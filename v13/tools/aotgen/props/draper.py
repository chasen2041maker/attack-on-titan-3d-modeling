"""布庄与门前装饰。招牌字形由短木刻笔划组合，褶皱、风向和垂坠由悬挂点决定。"""

from math import pi, sin, cos, tau
from .craft import cloth, line, hoop, vessel, tray


def _scallop(m, tone, x, y, z, w):
    n = (5, 3, 2)[m.lod]
    cloth(
        m,
        n,
        1,
        lambda u, v: (
            x + w * (u - 0.5),
            y + 0.011 * sin(pi * u),
            z - v * (0.071 + 0.081 * sin(pi * u)) + 0.014,
        ),
        tone,
    )
    if not m.lod:
        line(
            m,
            "chalk2",
            [
                (
                    x + w * (i / n - 0.5),
                    y + 0.012 * sin(pi * i / n),
                    z - 0.052 - 0.081 * sin(pi * i / n),
                )
                for i in range(n + 1)
            ],
            0.004,
        )


def _awning(m, b, w, d, z, pitched):
    count = 9 if b else 11
    shades = ("sky" if b else "fabric", "linen" if b else "chalk2")

    def top(u, v):
        sag = 0.071 * sin(pi * v) + 0.058 * sin(u * pi)
        crease = 0.017 * cos(tau * u * count) + 0.013 * sin(4 * pi * v + u * 9)
        slope = 0.49 * (abs(v * 2 - 1) if pitched else v)
        return (w * (u - 0.5), d * (v - 0.5), z - slope - sag + crease)

    tiles = (3, 1, 1)[m.lod]
    cols = tiles * count
    rows = (8, 4, 2)[m.lod]
    cloth(m, cols, rows, top, lambda i, j: shades[i // tiles % 2])
    for side in (0, 1) if pitched else (1,):
        for j in range(count):
            x, y, h = top((j + 0.5) / count, side)
            _scallop(m, shades[j % 2], x, y, h, w / count)
        if not m.lod:
            line(m, "linen", [top(i / cols, side) for i in range(cols + 1)], 0.009)
    for u in (0, 1):
        line(m, "trim", [top(u, j / rows) for j in range(rows + 1)], 0.015)
    for v in (0, 0.5, 1) if pitched else (0, 1):
        m.beam(
            "wood",
            (-w / 2 + 0.066, d * (v - 0.5), top(0, v)[2] - 0.097),
            (w / 2 - 0.066, d * (v - 0.5), top(1, v)[2] - 0.097),
            0.052,
        )


def canopy(m, b):
    w, d = 2.9, 1.55
    _awning(m, b, w, d, 1.09, False)
    for s in (-1, 1):
        x = s * 1.334
        m.box("wood", (x, -0.76, 0.538), (0.082, 0.08, 1.076))
        m.beam("trim", (x, -0.77, 0.056), (x, 0.742, 0.493), 0.067)
        m.beam("wood", (x, -0.773, 1.04), (x, 0.742, 0.493), 0.077)
        if not m.lod:
            line(
                m,
                "iron",
                [(x, -0.77, 1.048), (x, 0.256, 0.791), (x, 0.678, 0.541)],
                0.007,
            )
            m.box("iron", (x, -0.73, 0.212), (0.104, 0.044, 0.078))


def counter(m, b):
    width = 1.55 if b else 1.83
    m.box("wood", (0, 0, 0.427), (width - 0.092, 0.659, 0.754), 0.022)
    m.box("trim", (0, 0, 0.815), (width, 0.727, 0.07), 0.008)
    m.box("dark", (0, 0, 0.082), (width - 0.03, 0.68, 0.164), 0.013)
    if m.lod == 2:
        return
    count = 9 if b else 11
    for i in range(count):
        m.box(
            "shutter_green" if b else "trim",
            (width * ((i + 0.5) / count - 0.5), 0.347, 0.447),
            (width / count - 0.008, 0.032, 0.693),
        )
    m.box("wood", (0, 0.371, 0.229), (width, 0.034, 0.084))
    if not m.lod:
        for i in range(6):
            x = width * (i / 6 - 0.413)
            m.cyl("iron", (x, 0.387, 0.232), (x, 0.395, 0.232), 0.009, 7)


def _produce(m, b):
    # 摊上有一盘水果与一盘烤包，写入本资产，不再额外分配摆放点。
    for s in (-1, 1):
        x = s * 0.348
        shade = "bread" if s > 0 else "apple" if b else "leaf2"
        if m.lod:
            m.box("wood", (x, 0.025, 0.899), (0.62, 0.442, 0.098))
            m.box(shade, (x, 0.025, 0.98), (0.57, 0.387, 0.122))
            continue
        tray(m, x, 0.025, 0.85, 0.62, 0.442, 0.082, wood="wood")
        for i in range(6):
            px = x + (i % 3 - 1) * 0.174
            py = 0.027 + (i // 3 - 0.5) * 0.181
            m.ball(
                shade, (px, py, 0.952), (0.17, 0.131 if s > 0 else 0.16, 0.139), 9, 4
            )
            if s > 0:
                for k in (-1, 1):
                    m.cyl(
                        "chalk2",
                        (px + k * 0.026 - 0.01, py - 0.028, 1.009),
                        (px + k * 0.026 + 0.01, py + 0.028, 1.009),
                        0.01,
                        5,
                    )
            else:
                m.cyl("trim", (px, py, 1.016), (px + 0.012, py, 1.062), 0.008, 5)


def stall(m, b):
    counter(m, b)
    if m.lod == 2:
        m.box("leaf2" if b else "bread", (0, 0, 0.957), (1.328, 0.432, 0.193))
    else:
        _produce(m, b)
    for s in (-1, 1):
        x = 1.12 * s
        for t in (-1, 1):
            y = t * 0.683
            m.box("wood", (x, y, 1.057), (0.087, 0.087, 2.114))
            if not m.lod:
                m.beam("trim", (x, y, 1.695), (x - s * 0.37, y, 2.058), 0.051)
                m.box("iron", (x, y, 0.053), (0.096, 0.096, 0.106))
        m.beam("wood", (x, -0.842, 2.073), (x, 0.842, 2.073), 0.066)
        m.beam("wood", (x, 0, 2.068), (x, 0, 2.542), 0.074)
        for t in (-1, 1):
            m.beam("trim", (x, 0, 2.5), (x, t * 0.94, 2.01), 0.061)
    _awning(m, b, 2.7, 1.90, 2.637, True)


def _glyphs(m, b, y, z):
    # 字形均用不闭合笔画。正反面各自按从左到右的顺序安排。
    alphabet = (
        ((-0.4, 0.64), (0.13, 0.27), (-0.32, -0.39), (0.27, -0.59)),
        ((-0.24, -0.62), (-0.27, 0.29), (0.19, 0.62), (0.28, 0.12), (0.01, -0.26)),
        ((-0.39, 0.08), (0.31, 0.48), (0.05, -0.62), (-0.27, -0.23)),
        ((-0.34, 0.41), (0.11, 0.57), (0.31, 0.07), (-0.16, -0.12), (0.22, -0.56)),
        ((0.32, 0.49), (-0.36, 0.42), (0.09, -0.62)),
    )
    for i in range(5):
        points = alphabet[(i * 3 + int(b)) % len(alphabet)]
        for s in (-1, 1):
            path = [
                (s * ((i - 2) * 0.132 + 0.118 * u), s * y, z + 0.169 * v)
                for u, v in points
            ]
            line(m, "chalk2" if b else "brass", path, 0.011)


def sign(m, b):
    outline = [
        (-0.49, 0.107),
        (-0.386, 0.023),
        (-0.15, 0.023),
        (0, 0),
        (0.15, 0.023),
        (0.386, 0.023),
        (0.49, 0.107),
        (0.49, 0.277),
        (0.34, 0.387),
        (-0.34, 0.387),
        (-0.49, 0.277),
    ]
    m.panel("sign" if b else "dark", outline, -0.032, 0.032)
    path = [(x * 0.934, 0.19 + (z - 0.19) * 0.825) for x, z in outline]
    for s in (-1, 1):
        if m.lod < 2:
            m.panel(
                "shutter_green" if b else "shutter_blue",
                path,
                s * 0.036 - 0.005,
                s * 0.036 + 0.005,
            )
        if not m.lod:
            line(m, "brass", [(x, 0.042 * s, z) for x, z in path + [path[0]]], 0.005)
        x = s * 0.319
        hoop(
            m,
            "iron",
            (x, 0, 0.431),
            0.073,
            0.013,
            0.013,
            axis=1,
            n=10 if m.lod < 2 else 5,
        )
    m.beam("iron", (-0.462, 0, 0.479), (0.462, 0, 0.479), 0.028)
    if m.lod < 2:
        _glyphs(m, b, 0.045, 0.197)


def lantern(m, b):
    r, h = (0.103, 0.279) if b else (0.117, 0.322)
    n = 6 if b else 4
    metal = "brass" if b else "iron"
    vessel(
        m,
        "amber" if b else "chalk2",
        (0, 0, 0),
        [(0.041, r * 0.734), (h, r * 0.932)],
        n,
    )
    vessel(
        m, metal, (0, 0, 0), [(0, r * 0.56), (0.027, r * 0.86), (0.054, r * 0.86)], n
    )
    vessel(
        m,
        metal,
        (0, 0, h - 0.015),
        [(0, r * 1.08), (0.028, r * 1.08), (0.114, r * 0.286), (0.141, r * 0.186)],
        n,
    )
    for i in range(n):
        c, s = cos(tau * i / n), sin(tau * i / n)
        if m.lod == 2:
            break
        m.cyl(
            metal,
            (0.74 * r * c, 0.74 * r * s, 0.049),
            (0.95 * r * c, 0.95 * r * s, h),
            0.009,
            6,
        )
    # 以包围盒中心挂到离墙 235 毫米的安装点，两种灯帽轮廓都让底板咬墙 6 毫米。
    back = max(p[1] for p in m.verts) - 0.482
    m.box("iron", (0, back + 0.013, h + 0.102), (0.083, 0.026, 0.278))
    m.beam("iron", (0, back, h + 0.219), (0, 0.037, h + 0.219), 0.022)
    if m.lod:
        m.box("brass", (0, 0, h + 0.168), (0.03, 0.027, 0.099))
    else:
        m.beam(
            "iron", (0, back + 0.013, h + 0.017), (0, back + 0.198, h + 0.213), 0.019
        )
        for dz in (0.004, 0.208):
            m.cyl(
                "brass", (0, back + 0.018, h + dz), (0, back + 0.034, h + dz), 0.009, 7
            )
        hoop(m, "brass", (0, 0, h + 0.176), 0.051, 0.009, 0.011, axis=1)
        for k in (0.102, 0.217):
            u = r * (0.76 + 0.19 * k / h)
            line(
                m,
                metal,
                [(u * cos(tau * i / n), u * sin(tau * i / n), k) for i in range(n + 1)],
                0.005,
            )


def board(m, b):
    m.box("wood", (0, 0, 1.236), (1.379, 0.108, 0.94))
    for s in (-1, 1):
        m.box("trim", (s * 0.653, 0.043, 0.879), (0.117, 0.151, 1.758))
        m.box(
            "roof", (0, s * 0.131, 1.79), (1.626, 0.334, 0.065), rot=(-s * 0.431, 0, 0)
        )
    if m.lod < 2:
        for i in range(5):
            x = (i % 3 - 1) * 0.341
            z = 1.391 - 0.384 * (i // 3)
            m.box(
                "chalk2" if (i + int(b)) % 2 else "linen",
                (x, 0.061, z),
                (0.265, 0.009, 0.315),
                0.001,
                (0, m.rng.uniform(-0.102, 0.102), 0),
            )
            if not m.lod:
                for j in range(4):
                    m.box(
                        "wood",
                        (x, 0.069, z + 0.063 - 0.042 * j),
                        (m.rng.uniform(0.085, 0.19), 0.004, 0.011),
                        0.0008,
                    )
                m.cyl("iron", (x, 0.064, z + 0.117), (x, 0.079, z + 0.117), 0.009, 8)


def flag(m, b):
    w, h = 0.803, 1.59 if b else 1.31
    cols = (16, 8, 4)[m.lod]
    rows = (14, 7, 5)[m.lod]

    def point(u, v):
        edge = abs(u * 2 - 1) if b else 1 - abs(u * 2 - 1)
        wave = v * (0.048 * sin(3 * tau * u + v * 2.9) + 0.034 * cos(v * 3 + u * 5))
        return (
            (u - 0.5) * w + 0.086 * v * v + 0.019 * sin(tau * v),
            wave + 0.011 * cos(u * 31),
            h * (1 - v) + 0.248 * edge * v**5,
        )

    def tone(i, j):
        t = (i + 0.5) / cols
        if min(t, 1 - t) < 0.094 or j == 0:
            return "chalk2"
        if abs(t - 0.5) * 2 + abs((j + 0.5) / rows - 0.42) * 3 < 0.432:
            return "linen"
        return "sky" if b else "fabric"

    cloth(m, cols, rows, point, tone)
    m.cyl("wood", (-0.535, 0, h + 0.018), (0.49, 0, h + 0.018), 0.022, 10)
    m.ball("brass", (0.485, 0, h + 0.018), (0.069, 0.063, 0.063), 7, 4)
    m.box("iron", (-0.537, 0, h + 0.101), (0.041, 0.114, 0.331))
    m.beam("iron", (-0.536, 0, h + 0.22), (-0.272, 0, h + 0.023), 0.029)
    if not m.lod:
        for level in (-0.031, 0.214):
            for t in (-1, 1):
                m.cyl(
                    "brass",
                    (-0.536, 0.031 * t, h + level),
                    (-0.507, 0.031 * t, h + level),
                    0.008,
                    7,
                )
    line(m, "trim", [(-0.371, 0, h), (0, 0, h + 0.22), (0.371, 0, h)], 0.009)


def _tie(m, w, h, back):
    """绳环与挡头按跨度定位；墙下晾衣绳额外安装回墙斜撑。"""
    for s in (-1, 1):
        x = s * w * 0.5
        m.box("iron", (x, 0, h), (0.05, 0.049, 0.081))
        if back:
            m.beam("iron", (x, -0.402, h), (x, 0, h), 0.029)
            m.box("wood", (x, -0.399, h - 0.058), (0.066, 0.036, 0.243))
            if not m.lod:
                m.beam("iron", (x, -0.392, h - 0.137), (x, -0.174, h), 0.021)
        if not m.lod:
            hoop(m, "brass", (x - s * 0.034, 0, h), 0.041, 0.01, 0.011, axis=1, n=10)


def pennants(m, b):
    w = 5.5

    def vertex(t):
        return (w * (t - 0.5), 0.064 * sin(pi * t), 0.44 - 0.378 * sin(pi * t))

    _tie(m, w, 0.44, False)
    n = 13 if b else 11
    samples = (2 * n, n, 5)[m.lod]
    line(m, "trim", [vertex(i / samples) for i in range(samples + 1)], 0.008)
    colors = ("sky", "linen", "fabric", "linen2", "chalk2")
    for i in range(n):
        a = vertex((i + 0.074) / n)
        c = vertex((i + 0.917) / n)
        x, y, z = vertex((i + 0.5) / n)
        m.face(
            colors[(i + 2 * int(b)) % 5],
            [a, c, (x + 0.068, y + 0.147, z - (0.407 if b else 0.482))],
        )


def clothesline(m, b):
    w = 3.8

    def vertex(t):
        return (w * (t - 0.5), 0.042 * sin(t * pi), 0.97 - 0.226 * sin(pi * t))

    _tie(m, w, 0.97, True)
    samples = (16, 8, 5)[m.lod]
    line(m, "trim", [vertex(i / samples) for i in range(samples + 1)], 0.006)
    colors = ("chalk2", "sky", "linen", "fabric", "linen2")
    for k in range(5):
        center = (k + 0.5) / 5
        width = (0.55, 0.434, 0.643, 0.47, 0.529)[k]
        drop = (0.496, 0.783, 0.663, 0.516, 0.726)[k]

        def pt(u, v):
            x, y, z = vertex(center + width * (u - 0.5) / w)
            sleeve = 1 + 0.365 * (v < 0.34) * (k % 2 == 0)
            return (
                w * (center - 0.5) + (x - w * (center - 0.5)) * sleeve + 0.052 * v,
                y + 0.052 * sin(u * tau * 3 + k + v) + 0.167 * v**2,
                z - drop * v + 0.031 * sin(u * tau) * v,
            )

        tone = colors[(k + 2 * int(b)) % 5]
        cloth(m, (10, 4, 2)[m.lod], (9, 5, 3)[m.lod], pt, tone)
        if not m.lod:
            for side in (-1, 1):
                x, y, z = pt(0.5 + 0.394 * side, 0)
                m.box("trim", (x, y, z), (0.018, 0.024, 0.074), 0.002, (0.316, 0, 0))
            line(m, "linen", [pt(j / 10, 1) for j in range(11)], 0.006)


def quilt(m, b):
    w = 1.23 if b else 0.944
    n = (24, 12, 5)[m.lod]

    def sample(u, v):
        return (
            w * (u - 0.5),
            0.042 * cos(30 * u + v * 3) + 0.052 * sin(0.5 * pi * v),
            0.864 * (1 - v) + 0.013 * cos(12 * u) * v,
        )

    def patch(i, j):
        if j == 0 or j == n - 1 or i == 0 or i == n - 1:
            return "fabric" if b else "sky"
        return (
            "linen"
            if (int(i * 6 / n) + int(j * 6 / n)) % 2
            else "linen2"
            if b
            else "chalk2"
        )

    cloth(m, n, n, sample, patch)
    m.cyl("wood", (-w * 0.551, 0, 0.851), (w * 0.551, 0, 0.851), 0.034, 8)


BUILDERS = {
    "stall": stall,
    "counter": counter,
    "canopy": canopy,
    "sign": sign,
    "lantern": lantern,
    "board": board,
    "flag": flag,
    "pennants": pennants,
    "clothesline": clothesline,
    "quilt": quilt,
}
