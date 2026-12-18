"""门槛、门扇和真正贯通的地面层窗洞。沿用原开间和原店棚。"""

from math import cos, sin, pi
from aotgen.building import fronts
from aotgen.core.geometry import ZERO
from aotgen.layout.street_height import PAVE_Z

from .layout import WALL, FLOOR, STEP, LANDING, TREAD

SILL = 0.86


class OpenMesh(fronts.StudyMesh):
    """透空木格窗不加旧版的深色实心玻璃板。"""

    def box(self, mat, center, size, bevel=0, rot=ZERO):
        if mat != "glass":
            super().box(mat, center, size, bevel, rot)


def _leaf(m, x, sign, half):
    u = x + sign * (half - 0.008)
    d = half - 0.036
    h = 2.19
    y = -WALL - half / 2
    m.box("wood", (u, y, FLOOR + 0.018 + h / 2), (0.064, d, h), 0.008)
    for z in (0.48, 1.92):
        m.box("trim", (u - sign * 0.041, y, z), (0.029, d - 0.032, 0.115), 0.005)
        m.box(
            "iron", (u - sign * 0.063, y + 0.061, z), (0.022, d - 0.163, 0.042), 0.004
        )
        if not m.lod:
            for k in (-1, 1):
                m.cyl(
                    "brass",
                    (u - sign * 0.068, y + 0.061 + k * 0.131, z),
                    (u - sign * 0.076, y + 0.061 + k * 0.131, z),
                    0.013,
                    7,
                )
    if not m.lod:
        handle = -WALL - d + 0.11
        for j in range(1, 4):
            m.box(
                "trim",
                (u - sign * 0.033, y + d * (j / 4 - 0.5), 1.256),
                (0.005, 0.012, h - 0.021),
            )
        m.cyl("iron", (u, handle, 1.13), (u - sign * 0.049, handle, 1.13), 0.061, 12)
        m.ball("brass", (u - sign * 0.057, handle, 1.13), (0.036, 0.046, 0.069))


def _door(m, s):
    x = s.door
    w = s.door_width
    half = w / 2
    top = FLOOR + 2.23
    m.openings.append(("door", w - 0.17, 2.23))
    m.box(
        "stone",
        (x, (LANDING - WALL) / 2, (FLOOR - 0.15) / 2),
        (w + 0.01, LANDING + WALL, FLOOR + 0.15),
        0.005,
    )
    m.box(
        "stone",
        (x, (LANDING + TREAD) / 2, (STEP - 0.15) / 2),
        (w + 0.30, TREAD - LANDING, STEP + 0.15),
        0.012,
    )
    # 门墩前的过渡石低于人行铺装，跨过分块接缝并向内承托第一级台阶。
    m.box(
        "stone",
        (x, TREAD + 0.14, PAVE_Z - 0.056),
        (w + 0.30, 0.38, 0.10),
        0.003,
    )
    for sign in (-1, 1):
        u = x + sign * half
        m.box(
            "trim", (u, -0.107, (FLOOR + top) / 2), (0.134, 0.491, top - FLOOR), 0.009
        )
        m.box("stone", (u, 0.08, 0.274), (0.168, 0.22, 0.224), 0.006)
        _leaf(m, x, sign, half)
    m.box("wood", (x, -0.091, top + 0.081), (w + 0.249, 0.53, 0.162), 0.007)
    if s.lot["design"]["round"]:
        for i in range(9):
            a, b = pi * i / 9, pi * (i + 1) / 9
            p = [
                (x + cos(t) * radius, top - 0.01 + sin(t) * h)
                for radius, h, ang in (
                    (half + 0.147, 0.242, (a, b)),
                    (half + 0.014, 0.142, (b, a)),
                )
                for t in ang
            ]
            m.panel("stone" if i != 4 else "cream", p, 0.101, 0.20)
    else:
        m.box("stone", (x, 0.092, top + 0.17), (w + 0.387, 0.261, 0.096), 0.006)


