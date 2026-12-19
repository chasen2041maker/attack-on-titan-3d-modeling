"""八面石座与木构锥塔共用中轴。翼架停在田野上方，帆布沿弦向下垂。"""

from math import cos, sin, tan, pi, tau
from .joinery import INFILL, TIMBER, SIDES, turn, door, window

HUB_Z = 13.8
SHAFT_Y = -4.85
CANT = pi / 8
SLOPE = tan(CANT)
CAP_RADIUS = 2.31


def _ring(r, z):
    return [
        (
            r * sin(i * pi / 4 - CANT) / cos(CANT),
            -r * cos(i * pi / 4 - CANT) / cos(CANT),
            z,
        )
        for i in range(8)
    ]


def _band(m, key, r1, z1, r2, z2, seal=True):
    pts = _ring(r1, z1) + _ring(r2, z2)
    faces = [(j, (j + 1) % 8, 8 + (j + 1) % 8, 8 + j) for j in range(8)]
    if seal:
        faces.extend([tuple(reversed(range(8))), tuple(range(8, 16))])
    m.poly(key, pts, faces, (0, 0, 1))


def _plinth(m):
    # 石台在两扇门前各退到门框外缘，避免整圈贯穿门扇。
    for side in range(8):
        with turn(m, side * pi / 4):
            for sign in SIDES:
                gap = 0.704 if side in (0, 4) else 0.0
                pts = []
                for r, z in (
                    (3.7, -0.43),
                    (3.7, 0.48),
                    (3.78, 0.48),
                    (3.58, 0.67),
                    (3.47, 0.67),
                ):
                    pts.extend([(sign * gap, -r, z), (sign * r * SLOPE, -r, z)])
                for i in range(4):
                    m.face(
                        "quay" if not i else "curb",
                        [pts[j + 2 * i] for j in (0, 1, 3, 2)[::sign]],
                    )
                if gap:
                    m.face(
                        "quay",
                        [
                            pts[0],
                            pts[2],
                            (sign * gap, -3.478, 0.48),
                            (sign * gap, -3.478, -0.43),
                        ][::sign],
                    )
                    m.face(
                        "curb",
                        [pts[4], pts[6], pts[8], (sign * gap, -3.478, 0.48)][::sign],
                    )


def _stone_base(m, variant):
    _band(m, "stone", 3.53, -0.4, 3.40, 5.28)
    _plinth(m)
    _band(m, "curb", 3.51, 4.94, 3.57, 5.14)
    if not m.lod:
        for i in range(11):
            z = 0.676 + i * 0.387
            r = 3.53 - 0.13 * (z + 0.4) / 5.68
            _band(
                m,
                ("stone", "wall", "stone")[i % 3],
                r + 0.018,
                z,
                r + 0.009,
                z + 0.366,
                False,
            )
    for side in range(8):
        with turn(m, side * pi / 4):
            if side in (0, 4):
                door(m, 0, -3.533, 0.125, variant)
                m.box("stone", (0, -3.685, 0.034), (1.84, 0.49, 0.182), 0.018)
            elif side % 2 == 0:
                window(m, 0, -3.512, 1.26, variant, False, True)
            elif not m.lod:
                m.box("dark", (0, -3.479, 3.062), (0.283, 0.085, 0.825), 0.009)
                m.box("curb", (0, -3.535, 3.515), (0.52, 0.179, 0.097))


