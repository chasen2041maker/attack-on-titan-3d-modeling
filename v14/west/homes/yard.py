"""保留原围墙、菜地、柴垛和碰撞多边形，以相同地基搭建五类不同院棚。"""

from math import atan2, hypot
from aotgen.building import terrace
from aotgen.core.geometry import Mesh


class Yard:
    """转发原院落的围墙与杂物。旧棚的箱体、坡板和门由同一中心点的新网格替代。"""

    def __init__(self, m):
        self.mesh = m
        self.lod = m.lod
        self.cyl = m.cyl
        self.origin = None

    def box(self, material, center, size, *args, **kwargs):
        if material == "wood":
            if self.origin is not None:
                raise ValueError("同院出现重复的院棚主体")
            self.origin = center[:2]
        elif material not in ("roof", "dark"):
            self.mesh.box(material, center, size, *args, **kwargs)


def _gable(m, x, y, z, rise, cover):
    """山墙与面向前后的檐口。两坡共用脊线，背坡保留后院界内的出檐。"""
    peak = z + rise
    for sign in (-1, 1):
        edge = y + sign * 1.22
        m.panel(
            "wood",
            [(x - 1.21, z - 0.06), (x + 1.21, z - 0.06), (x, peak)],
            edge - 0.045,
            edge + 0.045,
        )
        Mesh.box(
            m,
            cover,
            (x + sign * 0.65, y, z + rise * 0.5),
            (hypot(1.30, rise) + 0.08, 2.833, 0.118),
            0,
            (0, sign * atan2(rise, 1.30), 0),
        )
        if m.lod == 0:
            m.beam(
                "trim",
                (x + sign * 1.315, y + 1.399, z - 0.025),
                (x, y + 1.399, peak),
                0.111,
                0.124,
                0,
            )
    if m.lod < 2:
        m.box("trim", (x, y, peak + 0.041), (0.162, 2.86, 0.152))


def _planks(m, x, y, z, width, height):
    """正面厚门板、两条搭接铁箍以及斜撑。"""
    m.box("trim", (x, y, z + height * 0.5), (width, 0.096, height))
    if not m.lod:
        count = round(width / 0.15)
        for i in range(count):
            u = x + width * ((i + 0.5) / count - 0.5)
            m.box(
                "wood",
                (u, y + 0.058, z + height * 0.5),
                (width / count - 0.012, 0.043, height - 0.09),
            )
        for h in (0.213, height - 0.194):
            m.box("iron", (x, y + 0.084, z + h), (width - 0.077, 0.036, 0.064))
        m.beam(
            "dark",
            (x - width * 0.4, y + 0.082, z + 0.207),
            (x + width * 0.4, y + 0.082, z + height - 0.192),
            0.074,
            0.045,
            0,
        )


def _woodshed(m, x, y):
    for side in (-1, 1):
        for end in (-1, 1):
            m.box(
                "trim", (x + side * 1.105, y + end * 1.094, 0.929), (0.146, 0.167, 2.12)
            )
    m.box("wood", (x, y - 1.14, 0.989), (2.328, 0.108, 2.084))
    m.box("dark", (x, y - 0.187, 0.678), (2.118, 1.794, 1.446))
    m.box("slate", (x, y, 1.966), (2.616, 2.771, 0.129), rot=(0.126, 0, 0))
    if m.lod:
        return
    for side in (-1, 1):
        for h in (0.515, 0.909, 1.35):
            m.box("wood", (x + side * 1.117, y, h), (0.113, 2.302, 0.121))
        m.beam(
            "wood",
            (x + side * 1.106, y + 1.11, 1.324),
            (x + side * 0.659, y + 1.112, 2.011),
            0.112,
            0.087,
            0,
        )
    for i in range(5):
        for j in range(7 - i % 2):
            u = x + (j - 3 + 0.5 * (i % 2)) * 0.294
            z = 0.134 + i * 0.246
            m.cyl(
                "wood",
                (u, y + 0.439, z),
                (u, y + m.rng.uniform(0.956, 1.103), z),
                0.146,
                8,
            )


