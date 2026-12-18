"""十种桌案骨架。台面高度统一，腿足和面板按用途开料。"""

from math import cos, sin, tau
from aotgen.props.craft import cloth, vessel

# 板厚、面材、架材、台下分格、围板高度
PROFILES = (
    (0.076, "sign", "trim", 2, 0.206),
    (0.044, "trim", "shutter_green", 1, 0.137),
    (0.052, "wood", "shutter_blue", 4, 0.171),
    (0.049, "trim", "dark", 3, 0.173),
    (0.045, "sign", "wood", 0, 0.154),
    (0.061, "dark", "trim", 3, 0.178),
    (0.085, "curb", "wood", 0, 0.192),
    (0.094, "sign", "trim", 2, 0.168),
    (0.072, "iron", "dark", 1, 0.198),
    (0.054, "trim", "wood", 5, 0.219),
)


def _turned(m, x, y, h, frame, i):
    r = 0.044 + i * 0.004
    profile = [
        (0, r),
        (0.065, r),
        (0.088, r * 0.71),
        (0.172, r * 0.9),
        (h * 0.6, r * 0.65),
        (h * 0.86, r * 1.25),
        (h, r),
    ]
    if not m.lod:
        profile[3:3] = [(0.11, r * 1.12), (0.136, r * 1.12)]
        profile[-2:-2] = [(h * 0.7, r * 0.76), (h * 0.75, r * 1.14)]
    vessel(m, frame, (x, y, 0), profile, n=6 if m.lod else 12)


def _base(m, room, i, frame, h):
    inner = 0.633 + i * 0.034
    width = 0.086 + room * 0.003
    for s in (-1, 1):
        x = s * inner
        for side in (-1, 1):
            y = side * 0.25
            if room in (1, 3, 4, 5):
                _turned(m, x, y, h, frame, i)
            else:
                m.box(frame, (x, y, h / 2), (width, width, h), 0.008)
                m.box(
                    "iron" if room in (6, 7, 8) else "trim",
                    (x, y, 0.092),
                    (width + 0.01, width + 0.01, 0.038),
                )
        m.box(frame, (x, 0, 0.207), (0.072, 0.509, 0.063))
        m.box(frame, (x, 0, h - 0.075), (0.073, 0.535, 0.15))
        if room in (7, 8):
            m.beam(frame, (x, -0.222, 0.22), (x, 0.223, h - 0.063), 0.063)
    if room in (0, 2, 5, 6, 7, 9):
        steps = 3 + i
        for k in range(steps):
            y = (k - (steps - 1) / 2) * (0.403 / steps)
            m.box("wood", (0, y, 0.25), (2 * inner + 0.018, 0.4 / steps - 0.005, 0.029))
    else:
        m.box(frame, (0, 0, 0.205), (2 * inner, 0.067, 0.067))
        for s in (-1, 1):
            m.beam(
                frame, (s * inner, 0, h - 0.085), (s * (inner - 0.244), 0, 0.21), 0.041
            )


def _drawers(m, frame, h, apron, cols, layers):
    step = 1.206 / cols
    for j in range(layers):
        z = h - apron * (j + 0.5)
        m.box("dark", (0, 0.002, z), (1.23, 0.509, apron))
        for p in range(cols):
            x = (p - (cols - 1) / 2) * step
            cover = frame if (p + j) % 2 == 0 else "trim"
            m.box(cover, (x, -0.271, z), (step - 0.012, 0.041, apron - 0.011), 0.006)
            m.box("sign", (x, -0.294, z), (step - 0.064, 0.012, apron - 0.048), 0.003)
            m.cyl(
                "brass",
                (x, -0.299, z),
                (x, -0.332, z),
                0.018,
                6 if m.lod else 12,
                0.025,
            )
            if not m.lod and step > 0.35:
                for s in (-1, 1):
                    m.cyl(
                        "iron",
                        (x + s * 0.387 * step, -0.294, z),
                        (x + s * 0.387 * step, -0.304, z),
                        0.008,
                        7,
                    )


def _dropcloth(m, i):
    def pos(u, v):
        x = -0.441 + 0.09 * i + 0.524 * u
        y = -0.309 + 0.023 * sin(tau * (4 + i) * u + 0.6 * v)
        return x, y, 0.846 - v * (0.418 + 0.028 * i) + 0.012 * cos(17 * u + 1.23 * v)

    rows = 4 if m.lod else 12

    def shade(_, j):
        return "linen" if j == rows - 2 else ("teal", "sky", "crimson")[i]

    cloth(m, 10 if m.lod else 30, rows, pos, shade)
    m.cyl("trim", (-0.53, -0.301, 0.834), (0.532, -0.301, 0.834), 0.018, 8)


def _vise(m, i):
    x = 0.403 - 0.355 * i
    m.box("wood", (x, -0.289, 0.663), (0.319, 0.077, 0.234))
    m.cyl("iron", (x, -0.295, 0.663), (x, -0.33, 0.663), 0.044, 8)
    m.cyl("sign", (x, -0.327, 0.503), (x, -0.327, 0.794), 0.012, 8)


def _ornaments(m, i):
    for s in (-1, 1):
        x = 0.435 * s
        for side in (-1, 1):
            m.beam(
                "brass", (x, -0.279, 0.351), (x + 0.134 * side, -0.279, 0.452), 0.017
            )
            m.beam(
                "brass", (x, -0.279, 0.553), (x + 0.134 * side, -0.279, 0.452), 0.017
            )
    m.box("trim", (0, -0.038, 0.442), (1.22, 0.463, 0.345))
    for j in range(2 + i):
        x = (j - (1 + i) / 2) * (0.543 - 0.113 * i)
        m.cyl("brass", (x, -0.267, 0.531), (x, -0.305, 0.531), 0.023, 9)


def build(m, room, i):
    """在空网格内按房间索引和款式 0–2 建桌，索引越界抛错。"""
    thick, top, frame, cells, apron = PROFILES[room]
    h = 0.90 - thick
    _base(m, room, i, frame, h)
    counts = 1 if room in (6, 8) else i + 3
    for k in range(counts):
        y = (k - (counts - 1) / 2) * 0.68 / counts
        m.box(top, (0, y, h + thick / 2), (1.60, 0.68 / counts, thick), 0.005)
    if cells:
        layers = 3 if room in (2, 9) else 1
        _drawers(m, frame, h, apron, cells + i % 2, layers)
    else:
        for side in (-1, 1):
            m.box(frame, (0, 0.25 * side, h - apron / 2), (1.329, 0.074, apron))
    if room == 1:
        _dropcloth(m, i)
    elif room == 5:
        _ornaments(m, i)
    elif room == 7:
        _vise(m, i)
    if room in (3, 5, 8, 9):
        m.box("brass", (0, -0.336, h + 0.018), (1.584, 0.008, 0.016), 0.002)
    if room == 0:
        m.cyl("wood", (-0.37, -0.149, 0.311), (0.37, -0.149, 0.311), 0.048, 12)
        m.cyl("sign", (-0.523, -0.149, 0.311), (0.523, -0.149, 0.311), 0.019, 10)