def _deck(m):
    _band(m, "trim", 4.21, 5.05, 4.21, 5.28)
    _band(m, "wood", 4.25, 5.255, 4.25, 5.365)
    if m.lod == 2:
        return
    half = 4.14 * SLOPE
    for side in range(8):
        with turn(m, side * pi / 4):
            for j in range(3):
                x = half * (j / 1.5 - 1)
                m.box("trim", (x, -4.14, 5.835), (0.111, 0.106, 1.062), 0.006)
                if not m.lod:
                    m.box("wood", (x, -4.14, 6.386), (0.143, 0.148, 0.076), 0.007)
            for z in (5.823, 6.312):
                m.box("wood", (0, -4.14, z), (2 * half + 0.024, 0.102, 0.071), 0.005)
            for sign in SIDES:
                x = sign * 1.934 * SLOPE
                m.beam(
                    "trim",
                    (x, -3.35, 3.612),
                    (x * 1.2, -4.152, 5.091),
                    0.161,
                    0.148,
                    0.011,
                )
                m.box("wood", (x * 1.2, -3.769, 5.022), (0.19, 1.078, 0.172), 0.009)


def _frame(m, variant):
    _band(m, INFILL[variant], 3.112, 5.27, 2.266, 12.225)
    for i in range(3):
        z = 5.41 + 3.365 * i
        r = 3.112 - 0.846 * (z - 5.27) / 6.955
        _band(m, TIMBER[variant], r + 0.14, z, r + 0.12, z + 0.198)
    for i in range(8):
        with turn(m, i * pi / 4):
            m.beam(
                "trim",
                (-3.13 * SLOPE, -3.134, 5.27),
                (-2.29 * SLOPE, -2.29, 12.311),
                0.174,
                0.177,
                0.01,
            )
            if i % 2:
                if m.lod < 2:
                    for j in range(2):
                        r1 = 3.104 - j * 0.41
                        r2 = r1 - 0.39
                        z = 5.575 + j * 3.365
                        k = (-1) ** (i + j + variant)
                        m.beam(
                            TIMBER[variant],
                            (k * (r1 * SLOPE - 0.124), -r1, z),
                            (-k * (r2 * SLOPE - 0.119), -r2, z + 3.235),
                            0.11,
                            0.137,
                        )
                        if not m.lod:
                            m.beam(
                                "wood",
                                (-k * (r1 * SLOPE - 0.112), -r1 + 0.04, z),
                                (k * (r2 * SLOPE - 0.107), -r2 + 0.04, z + 3.18),
                                0.099,
                                0.149,
                            )
            else:
                if i == 4:
                    start = len(m.verts)
                    door(m, 0, -3.119, 5.372, variant)
                    for k in range(start, len(m.verts)):
                        x, y, h = m.verts[k]
                        m.verts[k] = (x, y + (h - 5.372) * 0.12164, h)
                else:
                    _splayed_window(m, variant, 6.598, 2.96)
                _splayed_window(m, variant, 9.936, 2.555)


def _splayed_window(m, variant, z, r):
    start = len(m.verts)
    window(m, 0, -r, z, variant, False, True)
    for i in range(start, len(m.verts)):
        x, y, h = m.verts[i]
        m.verts[i] = (x, y + (h - z) * 0.12164, h)


def _cap(m, variant):
    _band(m, "trim", 2.468, 12.225, 2.514, 12.57)
    _band(m, "iron", 2.555, 12.39, 2.555, 12.58)
    _band(m, "wood", CAP_RADIUS, 12.58, CAP_RADIUS, 14.15)
    _band(m, "trim", 2.72, 14.14, 2.72, 14.348)
    tile = ("slate", "shingle", "roof")[variant]
    profile = [
        (2.789, 14.33),
        (2.183, 14.957),
        (1.385, 15.928),
        (0.89, 16.255),
        (0.31, 16.442),
    ]
    for (r, z), (q, h) in zip(profile, profile[1:]):
        _band(m, tile, r, z, q, h)
        if m.lod < 2:
            for a, b in zip(_ring(r, z), _ring(q, h), strict=True):
                m.beam("trim", a, b, 0.102, 0.124, 0.004)
    m.cyl("wood", (0, 0, 16.439), (0, 0, 17.515), 0.145, 8, 0.048)
    m.ball("brass", (0, 0, 16.774), (0.385, 0.385, 0.411), 10, 5)
    if m.lod < 2:
        with turn(m, variant * 0.37 + 0.2):
            m.panel(
                "iron",
                [(-0.815, 17.104), (0.824, 17.451), (0.824, 17.004)],
                -0.024,
                0.024,
            )
    m.box("trim", (0, -2.446, 13.761), (1.315, 0.459, 1.19), 0.032)
    m.cyl("wood", (0, -2.38, HUB_Z), (0, SHAFT_Y, HUB_Z), 0.482, 12, 0.347)
    m.cyl("iron", (0, -2.582, HUB_Z), (0, -2.869, HUB_Z), 0.536, 12)
    m.cyl(
        "trim",
        (0, SHAFT_Y + 0.233, HUB_Z),
        (0, SHAFT_Y - 0.337, HUB_Z),
        0.675,
        12,
        0.572,
    )
    m.cyl(
        "iron",
        (0, SHAFT_Y - 0.334, HUB_Z),
        (0, SHAFT_Y - 0.483, HUB_Z),
        0.397,
        10,
        0.257,
    )


