"""在 Blender 已求值的可见网格上独立检验运输街、西翼、墙根转弯与回城支路。"""

import hashlib
import json
import math
from pathlib import Path
import sys
from collections import Counter

import bpy
from mathutils.bvhtree import BVHTree
import numpy as np


LOW = -1.20
HIGH = 4.25
BODY_HEIGHT = 1.9
HEEL_M = 0.19
STEP = 0.1
SIDE_STEP = 0.40
SUPPORT_EPS = 0.06
VIEW_CLEAR_M = 2.0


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
                (x.max(-1) < -305)
                | (x.min(-1) > 8)
                | (y.max(-1) < -210)
                | (y.min(-1) > 205)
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
        raise ValueError("西城缺少可检测实体网格")
    return BVHTree.FromPolygons(vertices, faces, all_triangles=True), owners


def _body_samples(radius):
    """外圈十六方向、内圈八方向，采样人体占用的水平圆盘。"""
    return [
        (r * math.cos(math.tau * i / n), r * math.sin(math.tau * i / n))
        for r, n in ((radius, 16), (radius / 2, 8))
        for i in range(n)
    ]


def _spans(path):
    """将导览路径按实际长度分段，各路口均不跳过。"""
    for a, b in zip(path, path[1:]):
        n = math.ceil(math.dist(a, b) / STEP)
        for i in range(1, n + 1):
            point = tuple(u + (v - u) * i / n for u, v in zip(a, b))
            yield point


def _samples(path):
    yield (*path[0], True)
    for x, y in _spans(path):
        yield x, y, True
    # 沿各段法线横扫全幅路面，闭环端点和街道折角也要检测。
    for a, b in zip(path, path[1:]):
        run = math.dist(a, b)
        dx, dy = (b[0] - a[0]) / run, (b[1] - a[1]) / run
        spans = math.ceil(run / SIDE_STEP)
        for n in range(spans + 1):
            along = run * n / spans
            for j in range(-11, 12):
                if j:
                    yield (
                        a[0] + dx * along - dy * j * SIDE_STEP,
                        a[1] + dy * along + dx * j * SIDE_STEP,
                        False,
                    )


def _body(bvh, x, y, z, offsets):
    for dx, dy in offsets:
        point, _, tri, _ = bvh.ray_cast(
            (x + dx, y + dy, z + BODY_HEIGHT), (0, 0, -1), BODY_HEIGHT - HEEL_M
        )
        if point is not None:
            return tri, point
    return None


def _trace(bvh, owners, route, data, nav):
    offsets = _body_samples(route.RADIUS_M)
    counts = Counter()
    names = Counter()
    problems = []
    top, center = 0, 0
    low_z, high_z = HIGH, LOW
    for x, y, main in _samples(data["path"]):
        eye = nav.place(x, y)
        if not eye:
            counts["excluded"] += 1
            if main:
                counts["blocked_center"] += 1
                problems.append(dict(x=x, y=y, main=main, name="navigation"))
            continue
        target = eye[2] - route.EYE_M
        low_z = min(low_z, target)
        high_z = max(high_z, target)
        if main:
            counts["center"] += 1
        overlap = _body(bvh, x, y, target, offsets)
        if overlap:
            tri, point = overlap
            counts["body_intersections"] += 1
            names["body_" + owners[tri]] += 1
            if len(problems) < 100:
                problems.append(
                    dict(
                        x=x,
                        y=y,
                        main=main,
                        target_z=target,
                        body_hit=list(point),
                        name=owners[tri],
                    )
                )
        point, _, tri, _ = bvh.ray_cast(
            (x, y, target + BODY_HEIGHT), (0, 0, -1), target + BODY_HEIGHT - LOW
        )
        counts["rays"] += 1
        if point is None or abs(point.z - target) > SUPPORT_EPS:
            counts["exceptions"] += 1
            if main:
                counts["blocked_center"] += 1
            name = owners[tri] if tri is not None else "void"
            names["support_" + name] += 1
            if len(problems) < 100:
                problems.append(
                    dict(
                        x=x,
                        y=y,
                        main=main,
                        target_z=target,
                        actual_z=point.z if point else None,
                        name=name,
                    )
                )
            continue
        delta = abs(point.z - target)
        top = max(top, delta)
        if main:
            center = max(center, delta)
    return dict(
        counts=counts,
        body_offsets_m=offsets,
        issues=problems,
        problem_types=names,
        center_max_delta_m=center,
        within_tolerance_max_delta_m=top,
        elevation_m=[low_z, high_z],
    )


