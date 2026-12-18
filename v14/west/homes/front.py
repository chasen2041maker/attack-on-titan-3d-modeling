"""街屋外挑、雨罩和山墙吊臂。以模型自身的局部米制坐标拼接，原点在门面中心。"""

from math import cos, pi, radians, sin
from aotgen.building import terrace
from aotgen.core.geometry import Mesh


def _supports(m, x, y, z, width, depth):
    for side in (-1, 1):
        u = x + side * width * 0.39
        m.beam(
            "wood",
            (u, y + 0.09, z - 0.48),
            (u, y + depth - 0.11, z - 0.025),
            0.084,
            0.09,
            0,
        )
        m.box("trim", (u, y + depth * 0.5, z - 0.053), (0.107, depth + 0.034, 0.109))


def _gallery(m, x, y, z, width):
    front = y + 0.92
    m.box("wood", (x, y + 0.475, z + 0.111), (width, 0.975, 0.172))
    m.box("trim", (x, front, z + 1.142), (width, 0.119, 0.115))
    if m.lod == 2:
        return
    _supports(m, x, y, z + 0.064, width, 0.927)
    for sign in (-1, 1):
        u = x + sign * (width / 2 - 0.05)
        m.box("trim", (u, front, z + 0.617), (0.108, 0.111, 1.11))
        m.box("trim", (u, y + 0.452, z + 1.141), (0.093, 0.875, 0.102))
        if not m.lod:
            for offset in (0.214, 0.407, 0.600, 0.793):
                m.box("wood", (u, y + offset, z + 0.635), (0.046, 0.047, 0.942))
    bars = 5 if m.lod else round(width / 0.153)
    for j in range(1, bars):
        u = x + (width - 0.1) * (j / bars - 0.5)
        m.box("wood", (u, front, z + 0.649), (0.049, 0.051, 0.949))
        if not m.lod and j % 2:
            m.box("wood", (u, front, z + 0.714), (0.081, 0.083, 0.167))
    if not m.lod:
        m.box("trim", (x, front, z + 0.32), (width, 0.083, 0.082))
        for sign in (-1, 1):
            u = x + sign * (width / 2 - 0.05)
            m.box("iron", (u, front, z + 1.225), (0.13, 0.13, 0.066), 0.008)


def _hood(m, x, y, z, width, depth=0.778):
    m.box(
        "slate", (x, y + depth / 2, z), (width, depth + 0.06, 0.086), rot=(-0.288, 0, 0)
    )
    m.box(
        "trim", (x, y + depth - 0.027, z - depth * 0.146 - 0.031), (width, 0.082, 0.118)
    )
    if m.lod != 2:
        _supports(m, x, y, z - 0.14, width, depth - 0.12)


def _oriel(m, x, y, z, width):
    """挑窗从底部斜撑升起。下半木板围护，玻璃留在同一层高内。"""
    w = min(width, 1.745)
    front = y + 0.757
    m.box("wood", (x, y + 0.37, z + 0.665), (w, 0.76, 0.612))
    m.box("glass", (x, y + 0.381, z + 1.617), (w - 0.042, 0.742, 1.367))
    m.box(
        "slate", (x, y + 0.404, z + 2.431), (w + 0.16, 0.942, 0.127), rot=(-0.181, 0, 0)
    )
    if m.lod == 2:
        return
    m.box("trim", (x, y + 0.388, z + 0.953), (w + 0.087, 0.847, 0.105))
    m.box("trim", (x, y + 0.403, z + 2.265), (w + 0.11, 0.862, 0.119))
    for s in (-1, 1):
        u = x + s * (w * 0.5 - 0.042)
        m.box("trim", (u, front, z + 1.324), (0.11, 0.114, 1.951))
        m.beam(
            "wood",
            (u, y + 0.021, z - 0.044),
            (u, front - 0.036, z + 0.345),
            0.114,
            0.11,
            0,
        )
        m.box("wood", (x + s * w * 0.164, front, z + 1.625), (0.052, 0.061, 1.342))
        if not m.lod:
            m.box("trim", (u + s * 0.024, y + 0.387, z + 1.614), (0.064, 0.057, 1.341))
            m.box("trim", (u + s * 0.024, y + 0.417, z + 1.861), (0.064, 0.62, 0.067))
            m.box(
                "dark",
                (x + s * w * 0.242, front + 0.015, z + 0.645),
                (w * 0.374, 0.045, 0.343),
            )
            m.box(
                "wood",
                (x + s * w * 0.242, front + 0.049, z + 0.645),
                (w * 0.31, 0.037, 0.273),
            )
    if not m.lod:
        m.box("wood", (x, front, z + 1.861), (w, 0.067, 0.057))


def _pediment(m, x, width):
    half = min(0.928, (width - 0.08) * 0.5)
    m.panel("wood", [(x - half, 2.644), (x + half, 2.644), (x, 3.039)], 0.018, 0.612)
    for sign in (-1, 1):
        a = x + sign * half
        m.beam("trim", (a, 0.641, 2.638), (x, 0.641, 3.04), 0.085, 0.1, 0)
        Mesh.box(
            m,
            "roof",
            (x + sign * half / 2, 0.317, 2.864),
            (half / cos(0.421) + 0.09, 0.755, 0.079),
            0,
            (0, sign * 0.421, 0),
        )
        if not m.lod:
            m.beam(
                "wood",
                (a - sign * 0.182, 0.073, 2.177),
                (a - sign * 0.182, 0.579, 2.608),
                0.068,
                0.075,
                0,
            )


