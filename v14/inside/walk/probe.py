"""在实际场景网格上测量十间室内的门洞、楼面、家具、脚下支撑和人体通行。"""

from pathlib import Path
import sys
import hashlib
import json
import math

import bpy
from mathutils.bvhtree import BVHTree
import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from west.walk.probe import LOW, HIGH, BODY_HEIGHT, STEP, SIDE_STEP, SUPPORT_EPS
from west.walk.probe import _through, _trace, _spans, _view_checks

MIN_CLEAR_WIDTH = 1.0
MIN_CLEAR_HEIGHT = 2.0


def geometry():
    """只裁去行人扫掠带的外部三角面，保留穿过路面的长边。"""
    vertices = []
    faces = []
    owners = []
    for instance in bpy.context.evaluated_depsgraph_get().object_instances:
        obj = instance.object
        if obj.type != "MESH" or obj.display_type in ("WIRE", "BOUNDS"):
            continue
        matrix = np.array(instance.matrix_world)

        def world(local):
            return local @ matrix[:3, :3].T + matrix[:3, 3]

        def outside(verts):
            x, y, z = np.moveaxis(verts, -1, 0)
            return (
                (x.max(-1) < -324)
                | (x.min(-1) > -39)
                | (y.max(-1) < 64)
                | (y.min(-1) > 139)
                | (z.max(-1) < LOW)
                | (z.min(-1) > HIGH)
            )

        if outside(world(np.array(obj.bound_box))):
            continue
        mesh = obj.data
        xyz = np.empty((len(mesh.vertices), 3), "f")
        mesh.vertices.foreach_get("co", xyz.ravel())
        tris = np.empty((len(mesh.loop_triangles), 3), "i")
        mesh.loop_triangles.foreach_get("vertices", tris.ravel())
        xyz = world(xyz)
        selected = tris[~outside(xyz[tris])]
        if len(selected):
            ids, index = np.unique(selected, return_inverse=True)
            faces.extend((index.reshape((-1, 3)) + len(vertices)).tolist())
            vertices.extend(xyz[ids].tolist())
            owners.extend([obj.name] * len(selected))
    if not faces:
        raise ValueError("西集街缺少可检测实体网格")
    return BVHTree.FromPolygons(vertices, faces, all_triangles=True), owners


def _door(bvh, owners, nav, route, room, issues):
    """在门槛中心实测门洞净宽与净高，并从内部横向逼近左右门框。"""
    x, y = (sum(p[i] for p in room["threshold"]) / 4 for i in range(2))
    sx, sy = room["route"][0][:2]
    length = math.hypot(x - sx, y - sy)
    dx, dy = (x - sx) / length, (y - sy) / length
    eye = nav.place(x, y)
    if not eye:
        raise ValueError(room["id"] + " 门槛中心被挡")
    foot = eye[2] - route.EYE_M
    origin = (x, y, foot + 1.1)
    overhead, _, top, _ = bvh.ray_cast(origin, (0, 0, 1), 2.0)
    height = overhead.z - foot if overhead is not None else None
    walls = []
    for side in (-1, 1):
        u, v = side * dy, -side * dx
        stop = nav.advance(eye, u * 2, v * 2)
        point, _, tri, distance = bvh.ray_cast(origin, (u, v, 0), 2)
        gap = (
            (point.x - stop[0]) * u + (point.y - stop[1]) * v
            if point is not None
            else None
        )
        row = dict(
            id=room["id"],
            side=side,
            clearance_m=gap,
            span_m=distance,
            name=owners[tri] if point is not None else None,
            start=eye,
            stop=stop,
        )
        if gap is None or gap + 0.0001 < route.RADIUS_M:
            issues.append(row)
        walls.append(row)
    width = sum(row["span_m"] or 0 for row in walls)
    door = dict(
        id=room["id"],
        width_m=width,
        height_m=height,
        lintel=owners[top] if overhead is not None else None,
        center_m=(x, y, foot),
    )
    if width < MIN_CLEAR_WIDTH or height is None or height < MIN_CLEAR_HEIGHT:
        issues.append(door)
    return door, walls


def _crossings(bvh, owners, nav, route, data):
    issues = []
    walls = []
    doors = {}
    for key, house in route.VIEWS.items():
        door, sides = _door(bvh, owners, nav, route, data["rooms"][house], issues)
        doors[key] = door
        walls.extend(sides)
    corner = []
    for x, y in _spans(route.turn_path()):
        eye = nav.place(x, y)
        p, _, tri, _ = bvh.ray_cast((x, y, BODY_HEIGHT), (0, 0, -1), BODY_HEIGHT - LOW)
        record = dict(
            x=x,
            y=y,
            eye=eye,
            actual_z=p.z if p is not None else None,
            name=owners[tri] if p is not None else "void",
        )
        corner.append(record)
        if not eye or p is None or abs(eye[2] - route.EYE_M - p.z) > SUPPORT_EPS:
            issues.append(record)
    views = _view_checks(bvh, owners, route, data, issues)
    return dict(walls=walls, doors=doors, views=views, corner=corner, issues=issues)


def check(model, folder, dest):
    """非交互的通行测量使用步行交付包，异常按原始世界坐标记录。"""
    sys.path.insert(0, str(folder))
    sys.dont_write_bytecode = True
    from walk import route

    data = route.load(folder / "walk")
    nav = route.viewer(data)
    bvh, owners = geometry()
    result = _trace(bvh, owners, route, data, nav)
    result.update(
        crossings=_crossings(bvh, owners, nav, route, data),
        route_sha256=hashlib.sha256(
            (folder / "walk/route.py").read_bytes()
        ).hexdigest(),
        horizontal=_through(bvh, owners, data, nav, route.RADIUS_M),
        model=model.name,
        navigation_sha256=hashlib.sha256(
            (folder / "walk/inside.json").read_bytes()
        ).hexdigest(),
        triangles=len(owners),
        step_m=STEP,
        side_step_m=SIDE_STEP,
        top_m=HIGH,
        limit_m=SUPPORT_EPS,
        objects=len(set(owners)),
        model_sha256=hashlib.sha256(model.read_bytes()).hexdigest(),
    )
    dest.write_text(
        json.dumps(result, ensure_ascii=False, indent=2) + "\n", encoding="utf8"
    )
    print("INSIDE_BVH", result["counts"], result["issues"][:2], flush=True)
    if (
        result["counts"]["center"] < 8200
        or result["counts"]["blocked_center"]
        or result["counts"]["exceptions"]
        or result["horizontal"]["issues"]
        or result["crossings"]["issues"]
        or result["counts"]["body_intersections"]
    ):
        raise RuntimeError("可走地带存在阻隔或地面不连续，请检查检测结果")


if __name__ == "__main__":
    args = sys.argv[sys.argv.index("--") + 1 :]
    check(Path(bpy.data.filepath), Path(args[0]), Path(args[1]))
