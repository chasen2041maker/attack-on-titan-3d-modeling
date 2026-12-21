"""临街窗扇与手艺小店的双面挂板，单位为米。"""

from math import pi, sin, cos

BAY_CLEARANCE = 0.35
CASEMENT_GAP = 0.004
FRAME_OFFSET = 0.054
HINGE_PLANE = 0.092
BOARD_DEPTH = 0.038


def leaf_width(width):
    """两扇合拢与洞宽相配，中央预留固定装配缝。"""
    return (width - CASEMENT_GAP) / 2


def shutters(m, x, y, z, width, height):
    """沿墙面打开双扇并在精模增加上下合页，两侧均避让立柱。"""
    half = leaf_width(width)
    for side in (-1, 1):
        hinge = x + side * (width / 2 + FRAME_OFFSET)
        u = hinge + side * half / 2
        front = y + HINGE_PLANE
        m.box(m.design["shutter"], (u, front, z), (half, BOARD_DEPTH, height - 0.07))
        if m.lod:
            continue
        m.box("trim", (u, front + 0.021, z), (0.012, 0.008, height - 0.082))
        for edge in (-1, 1):
            h = z + edge * (height * 0.33)
            m.box(
                "iron", (hinge + side * 0.137, front + 0.026, h), (0.297, 0.019, 0.033)
            )
            m.cyl(
                "iron",
                (hinge, front + 0.027, h - 0.046),
                (hinge, front + 0.027, h + 0.046),
                0.018,
                6,
            )


def short_brace(m, x, y, z, width, side):
    """窗台下只留交替朝向的单斜木，末端低于第一道窗框。"""
    offset = side * width * 0.39
    m.beam(
        "wood",
        (x + offset, y + 0.046, z + 0.15),
        (x - offset, y + 0.046, z + 0.72),
        0.085,
        0.074,
        0,
    )


def _stamp(m, x, y, z, side, pattern):
    """牌面做穗纹、车轮或双菱形木刻，不使用现代字体。"""
    face = x + side * 0.069

    def stroke(a, b, w=0.018):
        m.beam(
            "cream", (face, y + a[0], z + a[1]), (face, y + b[0], z + b[1]), w, 0.014, 0
        )

    if pattern == 0:
        stroke((0, -0.169), (0, 0.178))
        for j in range(4):
            h = j * 0.057 - 0.084
            for k in (-1, 1):
                stroke((0, h), (k * (0.088 - j * 0.007), h + 0.063), 0.027)
    if pattern == 1:
        for i in range(16):
            a = pi * i / 8
            b = pi * (i + 1) / 8
            end = (0.139 * cos(a), 0.139 * sin(a))
            stroke(end, (0.139 * cos(b), 0.139 * sin(b)), 0.024)
            if i % 2 == 0:
                stroke((0, 0), end, 0.013)
    if pattern == 2:
        for shift in (-0.066, 0.066):
            for a in (-1, 1):
                for b in (-1, 1):
                    stroke((shift, a * 0.145), (shift + b * 0.113, 0))


def mark(m, x, round_sign, seed):
    """在旧牌面两侧增加镶边和手艺标记，中心与原板重合。"""
    y = 0.65
    z = 2.327 if round_sign else 2.321
    for side in (-1, 1):
        plane = x + side * 0.063
        if round_sign:
            m.cyl("trim", (plane - 0.004, y, z), (plane + 0.004, y, z), 0.28, 24)
            m.cyl("sign", (plane - 0.005, y, z), (plane + 0.005, y, z), 0.258, 24)
        else:
            for edge in (-1, 1):
                m.box("trim", (plane, y + edge * 0.323, z), (0.015, 0.022, 0.436))
                m.box("trim", (plane, y, z + edge * 0.21), (0.015, 0.64, 0.021))
        _stamp(m, x, y, z, side, seed % 3)
