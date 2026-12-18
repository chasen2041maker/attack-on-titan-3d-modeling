"""折线接缝共用角平分线断面。拱顶、泄水沟、路缘和街沿按同一里程铺设。"""

from math import ceil, cos, dist, sin

from aotgen.core.geometry import Mesh, seeded
from aotgen.layout.plots import _dot, _perp, _step, _unit
from aotgen.layout.street_height import (
    BASE,
    CURB_IN,
    CURB_OUT,
    KERB_Z,
    PAVE,
    PAVE_Z,
    ROAD_EDGE,
    SQUARE_Z,
    crosswalk,
    crown,
)


def _offsets(points):
    normals = [_perp(_unit(a, b)) for a, b in zip(points, points[1:])]
    yield normals[0]
    for a, b in zip(normals, normals[1:]):
        gain = 1 + _dot(a, b)
        if gain <= 0:
            raise ValueError("道路不能在同一节点原路折返")
        yield tuple((x + y) / gain for x, y in zip(a, b))
    yield normals[-1]


def _at_edge(base, point, tangent, bounds):
    """最外一排沿切线投到样板边界，避免斜街末端的路缘缩成零面积。"""
    for axis in (0, 1):
        if base[axis] in (bounds[0][axis], bounds[1][axis]) and tangent[axis]:
            return _step(point, tangent, (base[axis] - point[axis]) / tangent[axis])
    return point


def _face(m, key, pa, pb, pc, pd, side):
    vertices = (pa, pb, pc, pd) if side == 1 else (pd, pc, pb, pa)
    m.face(key, vertices)


def _seal(m, points, side):
    m.face("stone", points if side > 0 else points[::-1])


def _edge(m, sample, low, high, half, side, index):
    # 路缘由微小斜口和逐块退缝组成，沟内深色细带帮助低角度读出拱度。
    top = KERB_Z + (m.rng.uniform(-0.003, 0.003) if not m.lod else 0)
    curb = (
        (half, ROAD_EDGE),
        (half + CURB_IN, top - 0.018),
        (half + 0.028, top),
        (half + CURB_OUT, top),
        (half + CURB_OUT + 0.008, PAVE_Z),
        (half + PAVE, PAVE_Z),
        (half + PAVE, BASE),
    )
    if m.lod == 2:
        curb = (
            (half, ROAD_EDGE),
            (half + 0.015, top),
            (half + PAVE, PAVE_Z),
            (half + PAVE, BASE),
        )
    left = [sample(low, d * side, z) for d, z in curb]
    right = [sample(high, d * side, z) for d, z in curb]
    for k, (a, b, c, d) in enumerate(zip(left, right, right[1:], left[1:])):
        key = "stone" if k < len(curb) - 3 or index % 4 else "trim"
        _face(m, key, a, b, c, d, side)
    for f, ring, sign in ((low, left, -side), (high, right, side)):
        p = sample(f, side * half, BASE)
        for a, b in zip(ring, ring[1:]):
            _seal(m, [p, b, a], sign)


def _sidewalk(m, sample, road, roads, block, length, side):
    count = max(1, ceil(length / (1.21, 2.76, 4.80)[m.lod]))
    half = road["width_m"] / 2
    for i in range(count):
        x, y, _ = sample((i + 0.5) / count, (half + PAVE / 2) * side, 0)
        if crosswalk(x, y, road, roads, block):
            continue
        gap = 0.006 / length
        _edge(m, sample, i / count + gap, (i + 1) / count - gap, half, side, i)


def _station(a, b, u, v, bounds):
    tangent = _unit(a, b)

    def at(t, d, z):
        p = _at_edge(a, _step(a, u, d), tangent, bounds)
        q = _at_edge(b, _step(b, v, d), tangent, bounds)
        xy = tuple(x + t * (y - x) for x, y in zip(p, q))
        return (*xy, z)

    return at


def _crown(m, sample, profile, side):
    for i, ((a, z), (b, y)) in enumerate(zip(profile, profile[1:])):
        key = "paving" if i < 2 else "dark"
        _face(
            m,
            key,
            sample(0, a * side, z),
            sample(1, a * side, z),
            sample(1, b * side, y),
            sample(0, b * side, y),
            side,
        )
    edge, height = profile[-1]
    _face(
        m,
        "stone",
        sample(0, edge * side, height),
        sample(1, edge * side, height),
        sample(1, edge * side, BASE),
        sample(0, edge * side, BASE),
        side,
    )


def _run(m, road, roads, block):
    # 桥面与两岸斜坡由石桥构件负责，不向运河下方继续铺路。
    points = road["points_m"]
    if road["id"] == block["bridge"]["road_id"]:
        x, y = block["bridge"]["center_m"]
        points = [p for p in points if p[0] < x - 29] + [(x - 29, y)]
    offsets = list(_offsets(points))
    profile = crown(road["width_m"])
    for a, b, u, v in zip(points, points[1:], offsets, offsets[1:]):
        sample = _station(a, b, u, v, block["bounds_m"])
        for side in (-1, 1):
            _crown(m, sample, profile, side)
            _sidewalk(m, sample, road, roads, block, dist(a, b), side)


def _square(m, market):
    x, y = market["center_m"]
    w, d = market["size_m"]
    low = BASE - 0.008
    m.box("paving", (x, y, (SQUARE_Z + low) / 2), (w, d, SQUARE_Z - low), 0)
    # 以井台为中心铺两圈放射状石块，保持中间开放。
    for r in (1.48, 2.04):
        for i in range(24):
            a, b = i * 0.261799 + 0.004, (i + 1) * 0.261799 - 0.004
            points = [
                (x + radius * cos(t), y + radius * sin(t), SQUARE_Z + 0.013)
                for radius, t in ((r, a), (r + 0.533, a), (r + 0.533, b), (r, b))
            ]
            m.face("stone" if i % 3 else "trim", points)


def _terrain(m, spec):
    (x0, y0), (x1, y1) = spec["sample_block"]["bounds_m"]
    canal = spec["district"]["canal"]
    cx, w = canal["center_x_m"], canal["width_m"]
    for a, b in ((x0, cx - w / 2), (cx + w / 2, x1)):
        m.face("paving", [(a, y0, BASE), (b, y0, BASE), (b, y1, BASE), (a, y1, BASE)])


def roads(spec, seed, lod):
    """生成两岸地面和路面。道路不产生阻挡面，步行按断面取足底高度。"""
    m = Mesh(seeded(seed, "SM_Streets"), lod)
    block = spec["sample_block"]
    _terrain(m, spec)
    _square(m, block["market"])
    for road in spec["streets"]["roads"]:
        _run(m, road, spec["streets"]["roads"], block)
    yield "SM_Streets", m, []
