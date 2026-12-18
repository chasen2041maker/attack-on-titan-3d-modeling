"""首层地板、内墙护板、承重梁架和悬灯。"""

from math import cos, sin, pi

from .layout import WALL, FLOOR, LAMP_Z


def _boards(m, s, index):
    w, d = s.width - 2 * WALL, s.depth - 2 * WALL
    m.box("dark", (0, -s.depth / 2, -0.016), (w, d, 0.28))
    stone = index in {0, 2, 6, 8, 9}
    key = "stone" if stone else "wood"
    if m.lod:
        m.box(key, (0, -s.depth / 2, FLOOR - 0.018), (w, d, 0.036))
        return
    count = round(w / (0.64 if stone else 0.267))
    span = w / count
    for i in range(count):
        x = (i - (count - 1) / 2) * span
        offset = (i % 2) * 0.36 if stone else ((i + index) % 3) * 0.74
        length = 0.72 if stone else 3.01
        a = 0.0
        while a < d:
            b = min(d, offset if a == 0 and offset else a + length)
            if d - b < 0.12:
                b = d
            tint = "trim" if not stone and m.rng.random() < 0.117 else key
            m.box(
                tint,
                (x, -WALL - (a + b) * 0.5, FLOOR - 0.018),
                (span - 0.004, b - a - 0.005, 0.036),
                0.002,
            )
            a = b


def _runner(m, s, index):
    y = -s.depth * 0.48
    width = 1.42 if index == 4 else 1.74
    height = 4.47
    main, edge = ("crimson", "ochre") if index in (3, 5) else ("teal", "cream")
    m.box(main, (0, y, FLOOR + 0.003), (width, height, 0.006))
    for sign in (-1, 1):
        for inset in (0.047, 0.143):
            m.box(
                edge,
                (sign * (width / 2 - inset), y, FLOOR + 0.007),
                (0.028, height - 0.032, 0.002),
            )
            m.box(
                edge,
                (0, y + sign * (height / 2 - inset), FLOOR + 0.008),
                (width - 0.04, 0.034, 0.002),
            )
        if not m.lod:
            for i in range(39):
                x = (i - 19) * width / 40
                m.box(
                    "linen",
                    (x, y + sign * (height / 2 + 0.032), FLOOR + 0.002),
                    (0.012, 0.081, 0.004),
                )
    for j in range(-2, 3):
        yc = y + j * 0.779
        for k, (span, key) in enumerate(((0.49, edge), (0.399, main), (0.152, edge))):
            m.box(
                key,
                (0, yc, FLOOR + 0.008 + k * 0.002),
                (span, span, 0.002),
                rot=(0, 0, pi / 4),
            )


def _frame(m, s, index):
    w, d, h = s.width - 2 * WALL, s.depth - 2 * WALL, s.levels[0]
    m.box("cream", (0, -s.depth / 2, h - 0.046), (w, d, 0.092))
    for side in (-1, 1):
        x = side * (w / 2 - 0.033)
        for z, a in ((0.251, 0.197), (0.796, 0.087), (h - 0.208, 0.16)):
            m.box("wood", (x, -s.depth / 2, z), (0.082, d, a), 0.005)
        if index in (1, 3, 4, 5, 7):
            n = round(d / 0.287) if not m.lod else 1
            for i in range(n):
                m.box(
                    "wood",
                    (x, -WALL - (i + 0.5) * d / n, 0.547),
                    (0.032, d / n - 0.005, 0.432),
                    0.003,
                )
    if not m.lod:
        for i in range(12):
            x = w * ((i + 0.5) / 12 - 0.5)
            m.box("wood", (x, -s.depth / 2, h - 0.118), (0.084, d, 0.092))
    count = 4 if s.depth <= 10 else 5
    for i in range(count + 1):
        y = -WALL - 0.103 - (d - 0.206) * i / count
        m.box("wood", (0, y, h - 0.23), (w, 0.199, 0.217), 0.007)
        for side in (-1, 1):
            x = side * (w / 2 - 0.046)
            m.box(
                "trim",
                (x, y, (FLOOR + h - 0.13) / 2),
                (0.109, 0.165, h - 0.13 - FLOOR),
                0.006,
            )
            m.box("wood", (x - side * 0.087, y, h - 0.37), (0.263, 0.229, 0.088), 0.005)
            if not m.lod:
                m.beam(
                    "trim",
                    (x, y, h - 0.597),
                    (x - side * 0.412, y, h - 0.261),
                    0.083,
                    0.123,
                    0.004,
                )
                m.cyl(
                    "iron",
                    (x, y - 0.089, h - 0.532),
                    (x, y + 0.089, h - 0.532),
                    0.022,
                    7,
                )


def _pendant(m, s):
    y = -s.depth * 0.49
    z = LAMP_Z + 0.247
    m.cyl("iron", (0, y, z + 0.11), (0, y, s.levels[0] - 0.075), 0.015, 8)
    for i in range(8):
        a = i * pi / 4
        b = (i + 1) * pi / 4
        p = (0.251 * cos(a), y + 0.251 * sin(a), z)
        q = (0.251 * cos(b), y + 0.251 * sin(b), z)
        m.beam("brass", p, q, 0.035, 0.039, 0.003)
        x, v, _ = p
        if i % 2:
            m.cyl("iron", p, (0, y, z + 0.188), 0.009, 6)
        else:
            m.cyl("brass", p, (x, v, z + 0.026), 0.047, 8, 0.04)
            m.cyl("linen", (x, v, z + 0.025), (x, v, z + 0.14), 0.022, 8)
            m.ball("ochre", (x, v, z + 0.159), (0.026, 0.022, 0.059))


def fit(m, s, index):
    """陈设前生成净高一致的承重结构与地面。"""
    _boards(m, s, index)
    if index in (1, 3, 4, 5):
        _runner(m, s, index)
    _frame(m, s, index)
    _pendant(m, s)
