"""玛利亚内门段。局部放样完成后沿实际压缩半径弯曲，所有垂直高度保持米制。"""

from math import ceil, cos, pi, sin, sqrt

from aotgen.core.geometry import Mesh, seeded

LEFT = -260
RIGHT = 370
GATE_HALF = 6.0
COPING = 1.36
PLINTH = 2.2


def _bend(mesh, district, radius):
    gx, gy, _ = district["inner_gate_m"]
    front = gy - district["wall_thickness_parameter_m"] / 2

    def point(x, y, z):
        offset = (x - gx) ** 2
        return x, front + y + offset / (radius + sqrt(radius * radius - offset)), z

    mesh.verts = [point(*v) for v in mesh.verts]


def _bands(m, a, b, thickness, top):
    # 每个剖面自南侧墙脚沿外侧向上，经挑檐至北面，再回到墙脚。
    section = [
        (-0.24, 0),
        (-0.24, PLINTH - 0.34),
        (0.055, PLINTH),
        (0.055, top - COPING),
        (-0.34, top - 1.02),
        (-0.34, top - 0.76),
        (-0.21, top - 0.76),
        (-0.21, top - 0.39),
        (-0.49, top - 0.39),
        (-0.49, top),
        (thickness + 0.25, top),
        (thickness + 0.25, top - 0.35),
        (thickness, top - 0.65),
        (thickness, 0),
    ]
    for i, ((y, z), (v, w)) in enumerate(zip(section, section[1:])):
        mat = (
            "stone"
            if i in (0, 5, 6, 11)
            else "trim"
            if i in (1, 4, 8, 9, 10)
            else "wall"
        )
        m.face(mat, [(a, y, z), (b, y, z), (b, v, w), (a, v, w)])


def _block_rows(m, a, b, z0, z1):
    # 实体墙芯承托微凹灰缝。M2 逐块建最外层表皮，近处可以量读砌块尺寸。
    count = ceil((z1 - z0) / 1.48)
    for i in range(count):
        h = (z1 - z0) / count
        z = z0 + i * h + 0.015
        end = z0 + (i + 1) * h - 0.015
        width = 1.85 + m.rng.uniform(-0.11, 0.09)
        n = ceil((b - a) / width)
        for j in range(n + i % 2):
            # 错缝行两端各用半砖收口，完整砌块长度不超过两米。
            shift = 0.5 if i % 2 else 0
            x0 = (a if not j else a + (j - shift) * (b - a) / n) + 0.014
            x1 = (
                b if j == n - 1 + i % 2 else a + (j + 1 - shift) * (b - a) / n
            ) - 0.014
            y = m.rng.uniform(0.0, 0.016)
            m.face("wall", [(x0, y, z), (x1, y, z), (x1, y, end), (x0, y, end)])


def _piers(m, x, top):
    # 顶部排水口埋在压顶之下，竖向接缝只在墙脚和檐口加厚。
    m.box("wall", (x, -0.031, top / 2), (0.255, 0.26, top - 2.94), 0)
    m.box("stone", (x, -0.162, 1.24), (0.83, 0.55, 2.48), 0)
    m.box("trim", (x, -0.23, 2.52), (0.94, 0.62, 0.16), 0)
    m.box("stone", (x, -0.238, top - 2.04), (0.80, 0.64, 1.40), 0)
    m.box("dark", (x, -0.57, top - 1.925), (0.48, 0.042, 0.50), 0)
    m.box("trim", (x, -0.51, top - 2.21), (0.78, 0.99, 0.17), 0)
    for dx in (-0.31, 0.31):
        m.box("stone", (x + dx, -0.58, top - 2.055), (0.14, 0.88, 0.19), 0)


def _solid_wall(m, a, b, t, top):
    count = ceil((b - a) / 5.98)
    for i in range(count):
        left = a + i * (b - a) / count
        right = a + (i + 1) * (b - a) / count
        _bands(m, left, right, t, top)
        if i % 3 == 1:
            _piers(m, (left + right) / 2, top)
        elif m.lod < 2:
            m.box(
                "stone", ((left + right) / 2, -0.135, top - 1.73), (0.32, 0.46, 0.67), 0
            )
    if m.lod == 0:
        _block_rows(m, a, b, PLINTH, top - COPING)
    if m.lod < 2:
        for z in (14.04, 25.89, 37.75):
            for i in range(count):
                center = a + (i + 0.5) * (b - a) / count
                m.box(
                    "stone",
                    (center, -0.036, z),
                    ((b - a) / count - 0.016, 0.184, 0.095),
                    0,
                )


