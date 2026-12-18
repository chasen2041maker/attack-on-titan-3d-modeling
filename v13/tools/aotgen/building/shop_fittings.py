"""药剂铺的透雕铁架、双面铜质瓶徽、虚构商号和檐下风灯。"""

from math import cos, pi, sin, tau

from .shop_forms import hoop, plaque, tube, turned


def _bracket(m, x, level, end):
    m.box("iron", (x, 4.623, level - 0.064), (0.11, 0.076, 0.463), 0.008)
    m.cyl("iron", (x, 4.612, level), (x, end, level), 0.028, 9)
    m.ball("brass", (x, end, level), (0.096, 0.101, 0.096))
    if m.lod == 2:
        return
    sweep = end - 4.615
    path = [
        (4.62, level - 0.244),
        (4.62 + sweep * 0.32, level - 0.219),
        (4.62 + sweep * 0.5, level - 0.109),
        (4.62 + sweep * 0.614, level),
    ]
    tube(m, "iron", path, x, 0.032, side=True)
    if not m.lod:
        for z in (level - 0.238, level + 0.094):
            m.cyl("brass", (x, 4.658, z), (x, 4.686, z), 0.019, 7, 0.012)
        for y in (end - 0.053, 4.717):
            m.cyl("brass", (x, y - 0.017, level), (x, y + 0.017, level), 0.037, 10)
        # 弯铁逐步收紧，尾端拧成一粒铜珠。
        for sign in (-1, 1):
            radius = min(sweep * 0.17, 0.102)
            center = 4.63 + sweep * (0.25 if sign == -1 else 0.61)
            arc = []
            for i in range(19):
                r = radius * (1 - i * 0.047)
                a = pi * (i / 7 - 0.5)
                arc.append((center + r * cos(a), level + sign * (radius + r * sin(a))))
            tube(m, "iron", arc, x, 0.017, side=True)
            m.ball("brass", (x, *arc[-1]), (0.032, 0.035, 0.033), 6, 3)


def _flask(m, side, x, y, z):
    # 瓶身由铜片构成，偏心小反光用锤揲出的窄线表示。
    a, b = sorted((x + side * 0.048, x + side * 0.063))
    body = [
        (-0.124, -0.056),
        (-0.052, 0.071),
        (0.052, 0.071),
        (0.124, -0.056),
        (0.125, -0.11),
        (0.082, -0.166),
        (-0.081, -0.166),
        (-0.125, -0.11),
    ]
    plaque(m, "brass", [(y + du, z + dv) for du, dv in body], a, b, 0.003, side=True)
    m.box("brass", (x + side * 0.055, y, z + 0.116), (0.019, 0.088, 0.118), 0.003)
    m.box("brass", (x + side * 0.057, y, z + 0.166), (0.023, 0.124, 0.026), 0.003)
    if m.lod:
        return
    tube(
        m,
        "teal",
        [(y - 0.084, z - 0.051), (y - 0.061, z - 0.091), (y - 0.032, z - 0.114)],
        x + side * 0.066,
        0.013,
        side=True,
    )
    for s in (-1, 1):
        stem = [
            (y + s * u, z + v)
            for u, v in [
                (0.085, -0.204),
                (0.158, -0.163),
                (0.201, -0.089),
                (0.213, 0.009),
                (0.19, 0.109),
                (0.129, 0.185),
            ]
        ]
        tube(m, "brass", stem, x + side * 0.058, 0.012, side=True)
        for i, (cy, cz) in enumerate(stem[1:5]):
            sign = (-1 if i % 2 else 1) * s
            leaf = [
                (cy, cz),
                (cy + sign * 0.016, cz + 0.045),
                (cy + sign * 0.052, cz + 0.064),
                (cy + sign * 0.038, cz + 0.018),
            ]
            plaque(m, "brass", leaf, a, b, 0.002, side=True)


def _badge(m):
    x, y, z = 1.2, 5.267, 2.491
    _bracket(m, x, 3.04, 5.729)
    for offset in (-0.188, 0.188):
        m.cyl("iron", (x, y + offset, 2.731), (x, y + offset, 3.061), 0.01, 6)
        if m.lod == 0:
            for h in (2.835, 2.925, 3.014):
                hoop(m, "iron", y + offset, x, h, 0.021, 0.044, 0.011, 8, side=True)
    m.cyl("wood", (x - 0.043, y, z), (x + 0.043, y, z), 0.366, 16)
    m.cyl("teal", (x - 0.052, y, z), (x + 0.052, y, z), 0.326, 20)
    for side in (-1, 1):
        if m.lod < 2:
            hoop(m, "brass", y, x + side * 0.053, z, 0.315, 0.315, 0.021, 24, side=True)
        _flask(m, side, x, y, z)
    if not m.lod:
        for j in range(8):
            a = tau * j / 8
            u, h = y + 0.343 * cos(a), z + 0.343 * sin(a)
            m.cyl("brass", (x - 0.048, u, h), (x + 0.048, u, h), 0.013, 7)
        turned(
            m,
            "brass",
            (x, y, 2.045),
            [(0, 0.01), (0.047, 0.037), (0.092, 0.018), (0.12, 0.021)],
            8,
        )


