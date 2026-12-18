"""东栈桥的人力木吊机。以基座中心为原点，吊臂向西南探出岸线。"""

from math import cos, sin, tau

from avenue.streets.furnish import _drop
from .deck import DECK

CRANE_X, CRANE_Y = 139.30, 82.0
SWING = 0.197


def _pin(m, x, z, extent=0.432, rad=0.078):
    m.cyl("iron", (x, -extent, z), (x, extent, z), rad, 12)
    if not m.lod:
        for side in (-1, 1):
            y = extent * side
            m.cyl("brass", (x, y, z), (x, y + 0.032 * side, z), rad * 0.72, 6)


def _cable(m, start, end, radius=0.027, dip=0.14, tone="sign"):
    n = 3 if m.lod else 10
    last = start
    for i in range(1, n + 1):
        t = i / n
        x, y, z = (s + (e - s) * t for s, e in zip(start, end))
        point = (x, y, z - 4 * t * (1 - t) * dip)
        m.cyl(tone, last, point, radius, 7)
        last = point


def _windlass(m):
    # 轮圈以直木榫接，外圈有铁带。粗麻绳绕过鼓筒和顶端滚轮。
    x, z = -1.021, 1.51
    n = 16 if m.lod else 28
    for side in [-1, 1]:
        y = side * 0.585
        m.box("wood", (x, y, 0.932), (0.241, 0.218, 1.46), 0.017)
        m.beam("trim", (x + 0.421, y, 0.246), (x, y, 1.454), 0.147, 0.13, 0.01)
    m.cyl("wood", (x, -0.51, z), (x, 0.51, z), 0.284, 20)
    _pin(m, x, z, 1.034, 0.123)
    rings = 5 if m.lod else 16
    gap = 0.904 / rings
    for i in range(rings):
        y = i * gap - 0.452
        m.cyl("sign", (x, y, z), (x, y + gap * 0.965, z), 0.319, 16)
    for y in (-0.813, 0.823):
        m.cyl("trim", (x, y - 0.09, z), (x, y + 0.09, z), 0.247, 14)
        for i in range(n):
            a = i * tau / n
            b = (i + 1) * tau / n

            def pos(radius, angle=a):
                return x + radius * cos(angle), y, z + radius * sin(angle)

            m.beam("wood", pos(1.037), pos(1.037, b), 0.139, 0.116, 0.005)
            m.beam("iron", pos(1.108), pos(1.108, b), 0.034, 0.127, 0.002)
            if i % (n // 4) == 0 or (i + n // 8) % (n // 4) == 0:
                m.beam("trim", pos(0.21), pos(0.984), 0.082, 0.082, 0.006)
                px, _, pz = pos(1.013)
                m.cyl("wood", (px, y - 0.16, pz), (px, y + 0.16, pz), 0.033, 8)
                if not m.lod:
                    m.cyl("band", (px, y - 0.069, pz), (px, y + 0.069, pz), 0.057, 10)


def _feet(m):
    m.cyl("iron", (0, 0, 0.21), (0, 0, 0.35), 0.735, 22)
    m.cyl("wood", (0, 0, 0.34), (0, 0, 0.53), 0.722, 22, 0.621)
    m.cyl("iron", (0, 0, 0.53), (0, 0, 0.63), 0.65, 22)
    m.box("wood", (0, 0, 4.138), (0.492, 0.506, 7.08), 0.021)
    for z in (0.715, 1.23, 2.143, 2.511, 3.495, 5.892, 7.158, 7.631):
        m.box("iron", (0, 0, z), (0.51, 0.521, 0.103), 0.009)
        if not m.lod:
            _pin(m, 0, z, 0.283, 0.032)
    for s in (-1, 1):
        m.box("wood", (-0.227, 0.55 * s, 0.129), (1.97, 0.347, 0.253), 0.017)
        m.beam("wood", (0.15, 1.68 * s, 0.07), (0.018, 0, 2.606), 0.225, 0.227, 0.015)
        m.box("iron", (0.15, 1.68 * s, 0.086), (0.272, 0.305, 0.172), 0.012)
        m.beam(
            "wood", (-0.12, 1.76 * s, 0.042), (-0.123, 0, 1.176), 0.147, 0.197, 0.014
        )
        m.beam(
            "iron",
            (0.414, 1.74 * s, 0.075),
            (0.07, 0.154 * s, 7.2),
            0.037,
            0.053,
            0.005,
        )
    # 车轮外侧托梁跨出平台边线，以两根入水木桩支住。
    for y in (-0.61, 0.61):
        m.cyl("wood", (-1.782, y, -1.355), (-1.782, y, 0.011), 0.139, 10, 0.109)
        m.beam("trim", (-1.782, y, -0.753), (-0.722, y, -0.085), 0.115, 0.15, 0.007)
        m.cyl("iron", (-1.782, y, -0.158), (-1.782, y, -0.087), 0.142, 10)
        m.box("wood", (-1.26, y, 0.116), (1.6, 0.295, 0.213), 0.018)
        m.beam("trim", (-1.91, y, 0.052), (-0.68, y, 0.95), 0.143, 0.14, 0.007)
        m.beam("wood", (-1.26, y, 0.05), (-0.69, y, 0.95), 0.144, 0.157, 0.01)
        m.box("wood", (-0.756, y, 0.972), (0.25, 0.187, 1.91), 0.015)


def _boom(m):
    for side in [-1, 1]:
        y = side * 0.246
        m.beam("wood", (0.24, y, 2.36), (-5.72, y, 5.967), 0.248, 0.179, 0.015)
        m.beam("trim", (0.08, y, 1.19), (-3.558, y, 4.639), 0.151, 0.141, 0.009)
        m.beam("iron", (-5.59, y, 5.877), (-0.011, y, 7.16), 0.048, 0.061, 0.005)
        m.beam("wood", (-0.1, y, 5.864), (-2.468, y, 4.035), 0.148, 0.125, 0.011)
    for x in (-0.31, -1.677, -3.51, -4.92, -5.54):
        z = 2.36 + (0.24 - x) * 0.6052
        _pin(m, x, z, 0.363)
        if not m.lod:
            m.box("iron", (x, 0, z), (0.113, 0.705, 0.284), 0.009, (0, 0.544, 0))
    _pin(m, -0.201, 6.386, 0.411, 0.102)
    _pin(m, -5.506, 5.986, 0.396, 0.102)
    for x, z, r in ((-0.47, 6.3, 0.257), (-5.511, 5.986, 0.232)):
        m.cyl("wood", (x, -0.11, z), (x, 0.11, z), r, 16)
        m.cyl("band", (x, -0.152, z), (x, 0.152, z), r * 0.482, 16)
    _cable(m, (-1.332, -0.05, 1.592), (-0.703, -0.05, 6.388), 0.033, 0.056)
    _cable(m, (-0.471, -0.05, 6.553), (-5.55, -0.05, 6.222), 0.033, 0.092)
    for x in (-5.72, -5.315):
        m.cyl("sign", (x, -0.05, 5.992), (x, -0.05, 2.771), 0.028, 8)
    m.cyl("trim", (-5.515, -0.14, 2.77), (-5.515, 0.04, 2.77), 0.176, 16)
    m.cyl("iron", (-5.515, -0.18, 2.77), (-5.515, 0.081, 2.77), 0.079, 10)


def _freight(m):
    x, y = -5.515, -0.05
    m.box("iron", (x, y, 2.541), (0.071, 0.085, 0.224))
    for side in (-1, 1):
        m.box("wood", (x, y + side * 0.406, 0.432), (1.872, 0.141, 0.117))
        for end in (-1, 1):
            p = x + end * 0.82, y + side * 0.407, 0.417
            m.cyl("sign", p, (x, y, 2.458), 0.024, 8)
            m.cyl("iron", p, (p[0], p[1], p[2] + 0.172), 0.04, 8)
    for i in range(6):
        m.box("trim", (x + (i - 2.5) * 0.254, y, 0.524), (0.246, 1.062, 0.067))
    _drop(m, "chest", x - 0.22, y, 0.558, 0, "A")
    _drop(m, "sack", x + 0.426, y, 0.558, 0, "A")


def _top(m):
    m.box("wood", (0, 0, 7.818), (0.12, 0.126, 0.68))
    m.ball("brass", (0, 0, 8.178), (0.098, 0.098, 0.098), 10, 5)
    for i in range(12):

        def rim(j, top):
            u = j / 12
            z = 8.097 if top else 7.516 + 0.166 * u
            return (
                0.048 + 1.515 * u,
                0.116 * sin(6.3 * u),
                z - 0.159 * u + 0.059 * sin(8 * u),
            )

        m.face(
            "crimson" if i not in [2, 3] else "ochre",
            [rim(i, False), rim(i + 1, False), rim(i + 1, True), rim(i, True)],
        )
    _drop(m, "lantern", 0.37, -0.35, 2.91, 0, "B")
    m.beam("iron", (0, 0, 3.449), (0.378, -0.346, 3.449), 0.048)
    m.beam("iron", (0.37, -0.35, 3.345), (0.37, -0.35, 3.455), 0.026)


def build(m):
    _feet(m)
    _windlass(m)
    _boom(m)
    _freight(m)
    _top(m)
    c, s = cos(SWING), sin(SWING)
    m.verts = [
        (CRANE_X + x * c - y * s, CRANE_Y + x * s + y * c, DECK + z)
        for x, y, z in m.verts
    ]
