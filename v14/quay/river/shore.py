"""复用原桥、西码头及三条船。沿石岸铺阶口、污迹和护栏。"""

from math import ceil, sin, cos
from aotgen.core.geometry import Mesh, seeded
from aotgen.layout import finish
from aotgen.layout.street_height import BASE
from aotgen.layout.waterfront_boats import boats
from aotgen.layout.waterfront_bridge import build_bridge
from aotgen.layout.waterfront_canal import build_wharf, _bank_fence
from aotgen.layout.waterfront_height import (
    wharf,
    bridge_profile,
    WHARF_Z,
    WHARF_WIDTH,
    WATER_Z,
    RISER,
    STAIRS_COUNT,
    STAIRS_RUN,
)
from quay.cargo.deck import NORTH, SOUTH, BANK, STAIRS
from .channel import plane

BOAT_SHIFT = 34.0


def landmarks(spec, seed, lod):
    for key, builder in (("SM_StoneBridge", build_bridge), ("SM_Quay", build_wharf)):
        model = Mesh(seeded(seed, key), lod)
        builder(model, spec)
        finish.assign(key, model)
        yield key, model
    # 保留原西栈桥的构件和缝口，把支撑衬板置于踏面之下。
    liner = Mesh(seeded(seed, "SM_WharfLiner"), lod)
    base, a, b, stairs = wharf(spec)
    plane(liner, "wood", base, a, base + WHARF_WIDTH, b, WHARF_Z - 0.012)
    for start, end in stairs:
        step = STAIRS_RUN / STAIRS_COUNT
        for i in range(STAIRS_COUNT):
            x = base + i * step
            z = -RISER * (i + 1)
            plane(liner, "quay", x, start, x + step, end, z - 0.003)
    yield "SM_WharfLiner", liner
    for key, mesh, _ in boats(spec, seed, lod):
        if key == "PR_Lighter03":
            # 原来的第三条船与新货台相交，只沿东岸北移，保持甲板和系缆的相对位置。
            mesh.verts = [(x, y + BOAT_SHIFT, z) for x, y, z in mesh.verts]
        finish.assign(key, mesh)
        yield key, mesh


def _wall_course(m, x, side, a, b, z, top, material, stagger):
    step = 1.81 if m.lod == 0 else 3.51
    count = ceil((b - a) / step)
    for i in range(count):
        lo = a if not i else a + (b - a) * (i + stagger) / count
        hi = b if i == count - 1 else a + (b - a) * (i + 1 + stagger) / count
        depth = 0.526 if material == "curb" else 0.462
        nose = m.rng.uniform(0.023, 0.044)
        key = material
        if material == "quay" and m.rng.random() < 0.156:
            key = "damp" if z < -1.0 else "stone"
        shape = (depth + nose, hi - lo - 0.011, top - z)
        m.box(
            key,
            (x + side * (depth - nose) * 0.5, (lo + hi) * 0.5, (z + top) * 0.5),
            shape,
            0.011 if material == "curb" else 0.005,
        )


def _revetment(m, x, side, c, stairs):
    # 台阶口把墙面收至岸线，避免压顶侵入首级。湿色带上缘略高于水面。
    length = c.north - c.tail
    m.box(
        "damp",
        (x + side * 0.201, (c.tail + c.north) / 2, -1.74),
        (0.392, length, 3.28),
        0,
    )
    offset = c.tail
    intervals = []
    for a, b in stairs:
        intervals.append((offset, a))
        m.box(
            "quay",
            (x + side * 0.214, (a + b) / 2, BASE - 1.51),
            (0.428, b - a, 2.98),
            0,
        )
        offset = b
    intervals.append((offset, c.north))
    for a, b in intervals:
        for z, top, mat, stagger in [
            (WATER_Z - 0.83, WATER_Z - 0.055, "damp", 0),
            (WATER_Z - 0.052, WATER_Z + 0.134, "damp", 0.4),
            (WATER_Z + 0.138, -0.934, "quay", 0),
            (-0.928, -0.254, "quay", 0.49),
            (-0.251, 0.043, "curb", 0),
        ]:
            _wall_course(m, x, side, a, b, z, top, mat, stagger)