def _arch(m, center, half, spring, rise, t, top, base):
    """城门和水门都留出实际贯穿的拱腹，下沿与地面或水面相交。"""
    n = (36, 22, 14)[m.lod]
    points = [
        (center - half * cos(pi * i / n), spring + rise * sin(pi * i / n))
        for i in range(n + 1)
    ]
    for (x, z), (u, v) in zip(points, points[1:]):
        m.face("stone", [(x, 0, z), (x, t, z), (u, t, v), (u, 0, v)])
        m.face(
            "wall",
            [
                (x, 0.055, z),
                (u, 0.055, v),
                (u, 0.055, top - COPING),
                (x, 0.055, top - COPING),
            ],
        )
        m.face(
            "wall", [(u, t, v), (x, t, z), (x, t, top - COPING), (u, t, top - COPING)]
        )
    for s in (-1, 1):
        x = center + half * s
        ps = [(x, 0, base), (x, t, base), (x, t, spring), (x, 0, spring)]
        m.face("stone", ps if s < 0 else ps[::-1])
    # 门洞上方和两侧墙体平齐，压顶连续。
    a, b = center - half, center + half
    m.box("wall", (center, t / 2, top - COPING / 2), (2 * half, t, COPING), 0)
    m.box("trim", (center, -0.246, top - 0.195), (2 * half, 0.49, 0.39), 0)
    m.box("stone", (center, -0.14, top - 0.89), (2 * half, 0.4, 0.26), 0)
    if m.lod < 2:
        _block_rows(m, a, b, spring + rise + 1.6, top - COPING)
        for z in (25.89, 37.75):
            m.box("stone", (center, -0.058, z), (2 * half - 0.012, 0.22, 0.095), 0)


def _arch_ring(m, x, r, spring, rise, extra, depth, n, mat):
    for i in range(n):
        u, v = (i + 0.008) * pi / n, (i + 0.992) * pi / n
        stone = [
            (x - (r + w) * cos(theta), spring + (rise + w) * sin(theta))
            for w, theta in ((0, u), (0, v), (extra, v), (extra, u))
        ]
        key = i == n // 2
        m.panel("trim" if key else mat, stone, -depth - (0.18 if key else 0), 0.07)


def _timbers(m, cx, width, spring, rise, y):
    # 双扇木门居于隧道深处。门板单独按拱腹净高裁切。
    n = (32, 16, 8)[m.lod]
    w = width * 2 / n
    for i in range(n):
        a = -width + w * i
        b = a + w
        za, zb = [spring + rise * sqrt(max(0, 1 - (x / width) ** 2)) for x in (a, b)]
        m.panel(
            "wood",
            [(cx + a, 0), (cx + b, 0), (cx + b, zb), (cx + a, za)],
            y - 0.005 * (i % 3),
            y + 0.37,
        )
    for side in (-1, 1):
        x = cx + side * width / 2
        m.box(
            "iron",
            (cx + side * 0.15, y - 0.087, spring / 2 + 0.48),
            (0.24, 0.14, spring + 0.96),
            0,
        )
        for z in (1.1, 4.4, 7.7, 10.5):
            m.box("iron", (x, y - 0.206, z), (width - 0.18, 0.11, 0.24), 0)
            if not m.lod:
                for s in range(6):
                    u = cx + side * (0.52 + s * (width - 1) / 5)
                    m.cyl("trim", (u, y - 0.26, z), (u, y - 0.312, z), 0.056, 6)
        m.beam(
            "wood",
            (cx + side * 0.33, y - 0.08, 1.18),
            (cx + side * (width - 0.21), y - 0.08, 7.5),
            0.38,
            0.10,
            0,
        )


def _rose(m, x, z, r):
    for i in range(6):
        angle = i * pi / 3 + 0.21
        u, v = x + cos(angle) * r * 0.59, z + sin(angle) * r * 0.59
        m.ball("trim", (u, -1.665, v), (0.90 * r, 0.21, 0.90 * r), 6, 3)
    m.ball("stone", (x, -1.82, z), (0.81 * r, 0.3, 0.81 * r), 8, 4)


def _crest(m, x, z):
    outer = [
        (x + u, z + v)
        for u, v in (
            (-1.87, 2.06),
            (1.87, 2.06),
            (1.81, -0.56),
            (1.25, -1.63),
            (0, -2.47),
            (-1.25, -1.63),
            (-1.81, -0.56),
        )
    ]
    m.panel("trim", outer, -1.42, -0.078)
    inner = [(x + (u - x) * 0.91, z + (v - z) * 0.91) for u, v in outer]
    m.panel("dark", inner, -1.56, -1.38)
    if m.lod < 2:
        for sign in (-1, 1):
            _rose(m, x + 0.72 * sign, z + 0.34 + sign * 0.64, 0.78)
            m.beam(
                "stone",
                (x + 0.72 * sign, -1.62, z + 0.34 + sign * 0.64),
                (x - 0.26 * sign, -1.62, z - 1.63),
                0.095,
                0.12,
                0,
            )


