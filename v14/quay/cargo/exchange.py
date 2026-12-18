"""东岸转运廊和装卸道。货棚立柱落在地面，不占道路及码头入口。"""

from math import pi, sin
from aotgen.layout.street_height import BASE
from avenue.streets.furnish import _drop

X = 157.91
Y = 75.86
BAY = 3.48
COUNT = 4
SIDE = 2.92
RIDGE = 6.258
EAVE = 3.664


def _frame(m, y):
    for sign in [-1, 1]:
        x = X + sign * SIDE
        m.box("quay", (x, y, 0.198), (0.51, 0.51, 0.516), 0.015)
        m.box("curb", (x, y, 0.486), (0.557, 0.533, 0.099), 0.014)
        m.box("wood", (x, y, 2.052), (0.266, 0.267, 3.073), 0.013)
        for z in [0.613, 3.04, 3.379]:
            m.box("iron", (x, y, z), (0.289, 0.288, 0.087), 0.006)
        m.beam("trim", (x, y, 2.33), (x - sign * 1.058, y, 3.47), 0.147, 0.148, 0.01)
        m.beam(
            "wood",
            (x + sign * 0.552, y, 3.448),
            (X, y, RIDGE - 0.13),
            0.189,
            0.179,
            0.012,
        )
        m.beam("trim", (X, y, 3.475), (X + sign * 1.76, y, 4.762), 0.156, 0.146, 0.008)
        if not m.lod:
            for h in (3.474, 2.397):
                m.cyl("iron", (x, y - 0.167, h), (x, y + 0.161, h), 0.043, 8)
    m.beam(
        "wood",
        (X - SIDE - 0.245, y, 3.479),
        (X + SIDE + 0.245, y, 3.479),
        0.209,
        0.194,
        0.014,
    )
    m.box("wood", (X, y, 4.758), (0.171, 0.176, 2.883), 0.008)


def _roof(m):
    y0 = Y - 0.368
    y1 = Y + BAY * COUNT + 0.368
    m.cyl("trim", (X, y0, RIDGE - 0.008), (X, y1, RIDGE - 0.008), 0.124, 10)
    for side in (-1, 1):
        x = X + side * (SIDE + 0.56)
        z = EAVE
        pts = [(x, y0, z), (x, y1, z), (X, y1, RIDGE), (X, y0, RIDGE)]
        m.face("roof", pts[::side])
        m.face("trim", [(u, v, w - 0.09) for u, v, w in pts][::-side])
        for y in [y0, y1]:
            m.beam(
                "wood", (x, y, z - 0.051), (X, y, RIDGE - 0.049), 0.167, 0.129, 0.008
            )
        m.beam("wood", (x, y0, z - 0.059), (x, y1, z - 0.059), 0.127, 0.131, 0.007)
        if m.lod:
            continue
        for row in range(1, 13):
            f = row / 13
            point = (x * (1 - f) + X * f, z * (1 - f) + RIDGE * f)
            m.beam(
                "shingle",
                (point[0], y0, point[1]),
                (point[0], y1, point[1]),
                0.035,
                0.035,
                0,
            )
        for i in range(39):
            y = y0 + (i + 0.5) * (y1 - y0) / 39
            m.cyl(
                "shingle",
                (x - side * 0.102, y, z + 0.048),
                (x + side * 0.159, y, z - 0.14),
                0.047,
                7,
            )
        for i in range(1, 7):
            f = i / 7
            off = x * (1 - f) + X * f
            m.beam(
                "wood",
                (off, y0, z * (1 - f) + RIDGE * f - 0.14),
                (off, y1, z * (1 - f) + RIDGE * f - 0.14),
                0.119,
            )


def _curtain(m, y, tone):
    """布帘系在梁上，收绳处捏窄。"""
    x = X - SIDE + 0.11

    def knot(u, v):
        band = 1 - 0.58 * sin(pi * v * 0.98) ** 2
        h = 0.135 * sin(u * pi) * v**5
        return (
            x + 0.081 * sin(24 * u + 0.88 * v) + 0.076 * sin(2 * pi * v),
            y + 0.194 + 1.39 * u * band,
            3.261 - 2.506 * v + h,
        )

    width = 16 if not m.lod else 8
    height = 14 if not m.lod else 6
    for i in range(width):
        for j in range(height):
            key = "linen" if j == height - 2 else tone
            m.face(
                key,
                [
                    knot((i + a) / width, (j + b) / height)
                    for a, b in [(0, 0), (1, 0), (1, 1), (0, 1)]
                ],
            )
    m.box("sign", (x, y + 0.489, 2.021), (0.321, 0.867, 0.077), 0.014)


def _goods(m, y, idx):
    for side in [-1, 1]:
        x = X + SIDE * side
        m.beam("trim", (x, y, 3.398), (x, y + BAY, 3.398), 0.224)
        m.beam("wood", (x, y, 2.565), (x, y + 0.818, 3.385), 0.128)
        m.beam("wood", (x, y + BAY, 2.565), (x, y + BAY - 0.818, 3.385), 0.128)
    if idx in (0, 3):
        _curtain(m, y, "crimson" if idx == 0 else "teal")
    _drop(m, "lantern", X - SIDE - 0.215, y, 2.613, pi / 2, "A")
    if idx == 2:
        _drop(m, "wagon", X, y + BAY / 2, BASE, pi / 2 + 0.03, "B")
        return
    for i, key in enumerate(
        [
            ("barrel_stack", "barrel", "sacks"),
            ("bale", "chest", "crates"),
            (),
            ("logs", "crates", "cask"),
        ][idx]
    ):
        _drop(m, key, X - 1.754 + i * 1.79, y + BAY / 2, BASE, i * 0.081, "B")
    if not m.lod:
        _drop(m, "sack" if idx else "basket", X - 0.866, y + 0.531, BASE, 0.26, "B")


