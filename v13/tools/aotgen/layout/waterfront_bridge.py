"""三孔石拱桥。翼墙设四条步行侧坡，留出两岸沿河道路。"""

from math import ceil, cos, hypot, pi, sin

from .waterfront_height import (
    DECK_HALF,
    RAIL_INSIDE,
    RAMP_LIMIT,
    SHOULDER_LIMIT,
    bridge_profile,
    crossings,
    deck_z,
)


def _arch(m, x, cy, r, top):
    n = (27, 17, 11)[m.lod]
    spring = -1.03
    rise = top - spring - 1.09
    y0, y1 = cy - 3.0, cy + 3.0

    def arc(theta, add=0):
        return x - (r + add) * cos(theta), spring + (rise + add) * sin(theta)

    for i in range(n):
        t, u = i * pi / n, (i + 1) * pi / n
        (a, z), (b, w) = arc(t), arc(u)
        m.face("stone", [(a, y0, z), (a, y1, z), (b, y1, w), (b, y0, w)])
        m.face(
            "stone", [(a, y0, z), (b, y0, w), (b, y0, top - 0.28), (a, y0, top - 0.28)]
        )
        m.face(
            "stone", [(b, y1, w), (a, y1, z), (a, y1, top - 0.28), (b, y1, top - 0.28)]
        )
        left, right = t + 0.002, u - 0.002
        keystone = i == n // 2
        ring = [arc(left), arc(right), arc(right, 0.53), arc(left, 0.53)]
        delta = 0.205 if keystone else 0.145
        for y in (y0, y1):
            m.panel("trim" if keystone else "wall", ring, y - delta, y + delta)


def _spans(m, profile):
    cx, cy, top, half = profile
    # 石墩带三角迎水鼻。岸墙压住两端拱脚，桥下不填实体。
    center_r = half * 0.457
    pier_w = 1.46
    other_r = (half - center_r - pier_w) / 2
    _arch(m, cx, cy, center_r, top)
    for side in (-1, 1):
        _arch(m, cx + side * (half - other_r), cy, other_r, top)
        x = cx + side * (center_r + pier_w / 2)
        m.box("stone", (x, cy, -0.09), (pier_w, 6, 2 * (top - 0.19)), 0)
        for sign in (-1, 1):
            y = cy + 3 * sign
            for z, h, w in [(-2.7, 3.54, 0.73), (0.84, 0.18, 0.84), (1.02, 1.0, 0.49)]:
                points = [
                    (x + w, y - 0.08 * sign),
                    (x, y + w * 1.35 * sign),
                    (x - w, y - 0.08 * sign),
                ]
                if sign < 0:
                    points.reverse()
                m._prism(
                    "stone" if z < 0 else "trim",
                    [(a, b, k) for k in (z, z + h) for a, b in points],
                    3,
                )
    m.box("paving", (cx, cy, top - 0.14), (2 * half, DECK_HALF * 2, 0.28), 0)


def _railing(m, a, b, profile, side):
    _, cy, _, _ = profile
    y = cy + side * (DECK_HALF + RAIL_INSIDE) / 2
    h0, h1 = deck_z(a, profile), deck_z(b, profile)
    width = DECK_HALF - RAIL_INSIDE
    shape = [(a, h0 - 0.06), (b, h1 - 0.06), (b, h1 + 0.756), (a, h0 + 0.756)]
    m.panel("stone", shape, y - width / 2, y + width / 2)
    # 压顶石逐块拼合，桥上人眼可以看见顶部细缝。
    count = ceil(hypot(b - a, h1 - h0) / (1.36 if not m.lod else 3.1))
    for i in range(count):
        x = a + (b - a) * i / count + 0.009
        u = a + (b - a) * (i + 1) / count - 0.009
        z = deck_z(x, profile) + 0.754
        w = deck_z(u, profile) + 0.754
        shape = [(x, z), (u, w), (u, w + 0.166), (x, z + 0.166)]
        m.panel("trim", shape, y - 0.199, y + 0.199)
    for x in (a + 0.21, b - 0.21):
        z = deck_z(x, profile)
        m.box("wall", (x, y, z + 0.455), (0.416, 0.458, 0.98), 0)
        m.box("trim", (x, y, z + 1.0), (0.56, 0.56, 0.16), 0)


def _sidewalk(m, a, b, profile, sign):
    _, cy, _, _ = profile
    outer, inner = cy + sign * SHOULDER_LIMIT, cy + sign * DECK_HALF
    # 双线性曲面细分三角形，避免非共面斜四边形被渲染器任意剖分。
    steps = (10, 7, 4)[m.lod]
    for i in range(steps):
        left, right = a + (b - a) * i / steps, a + (b - a) * (i + 1) / steps
        for j in range(steps):
            p, q = j / steps, (j + 1) / steps
            corners = [
                (x, outer * (1 - s) + inner * s, deck_z(x, profile) * s)
                for x, s in ((left, p), (right, p), (right, q), (left, q))
            ]
            if sign > 0:
                corners.reverse()
            m.poly("paving", corners, [(0, 1, 2), (0, 2, 3)])
    for x in (a, b):
        z = deck_z(x, profile)
        side = [(x, outer, -0.063), (x, inner, -0.063), (x, inner, z), (x, outer, 0)]
        m.face("stone", side if (x == a) == (sign > 0) else side[::-1])
        for y, f in ((inner, 1), (0.5 * (inner + outer), 0.5), (outer, 0)):
            m.box("stone", (x, y, z * f + 0.451), (0.23, 0.23, 0.9), 0)
            m.box("trim", (x, y, z * f + 0.935), (0.278, 0.278, 0.082), 0)
        for h in (0.28, 0.82):
            m.beam("wood", (x, outer, h), (x, inner, z + h), 0.115, 0.14, 0)


def build_bridge(m, spec):
    profile = bridge_profile(spec)
    cx, cy, top, half = profile
    _spans(m, profile)
    (west1, west2), (east1, east2) = crossings(cx)
    start, end = cx - RAMP_LIMIT, cx + RAMP_LIMIT
    for a, b in ((start, cx - half), (cx + half, end)):
        shape = [
            (a, -0.073),
            (b, -0.073),
            (b, deck_z(b, profile)),
            (a, deck_z(a, profile)),
        ]
        m.panel("paving", shape, cy - DECK_HALF, cy + DECK_HALF)
    for sign in (-1, 1):
        for a, b in (
            (start, west1),
            (west2, cx - half),
            (cx - half, cx + half),
            (cx + half, east1),
            (east2, end),
        ):
            _railing(m, a, b, profile, sign)
        for a, b in crossings(cx):
            _sidewalk(m, a, b, profile, sign)
