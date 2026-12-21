"""无桅浅吃水驳船，横剖面控制舷侧，低矮货舱保留石桥净空。"""

from dataclasses import dataclass
from math import sin, pi
from aotgen.core.geometry import Mesh, seeded
from aotgen.layout.waterfront_boats import _hull, _cargo, _mooring
from aotgen.layout.waterfront_height import WATER_Z, WHARF_WIDTH, wharf


@dataclass(frozen=True)
class Barge:
    x: float
    y: float
    length: float
    beam: float

    def frame(self, t, side, level):
        """按首尾比例、舷侧符号与高度计算曲面截面点。"""
        end = abs(2 * t - 1)
        width = 1 - 0.56 * end**4
        x = self.x + side * self.beam * 0.5 * width * (0.77 + 0.23 * level)
        y = self.y + (t - 0.5) * self.length * (0.91 + 0.09 * level)
        z = WATER_Z - 0.46 + level * (1.49 + 0.43 * (1 - t) ** 5 + 0.21 * t**4)
        return x, y, z


def fittings(m, barge, index):
    """低矮的手摇绞盘、系缆桩、撑篙和帆布遮盖，不设桅杆或帆桁。"""
    shade = ("shutter_green", "crimson", "teal")[index - 1]
    for side in (-1, 1):
        for f in (0.09, 0.91):
            x, y, z = barge.frame(f, 0.63 * side, 1)
            m.cyl("cast", (x, y, z - 0.55), (x, y, z + 0.16), 0.083, 8)
            m.cyl("band", (x, y, z + 0.11), (x, y, z + 0.18), 0.124, 8)
        start, stop = barge.frame(0.22, side, 1), barge.frame(0.76, side, 1)
        m.cyl(
            "trim",
            (start[0], start[1], start[2] + 0.18),
            (stop[0], stop[1], stop[2] + 0.18),
            0.04,
            8,
        )
        for f in (0.31, 0.43, 0.58, 0.69):
            x, y, z = barge.frame(f, side, 1)
            m.ball(
                "fabric", (x + side * 0.116, y, z - 0.396), (0.175, 0.182, 0.32), 8, 5
            )
        for j in range(14):
            t = (j + 1) / 15
            m.beam(
                shade,
                barge.frame(t, side, 0.88),
                barge.frame(t + 0.066, side, 0.88),
                0.114,
                0.148,
                0,
            )
    for f in (0.12, 0.86):
        x, y, z = barge.frame(f, 0, 0.755)
        m.box("wood", (x, y, z + 0.08), (barge.beam * 0.57, 0.43, 0.135), 0.018)
    y = barge.y - barge.length * 0.325
    z = WATER_Z + 1.16
    for side in (-1, 1):
        m.box("wood", (barge.x + side * 0.52, y, z - 0.2), (0.134, 0.198, 0.69), 0.013)
    m.cyl("cast", (barge.x - 0.88, y, z), (barge.x + 0.88, y, z), 0.071, 10)
    m.cyl("fabric", (barge.x - 0.466, y, z), (barge.x + 0.466, y, z), 0.20, 12)
    for k in range(11):
        x = barge.x - 0.45 + k * 0.09
        m.cyl("trim", (x, y, z), (x + 0.023, y, z), 0.218, 10)
    for sign in (-1, 1):
        y = barge.y + barge.length * 0.172 * sign
        for i in range(-3, 4):
            x = barge.x + i * 0.256
            h = WATER_Z + 1.83 + 0.087 * sin(pi * (i + 3) / 6)
            m.box(shade, (x, y + 0.185, h), (0.258, 0.856, 0.115), 0.024)
        for side in (-1, 1):
            x = barge.x + side * 0.625
            m.box(
                "fabric", (x, y + 0.185, WATER_Z + 1.937), (0.063, 0.893, 0.061), 0.008
            )
            for sign2 in (-1, 1):
                v = y + 0.185 + sign2 * 0.439
                m.box("fabric", (x, v, WATER_Z + 1.612), (0.061, 0.05, 0.689), 0)


def boats(spec, seed, lod):
    """复用原锚点与西岸系缆，船体和岸绳分物体，净空仅按船体及所载货物计。"""
    x, a, b, _ = wharf(spec)
    east = x + spec["district"]["canal"]["width_m"]
    craft = [
        (Barge(x + WHARF_WIDTH + 2.58, a + 8.99, 13.89, 3.96), (0, 3)),
        (Barge(x + WHARF_WIDTH + 3.05, b - 10.04, 17.43, 4.89), (4, 8)),
        (Barge(east - 2.44, b + 7.30, 12.79, 3.78), ()),
    ]
    for index, (boat, posts) in enumerate(craft, 1):
        key = f"PR_Lighter{index:02d}"
        m = Mesh(seeded(seed, key), lod)
        _hull(m, boat)
        _cargo(m, boat)
        fittings(m, boat, index)
        yield key, m
        key = f"PR_Mooring{index:02d}"
        ropes = Mesh(seeded(seed, key), lod)
        _mooring(ropes, boat, spec, posts)
        yield key, ropes
