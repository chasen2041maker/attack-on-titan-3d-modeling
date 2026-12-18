"""三开间店住楼屋顶，局部 +Y 为临街山墙，左右坡沿 X 展开。"""

from math import cos, pi, sin

from .roof_tiles import (
    BACK,
    FRONT,
    GUTTER_X,
    OUTLET_Y,
    deck,
    make_cover,
)
from .roof_details import chimney, dormer


BASE = 9.5
FACADE = 5.71
TIE = 12.05
WOOD = "wood"
WINDOW = 10.35


def _wall(m):
    # 洞口分块围合，保留窗洞内厚和前后错台。斜边伸到承瓦板下。
    edge = 3.75
    opening = 0.84
    low = deck(edge, FACADE) - 0.013
    high = deck(opening, FACADE) - 0.02
    for sign in (-1, 1):
        x = sign * opening
        e = sign * edge
        m.panel("plaster", ((x, BASE), (e, BASE), (e, low), (x, high)), 5.42, FACADE)
        # 檐下纵墙与第三层顶相接。
        m.box("wood", (sign * 3.666, 1.00, 9.726), (0.168, 9.06, 0.46), 0.008)
    m.box("plaster", (0, 5.571, (BASE + WINDOW) / 2), (1.686, 0.272, WINDOW - BASE))
    m.panel(
        "plaster",
        (
            (-opening, 11.75),
            (opening, 11.75),
            (opening, high),
            (0, deck(0, FACADE) - 0.01),
            (-opening, high),
        ),
        5.421,
        FACADE - 0.006,
    )
    m.panel(
        "ochre",
        ((-edge, BASE), (edge, BASE), (edge, low), (0, deck(0, BACK)), (-edge, low)),
        -3.56,
        -3.37,
    )
    m.box("wood", (0, -3.575, 10.30), (6.72, 0.14, 0.16))
    m.box("wood", (0, -3.58, TIE), (4.02, 0.16, 0.155))
    for x in (-1.60, 0.0, 1.60):
        h = deck(x, -3.5) - BASE - 0.16
        m.box("wood", (x, -3.608, BASE + h / 2), (0.16, 0.15, h))
    m.box("dark", (0, 5.05, 11.08), (1.88, 0.08, 1.78))
    if not m.lod:
        for side in (-1, 1):
            m.box("wood", (0.858 * side, 5.36, 11.064), (0.108, 0.64, 1.56))


def _glazing(m):
    # 单片玻璃与内侧织物错开，窗芯、立梃和木框均留进深。
    m.box("glass", (0, 5.61, 11.055), (1.672, 0.018, 1.405), 0.001)
    for x in (-0.85, 0, 0.85):
        m.box("wood2", (x, 5.728, 11.06), (0.106, 0.245, 1.51), 0.007)
    m.box("wood", (0, 5.805, WINDOW - 0.055), (1.98, 0.344, 0.13), 0.012)
    m.box("wood2", (0, 5.788, 11.774), (1.918, 0.234, 0.146), 0.007)
    if m.lod == 2:
        return
    m.box("oak", (0, 5.925, 10.348), (1.96, 0.097, 0.05))
    for sign in (-1, 1):
        for x in (0.081, 0.773):
            m.box("oak", (sign * x, 5.668, 11.02), (0.048, 0.093, 1.4))
        for z in (10.384, 11.275, 11.692):
            m.box("wood2", (sign * 0.421, 5.679, z), (0.681, 0.116, 0.059))
        if m.lod:
            continue
        for z in (10.795, 11.044, 10.566, 11.491):
            m.box("iron", (sign * 0.426, 5.637, z), (0.68, 0.024, 0.015), 0.002)
        for x in (0.323, 0.536):
            m.box("iron", (sign * x, 5.643, 11.05), (0.017, 0.027, 1.312), 0.002)
        for i in range(4):
            x = sign * (0.744 - i * 0.066)
            m.box(
                "linen",
                (x, 5.364 + (i % 2) * 0.038, 11.074),
                (0.085, 0.046, 1.36 - m.rng.uniform(0, 0.079)),
                0.009,
            )


