"""贯通的墙芯。整条外轮廓共享边界，不在接头留下内封口或重复的承重面。"""

from dataclasses import dataclass
from math import ceil, cos, pi, sin, sqrt

from aotgen.core.geometry import Mesh, seeded
from aotgen.layout.waterfront_wall import GATE_HALF

SPRING = 9.5
RISE = 6.0
SLUICE_SPRING = 3.9
SLUICE_RISE = 7.1
BASE = -3.0
END_BLEND = 50.0


@dataclass(frozen=True)
class Shape:
    """主墙正面朝南，弧墙正面朝北，局部纵深从城内表面向城外递增。"""

    center: float
    radius: float
    thickness: float
    top: float
    maria: float
    water: float
    whalf: float

    @classmethod
    def load(cls, spec):
        d, w = spec["district"], spec["world"]
        canal = d["canal"]
        shape = cls(
            d["inner_gate_m"][1],
            d["district_arc"]["span_m"] / 2,
            d["wall_thickness_parameter_m"],
            w["wall_height_m"],
            w["wall_radius_real_km"]["maria"] * 1000 * w["distance_scale"],
            canal["center_x_m"],
            canal["width_m"] / 2,
        )
        if abs(shape.center - shape.radius - d["outer_gate_m"][1]) > 1e-5:
            raise ValueError("南弧与外门中心不合")
        if (
            not 9.5 <= shape.thickness <= 22
            or shape.top < 32
            or shape.radius <= END_BLEND
        ):
            raise ValueError("门叶和收口超出可用范围")
        return shape

    @property
    def end(self):
        return self.radius * pi / 2

    @property
    def near(self):
        return self.radius - self.thickness / 2

    @property
    def far(self):
        return self.radius + self.thickness / 2

    def front(self, x):
        """避免直接对两个近等的主墙半径做减法。"""
        return (
            self.center
            - self.thickness / 2
            + x * x / (self.maria + sqrt(self.maria**2 - x * x))
        )

    def point(self, arc, u, v, z):
        if not arc:
            return (u, self.front(u) + v, z)
        radius = self.near + v
        if abs(abs(u) - self.end) < 1e-7:
            x = -radius if u > 0 else radius
            return (x, self.front(x), z)
        a = -u / self.radius
        x = radius * sin(a)
        y = self.center - radius * cos(a)
        # 弧墙最后一段逐渐把落点收至主墙南面。端面上下两边采用主墙同一条弦。
        f = max(0, 1 - (self.end - abs(u)) / END_BLEND)
        return (x, y + (self.front(radius) - self.center) * f * f * (3 - 2 * f), z)


def fresh(name, lod):
    return Mesh(seeded(845, name), lod)


def _strip(m, s, a, b, ma, mb, front=True):
    # 每个端点只设一个内部分层。拱门相邻剖面的分层点就是起拱点。
    t = s.thickness
    for za, zb, ea, eb in ((BASE, BASE, ma, mb), (ma, mb, s.top, s.top)):
        if front:
            m.face("wall", [(a, 0, za), (b, 0, zb), (b, 0, eb), (a, 0, ea)])
        m.face("wall", [(b, t, zb), (a, t, za), (a, t, ea), (b, t, eb)])
    m.face("wall", [(a, 0, s.top), (b, 0, s.top), (b, t, s.top), (a, t, s.top)])
    m.face("quay", [(a, t, BASE), (b, t, BASE), (b, 0, BASE), (a, 0, BASE)])


def _run(m, s, a, b, first=SPRING, last=SPRING):
    n = ceil((b - a) / (3.95 if m.lod == 0 else 5.94))
    for i in range(n):
        _strip(
            m,
            s,
            a + i * (b - a) / n,
            a + (i + 1) * (b - a) / n,
            first if i == 0 else SPRING,
            last if i + 1 == n else SPRING,
        )


def _wing(m, s, sign):
    # 这两段南侧没有面，弧形墙在此接入。东西端只有侧面，底板和顶板同弧墙共边。
    a, b = sorted([s.near * sign, s.far * sign])
    _strip(m, s, a, b, SPRING, SPRING, False)
    x = sign * s.far
    for z, h in [(BASE, SPRING), (SPRING, s.top)]:
        face = [(x, 0, z), (x, s.thickness, z), (x, s.thickness, h), (x, 0, h)]
        m.face("wall", face[::sign])


def _opening(m, s, c, r, spring, rise):
    t = s.thickness
    n = 48 if m.lod == 0 else 24
    pts = [
        (c - r * cos(pi * k / n), spring + rise * sin(pi * k / n)) for k in range(n + 1)
    ]
    pts[0], pts[-1] = (c - r, spring), (c + r, spring)
    for (x, z), (y, h) in zip(pts, pts[1:]):
        m.face("quay", [(x, 0, z), (x, t, z), (y, t, h), (y, 0, h)])
        m.face("wall", [(x, 0, z), (y, 0, h), (y, 0, s.top), (x, 0, s.top)])
        m.face("wall", [(y, t, h), (x, t, z), (x, t, s.top), (y, t, s.top)])
        m.face("wall", [(x, 0, s.top), (y, 0, s.top), (y, t, s.top), (x, t, s.top)])
    for side in (-1, 1):
        x = c + side * r
        ring = [(x, 0, BASE), (x, t, BASE), (x, t, spring), (x, 0, spring)]
        m.face("stone", ring[::-side])


def skeleton(s, lod):
    """输出无内部重合面的连续外壳；各拱洞墙芯与墙段共边。"""
    maria = fresh("Maria", lod)
    for side in (-1, 1):
        _wing(maria, s, side)
    _run(maria, s, -s.near, -GATE_HALF)
    _run(maria, s, GATE_HALF, s.water - s.whalf, last=SLUICE_SPRING)
    _run(maria, s, s.water + s.whalf, s.near, first=SLUICE_SPRING)
    yield "KW_Maria", maria, False
    water = fresh("Watergate", lod)
    _opening(water, s, s.water, s.whalf, SLUICE_SPRING, SLUICE_RISE)
    yield "KW_Watergate", water, False
    for key, arc in [("KW_InnerGate", False), ("KW_SouthGate", True)]:
        m = fresh(key, lod)
        _opening(m, s, 0, GATE_HALF, SPRING, RISE)
        yield key, m, arc
    for side, a, b in [("East", -s.end, -GATE_HALF), ("West", GATE_HALF, s.end)]:
        key = "KW_Arc_" + side
        m = fresh(key, lod)
        _run(m, s, a, b)
        yield key, m, True