# 仅定义本店笔画，避免使用现实文字或作品中的商标。
_SIGNS = (
    [(0.7, 0.3), (0, 1), (-0.6, 0), (0, -1), (0.86, -0.69)],
    [(-0.68, 0.42), (-0.31, 0.92), (0.47, 0), (0, -1), (-0.63, -0.32)],
    [(-0.6, -0.86), (0.18, 0.26), (-0.63, 0.85), (0.66, 0.69), (0.54, -0.69)],
    [(0.6, 0.84), (0.05, -0.81), (-0.62, 0.33), (0.52, -0.05)],
    [(0.49, -0.73), (-0.39, -0.32), (0.55, 0.58), (-0.36, 0.91), (-0.68, 0.43)],
    [(0.65, 0.63), (-0.26, -0.37), (-0.64, 0.89), (0.58, 0.11), (0.41, -0.87)],
    [(0, 1), (-0.67, -0.38), (0.54, 0.12), (0.18, -0.88), (-0.33, -0.56)],
)


def _board(m):
    plaque(
        m,
        "wood",
        [
            (-1.048, 2.981),
            (-0.929, 2.847),
            (0.934, 2.847),
            (1.047, 2.981),
            (1.018, 3.231),
            (-1.021, 3.231),
        ],
        4.459,
        4.594,
        0.014,
    )
    m.box("teal", (0, 4.591, 3.049), (1.931, 0.029, 0.302), 0.006)
    if m.lod == 2:
        return
    for s in (-1, 1):
        m.box("oak", (0, 4.611, 3.049 + s * 0.15), (1.956, 0.022, 0.028), 0.004)
        m.ball("brass", (s * 0.894, 4.602, 3.052), (0.068, 0.038, 0.065), 7, 3)
    for j, strokes in enumerate(_SIGNS):
        points = [
            ((3 - j) * 0.224 + u * 0.097, 4.617, 3.044 + v * 0.099) for u, v in strokes
        ]
        for a, b in zip(points, points[1:]):
            m.cyl("brass", a, b, 0.014, 5, 0.011)
        if not m.lod and j in (1, 3, 6):
            x = points[0][0] + 0.041
            m.cyl("brass", (x, 4.603, 3.121), (x, 4.629, 3.121), 0.017, 6)


def _lantern(m):
    x, y, z = -1.2, 4.96, 2.30
    _bracket(m, x, 2.86, 5.081)
    m.cyl("iron", (x, y, z + 0.282), (x, y, 2.848), 0.012, 7)
    turned(
        m,
        "iron",
        (x, y, z),
        [
            (-0.314, 0.015),
            (-0.261, 0.037),
            (-0.201, 0.129),
            (-0.179, 0.133),
            (-0.158, 0.111),
        ],
        8,
    )
    turned(
        m,
        "iron",
        (x, y, z),
        [
            (0.146, 0.165),
            (0.167, 0.181),
            (0.197, 0.141),
            (0.264, 0.037),
            (0.316, 0.036),
        ],
        8,
    )
    m.cyl("glass", (x, y, z - 0.165), (x, y, z + 0.154), 0.106, 8, 0.135)
    m.cyl("amber", (x, y, z - 0.149), (x, y, z + 0.119), 0.063, 8, 0.076)
    for j in range(8):
        a, b = cos(pi * j / 4), sin(pi * j / 4)
        m.cyl(
            "iron",
            (x + 0.114 * a, y + 0.114 * b, z - 0.184),
            (x + 0.152 * a, y + 0.152 * b, z + 0.165),
            0.012,
            6,
        )
    if m.lod == 0:
        for h, r in ((-0.183, 0.136), (0.137, 0.154), (0.177, 0.17)):
            m.cyl("brass", (x, y, z + h), (x, y, z + h + 0.011), r, 8)
        hoop(m, "brass", x, y, z + 0.363, 0.037, 0.053, 0.014, 12)
        m.ball("brass", (x, y, z - 0.315), (0.056, 0.056, 0.062))


def fittings(m):
    """在门楣与门侧承重柱上安装药剂铺标识和风灯，所有级别共用挂点。"""
    _board(m)
    _badge(m)
    _lantern(m)