def _gate_piers(m, cx, half, top, relief):
    for s in (-1, 1):
        x = cx + s * (half + 2.77)
        m.box("stone", (x, -0.70, 12.19), (2.75, 1.72, 24.38), 0)
        m.box("trim", (x, -1.07, 1.39), (3.47, 2.31, 2.78), 0)
        for z in (2.78, 9.5, 16.8, 23.9):
            m.box("trim", (x, -0.95, z), (3.23, 2.14, 0.39), 0)
        for z in (5.82, 13.12, 20.42):
            m.box("wall", (x, -1.62, z), (1.93, 0.2, 6.32), 0)
            for dx in (-0.73, 0.73):
                m.box("trim", (x + dx, -1.75, z), (0.12, 0.23, 6.15), 0)
        for dz in (1.31, 3.77, 6.23, 8.69, 11.15):
            m.box("stone", (x, -0.15, top - dz - 1.0), (0.66, 0.29, 1.41), 0)
        m.beam("stone", (x, -0.19, 24.02), (x, -0.19, top - 1.34), 0.29, 0.26, 0)
    m.box("trim", (cx, -0.90, 24.61), (2 * half + 9.12, 2.35, 0.60), 0)
    m.box("stone", (cx, -0.74, 23.84), (2 * half + 8.87, 2.02, 0.41), 0)
    for i in range(-4, 5):
        m.box("stone", (cx + i * 1.49, -0.71, 23.26), (0.55, 1.61, 0.84), 0)
    if not relief:
        _crest(m, cx, 20.33)


def _portal(mesh, cx, half, t, top, water, relief=False):
    spring, rise, base = (3.9, 7.1, -3.0) if water else (9.5, 6.0, 0.0)
    _arch(mesh, cx, half, spring, rise, t, top, base)
    _arch_ring(mesh, cx, half, spring, rise, 1.16, 0.87, 33 if water else 23, "stone")
    _arch_ring(mesh, cx, half + 1.16, spring, rise + 1.16, 0.28, 1.02, 19, "trim")
    for side in (-1, 1):
        u = cx + side * (half + 0.57)
        mesh.box(
            "stone", (u, -0.389, (spring + base) / 2), (1.14, 0.966, spring - base), 0
        )
        mesh.box("trim", (u, -0.424, spring - 0.25), (1.64, 1.325, 0.41), 0)
        if water:
            mesh.box("wall", (u + side * 1.84, -0.495, 5.98), (2.71, 1.47, 17.7), 0)
            mesh.box("trim", (u + side * 1.84, -0.59, 14.91), (3.16, 2.15, 0.46), 0)
    if water:
        for side in (-1, 1):
            mesh.box(
                "stone",
                (cx + side * half * 0.68, t / 2, 2.91),
                (1.06, t - 0.58, 11.76),
                0,
            )
            mesh.box(
                "trim",
                (cx + side * half * 0.68, t / 2, 3.68),
                (1.53, t - 0.33, 0.47),
                0,
            )
        mesh.box("stone", (cx, t / 2, 4.23), (2 * half, t - 0.86, 0.72), 0)
        mesh.box("trim", (cx, t / 2, 4.68), (2 * half, t - 0.57, 0.25), 0)
        mesh.box("stone", (cx, -0.47, 13.52), (2 * half + 5, 1.31, 0.55), 0)
    else:
        _timbers(mesh, cx, half, spring, rise, 3.65)
        _gate_piers(mesh, cx, half, top, relief)


def wall_features(spec, seed, lod, relief=False):
    district, world = spec["district"], spec["world"]
    radius = world["wall_radius_real_km"]["maria"] * 1000 * world["distance_scale"]
    t, top = district["wall_thickness_parameter_m"], world["wall_height_m"]
    gate = district["inner_gate_m"][0]
    canal = district["canal"]
    port, half = canal["center_x_m"], canal["width_m"] / 2
    m = Mesh(seeded(seed, "KW_Maria"), lod)
    for a, b in (
        (LEFT, gate - GATE_HALF),
        (gate + GATE_HALF, port - half),
        (port + half, RIGHT),
    ):
        _solid_wall(m, a, b, t, top)
    for x in (LEFT, RIGHT):
        ps = [(x, 0, 0), (x, t, 0), (x, t, top), (x, 0, top)]
        m.face("wall", ps if x == RIGHT else ps[::-1])
    _bend(m, district, radius)
    yield "KW_Maria", m, []
    for key, cx, r, water in (
        ("KW_InnerGate", gate, GATE_HALF, False),
        ("KW_Watergate", port, half, True),
    ):
        m = Mesh(seeded(seed, key), lod)
        _portal(m, cx, r, t, top, water, relief)
        _bend(m, district, radius)
        yield key, m, []
    if relief:
        from .garrison import crest

        emblem = Mesh(seeded(seed, "KW_Garrison"), lod)
        crest(emblem, gate)
        _bend(emblem, district, radius)
        yield "KW_Garrison", emblem, []
