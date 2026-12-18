"""各室落地陈设。正面朝 −Y，靠墙侧留火道、横撑和装卸余地。"""

from math import pi, cos, sin, tau
from aotgen.props.craft import cloth, hoop, line, vessel

PIGMENTS = ("teal", "crimson", "sky", "ochre", "linen2", "fabric")


def _oven(m, i):
    radius = 0.377 + 0.033 * i
    m.box("stone", (0, 0.029, 0.396), (1.472, 0.811, 0.79), 0.017)
    m.box("dark", (0, -0.38, 0.379), (1.062, 0.025, 0.535))
    for k in range(6 + i):
        x = (k - (5 + i) / 2) * 0.126
        m.cyl("wood", (x, -0.33, 0.198), (x, -0.422, 0.198), 0.067, 6, 0.059)
        if k % 2 == 0:
            m.cyl("sign", (x, -0.337, 0.298), (x, -0.429, 0.298), 0.048, 6)
    m.box("curb", (0, -0.011, 0.808), (1.556, 0.895, 0.096), 0.012)
    m.box("cream", (0, 0.079, 1.356), (1.423, 0.72, 1.002), 0.047)
    m.box("dark", (0, -0.284, 1.004), (2 * radius, 0.026, 0.31))
    arch = [(-radius, 1.153), (radius, 1.153)]
    arch.extend(
        (radius * cos(pi * j / 16), 1.153 + radius * sin(pi * j / 16))
        for j in range(1, 16)
    )
    m.panel("dark", arch, -0.298, -0.279)
    depth = 0.108
    count = 9 + 2 * i
    for k in range(count):
        a = pi * (k + 0.5) / count
        r = radius + depth * 0.51
        m.box(
            "tile" if k % 2 else "roof",
            (r * cos(a), -0.338, 1.153 + r * sin(a)),
            (depth, 0.15, pi * r / count - 0.007),
            0.006,
            (0, -a, 0),
        )
    for s in (-1, 1):
        for k in range(3):
            m.box(
                "roof",
                ((radius + 0.055) * s, -0.338, 0.9 + 0.1 * k),
                (0.111, 0.15, 0.093),
            )
        m.box("stone", (0.615 * s, -0.366, 0.396), (0.193, 0.149, 0.781))
    m.box("slate", (0, 0.051, 1.866), (1.544, 0.787, 0.133))
    x = (i - 1) * 0.298
    m.box("tile", (x, 0.127, 2.155), (0.391, 0.331, 0.448), 0.008)
    m.box("curb", (x, 0.127, 2.331), (0.428, 0.388, 0.073))
    m.box("iron", (0, -0.312, 0.988), (1.72 * radius, 0.054, 0.247))
    for k in (-1, 1):
        m.cyl("iron", (0.197 * k, -0.33, 1.044), (0.197 * k, -0.402, 1.044), 0.017, 7)
    m.cyl("trim", (-0.232, -0.403, 1.044), (0.232, -0.403, 1.044), 0.029, 9)


def _stand(m, w, d, h):
    for s in (-1, 1):
        x = s * (w - 0.111) / 2
        for side in (-1, 1):
            m.box("wood", (x, side * d / 2, h / 2), (0.092, 0.091, h), 0.006)
        for z in (0.098, h - 0.086):
            m.box("trim", (x, 0, z), (0.09, d + 0.009, 0.104))
    m.box("wood", (0, d / 2, h - 0.057), (w, 0.097, 0.11))