def exchange(m):
    for i in range(COUNT + 1):
        y = Y + i * BAY
        _frame(m, y)
        if i < COUNT:
            _goods(m, y, i)
    _roof(m)
    _drop(m, "pennants", X, Y - 0.185, 2.607, 0, "A", "crimson")
    _drop(m, "anchor", X, Y - 0.172, 3.859, 0, "B")
    # 锚环、串旗和竖旗固定在入口的横担上。
    m.cyl("iron", (X, Y - 0.246, 4.899), (X, Y, 4.899), 0.033, 8)
    m.beam(
        "trim", (X - SIDE, Y - 0.158, 3.481), (X + SIDE, Y - 0.158, 3.481), 0.157, 0.17
    )
    for side in [-1, 1]:
        _drop(m, "flag", X + side * (SIDE - 0.64), Y - 0.17, 1.813, 0, "B", "teal")
    _drop(m, "sign", X - SIDE - 0.137, Y + 2.39, 2.731, pi / 2, "B")
    for dy in (-0.319, 0.319):
        y = Y + 2.39 + dy
        m.beam("iron", (X - SIDE - 0.137, y, 3.205), (X - SIDE - 0.068, y, 3.37), 0.027)
    for i in (0, 3):
        y = Y + i * BAY
        m.beam("sign", (X - SIDE, y + 0.41, 2.021), (X - SIDE, y, 2.021), 0.041)


def quay(m):
    # 靠岸一列零散摊点打断围栏的重复节奏，岸道另一侧以树和靠车位对景。
    for x, y, trade, angle, variant in [
        (145.86, 47.21, "trough", pi / 2, "A"),
        (146.27, 52.12, "handcart", 0.133, "A"),
        (145.76, 57.67, "crates", pi / 2, "B"),
        (145.96, 59.24, "sacks", 0.17, "A"),
        (146.18, 63.42, "board", pi / 2, "B"),
        (145.86, 79.46, "cask", pi / 2, "B"),
        (145.67, 80.52, "barrel", -0.1, "B"),
        (146.04, 91.21, "bench", pi / 2, "A"),
        (146.25, 95.33, "water_tub", pi / 2, "B"),
        (145.99, 114.65, "crates", pi / 2, "A"),
        (146.31, 117.02, "anchor", 0.67, "B"),
        (146.06, 128.06, "wheelbarrow", 0.15, "B"),
        (145.62, 131.07, "basket", -0.218, "A"),
        (145.92, 143.95, "trough", pi / 2, "B"),
        (156.91, 39.24, "wagon", 0.218, "A"),
        (155.22, 43.54, "barrel_stack", -0.221, "B"),
        (155.17, 65.92, "handcart", -0.205, "B"),
        (157.39, 68.05, "sacks", 0.532, "A"),
        (155.90, 96.19, "barrel_stack", 0.273, "A"),
        (156.64, 107.48, "wagon", -0.347, "B"),
        (155.93, 111.12, "sacks", 0.289, "A"),
        (155.42, 112.44, "crate", 0.146, "A"),
        (155.93, 128.78, "stall", pi / 2, "A"),
        (156.12, 132.5, "stall", pi / 2, "B"),
        (156.10, 149.98, "logs", 0.013, "B"),
    ]:
        _drop(
            m, trade, x, y, BASE, angle, variant, "teal" if variant == "A" else "ochre"
        )
    for i, y in enumerate([46.66, 61.17, 72.86, 92.36, 103.3, 119.75, 138.71, 153.73]):
        x = 155.9 + 0.496 * sin(i)
        _drop(m, "sapling", x, y, BASE, i * 0.277, "B" if i % 2 else "A")
        if not m.lod:
            _drop(m, "weeds", x + 0.43, y + 0.13, BASE, 0.266 * i, "B")
    for i, y in enumerate([44.19, 65.51, 76.86, 100.86, 119.71, 137.03, 156.71]):
        x = 145.51
        m.box("curb", (x, y, 0.188), (0.336, 0.336, 0.50), 0.012)
        m.box("wood", (x, y, 1.938), (0.134, 0.148, 3.137), 0.009)
        m.beam("trim", (x - 0.17, y, 3.408), (x + 0.792, y, 3.408), 0.119)
        m.beam("iron", (x, y, 2.868), (x + 0.52, y, 3.408), 0.048)
        _drop(m, "lantern", x + 0.552, y, 2.839, pi / 2, "A")
        m.cyl("iron", (x + 0.744, y, 3.322), (x + 0.744, y, 3.414), 0.022, 8)
        if i % 2:
            _drop(
                m, "flag", x - 0.553, y, 1.788, 0, "B", "crimson" if i == 3 else "teal"
            )
            m.beam("wood", (x - 1.043, y, 3.386), (x, y, 3.386), 0.072)