def _pane(m, x, w, z, h):
    # 里侧窗凳和外边的木棂在同一开口，两侧之间没有填充体。
    for sign in (-1, 1):
        u = x + sign * w / 2
        m.box("trim", (u, -WALL / 2, z + h / 2), (0.075, WALL + 0.07, h + 0.035), 0.003)
    m.box("wood", (x, -WALL * 0.66, z - 0.014), (w + 0.163, WALL + 0.111, 0.073), 0.005)
    m.box(
        "wood", (x, -WALL * 0.5, z + h + 0.042), (w + 0.168, WALL + 0.093, 0.095), 0.005
    )
    if m.lod:
        m.box("trim", (x, 0.019, z + h * 0.61), (w, 0.059, 0.048))
    if not m.lod:
        for side in (-1, 1):
            u = x + side * (w * 0.5 - 0.049)
            m.box("iron", (u, -WALL - 0.04, z + h + 0.01), (0.043, 0.1, 0.074))


def _opening(s, i, front):
    if not front:
        return 1.04, 1.423, False
    if i == s.lot["design"]["entry"]:
        return s.door_width, 2.23, False
    shop = s.lot["archetype"] != "residence"
    return (
        (min(s.span - 0.27, 1.95), 1.69, True)
        if shop
        else (min(s.span - 0.51, 1.27), 1.55, False)
    )


def _panel(m, s, left, right, bottom, top):
    # 内壁单独铺一层浅灰泥，避免把街石纹理直接延伸进堂屋。
    w = right - left
    x, z = (left + right) * 0.5, (top + bottom) * 0.5
    m.box("stone", (x, -WALL * 0.5, z), (w, WALL, top - bottom))
    m.box(s.lot["design"]["shade"], (x, -WALL - 0.006, z), (w, 0.012, top - bottom))


def _wall(m, s, front):
    z = s.levels[0]
    left = -s.width / 2
    design = s.lot["design"]
    for i in range(s.bays):
        x = s.bay(i)
        width, h, shop = _opening(s, i, front)
        door = front and i == design["entry"]
        sill = FLOOR if door else SILL
        _panel(m, s, left, x - width / 2, -0.16, z)
        _panel(m, s, x - width / 2, x + width / 2, sill + h, z)
        left = x + width / 2
        if door:
            _door(m, s)
            continue
        _panel(m, s, x - width / 2, x + width / 2, -0.16, sill)
        if shop:
            fronts.storefront(m, x, 0, s.span, design["awning"])
        else:
            fronts.window(m, x, 0, sill, width, h, design["style"] if front else i % 4)
        _pane(m, x, width, sill, h)
        m.box("wood", (x, 0.045, sill - 0.096), (s.span - 0.161, 0.116, 0.103))
    _panel(m, s, left, s.width / 2, -0.16, z)
    m.box("wood", (0, 0.07, z - 0.064), (s.width - 0.012, 0.17, 0.20))
    for i in range(s.bays + 1):
        u = (s.width - 0.18) * (i / s.bays - 0.5)
        m.box("wood", (u, 0.056, z / 2), (0.143, 0.151, z - 0.08), 0.006)
        if not m.lod and front:
            m.beam(
                "trim",
                (u, 0.088, z - 0.65),
                (u, design["extension"] + 0.025, z - 0.1),
                0.123,
                0.113,
                0,
            )


def _flank(m, s, sign):
    # 街角旧有的侧开窗也保留，并贯通至首层。
    start = len(m.verts)
    left = -s.depth / 2 + WALL
    end = -left
    z = s.levels[0]
    field = "end_right" if sign > 0 else "end_left"
    if s.lot[field]:
        for j in range(3):
            x = (j - 1) * s.depth * 0.307
            _panel(m, s, left, x - 0.555, -0.16, z)
            _panel(m, s, x - 0.555, x + 0.555, -0.16, 0.85)
            _panel(m, s, x - 0.555, x + 0.555, 2.273, z)
            fronts.window(m, x, 0, 0.85, 1.11, 1.423, j + 1)
            _pane(m, x, 1.11, 0.85, 1.423)
            left = x + 0.555
    _panel(m, s, left, end, -0.16, z)
    m.verts[start:] = [
        (sign * (s.width / 2 + y), -x * sign - s.depth * 0.5, h)
        for x, y, h in m.verts[start:]
    ]