def _through(bvh, owners, data, nav, radius):
    """逐段沿导览中心和人体两侧分层检查，覆盖不能被竖直射线检测的立墙。"""
    counts = Counter()
    issues = []
    levels = (0.22, 0.50, 1.0, 1.65, 1.85)
    x, y = data["path"][0]
    for u, v in _spans(data["path"]):
        height = max(nav.floor(x, y), nav.floor(u, v))
        length = math.hypot(u - x, v - y)
        dx, dy = (u - x) / length, (v - y) / length
        for shift in (-radius, 0, radius):
            for z in levels:
                point, _, tri, _ = bvh.ray_cast(
                    (x - dy * shift, y + dx * shift, height + z), (dx, dy, 0), length
                )
                counts["rays"] += 1
                if point is not None:
                    counts["blocked"] += 1
                    issues.append(dict(position=list(point), name=owners[tri]))
        x, y = u, v
    return dict(levels_m=levels, radius_m=radius, counts=counts, issues=issues)


def _view_checks(bvh, owners, route, data, issues):
    """在每个预设点精确检查支撑高度、人体占用和眼前两米，补足横向采样的间隙。"""
    views = {}
    offsets = _body_samples(route.RADIUS_M)
    for key in route.VIEWS:
        eye, direction = route.pose(data, key)
        x, y, z = eye
        floor_z = z - route.EYE_M
        floor, _, face, _ = bvh.ray_cast(eye, (0, 0, -1), z - LOW)
        body = _body(bvh, x, y, floor_z, offsets)
        front, _, object_index, distance = bvh.ray_cast(eye, direction, VIEW_CLEAR_M)
        view = dict(
            key=key,
            eye_m=eye,
            support=owners[face] if floor is not None else None,
            support_delta_m=abs(floor.z - floor_z) if floor is not None else None,
            body_obstacle=owners[body[0]] if body else None,
            view_clear_m=VIEW_CLEAR_M if front is None else distance,
            view_obstacle=owners[object_index] if front is not None else None,
        )
        if (
            floor is None
            or view["support_delta_m"] > SUPPORT_EPS
            or body
            or front is not None
        ):
            issues.append(view)
        views[key] = view
    return views


def _crossings(bvh, owners, nav, route, data):
    """实测南弧贴墙路的转弯净距、双门洞横向阻挡，另逐点检查四格交叉。"""
    tests = []
    issues = []
    points = [
        (
            point,
            (
                (point[0]) / route.ARC_RADIUS,
                (point[1] - route.CENTER) / route.ARC_RADIUS,
            ),
        )
        for point in route.ARC_LINK[2:-2]
    ]
    for y in (route.CENTER, route.CENTER - 375):
        points.extend([((0, y), (sign, 0)) for sign in (-1, 1)])
    for point, (dx, dy) in points:
        start = nav.place(*point)
        stop = nav.advance(start, dx * 9, dy * 9)
        hit, _, tri, _ = bvh.ray_cast((*point, 1.1), (dx, dy, 0), 12)
        gap = (hit.x - stop[0]) * dx + (hit.y - stop[1]) * dy if hit else None
        record = dict(
            start=start,
            stop=stop,
            hit=list(hit) if hit else None,
            name=owners[tri] if hit else "void",
            clearance_m=gap,
        )
        tests.append(record)
        if gap is None or gap < route.RADIUS_M:
            issues.append(record)
    corner = []
    for x, y in _spans(route.turn_path()):
        eye = nav.place(x, y)
        p, _, tri, _ = bvh.ray_cast((x, y, BODY_HEIGHT), (0, 0, -1), BODY_HEIGHT - LOW)
        record = dict(
            x=x,
            y=y,
            eye=eye,
            actual_z=p.z if p else None,
            name=owners[tri] if p else "void",
        )
        corner.append(record)
        if not eye or not p or abs(eye[2] - route.EYE_M - p.z) > SUPPORT_EPS:
            issues.append(record)
    views = _view_checks(bvh, owners, route, data, issues)
    return dict(walls=tests, corner=corner, views=views, issues=issues)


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
            (folder / "walk/west.json").read_bytes()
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
    print("WEST_BVH", result["counts"], result["issues"][:2], flush=True)
    if (
        result["counts"]["center"] < 13000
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
