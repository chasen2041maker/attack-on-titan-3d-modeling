"""货栈上按装箱、转运与渔货分段。沿阶梯至栈桥中线留出连贯通道。"""

from math import pi, sin
from avenue.streets.furnish import _drop
from .deck import DECK


def _stall(m, start, end, tone):
    # 东侧挑篷的缆风绳沿码头纵向落地，外挑布边不遮挡中线。
    for y in (start, end):
        for x, h in [(142.636, 2.63), (144.173, 3.306)]:
            m.box("wood", (x, y, DECK + h / 2), (0.135, 0.135, h), 0.007)
            for level in (0.206, h - 0.168):
                m.box("iron", (x, y, DECK + level), (0.15, 0.15, 0.088), 0.004)
        m.beam("trim", (142.614, y, DECK + 2.56), (144.21, y, DECK + 3.27), 0.12, 0.084)
        m.beam("wood", (144.17, y, DECK + 2.31), (143.226, y, DECK + 2.83), 0.093)
    for x, h in ((142.61, 2.61), (144.13, 3.286)):
        m.beam("wood", (x, start - 0.209, DECK + h), (x, end + 0.209, DECK + h), 0.109)
    _drop(m, "lantern", 142.62, start + 0.235, DECK + 2.017, 0, "A")
    start -= 0.196
    end += 0.196

    def vertex(t, u, hem=False):
        wave = sin(16 * pi * t)
        x = 144.245 - 1.931 * u
        y = start + (end - start) * t
        z = (
            DECK
            + 3.42
            - 0.854 * u
            - 0.153 * sin(pi * u)
            + 0.032 * wave
            - 0.094 * sin(pi * t)
        )
        if hem:
            x -= 0.029 * wave
            z -= 0.236 + 0.073 * sin(16 * pi * t) ** 2
        return x, y, z

    n = 48 if not m.lod else 16
    rows = 9 if not m.lod else 3
    for i in range(n):
        a, b = i / n, (i + 1) / n
        color = tone if (i * 16 // n) % 4 != 2 else "linen"
        for j in range(rows):
            u, v = j / rows, (j + 1) / rows
            m.face(color, [vertex(a, u), vertex(b, u), vertex(b, v), vertex(a, v)])
        m.face(
            color, [vertex(a, 1), vertex(b, 1), vertex(b, 1, True), vertex(a, 1, True)]
        )


def _stack(m, x, y, key, angle, variant):
    _drop(m, key, x, y, DECK, angle, variant)
    if key == "bale" and not m.lod:
        _drop(m, "bale", x, y, DECK + 0.61, angle + 0.06, "B", tint="teal")


def stores(m):
    # 两侧货垛和落货间，给脚夫留出完整的两米中线。
    _stall(m, 74.36, 78.8, "teal")
    _stall(m, 99.03, 104.88, "crimson")
    stacks = [
        (139.39, 64.57, "barrel_stack", 0.31, "A"),
        (143.38, 66.06, "crates", -0.079, "B"),
        (139.39, 68.24, "sack", 0.28, "A"),
        (139.2, 70.88, "rope", 0.33, "B"),
        (143.64, 72.28, "basket", 0.336, "A"),
        (139.28, 73.14, "barrel", -0.38, "B"),
        (143.16, 75.25, "crates", pi / 2, "B"),
        (143.21, 76.74, "bale", pi / 2, "B"),
        (143.22, 77.84, "sacks", 0.53, "A"),
        (139.31, 76.88, "bale", 1.62, "B"),
        (139.33, 78.56, "sacks", 0.29, "B"),
        (143.47, 80.026, "crate", 0.043, "A"),
        (143.32, 82.72, "handcart", -0.028, "A"),
        (139.22, 85.54, "rope", 0.14, "A"),
        (143.34, 86.14, "barrel_stack", pi / 2, "A"),
        (143.12, 87.59, "barrel", 0.27, "B"),
        (139.37, 89.53, "crates", 1.634, "A"),
        (139.29, 90.9, "bucket", -0.19, "A"),
        (143.37, 91.21, "net", pi / 2, "B"),
        (143.57, 92.77, "fish_box", 0.264, "A"),
        (139.39, 96.6, "anchor", -0.55, "A"),
        (139.32, 97.57, "rope", 0.23, "A"),
        (143.46, 100.05, "sacks", 0.03, "B"),
        (143.48, 101.62, "crates", pi / 2, "B"),
        (143.43, 103.47, "bale", pi / 2, "B"),
        (139.14, 104.34, "basket", 0.26, "A"),
        (139.32, 106.45, "barrel", 0.08, "A"),
        (143.62, 107.28, "bucket", 0.2, "B"),
        (139.25, 112.78, "crate", 0.339, "A"),
        (143.53, 114.12, "logs", -0.05, "B"),
        (139.4, 115.26, "chest", -0.36, "B"),
    ]
    for row in stacks:
        _stack(m, *row)
    if not m.lod:
        for x, y in (
            (139.817, 64.13),
            (139.186, 73.926),
            (143.545, 81.068),
            (143.122, 93.051),
            (139.515, 105.11),
            (143.692, 115.24),
        ):
            _drop(m, "basket", x, y, DECK, 0.61, "B")
