"""在 Blender 已求值的可见网格上独立检验桥面、两岸台阶、码头与桥头新街。"""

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
                (x.max(-1) < 102)
                | (x.min(-1) > 186)
                | (y.max(-1) < 24)
                | (y.min(-1) > 168)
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
        raise ValueError("河岸缺少可检测实体网格")
    return BVHTree.FromPolygons(vertices, faces, all_triangles=True), owners


def _body_samples(radius):
    """外圈十六方向、内圈八方向，采样人体占用的水平圆盘。"""
    return [
        (r * math.cos(math.tau * i / n), r * math.sin(math.tau * i / n))
        for r, n in ((radius, 16), (radius / 2, 8))
        for i in range(n)
    ]


def _spans(path):
    """将导览路径按实际长度分段，阶梯两侧均不跳过。"""
    for a, b in zip(path, path[1:]):
        n = math.ceil(math.dist(a, b) / STEP)
        for i in range(1, n + 1):
            point = tuple(u + (v - u) * i / n for u, v in zip(a, b))
            yield point


def _samples(path):
    yield (*path[0], True)
    for x, y in _spans(path):
        yield x, y, True
    # 对两岸、桥头和跨河桥面做独立规则网格检测，兼顾离开自动路线后的手动行走。
    for x0, x1, y0, y1 in (
        (103, 185, 24.9, 30),
        (106, 120, 30, 85),
        (140, 153, 30, 167),
    ):
        for i in range(round((x1 - x0) / SIDE_STEP) + 1):
            for j in range(round((y1 - y0) / SIDE_STEP) + 1):
                yield (x0 + i * SIDE_STEP, y0 + j * SIDE_STEP, False)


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


def _crossings(bvh, owners, nav, route):
    """向桥栏主动撞击，记录几何命中和净距。每个踏步单独核对支撑面。"""
    rails = []
    stairs = []
    issues = []
    for x in (114.0, 130.0, 145.0):
        y = route.BRIDGE_Y
        start = nav.place(x, y)
        for side in (-1, 1):
            stop = nav.advance(start, 0, side * 5)
            p, _, tri, _ = bvh.ray_cast((x, y, nav.floor(x, y) + 0.50), (0, side, 0), 4)
            record = dict(
                start=start,
                stop=stop,
                hit=list(p) if p else None,
                name=owners[tri] if p else "void",
                clearance_m=(p.y - stop[1]) * side if p else None,
            )
            rails.append(record)
            if p is None or not route.RADIUS_M <= record["clearance_m"] <= 0.65:
                issues.append(record)
    tread = route.STAIRS_RUN / route.STAIRS_COUNT
    for edge, direction, centers in (
        (route.WEST_EDGE, 1, route.WEST_STAIRS),
        (route.EAST_EDGE, -1, route.CARGO_Y),
    ):
        for y in centers:
            for i in range(route.STAIRS_COUNT):
                x = edge + direction * (i + 0.5) * tread
                eye = nav.place(x, y)
                expected = -route.RISER * (i + 1)
                p, _, tri, _ = bvh.ray_cast((x, y, expected + 1.0), (0, 0, -1), 1.25)
                record = dict(
                    x=x,
                    y=y,
                    step=i + 1,
                    target_z=expected,
                    actual_z=p.z if p else None,
                    name=owners[tri] if p else "void",
                )
                stairs.append(record)
                if (
                    not eye
                    or p is None
                    or abs(p.z - expected) > 0.02
                    or abs(eye[2] - route.EYE_M - expected) > 0.001
                ):
                    issues.append(record)
    return dict(stairs=stairs, rails=rails, issues=issues)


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
        crossings=_crossings(bvh, owners, nav, route),
        route_sha256=hashlib.sha256(
            (folder / "walk/route.py").read_bytes()
        ).hexdigest(),
        horizontal=_through(bvh, owners, data, nav, route.RADIUS_M),
        model=model.name,
        navigation_sha256=hashlib.sha256(
            (folder / "walk/quay.json").read_bytes()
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
    print("QUAY_BVH", result["counts"], result["issues"][:2], flush=True)
    if (
        result["counts"]["center"] < 4000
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