def _rings(m, x, y):
    m.cyl("cast", (x, y, -0.71), (x, y, 0.123), 0.12, 9)
    for z in (-0.5, -0.05, 0.07):
        m.cyl("iron", (x, y, z), (x, y, z + 0.053), 0.136, 9)
    if m.lod:
        return
    for i in range(18):
        a, b = i * 0.349066, (i + 1) * 0.349066
        m.cyl(
            "band",
            (x - 0.121, y + 0.096 * cos(a), -0.173 + 0.096 * sin(a)),
            (x - 0.121, y + 0.096 * cos(b), -0.173 + 0.096 * sin(b)),
            0.018,
            6,
        )


def _ivy(m, x, y, side):
    # 向水侧垂下的常春藤，叶片沿茎交替并带中脊。
    for i in range(4):
        dy = y + i * 0.136
        prev = (x - side * 0.034, dy, 0.021)
        n = m.rng.randint(7, 18)
        for j in range(n):
            z = -j * 0.086
            u = x - side * (0.085 + 0.04 * sin(j * 0.6))
            v = dy + 0.053 * sin(j * 0.72)
            current = (u, v, z)
            m.cyl("oakshade", prev, current, 0.008, 4)
            prev = current
            leaf = m.rng.choice(["oakleaf", "oakshade", "leaf2", "oaklight"])
            s = (-1) ** j
            size = m.rng.uniform(0.081, 0.157)
            a = current
            b = (u - side * 0.029, v + s * size * 0.65, z + 0.12 * size)
            c = (u - side * 0.066, v + s * size, z - 0.94 * size)
            d = (u - side * 0.026, v + s * size * 0.08, z - 0.81 * size)
            p = (u - side * 0.086, v + s * size * 0.45, z - 0.36 * size)
            faces = [(0, 1, 4), (1, 2, 4), (2, 3, 4), (3, 0, 4)]
            m.poly(
                leaf, [a, b, c, d, p], faces if s == side else [f[::-1] for f in faces]
            )


def _fenders(m, x, y, side):
    u = x - side * 0.164
    for offset in (-0.445, 0.445):
        v = y + offset
        m.cyl("wood", (u, v, WATER_Z - 0.44), (u, v, 0.218), 0.116, 10, 0.136)
        for z in (-1.068, -0.248, 0.093):
            m.cyl("iron", (u, v, z), (u, v, z + 0.073), 0.151, 10)
    for z in (-1.086, -0.265):
        m.box("wood", (u - side * 0.12, y, z), (0.142, 1.195, 0.197), 0.006)


def banks(spec, c, seed, lod):
    if abs(c.east - BANK) > 1e-6:
        raise ValueError("货运岸线与规格不合")
    _, cy, *_ = bridge_profile(spec)
    _, a, b, western = wharf(spec)
    for side, x, tag, stairs, gap in [
        (-1, c.west, "West", western, (a - 0.32, b + 0.31)),
        (1, c.east, "East", STAIRS, (SOUTH - 0.3, NORTH + 0.3)),
    ]:
        key = "SM_Bank_" + tag
        m = Mesh(seeded(seed, key), lod)
        _revetment(m, x, side, c, stairs)
        for lo, hi in (
            (c.tail + 0.45, cy - 3.38),
            (cy + 3.38, gap[0]),
            (gap[1], c.shape.front(x) - 6.28),
        ):
            _bank_fence(m, x, lo, hi)
        finish.assign("SM_Canal", m)
        yield key, m
        details = Mesh(seeded(seed, key + "_Fittings"), lod)
        for y in (-4.8, 14.2, 39.4, 158.1):
            _fenders(details, x, y, side)
        if side > 0:
            for y in (123.14, 136.47):
                _rings(details, x - 0.087, y)
        if not lod:
            for y in (
                -32.4,
                -10.28,
                -5.35,
                2.92,
                12.4,
                19.65,
                31.4,
                32.51,
                42.37,
                121.21,
                141.37,
                139.1,
                155.73,
                161.88,
                166.01,
            ):
                _ivy(details, x, y + details.rng.uniform(-0.55, 0.55), side)
        yield key + "_Fittings", details
