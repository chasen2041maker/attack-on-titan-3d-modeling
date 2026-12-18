"""三艘浅吃水木船。船头朝南。船舷、甲板和系缆共用横剖面控制点。"""

from dataclasses import dataclass
from math import cos, pi, sin

from aotgen.core.geometry import Mesh, seeded

from .waterfront_height import WATER_Z, WHARF_WIDTH, WHARF_Z, moorings, wharf


@dataclass(frozen=True)
class Boat:
    x: float
    y: float
    length: float
    beam: float
    sail: bool

    def frame(self, t, side, level):
        """t 为首尾之间的归一化位置，level 为舷侧高度份额。"""
        xratio = 0.045 + 0.955 * sin(pi * t) ** 0.53
        y = t - 0.5
        x = self.beam / 2 * xratio * (0.57 + 0.43 * level**0.55) * side
        z = WATER_Z - 0.46 + level * (1.49 + 0.76 * (1 - t) ** 6 + 0.275 * t**6)
        return (self.x + x, self.y + self.length * y * (0.87 + 0.13 * level), z)


def _line(m, a, b, r, mat="fabric", sag=0.0):
    segments = 7 if sag and m.lod == 0 else 2 if sag else 1
    p = a
    for i in range(1, segments + 1):
        t = i / segments
        x, y, z = [s + t * (u - s) for s, u in zip(a, b)]
        q = (x, y, z - 4 * sag * t * (1 - t))
        m.cyl(mat, p, q, r, 5)
        p = q


def _hull(m, boat):
    n = (20, 13, 8)[m.lod]
    levels = (0, 0.40, 0.53, 0.65, 0.77, 0.88, 1) if m.lod == 0 else (0, 0.54, 1)
    for i in range(n):
        a, b = i / n, (i + 1) / n
        for side in (-1, 1):
            for lo, hi in zip(levels, levels[1:]):
                pts = [
                    boat.frame(t, side, level)
                    for t, level in ((a, lo), (b, lo), (b, hi), (a, hi))
                ]
                m.face("wood" if hi != 0.65 else "trim", pts if side > 0 else pts[::-1])
                if not m.lod and hi > 0.50:
                    m.beam(
                        "stone" if hi == 0.65 else "wood",
                        pts[2],
                        pts[3],
                        0.042,
                        0.053,
                        0,
                    )
            p, q = boat.frame(a, side, 1), boat.frame(b, side, 1)
            m.beam("trim", p, q, 0.111, 0.144, 0)
            if i % 3 == 0:
                m.beam("wood", boat.frame(a, side, 0.26), p, 0.121, 0.107, 0)
        deck = [boat.frame(t, s, 0.76) for t, s in ((a, -1), (a, 1), (b, 1), (b, -1))]
        m.face("paving", deck)
        if not m.lod:
            m.beam("wood", deck[0], deck[1], 0.035, 0.024, 0)
    for t in (0, 1):
        a, b = boat.frame(t, -1, 1), boat.frame(t, 1, 1)
        poly = [a, b, boat.frame(t, 1, 0), boat.frame(t, -1, 0)]
        m.face("wood", poly if t else poly[::-1])
        foot = boat.frame(t, 0, 0)
        m.beam(
            "wood",
            foot,
            (boat.x, a[1] + 0.10 * (t * 2 - 1), a[2] + 0.37),
            0.195,
            0.165,
            0,
        )