def _canvas(m, point, start, stop, variant):
    # 帆布前缘绑在主梁侧边，帆肚轻微鼓起，梢端有一段窄色带。
    n = (16, 8, 3)[m.lod]
    width = (5, 3, 1)[m.lod]
    for i in range(n):

        def sample(row, column):
            t = row / n
            f = column / width
            u = 0.14 + (1.567 - 0.154 * t) * f
            belly = 0.137 * sin(pi * f) * (1 + 0.071 * sin(t * tau * 4))
            offset = 0.075 + belly + 0.025 * sin(pi * t) * f
            return point(start + (stop - start) * t, u, offset)

        key = (
            ("fabric", "linen2", "sky")[variant]
            if i == n - 2 and m.lod < 2
            else "linen"
        )
        for j in range(width):
            verts = [
                sample(i, j),
                sample(i + 1, j),
                sample(i + 1, j + 1),
                sample(i, j + 1),
            ]
            m.poly(key, verts, [(0, 1, 2), (0, 2, 3)])


def _blade(m, theta, variant):
    c, s = cos(theta), sin(theta)

    def point(r, h=0, shift=0):
        return (c * r - s * h, SHAFT_Y + 0.124 * h - shift, HUB_Z + s * r + c * h)

    m.beam("trim", point(0.37), point(10.91), 0.235, 0.191, 0.015)
    m.beam("wood", point(0.37, 0, 0.032), point(4.09, 0, 0.032), 0.325, 0.231, 0.013)
    start = (3.17, 4.32, 3.672)[variant]
    _canvas(m, point, start, 10.54, variant)
    m.beam("wood", point(2.386, 1.75), point(10.76, 1.601), 0.072, 0.092, 0.004)
    if m.lod == 2:
        return
    for u in (0.644, 1.181):
        m.beam("wood", point(2.392, u), point(10.74, u * 0.89), 0.049, 0.052)
    for i in range(16 if m.lod == 0 else 9):
        t = i / (15 if m.lod == 0 else 8)
        r = 2.462 + 8.192 * t
        m.beam(
            "wood", point(r, -0.172), point(r, 1.832 - 0.167 * t), 0.059, 0.05, 0.003
        )
    if not m.lod:
        for r in (0.877, 1.238, 3.569, 3.872):
            m.beam(
                "iron",
                point(r, -0.176, 0.171),
                point(r, 0.176, 0.133),
                0.109,
                0.032,
                0.004,
            )
        m.cyl("wood", point(0.507, 0.069, 0.302), point(6.89, 0.235, 0.078), 0.021, 6)


def windmill(m, variant):
    """向传入的空网格添加整座风磨，三种停翼角度对应三种帆色。"""
    _stone_base(m, variant)
    _deck(m)
    _frame(m, variant)
    _cap(m, variant)
    for i in range(4):
        _blade(m, (0.866, 0.399, 1.045)[variant] + i * pi / 2, variant)