def _sign(m, s, index):
    """按商铺、工坊或货仓内容配悬挂的木牌。"""
    x = (s.width - 0.61) * 0.5
    m.beam("iron", (x, 0.062, 2.81), (x, 1.072, 2.81), 0.062, bevel=0)
    m.beam("iron", (x, 0.086, 3.19), (x, 0.562, 2.8), 0.042, bevel=0)
    for u in (0.46, 0.84):
        m.box("iron", (x, u, 2.69), (0.034, 0.038, 0.273))
    z = 2.351
    m.cyl("sign", (x - 0.06, 0.65, z), (x + 0.06, 0.65, z), 0.316, 16)
    for side in (-1, 1):
        u = x + side * 0.062
        m.cyl("brass", (u, 0.65, z), (u + 0.013 * side, 0.65, z), 0.282, 16)
        m.cyl(
            "shutter_green",
            (u + side * 0.013, 0.65, z),
            (u + side * 0.019, 0.65, z),
            0.258,
            16,
        )
        u += side * 0.025
        if index == 0:
            m.ball("ochre", (u, 0.65, z), (0.032, 0.417, 0.232), 10, 4)
            for offset in (-0.10, 0, 0.1):
                m.box(
                    "cream",
                    (u + 0.016 * side, 0.65 + offset, z + 0.037),
                    (0.019, 0.027, 0.134),
                    rot=(0.35, 0, 0),
                )
        elif index == 2:
            m.ball("cream", (u, 0.65, z - 0.025), (0.03, 0.265, 0.283), 10, 5)
            m.box("cream", (u, 0.65, z + 0.109), (0.025, 0.102, 0.123))
            m.box("cream", (u, 0.65, z + 0.165), (0.026, 0.173, 0.041))
        elif index == 3:
            for j in (-1, 1):
                m.box(
                    "cream",
                    (u, 0.65 + 0.094 * j, z),
                    (0.022, 0.179, 0.23),
                    rot=(j * 0.19, 0, 0),
                )
        else:
            for j in (-1, 0, 1):
                m.box(
                    "cream" if j else "ochre",
                    (u, 0.65 + j * 0.091, z),
                    (0.025, 0.066, 0.30 - 0.07 * abs(j)),
                    rot=(index * 0.36, 0, 0),
                )


def _drape(m, x, width, height, tint, offset):
    """两片收腰的布幅悬在室内。布褶的轮廓跟随垂坠和绑带收紧。"""
    z = SILL + height + 0.136
    y = -WALL - 0.097
    extent = width / 2 + 0.098
    m.cyl("wood", (x - extent, y, z), (x + extent, y, z), 0.018, 8)
    for sign in (-1, 1):
        u = x + sign * (width / 2 + 0.063)
        m.cyl("iron", (u, y, z), (u, -WALL, z), 0.016, 6)
        m.ball("brass", (x + sign * extent, y, z), (0.059, 0.058, 0.059))
        reach = width * (0.192 + 0.049 * sin(offset + sign * 1.15))
        previous = None
        folds = 6 if m.lod else 18
        for j in range(folds + 1):
            t = j / folds
            wave = cos(t * 8 * pi)
            strip = [
                (u - sign * t * reach, y + 0.014 * wave, z),
                (
                    u - sign * t * reach * 0.9,
                    y - 0.019 + 0.016 * wave,
                    z - height * 0.38,
                ),
                (u - sign * t * reach * 0.52, y + 0.011 * wave, z - height * 0.683),
                (u - sign * t * reach * 0.52, y + 0.011 * wave, z - height * 0.722),
                (
                    u - sign * t * reach * 1.04,
                    y - 0.032 + 0.019 * wave,
                    SILL + 0.069 + 0.021 * wave,
                ),
            ]
            if previous:
                for k in range(4):
                    p = [previous[k], previous[k + 1], strip[k + 1], strip[k]]
                    m.face(
                        "ochre" if k == 2 else tint,
                        p if sign < 0 else list(reversed(p)),
                    )
            previous = strip


def exterior(m, s, index):
    """生成首层门窗与四壁。门宽与碰撞都取自同一组开间参数。"""
    _wall(m, s, True)
    if index in (1, 3, 4, 5, 6):
        tint = {1: "teal", 3: "linen", 4: "curtain", 5: "crimson", 6: "linen"}[index]
        for i in range(s.bays):
            if i != s.lot["design"]["entry"]:
                w, h, _ = _opening(s, i, True)
                _drape(m, s.bay(i), w, h, tint, index + i)
    start = len(m.verts)
    _wall(m, s, False)
    m.verts[start:] = [(-x, -y - s.depth, z) for x, y, z in m.verts[start:]]
    for sign in (-1, 1):
        _flank(m, s, sign)
    if s.lot["archetype"] != "residence":
        _sign(m, s, index)