def _washhouse(m, x, y):
    m.box("stone", (x, y, 1.066), (2.412, 2.51, 2.362))
    _gable(m, x, y, 2.227, 0.701, "slate")
    m.box("stone", (x - 0.799, y - 0.575, 2.598), (0.425, 0.43, 1.623))
    if m.lod == 2:
        return
    m.box("dark", (x - 0.799, y - 0.575, 3.387), (0.537, 0.528, 0.12))
    m.box("glass", (x - 0.624, y + 1.292, 1.254), (0.801, 0.081, 0.655))
    _planks(m, x + 0.433, y + 1.302, -0.064, 0.931, 2.091)
    if not m.lod:
        for z in (0.901, 1.618):
            m.box("wood", (x - 0.624, y + 1.33, z), (0.94, 0.123, 0.089))
        for dx in (-0.413, 0, 0.413):
            m.box("trim", (x - 0.624 + dx, y + 1.324, 1.252), (0.08, 0.111, 0.663))


def _loft(m, x, y):
    m.box("wood", (x, y, 1.271), (2.412, 2.525, 2.748))
    _gable(m, x, y, 2.63, 1.278, "tile")
    if m.lod == 2:
        return
    for side in (-1, 1):
        _planks(m, x + side * 0.48, y + 1.269, -0.06, 0.95, 2.15)
    m.box("dark", (x, y + 1.287, 2.963), (0.637, 0.086, 0.657))
    m.box("trim", (x, y + 1.363, 2.617), (2.464, 0.15, 0.111))
    if not m.lod:
        for i in range(-2, 3):
            m.box("wood", (x + i * 0.128, y + 1.348, 2.967), (0.072, 0.077, 0.681))
        m.box("wood", (x, y + 1.312, 2.179), (2.351, 0.157, 0.151))


def _kiln(m, x, y):
    m.box("stone", (x, y, 0.405), (2.41, 2.506, 1.025))
    m.cyl("stone", (x, y, 0.877), (x, y, 1.633), 1.18, 10, 0.811)
    m.cyl("stone", (x, y, 1.624), (x, y, 1.873), 0.812, 10, 0.376)
    m.box("stone", (x, y, 2.189), (0.557, 0.549, 1.042))
    if m.lod == 2:
        return
    m.box("dark", (x, y, 2.69), (0.712, 0.708, 0.143))
    m.box("dark", (x, y + 1.266, 0.406), (0.889, 0.072, 0.671))
    if not m.lod:
        for sign in (-1, 1):
            m.box("trim", (x + sign * 0.439, y + 1.228, 0.446), (0.125, 0.166, 0.772))
        m.box("stone", (x, y + 1.247, 0.814), (1.081, 0.226, 0.182))
        for i in range(-3, 4):
            m.box("iron", (x + i * 0.116, y + 1.302, 0.416), (0.041, 0.043, 0.668))


def _store(m, x, y):
    m.box("wood", (x, y, 0.956), (2.42, 2.523, 2.119))
    # 四面收坡的低库房，后端外檐仍在原有地块内。
    m.poly(
        "roof",
        [
            (x + sx * 1.311, y + sy * 1.415, 1.986)
            for sx, sy in ((-1, -1), (1, -1), (1, 1), (-1, 1))
        ]
        + [(x, y - 0.474, 2.633), (x, y + 0.474, 2.633)],
        [(0, 1, 4), (1, 2, 5, 4), (2, 3, 5), (3, 0, 4, 5)],
    )
    if m.lod == 2:
        return
    m.box("trim", (x, y, 1.986), (2.646, 2.816, 0.136))
    m.box("dark", (x, y + 1.267, 0.903), (1.966, 0.032, 1.882))
    _planks(m, x + 0.543, y + 1.309, -0.056, 0.979, 1.966)
    if not m.lod:
        for i in range(5):
            h = 0.123 + i * 0.241
            m.box("wood", (x - 0.398, y + 1.314, h), (0.994, 0.127, 0.177))


BUILDERS = {
    "woodshed": _woodshed,
    "washhouse": _washhouse,
    "loft": _loft,
    "kiln": _kiln,
    "store": _store,
}


def build(m, lot):
    """返回原后院碰撞。新棚无对应旧地基时拒绝装配。"""
    if not lot.get("shed"):
        return terrace._yard(m, lot)
    proxy = Yard(m)
    collisions = terrace._yard(proxy, lot)
    if proxy.origin is None:
        raise ValueError("院棚缺少地基 " + lot["building_id"])
    BUILDERS[lot["shed"]](m, *proxy.origin)
    return collisions