def _cargo(m, boat):
    x, y = boat.x, boat.y
    deck = WATER_Z + 0.72
    # 两个舱口、捆绳木箱与鼓腹货桶。
    w = boat.beam * 0.48
    for end in (-1, 1):
        v = y + end * boat.length * 0.172
        m.box("wood", (x, v, deck + 0.18), (w, 1.98, 0.51), 0)
        m.box("trim", (x, v, deck + 0.49), (w + 0.11, 2.08, 0.145), 0)
        if m.lod < 2:
            for dx in (-0.39, 0.39):
                m.box("iron", (x + w * dx, v, deck + 0.565), (0.065, 2.087, 0.045), 0)
            for i in range(3):
                u = x + (i - 1) * 0.56
                m.box("wood", (u, v + 0.18, deck + 0.834), (0.521, 0.66, 0.481), 0)
                m.box("iron", (u, v + 0.18, deck + 1.075), (0.075, 0.67, 0.048), 0)
    if m.lod == 2:
        return
    for i in range(6):
        u = x + (i % 3 - 1) * 0.67
        v = y + (i // 3 - 0.5) * 0.69
        for z, h, r, r1 in ((0, 0.41, 0.252, 0.304), (0.41, 0.38, 0.304, 0.244)):
            m.cyl("wood", (u, v, deck + z), (u, v, deck + z + h), r, 10, r1)
        for h in (0.12, 0.65):
            m.cyl("iron", (u, v, deck + h), (u, v, deck + h + 0.064), 0.281, 10)


def _rig(m, boat):
    x = boat.x
    y = boat.y - boat.length * 0.308
    start = WATER_Z + 0.74
    height = 9.38 if boat.sail else 5.68
    top = start + height
    yard = boat.beam * 0.48
    m.cyl("wood", (x, y, start - 0.09), (x, y, top), 0.124, 10, 0.062)
    m.ball("trim", (x, y, top), (0.232, 0.232, 0.205), 8, 4)
    for side in (-1, 1):
        _line(m, (x, y, top - 0.75), boat.frame(0.55, side, 1), 0.019)
        if not m.lod:
            _line(m, (x, y, top - 1.37), boat.frame(0.63, side, 1), 0.015)
    _line(m, (x, y, top - 0.54), boat.frame(0.025, 0, 1), 0.019)
    _line(m, (x, y, top - 0.74), boat.frame(0.958, 0, 1), 0.019)
    a, b = (x - yard, y - 0.44, top - 1.35), (x + yard, y + 0.44, top - 1.06)
    m.cyl("wood", a, b, 0.083, 8)
    for i in range(12):
        t = i / 12
        p = (x - yard + yard * 2 * t, y - 0.44 + 0.88 * t, top - 1.35 + 0.29 * t)
        q = (p[0] + yard / 6, p[1] + 0.88 / 12, p[2] + 0.29 / 12)
        p, q = [(u, v, z - 0.122) for u, v, z in (p, q)]
        m.cyl("fabric", p, q, 0.174 + 0.022 * cos(pi * i), 6)
        if i % 2 == 0:
            m.cyl("iron", p, (p[0] + 0.057, p[1], p[2]), 0.211, 7)
    for i in range(5):
        points = []
        for t, s in ((i, 0), (i + 1, 0), (i + 1, 1), (i, 1)):
            points.append(
                (
                    x + 0.355 * t,
                    y + 0.143 * sin(1.71 * t),
                    top - 0.15 - 0.04 * t - s * (0.622 - 0.105 * t),
                )
            )
        m.face("fabric", points)


def _mooring(m, boat, spec, indices):
    if indices:
        posts = moorings(spec)
        for i, t in zip(indices, (0.071, 0.91), strict=True):
            x, y = posts[i]
            _line(m, (x, y, WHARF_Z + 0.244), boat.frame(t, -1, 1), 0.035, sag=0.225)
    else:
        x = (
            spec["district"]["canal"]["center_x_m"]
            + spec["district"]["canal"]["width_m"] / 2
        )
        for t, s in ((0.09, -1), (0.91, 1)):
            _line(
                m,
                (x, boat.y + s * (boat.length * 0.52), 0.15),
                boat.frame(t, 1, 1),
                0.035,
                sag=0.204,
            )


def boats(spec, seed, lod):
    x, a, b, _ = wharf(spec)
    east = x + spec["district"]["canal"]["width_m"]
    craft = [
        (Boat(x + WHARF_WIDTH + 2.58, a + 8.99, 13.89, 3.96, False), (0, 3)),
        (Boat(x + WHARF_WIDTH + 3.05, b - 10.04, 17.43, 4.89, True), (4, 8)),
        (Boat(east - 2.44, b + 7.30, 12.79, 3.78, False), ()),
    ]
    for index, (boat, posts) in enumerate(craft, 1):
        key = f"PR_Lighter{index:02d}"
        m = Mesh(seeded(seed, key), lod)
        _hull(m, boat)
        _cargo(m, boat)
        _rig(m, boat)
        _mooring(m, boat, spec, posts)
        yield key, m, []