def _loom(m, i):
    w = 1.365 + 0.087 * i
    _stand(m, w, 0.606, 1.934)
    for x in (-1, 1):
        m.beam(
            "wood", (x * w * 0.425, -0.34, 0.123), (x * w * 0.425, 0.339, 1.263), 0.079
        )
    for y, z in [(0.263, 1.865), (-0.316, 0.727), (0.237, 0.241), (-0.208, 1.079)]:
        m.cyl("sign", (-w / 2, y, z), (w / 2, y, z), 0.069, 8 if m.lod else 14)
    for s in (-1, 1):
        m.box("wood", (s * (w - 0.111) / 2, 0, 1.079), (0.067, 0.616, 0.094))
    n = 10 if m.lod else 28
    for k in range(n):
        x = (k / (n - 1) - 0.5) * 0.97
        m.cyl("linen", (x, 0.211, 1.884), (x, -0.259, 1.101), 0.004, 4)

    def surface(u, v):
        z = 1.113 - 0.572 * v
        return (
            (u - 0.5) * 1.022,
            -0.264 - 0.119 * sin(v * pi * 0.804),
            z + 0.009 * sin(u * 41),
        )

    def pattern(a, b):
        if b in (1, 10) or a in (1, 18):
            return "linen"
        return PIGMENTS[i] if (a // 3 + b // 3) % 2 == 0 else PIGMENTS[i + 2]

    cloth(m, 20, 12, surface, pattern)
    for k in range(2 + i):
        x = 0.151 * (k - (1 + i) / 2)
        m.beam("trim", (x, -0.374, 0.059), (x, 0.234, 0.236), 0.116, 0.053)
    hoop(m, "brass", (w / 2, -0.312, 0.727), 0.126, 0.02, 0.033, 0, 10)


def _shelves(m, i):
    n = 3 + i
    step = 1.822 / n
    _stand(m, 1.503, 0.417, 2.129)
    m.box("wood", (0, 0.234, 1.101), (1.416, 0.034, 1.945))
    m.box("trim", (0, 0, 2.119), (1.56, 0.556, 0.076))
    for row in range(n):
        z = 0.217 + step * row
        m.box("sign", (0, 0, z - 0.025), (1.469, 0.515, 0.05))
        yield row, z, step - 0.067


def _pots(m, i):
    for row, z, space in _shelves(m, i):
        count = 4 + (row + i) % 3
        for j in range(count):
            x = (j - (count - 1) / 2) * 1.251 / count
            r = 0.53 / count
            h = space * (0.59 + 0.29 * cos(row * 3 + j**2))
            shape = [
                (0, r * 0.57),
                (0.282 * h, r),
                (0.635 * h, 0.84 * r),
                (0.834 * h, 0.47 * r),
                (h, 0.56 * r),
                (h, 0.42 * r),
                (0.411 * h, 0.6 * r),
            ]
            shade = ("tile", "ceramic", "amber", "cream")[(row + j + i) % 4]
            vessel(m, shade, (x, 0, z), shape, 6 if m.lod else 12)
            if not m.lod and j % 2:
                hoop(m, "silver", (x, 0, z + h * 0.842), 0.51 * r, 0.009, 0.018, n=8)


def _books(m, i):
    tones = ("fabric", "wood", "shutter_green", "sign", "dark", "shutter_blue")
    for row, z, space in _shelves(m, i):
        count = 10 + row
        d = 1.252 / count
        for j in range(count):
            x = (j - (count - 1) / 2) * d
            h = space * m.rng.uniform(0.609, 0.94)
            shade = tones[(i + j * 5 + row) % len(tones)]
            m.box(shade, (x, 0.021, z + h / 2), (d - 0.006, 0.338, h), 0.006)
            m.box("chalk2", (x, 0.012, z + h - 0.018), (d - 0.021, 0.291, 0.033))
            if not m.lod:
                for f in (0.164, 0.715, 0.792):
                    m.box(
                        "brass" if (j + row) % 2 == 0 else "trim",
                        (x, -0.148, z + h * f),
                        (d - 0.014, 0.009, 0.011),
                        0,
                    )


def _drape(m, shade, x, y, h, hand, i):
    def pos(u, v):
        fold = 0.57 + 0.43 * cos(tau * v)
        w = (0.57 + 0.066 * i) * (0.449 + 0.551 * fold)
        return (
            x + hand * (w * u + 0.024),
            y + 0.047 * cos(tau * (5 + i) * u - 0.37 * v) + 0.019 * v,
            h - 1.542 * v + 0.017 * v * sin(tau * 5 * u),
        )

    n = 6 if m.lod else 16
    cloth(
        m,
        12 if m.lod else 32,
        n,
        pos,
        lambda a, b: "linen" if b in (1, n - 2) else shade,
    )
    line(
        m,
        "brass",
        [
            (x, y - 0.048, h - 0.694),
            (x + hand * 0.251, y - 0.078, h - 0.743),
            (x + hand * 0.331, y - 0.014, h - 0.706),
        ],
        0.019,
    )


def _bed(m, i):
    shade = PIGMENTS[i]
    m.box("wood", (0, 0, 0.352), (1.949, 0.825, 0.133))
    m.box("linen", (0, 0, 0.491), (1.866, 0.773, 0.171), 0.033)
    for s in (-1, 1):
        x = 0.966 * s
        for t in (-1, 1):
            y = t * 0.405
            m.box("trim", (x, y, 1.035), (0.085, 0.081, 2.07), 0.008)
            m.ball("sign", (x, y, 2.105), (0.119, 0.114, 0.133), 8, 4)
        m.box("trim", (x, 0, 2.022), (0.076, 0.817, 0.094))
        m.box("wood", (x, 0, 0.573), (0.069, 0.786, 0.354 if s == 1 else 0.611))
        _drape(m, shade, x, -0.386, 2.013, -s, i)
    m.cyl("sign", (-1.013, -0.4, 2.038), (1.013, -0.4, 2.038), 0.031, 8)
    m.box("wood", (0, 0.4, 2.017), (1.948, 0.079, 0.107))
    m.box("linen", (-0.676, 0.006, 0.64), (0.376, 0.612, 0.159), 0.038, (0, 0.097, 0))
    m.box(shade, (0.17, 0, 0.601), (1.448, 0.787, 0.081), 0.014)
    for k in range(2 + i):
        m.box("linen", (0.411 + 0.088 * k, 0, 0.642), (0.034, 0.789, 0.008), 0.001)


def _armchair(m, i):
    w = 0.615 + 0.083 * i
    height = 1.338 + 0.105 * i
    shade = PIGMENTS[i]
    for s in (-1, 1):
        x = s * w / 2
        for side in (-1, 1):
            y = 0.261 * side
            leg = height if side == 1 else 0.718
            vessel(
                m,
                "wood",
                (x, y, 0),
                [
                    (0, 0.051),
                    (0.063, 0.055),
                    (0.087, 0.036),
                    (0.251, 0.029),
                    (0.416, 0.052),
                    (leg, 0.034),
                ],
            )
            m.ball("brass", (x, y, leg), (0.087, 0.087, 0.085))
        m.box("trim", (x, 0, 0.713), (0.083, 0.552, 0.077), 0.011)
    m.box("wood", (0, 0, 0.409), (w + 0.063, 0.599, 0.097))
    m.box(shade, (0, -0.02, 0.48), (w, 0.551, 0.116), 0.022)
    m.box(shade, (0, 0.251, 0.34 + height / 2), (w, 0.083, height - 0.61), 0.019)
    m.box("trim", (0, 0.26, height - 0.051), (w + 0.083, 0.076, 0.101), 0.013)
    for s in (-1, 1):
        m.beam(
            "sign", (s * w / 2, 0.26, height - 0.041), (0, 0.26, height + 0.133), 0.075
        )
    for j in range(3 + i):
        for s in (-1, 1):
            m.ball("brass", (s * 0.116, 0.208, 0.81 + 0.127 * j), (0.028, 0.016, 0.028))


def _fish(m, i):
    _stand(m, 1.448, 0.45, 1.986)
    for tier in range(2):
        z = 0.918 + 0.796 * tier
        for s in (-1, 1):
            m.box("trim", (0.669 * s, 0, z), (0.087, 0.453, 0.083))
        m.cyl("wood", (-0.712, 0, z), (0.712, 0, z), 0.034, 10)
        n = 5 + tier + i
        for j in range(n):
            x = (j - (n - 1) / 2) * 1.213 / n
            h = 0.375 + 0.063 * sin(j * 3.67 + 1.367 * i)
            m.cyl("sign", (x, 0, z), (x, 0, z - 0.172), 0.008, 6)
            m.ball(
                "field",
                (x, 0, z - h / 2 - 0.13),
                (0.113, 0.082, h),
                8 if m.lod else 12,
                4 if m.lod else 7,
            )
            for s in (-1, 1):
                m.beam(
                    "trim",
                    (x, 0, z - 0.163),
                    (x + 0.046 * s, 0, z - 0.079),
                    0.044,
                    0.022,
                )
            m.ball("dark", (x, -0.032, z - 0.079 - h), (0.027, 0.017, 0.027), 6, 3)
    m.box("wood", (0, 0, 0.096), (1.37, 0.471, 0.072))


def _gouges(m, i):
    _stand(m, 1.463, 0.355, 1.739)
    for k in range(7 + i):
        x = (k / (6 + i) - 0.5) * 1.249
        m.box("trim", (x, 0.186, 0.908), (1.203 / (6 + i), 0.066, 1.574))
    for tier in range(2):
        z = 0.424 + 0.67 * tier
        for s in (-1, 1):
            m.box("wood", (0.674 * s, 0, z), (0.071, 0.364, 0.092))
        m.box("sign", (0, -0.044, z), (1.414, 0.117, 0.08))
        n = 6 + i + tier
        for j in range(n):
            x = (j / (n - 1) - 0.5) * 1.081
            h = 0.168 + 0.029 * ((j + i) % 4)
            m.box(
                "field", (x, -0.05, z - 0.087), (0.037 + 0.014 * (j % 3), 0.018, 0.317)
            )
            vessel(
                m,
                "sign" if j % 2 else "wood",
                (x, -0.05, z + 0.051),
                [(0, 0.019), (0.048, 0.037), (h * 0.711, 0.027), (h, 0.038)],
            )
            m.cyl("brass", (x, -0.05, z + 0.065), (x, -0.05, z + 0.088), 0.037, 8)


def _forge(m, i):
    m.box("quay", (0, 0, 0.377), (1.271, 0.743, 0.754), 0.014)
    m.box("iron", (0, 0, 0.779), (1.33, 0.815, 0.073))
    x = -0.136
    for row in range(2):
        count = 10 + 2 * i
        for j in range(count):
            a = tau * (j + 0.5 * row) / count
            m.box(
                "slate" if j % 3 else "tile",
                (x + 0.302 * cos(a), 0.04 + 0.302 * sin(a), 0.862 + row * 0.1),
                (0.111, 1.875 / count, 0.097),
                0.007,
                (0, 0, a),
            )
    for j in range(17 if not m.lod else 8):
        a = j * 2.4
        r = 0.187 * (j % 5) / 5
        m.ball(
            "dark" if j % 4 else "iron",
            (x + r * cos(a), 0.04 + r * sin(a), 0.914 + 0.018 * cos(a)),
            (0.115, 0.079, 0.103),
            7,
            4,
        )
    m.cyl("dark", (x, 0.04, 0.804), (x, 0.04, 0.909), 0.229, 10)
    m.box("trim", (0.399, 0, 0.842), (0.441, 0.408, 0.084))
    m.box("dark", (0.399, 0, 1.007), (0.43, 0.379, 0.325), 0.037)
    for k in range(3 + i):
        m.box("trim", (0.407, 0, 0.877 + k * 0.237 / (2 + i)), (0.446, 0.422, 0.038))
    m.cyl("wood", (0.4, 0, 1.137), (0.411, 0.341, 1.484), 0.036, 9)
    m.cyl("brass", (0.17, 0, 1.076), (0.41, 0, 1.076), 0.038, 8)
    for s in (-1, 1):
        m.box("iron", (x + 0.447 * s, 0.294, 1.372), (0.063, 0.053, 1.136))
    m.box("iron", (x, 0.043, 1.806), (0.95, 0.693, 0.127))
    for s in (-1, 1):
        m.beam(
            "iron",
            (x + 0.438 * s, 0.061, 1.849),
            (x + 0.121 * s, 0.061, 2.116),
            0.103,
            0.577,
        )
    m.panel(
        "soot",
        [
            (x - 0.453, 1.847),
            (x + 0.453, 1.847),
            (x + 0.137, 2.111),
            (x - 0.137, 2.111),
        ],
        -0.209,
        0.333,
    )
    m.box("dark", (x, 0.061, 2.176), (0.343, 0.482, 0.351))


def _freight(m, i):
    for x in (-0.574, 0, 0.574):
        m.box("wood", (x, 0, 0.056), (0.139, 0.889, 0.111))
    for j in range(6):
        m.box("sign", (0, (j - 2.5) * 0.151, 0.123), (1.524, 0.139, 0.041))
    for row in range(3 + i):
        cols = 2 + row % 2
        w = 1.409 / cols
        for k in range(cols):
            x = (k - (cols - 1) / 2) * w
            z = 0.303 + row * 0.319
            m.box(
                "trim" if (k + row) % 2 else "wood",
                (x, 0, z),
                (w - 0.008, 0.778, 0.319),
                0.016,
            )
            for s in (-1, 1):
                m.box("dark", (x + s * 0.31 * w, 0, z), (0.045, 0.796, 0.326), 0.003)
                m.box("sign", (x, s * 0.39, z), (w - 0.017, 0.023, 0.048))
            m.box(
                "chalk2",
                (x, -0.391, z + 0.066),
                (0.123, 0.009, 0.088),
                0,
                (0, -0.036, 0),
            )
            m.ball("wine", (x, -0.399, z + 0.051), (0.026, 0.011, 0.026), 6, 3)


BUILDERS = (
    _oven,
    _loom,
    _pots,
    _books,
    _bed,
    _armchair,
    _fish,
    _gouges,
    _forge,
    _freight,
)


def build(m, room, i):
    """在空网格中按房间和款式序号创建一件大型陈设，越界索引抛错。"""
    BUILDERS[room](m, i)