def _shutters(m, sign):
    # 开启的窗扇略离开墙面，压条、铰链和铆钉依次向临街一侧伸出。
    if m.lod:
        m.box("teal", (sign * 1.30, 5.839, 11.06), (0.68, 0.08, 1.338))
        return
    for k in range(5):
        x = sign * (1.014 + k * 0.144)
        m.box("teal", (x, 5.857 + 0.011 * k, 11.059), (0.140, 0.068, 1.352), 0.004)
    for z in (10.593, 11.492):
        m.beam("wood2", (sign * 0.95, 5.918, z), (sign * 1.64, 5.97, z), 0.086, 0.05)
        m.beam("iron", (sign * 0.873, 5.952, z), (sign * 1.456, 5.993, z), 0.039, 0.018)
        m.cyl(
            "iron",
            (sign * 0.921, 5.942, z - 0.075),
            (sign * 0.921, 5.942, z + 0.075),
            0.024,
            8,
        )
        for x in (1.044, 1.194, 1.404):
            m.ball(
                "iron",
                (sign * x, 5.971 + 0.066 * (x - 1), z),
                (0.029, 0.023, 0.029),
                6,
                3,
            )
    m.beam(
        "teal", (sign * 0.98, 5.926, 10.63), (sign * 1.61, 5.964, 11.446), 0.069, 0.042
    )


def _framework(m):
    y = 5.753
    for z, width, thick in (
        (9.59, 7.61, 0.217),
        (10.267, 6.69, 0.16),
        (TIE, 4.04, 0.193),
        (13.534, 1.838, 0.133),
    ):
        for side in (-1, 1):
            m.beam(
                "wood", (0, y, z - 0.022), (side * width / 2, y, z), thick, 0.186, 0.008
            )
    for s in (-1, 1):
        for x in (0.924, 1.807, 2.389, 3.111):
            z = deck(x, y) - 0.17
            m.box(
                "wood",
                (s * x, y - 0.011, (BASE + z) / 2),
                (0.152, 0.17, z - BASE),
                0.008,
            )
        m.beam(
            "wood2", (s * 1.86, y + 0.009, 10.34), (s * 2.423, y, 11.47), 0.145, 0.173
        )
        m.beam(
            "wood2",
            (s * 1.88, y, TIE - 0.02),
            (s * 2.965, y + 0.012, 10.27),
            0.121,
            0.17,
        )
        m.beam(
            "wood", (s * 0.545, y + 0.004, 12.07), (s * 0.518, y, 13.52), 0.134, 0.226
        )
        m.beam(
            "wood2", (s * 1.726, y + 0.008, 12.10), (s * 0.574, y, 13.218), 0.143, 0.18
        )
        if m.lod < 2:
            for a, b in ((0, 0.89), (0.89, 1.805), (1.805, 2.40), (2.4, 3.092)):
                m.beam(
                    "wood2",
                    (s * a, y + 0.022, 9.64),
                    (s * b, y + 0.005, 10.242),
                    0.103,
                    0.162,
                )
                m.beam(
                    "wood",
                    (s * a, y + 0.02, 10.235),
                    (s * b, y + 0.01, 9.63),
                    0.098,
                    0.144,
                )
        if not m.lod:
            for x, z in (
                (0.922, TIE),
                (1.806, TIE),
                (2.38, 10.27),
                (1.83, 10.27),
                (2.32, 9.59),
                (3.08, 9.59),
            ):
                m.cyl("oak", (s * x, 5.829, z), (s * x, 5.867, z), 0.022, 8)
    m.box("wood", (0, y, 13.962), (0.194, 0.231, 1.19), 0.008)


def _loft(m):
    # 仓储小门和小型滑轮架，门板嵌在梁下。滑轮轴沿 X。
    m.box("dark", (0, 5.731, 12.821), (1.005, 0.08, 1.372))
    count = 8 if not m.lod else 2
    for i in range(count):
        width = 0.95 / count
        m.box(
            "wood2",
            (-0.475 + (i + 0.5) * width, 5.782, 12.815),
            (width - 0.0045, 0.091, 1.29),
        )
    for z in (12.307, 13.259):
        m.box("wood", (0, 5.845, z), (0.965, 0.068, 0.116))
        if not m.lod:
            for side in (-1, 1):
                m.box("iron", (side * 0.378, 5.887, z), (0.336, 0.026, 0.036))
    m.beam("wood", (-0.453, 5.846, 12.373), (0.449, 5.846, 13.205), 0.096, 0.064)
    m.box("wood", (0, 6.144, 13.602), (0.225, 1.40, 0.231), 0.012)
    if m.lod == 2:
        return
    for side in (-1, 1):
        m.beam(
            "wood2", (side * 0.523, 5.826, 13.122), (side * 0.074, 6.423, 13.542), 0.093
        )
        m.box("iron", (side * 0.111, 6.623, 13.421), (0.031, 0.126, 0.482))
    m.cyl("iron", (-0.18, 6.623, 13.252), (0.18, 6.623, 13.252), 0.031)
    m.cyl("oak", (-0.089, 6.623, 13.252), (0.089, 6.623, 13.252), 0.135, 18)
    if not m.lod:
        m.box("iron", (0, 6.63, 13.602), (0.234, 0.14, 0.247))
        for side in (-1, 1):
            x = side * 0.073
            m.cyl(
                "wood", (x, 6.623, 13.252), (x + side * 0.018, 6.623, 13.252), 0.152, 20
            )
            m.cyl(
                "oak",
                (0, 6.623 + side * 0.136, 13.252),
                (0, 6.623 + side * 0.125, 12.467),
                0.013,
                7,
            )
        m.cyl("oak", (0, 6.498, 12.467), (0, 6.748, 12.467), 0.015, 7)
        m.cyl("iron", (0, 6.619, 12.49), (0, 6.619, 12.352), 0.029, 8)
        for i in range(7):
            a = pi * i / 5
            b = pi * (i + 1) / 5
            m.cyl(
                "iron",
                (0, 6.707 - 0.088 * cos(a), 12.352 - 0.088 * sin(a)),
                (0, 6.707 - 0.088 * cos(b), 12.352 - 0.088 * sin(b)),
                0.014,
                7,
            )