def _swag(m, x, width):
    """延续店棚每根辐条的分缝，在低檐悬挂六段弧边帆布。"""
    step = (width + 0.22) / 6
    if m.lod:
        m.box("fabric", (x, 1.142, 2.232), (width + 0.22, 0.05, 0.12))
        return
    for j in range(6):
        u = x + step * (j - 2.5)
        corners = [
            (u + step * 0.487 * cos(pi * k / 6), 2.29 - 0.154 * sin(pi * k / 6))
            for k in range(7)
        ]
        m.panel("fabric" if not j % 2 else "linen", corners, 1.116, 1.15)


def _shop(m, x, width):
    """窄木搁板贴住石窗沿，托臂和货样都收在原窗台 0.255 m 以内。"""
    m.box("wood", (x, 0.133, 0.88), (width + 0.123, 0.24, 0.078))
    m.box("trim", (x, 0.231, 0.978), (width + 0.115, 0.04, 0.155))
    for sign in (-1, 1):
        u = x + sign * width * 0.392
        m.beam("trim", (u, 0.03, 0.395), (u, 0.19, 0.779), 0.096, 0.087, 0)
        if not m.lod:
            m.box("trim", (x + sign * width / 2, 0.157, 0.974), (0.066, 0.162, 0.155))
    if m.lod:
        return
    for j in range(4):
        u = x + width * (j / 4 - 0.375)
        m.box("trim", (u, 0.145, 0.976), (0.039, 0.158, 0.155))
        for k in (-1, 1):
            a = u + width * 0.047 * k
            h = 0.12 + 0.11 * ((j + k) % 3)
            m.cyl(
                "cream" if (j + k) % 2 else "plaster_ochre",
                (a, 0.149, 0.906),
                (a, 0.149, 0.906 + h),
                0.049,
                8,
                0.056,
            )
            m.cyl("wood", (a, 0.149, 0.902 + h), (a, 0.149, 0.931 + h), 0.062, 8)


def _base(m, lot, design, kind):
    n = design["bays"]
    span = lot["frontage_m"] / n
    entry = design["entry"]
    x = (entry + 0.5 - n / 2) * span
    if kind == "pediment":
        _pediment(m, x, span)
    if kind == "transom":
        w = min(span - 0.314, 1.427)
        m.box("glass", (x, 0.083, 2.771), (w, 0.068, 0.353))
        for z in (2.604, 2.939):
            m.box("wood", (x, 0.144, z), (w + 0.101, 0.079, 0.077))
        for i in range(-2, 3):
            m.box("trim", (x + i * w / 4, 0.125, 2.765), (0.053, 0.102, 0.373))
    if kind in ("shelf", "scallop"):
        for i in range(n):
            if i != entry:
                (_shop if kind == "shelf" else _swag)(
                    m, (i + 0.5 - n / 2) * span, min(span - 0.27, 1.95)
                )


def _attic(m, lot, d, top, kind):
    z = sum(d["levels"])
    y = (lot["floors"] - 1) * d["extension"]
    if not d["gable"]:
        # 非临街山墙的屋顶局部 X 在旋转后朝街。中档保留对应老虎窗剪影。
        width = lot["frontage_m"] - 0.434
        if m.lod == 1 and d["dormer"] and width > 5.3:
            start = len(m.verts)
            terrace._dormer(
                m,
                lot["body_depth_m"] + y,
                width,
                width / 2,
                z,
                radians(d["pitch"]),
                d["tiles"],
            )
            m.verts[start:] = [
                (-b, a + (y - lot["body_depth_m"]) * 0.5, c)
                for a, b, c in m.verts[start:]
            ]
        return
    if kind == "plain":
        return
    if kind == "truss":
        for side in (-1, 1):
            x = side * (lot["frontage_m"] * 0.37)
            m.beam(
                "trim",
                (x, y + 0.196, z + 0.22),
                (0, y + 0.196, top - 0.215),
                0.138,
                0.141,
                0,
            )
        m.box("trim", (0, y + 0.17, top - 0.18), (0.194, 0.224, 1.073))
        m.box("iron", (0, y + 0.17, top + 0.331), (0.241, 0.254, 0.126))
        return
    center = z + 0.746 * (top - z)
    m.box("wood", (0, y + 0.669, center), (0.204, 1.549, 0.224))
    m.beam(
        "wood",
        (0, y + 0.1, center - 0.592),
        (0, y + 0.904, center - 0.086),
        0.143,
        0.139,
        0,
    )
    if not m.lod:
        m.cyl(
            "iron",
            (-0.169, y + 1.256, center - 0.101),
            (0.169, y + 1.256, center - 0.101),
            0.144,
            12,
        )
        m.cyl(
            "wood", (0, y + 1.387, center - 0.129), (0, y + 1.387, z + 0.08), 0.019, 6
        )
        m.box("iron", (0, y + 1.387, z + 0.089), (0.104, 0.108, 0.165), 0.015)


def add(m, lot, top):
    """在完成原房屋构造后按同一开间坐标补装可见构件。"""
    design = lot["design"]
    detail = lot.get("front")
    if not detail:
        return
    if m.lod != 2:
        _base(m, lot, design, detail["base"])
    width = lot["frontage_m"]
    count = design["bays"]
    span = width / count
    x = (count - 1) * span / 2 * (-1 if design["entry"] else 1)
    y = design["extension"]
    z = design["levels"][0]
    feature = detail["upper"]
    if feature == "gallery":
        _gallery(m, x, y, z, span - 0.16)
    elif feature == "oriel":
        _oriel(m, x, y, z, span - 0.1)
    elif feature == "hood":
        _hood(m, x, y, z + 2.585, span - 0.109)
    _attic(m, lot, design, top, detail["attic"])
