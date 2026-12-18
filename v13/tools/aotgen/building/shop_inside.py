"""药剂铺的室内陈设。近窗柜台与后排药柜之间留出 1.1 m 过道。"""

from math import cos, pi, sin

from .shop_forms import hoop, turned


def _flacon(m, x, y, z, h, radius, mat, wrapped=False):
    squat = mat == "ceramic"
    neck = 0.74 if squat else 0.36
    n = 24 if y > 3 else 16
    if m.lod:
        m.cyl(mat, (x, y, z), (x, y, z + 0.7 * h), radius, 6)
        m.cyl(mat, (x, y, z + 0.7 * h), (x, y, z + h), radius, 6, radius * neck)
        return
    profile = [
        (0, 0.86),
        (0.057, 1),
        (0.559, 1),
        (0.667, 0.91),
        (0.786, neck),
        (0.861, neck),
        (0.899, neck + 0.1),
        (0.935, neck + 0.1),
    ]
    turned(m, mat, (x, y, z), [(v * h, r * radius) for v, r in profile], n, pi / n)
    m.cyl(
        "oak" if not squat else "wood2",
        (x, y, z + h * 0.921),
        (x, y, z + h),
        radius * neck,
        n,
        radius * (neck + 0.06),
    )
    if wrapped:
        # 瓶身用短条麻布扎带。贴在棱面外侧，避免与玻璃重合。
        for j in range(-n // 4, n // 4):
            a, b = pi / 2 + (2 * j + 1) * pi / n, pi / 2 + (2 * j + 3) * pi / n
            points = [
                (
                    x + (radius + 0.002) * cos(angle),
                    y + (radius + 0.002) * sin(angle),
                    z + h * level,
                )
                for angle, level in ((a, 0.21), (b, 0.21), (b, 0.462), (a, 0.462))
            ]
            m.face("linen", points)


def _cupboard(m, cx):
    # 宽窄两组药格和小抽屉。不同层级使用不同数量的轮廓。
    m.box("wood", (cx, 1.869, 1.549), (2.182, 0.128, 2.716), 0.011)
    for side in (-1, 1):
        m.box("wood2", (cx + side * 1.048, 2.072, 1.547), (0.103, 0.38, 2.731), 0.011)
    m.box("wood2", (cx, 2.147, 0.593), (2.042, 0.307, 0.846), 0.011)
    m.box("oak", (cx, 2.051, 2.886), (2.219, 0.49, 0.076), 0.008)
    for row, top in enumerate((1.064, 1.548, 2.049, 2.506)):
        m.box("wood2", (cx, 2.087, top - 0.027), (2.044, 0.398, 0.054), 0.005)
        if m.lod == 2:
            continue
        if row == 3 and cx < 0:
            continue
        count = 7 if not m.lod else 4
        for k in range(count):
            if (k + row) % 6 == 0:
                continue
            x = cx - 0.851 + 1.706 * k / (count - 1) + m.rng.uniform(-0.021, 0.021)
            y = m.rng.uniform(2.058, 2.153)
            mat = m.rng.choice(("tonic", "bottle", "ceramic", "ceramic"))
            h = (
                m.rng.uniform(0.154, 0.279)
                if mat == "ceramic"
                else m.rng.uniform(0.238, 0.324)
            )
            _flacon(m, x, y, top, h, m.rng.uniform(0.061, 0.099), mat)
    if m.lod:
        return
    for row in range(2):
        for j in range(5):
            x, z = cx + (j - 2) * 0.392, 0.491 + row * 0.345
            y = 2.323 + (0.085 if j == 3 and row == 1 and cx > 0 else 0)
            m.box(
                "wood" if j % 2 else "wood2",
                (x, y - 0.07, z),
                (0.378, 0.149, 0.326),
                0.007,
            )
            m.cyl("brass", (x, y + 0.004, z), (x, y + 0.052, z), 0.019, 7, 0.037)


def _flame(m, x, y, base, z):
    bottom = (x, y, base)
    m.cyl("brass", bottom, (x, y, base + 0.037), 0.084, 10, 0.069)
    m.cyl("brass", (x, y, base + 0.035), (x, y, z - 0.193), 0.022, 9, 0.029)
    m.cyl("brass", (x, y, z - 0.196), (x, y, z - 0.157), 0.052, 9, 0.066)
    m.cyl("ceramic", (x, y, z - 0.164), (x, y, z - 0.034), 0.033, 10)
    m.ball("amber", (x, y, z - 0.006), (0.03, 0.03, 0.056), 8, 4)
    m.cyl("amber", (x, y, z - 0.004), (x + 0.008, y, z + 0.055), 0.015, 8, 0.001)


def _mortar(m):
    # 研钵口向内翻边，杵斜靠在口沿。钵心低于窗框亮带。
    x, y, z = -2.684, 3.917, 0.946
    profile = [
        (0, 0.116),
        (0.022, 0.124),
        (0.047, 0.089),
        (0.068, 0.091),
        (0.159, 0.156),
        (0.202, 0.173),
        (0.228, 0.175),
        (0.233, 0.155),
        (0.194, 0.143),
        (0.09, 0.063),
    ]
    turned(m, "stone2", (x, y, z), profile, 28)
    m.cyl(
        "stone",
        (x + 0.016, y, z + 0.113),
        (x + 0.22, y + 0.037, z + 0.406),
        0.055,
        10,
        0.031,
    )
    m.ball("stone2", (x + 0.22, y + 0.037, z + 0.406), (0.073, 0.073, 0.071))


def _balance(m):
    # 两个浅铜盘悬在偏心横梁上，明暗不同于架后的瓶罐。
    x, y, z = 2.104, 3.843, 0.946
    profile = [
        (0, 0.107),
        (0.027, 0.119),
        (0.051, 0.097),
        (0.092, 0.046),
        (0.131, 0.029),
        (0.495, 0.021),
        (0.516, 0.039),
        (0.547, 0.021),
    ]
    turned(m, "brass", (x, y, z), profile)
    m.cyl("brass", (x - 0.231, y, z + 0.455), (x + 0.231, y, z + 0.493), 0.015, 7)
    m.cyl("iron", (x, y - 0.037, z + 0.473), (x, y + 0.037, z + 0.473), 0.032, 9)
    for s in (-1, 1):
        px, pz = x + s * 0.216, z + 0.131 + 0.018 * s
        turned(
            m,
            "brass",
            (px, y, pz),
            [
                (0, 0.037),
                (0.016, 0.086),
                (0.055, 0.114),
                (0.062, 0.11),
                (0.029, 0.081),
                (0.011, 0.037),
            ],
            12,
        )
        for i in range(3):
            angle = i * 2 * pi / 3
            m.cyl(
                "iron",
                (px, y, pz + 0.35),
                (px + 0.11 * cos(angle), y + 0.11 * sin(angle), pz + 0.051),
                0.0047,
                5,
            )
        hoop(m, "brass", px, y, pz + 0.343, 0.016, 0.031, 0.006, 10)


def _counter(m, side):
    cx = side * 2.4
    m.box("wood2", (cx, 3.829, 0.512), (2.024, 0.674, 0.723), 0.007)
    m.box("oak", (cx, 3.824, 0.906), (2.109, 0.754, 0.08), 0.005)
    if m.lod == 2:
        return
    m.box("wood2", (cx, 3.577, 1.067), (1.927, 0.218, 0.242), 0.006)
    for j in range(7):
        x = cx + (j - 3) * 0.251 + m.rng.uniform(-0.023, 0.023)
        mat = ("tonic", "ceramic", "bottle")[(j + side) % 3]
        r = m.rng.uniform(0.065, 0.094)
        h = m.rng.uniform(0.207, 0.387) if mat != "ceramic" else r * 2.2
        _flacon(m, x, 3.575, 1.188, h, r, mat, j % 2 == 0)
    for dx, height, mat in (
        (-0.79, 0.331, "tonic"),
        (-0.568, 0.25, "ceramic"),
        (0.764, 0.377, "bottle"),
    ):
        _flacon(m, cx + side * dx, 3.897, 0.946, height, 0.083, mat, True)
    if side < 0:
        _flame(m, -2.1, 3.94, 0.946, 1.40)
        if not m.lod:
            _mortar(m)
    else:
        _flame(m, 2.72, 3.82, 0.946, 1.35)
        if not m.lod:
            _balance(m)


def interior(m):
    """在门后留出通道。人眼透过窗口、门扇窥窗可见柜台和后排陈设。"""
    m.box("plaster", (0, 1.752, 1.721), (7.073, 0.104, 3.135), 0.006)
    m.box("wood2", (0, 2.976, 0.123), (7.091, 2.534, 0.074), 0.005)
    m.box("plaster", (0, 3.01, 3.248), (7.091, 2.442, 0.081), 0.006)
    m.box("teal", (0.156, 1.836, 1.277), (1.233, 0.085, 2.24), 0.006)
    m.box("wood", (0.156, 1.856, 2.431), (1.446, 0.122, 0.149), 0.006)
    for side in (-1, 1):
        m.box("wood", (0.156 + side * 0.647, 1.862, 1.266), (0.117, 0.132, 2.25), 0.008)
        m.box("ochre", (side * 3.494, 3.017, 1.672), (0.092, 2.445, 3.057), 0.005)
        m.box("wood", (side * 1.225, 3.023, 3.112), (0.179, 2.476, 0.217), 0.007)
        _counter(m, side)
        _cupboard(m, side * 2.271)