def _verge(m):
    for y, sign in ((FRONT, 1), (BACK, -1)):
        for s in (-1, 1):
            m.beam(
                "wood",
                (0, y, deck(0, y) - 0.094),
                (s * 4.086, y, deck(4.086, y) - 0.094),
                0.24,
                0.154,
                0.009,
            )
            if m.lod == 2:
                continue
            m.beam(
                "wood2",
                (0, y + sign * 0.072, deck(0, y) + 0.026),
                (s * 4.095, y + sign * 0.072, deck(4.095, y) + 0.026),
                0.08,
                0.092,
            )
            m.beam(
                "wood",
                (0, y - sign * 0.214, deck(0, y) - 0.155),
                (s * 3.93, y - sign * 0.214, deck(3.93, y) - 0.155),
                0.201,
                0.142,
                0.01,
            )
            if not m.lod:
                for x in (0.418, 1.143, 1.875, 2.54, 3.271, 3.95):
                    z = deck(x, y) - 0.08
                    m.cyl(
                        "iron",
                        (s * x, y + sign * 0.064, z),
                        (s * x, y + sign * 0.101, z),
                        0.023,
                        8,
                    )
        if not m.lod:
            m.box("wood2", (0, y + sign * 0.018, 14.738), (0.136, 0.176, 0.542), 0.012)
            m.ball("wood2", (0, y + sign * 0.018, 15.059), (0.165, 0.186, 0.19), 8, 5)


def _gutter(m, side):
    x = side * GUTTER_X

    # 微坡将雨水引至前端，圆底檐沟沿折线布置。
    def height(y):
        return 9.484 + 0.006 * (OUTLET_Y - y) + 0.008 * sin(y * 0.95)

    spans = (10, 6, 2)[m.lod]
    arc = (8, 5, 3)[m.lod]
    pts, faces = [], []
    for i in range(spans + 1):
        y = BACK + (FRONT - BACK) * i / spans
        z = height(y)
        pts.extend(
            (x + 0.123 * cos(k * pi / arc), y, z - 0.121 * sin(k * pi / arc))
            for k in range(arc + 1)
        )
        if not i:
            continue
        a = (i - 1) * (arc + 1)
        faces.extend(
            (a + j, a + j + 1, a + j + arc + 2, a + j + arc + 1) for j in range(arc)
        )
        y0 = y - (FRONT - BACK) / spans
        if m.lod < 2:
            for edge in (-0.123, 0.123):
                m.cyl("iron", (x + edge, y0, height(y0)), (x + edge, y, z), 0.012, 6)
        if not m.lod:
            m.beam(
                "wood2",
                (side * 3.654, y, 9.694),
                (side * 4.027, y, z + 0.014),
                0.106,
                0.106,
            )
            m.cyl("iron", (x, y, z - 0.121), (x, y, z - 0.097), 0.038, 8)
            m.beam(
                "iron", (x, y, z - 0.111), (side * 3.738, y, z + 0.105), 0.033, 0.047
            )
    faces.extend(
        (tuple(reversed(range(arc + 1))), tuple(range(spans * (arc + 1), len(pts))))
    )
    m.poly("iron", pts, faces)
    m.cyl("iron", (x, OUTLET_Y, 9.25), (x, OUTLET_Y, 9.382), 0.065, 12, 0.115)
    if not m.lod:
        m.cyl("iron", (x, OUTLET_Y, 9.265), (x, OUTLET_Y, 9.293), 0.086, 12)


def make(m):
    """生成该楼米制屋顶。m 为当前 LOD 的 Mesh，写入面、材质和瓦片实例。"""
    make_cover(m)
    _wall(m)
    _framework(m)
    _glazing(m)
    for side in (-1, 1):
        _shutters(m, side)
        _gutter(m, side)
    _loft(m)
    _verge(m)
    dormer(m)
    chimney(m)
