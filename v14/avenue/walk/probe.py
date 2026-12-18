"""在 Blender 已求值的可见网格上独立检验脚下路面和两个门洞。"""

import hashlib
import json
import math
from pathlib import Path
import sys
from collections import Counter

import bpy
from mathutils.bvhtree import BVHTree
import numpy as np


LOW = -0.125
HIGH = 1.90
LANE_HALF = 4.30
STEP = 0.1
SIDE_STEP = 0.2
SUPPORT_EPS = 0.06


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
                (x.max(-1) < -6)
                | (x.min(-1) > 6)
                | (y.max(-1) < -203)
                | (y.min(-1) > 197)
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
        raise ValueError("主街缺少可检测实体网格")
    return BVHTree.FromPolygons(vertices, faces, all_triangles=True), owners


def _body_samples(radius):
    """外圈十六方向、内圈八方向，采样人体占用的水平圆盘。"""
    return [
        (r * math.cos(math.tau * i / n), r * math.sin(math.tau * i / n))
        for r, n in ((radius, 16), (radius / 2, 8))
        for i in range(n)
    ]


def _intersect(bvh, x, y, offsets):
    for dx, dy in offsets:
        point, _, tri, _ = bvh.ray_cast(
            (x + dx, y + dy, HIGH), (0, 0, -1), HIGH - SUPPORT_EPS
        )
        if point is not None:
            return tri, point
    return None


def _trace(bvh, owners, route, data, nav):
    offsets = _body_samples(route.RADIUS_M)
    counts = Counter()
    problems = []
    hi_delta = 0
    center_delta = 0
    for i in range(round((route.NORTH - route.SOUTH) / STEP) + 1):
        y = round(route.NORTH - i * STEP, 5)
        c, _ = route._center(data, y)
        for lateral in (
            -LANE_HALF,
            *(j * SIDE_STEP for j in range(-21, 22)),
            LANE_HALF,
        ):
            x = c + lateral
            overlap = _intersect(bvh, x, y, offsets)
            if not nav.place(x, y):
                if not overlap:
                    counts["excluded_without_body_hit"] += 1
                counts["excluded"] += 1
                continue
            if overlap:
                tri, point = overlap
                counts["body_intersections"] += 1
                if len(problems) < 50:
                    problems.append(
                        dict(x=x, y=y, body_hit=list(point), name=owners[tri])
                    )
            target = nav.floor(x, y)
            p, _, tri, _ = bvh.ray_cast((x, y, HIGH), (0, 0, -1), HIGH - LOW)
            counts["rays"] += 1
            if lateral == 0:
                counts["center"] += 1
            if p is None or abs(p.z - target) > SUPPORT_EPS:
                counts["exceptions"] += 1
                if lateral == 0:
                    counts["blocked_center"] += 1
                if len(problems) < 50:
                    problems.append(
                        dict(
                            x=x,
                            y=y,
                            lateral=lateral,
                            target_z=target,
                            actual_z=p.z if p else None,
                            name=owners[tri] if tri is not None else "void",
                        )
                    )
            else:
                hi_delta = max(hi_delta, abs(p.z - target))
                if lateral == 0:
                    center_delta = max(center_delta, abs(p.z - target))
    return dict(
        counts=counts,
        body_offsets_m=offsets,
        issues=problems,
        center_max_delta_m=center_delta,
        within_tolerance_max_delta_m=hi_delta,
    )


def _through(bvh, owners, data, radius):
    """逐段沿道路中心和人体两侧分层检查，覆盖不能被竖直射线检测的立墙。"""
    counts = Counter()
    issues = []
    levels = (0.10, 0.50, 1.00, 1.65, 1.85)
    for (ax, ay), (bx, by) in zip(data["path"], data["path"][1:]):
        delta = (bx - ax, by - ay, 0)
        distance = float(np.linalg.norm(delta))
        for shift in (-radius, 0, radius):
            for z in levels:
                point, _, tri, _ = bvh.ray_cast((ax + shift, ay, z), delta, distance)
                counts["rays"] += 1
                if point is not None:
                    counts["blocked"] += 1
                    issues.append(dict(position=list(point), name=owners[tri]))
    return dict(levels_m=levels, radius_m=radius, counts=counts, issues=issues)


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
        horizontal=_through(bvh, owners, data, route.RADIUS_M),
        model=model.name,
        navigation_sha256=hashlib.sha256(
            (folder / "walk/avenue.json").read_bytes()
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
    print("AVENUE_BVH", result["counts"], result["issues"][:2], flush=True)
    if (
        result["counts"]["center"] != round((route.NORTH - route.SOUTH) / STEP) + 1
        or result["counts"]["exceptions"]
        or result["horizontal"]["issues"]
        or result["counts"]["body_intersections"]
    ):
        raise RuntimeError("可走地带存在阻隔或地面不连续，请检查检测结果")


if __name__ == "__main__":
    args = sys.argv[sys.argv.index("--") + 1 :]
    check(Path(bpy.data.filepath), Path(args[0]), Path(args[1]))
