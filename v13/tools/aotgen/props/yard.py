"""后院家务与劳作工具。"""

from math import cos, sin, tau
from .craft import line, vessel, shift, rings


def laundry(m, b):
    r, h = (0.293, 0.437) if b else (0.354, 0.356)
    vessel(
        m,
        "sign",
        (0, 0, 0),
        [
            (0, r * 0.731),
            (0.89 * h, r),
            (0.97 * h, r * 1.053),
            (h, r * 0.951),
            (0.876 * h, r * 0.92),
        ],
        ratio=0.739,
    )
    for i in range(4):
        x, y = (i % 2 - 0.5) * r * 0.77, (i // 2 - 0.5) * r * 0.53
        mat = ("chalk2", "linen2", "linen", "sky" if b else "fabric")[i]
        m.ball(
            mat,
            (x, y, h),
            (r, r * 0.71, 0.153 + i * 0.032),
            (10, 6, 4)[m.lod],
            (6, 4, 3)[m.lod],
        )
    for s in (-1, 1):
        line(
            m,
            "trim",
            [
                (s * r, -0.085, h * 0.87),
                (s * r, -0.06, h + 0.075),
                (s * r, 0.06, h + 0.075),
                (s * r, 0.085, h * 0.87),
            ],
            0.017,
        )
    if not m.lod:
        for i in range(23):
            t = tau * i / 23
            m.cyl(
                "trim",
                (0.724 * r * cos(t), 0.532 * r * sin(t), 0.007),
                (1.033 * r * cos(t), 0.766 * r * sin(t), h * 0.916),
                0.009,
                6,
            )


def logs(m, b, split=False):
    width = 5 if split else 4
    layers = 3 if b else 4
    for row in range(layers):
        count = width - row
        radius = 0.083 if split else 0.137
        for i in range(count):
            x = (i - count * 0.5 + 0.5) * radius * 2.061
            z = radius * (1 + 0.018 + row * 1.791)
            length = (
                m.rng.uniform(0.38, 0.483) if split else m.rng.uniform(0.782, 1.041)
            )
            start = len(m.verts)
            wood = "trim" if (i + row) % 2 and split else "wood"
            n = (5 if split else 11, 6, 4)[m.lod]
            m.cyl(
                wood, (x, -length / 2, z), (x, length / 2, z), radius, n, radius * 0.951
            )
            if m.lod < 2:
                for s in (-1, 1):
                    m.cyl(
                        "sign",
                        (x, s * length / 2, z),
                        (x, s * (length / 2 + 0.005), z),
                        radius * 0.815,
                        n,
                    )
            if not m.lod:
                m.cyl(
                    "trim",
                    (x, length / 2 + 0.004, z),
                    (x, length / 2 + 0.007, z),
                    radius * 0.406,
                    8,
                )
            if not split:
                shift(m, start, (0, 0, 0), (0, 0, tau / 4))
    if not split:
        for s in (-1, 1):
            m.box("dark", (0, s * 0.554, 0.061), (0.781, 0.108, 0.122))


def chopping_block(m, b):
    r, h = (0.274, 0.512) if b else (0.225, 0.429)
    m.cyl("wood", (0, 0, 0), (0, 0, h), r * 1.07, (17, 9, 6)[m.lod], r)
    m.cyl("sign", (0, 0, h - 0.008), (0, 0, h + 0.013), r * 0.91, (17, 9, 6)[m.lod])
    m.beam("trim", (-0.136, 0, h + 0.111), (0.54, 0, h + 0.381), 0.039, 0.046)
    m.panel(
        "iron",
        [
            (-0.14, h + 0.169),
            (-0.133, h + 0.073),
            (-0.224, h - 0.029),
            (0.024, h + 0.003),
            (-0.041, h + 0.098),
            (-0.028, h + 0.179),
        ],
        -0.031,
        0.031,
    )
    if not m.lod:
        for i in range(13):
            a = tau * i / 13
            m.cyl(
                "dark",
                (1.068 * r * cos(a), 1.068 * r * sin(a), 0.039),
                (r * cos(a), r * sin(a), h - 0.003),
                0.007,
                6,
            )


def _tool(m, b, h):
    wood = "sign" if b else "trim"
    m.cyl(wood, (0, 0, 0.136), (0, -0.149, h), 0.019, (9, 6, 4)[m.lod], 0.026)
    m.cyl("iron", (0, 0.012, 0.084), (0, -0.024, 0.28), 0.031, 7)


def rake(m, b):
    _tool(m, b, 1.388 if b else 1.551)
    w = 0.58 if b else 0.491
    m.box("wood", (0, 0, 0.104), (w, 0.064, 0.072))
    n = (11, 8, 5)[m.lod]
    for i in range(n):
        x = w * ((i + 0.5) / n - 0.5)
        m.cyl(
            "iron" if b else "sign", (x, 0.011, 0.104), (x, 0.094, 0), 0.012, 6, 0.007
        )


def shovel(m, b):
    h = 1.184 if b else 1.442
    _tool(m, b, h)
    edge = (
        [(-0.159, 0.306), (-0.16, 0.039), (0.16, 0.039), (0.159, 0.306)]
        if b
        else [
            (-0.124, 0.326),
            (-0.126, 0.142),
            (-0.088, 0.052),
            (0, 0),
            (0.088, 0.052),
            (0.126, 0.142),
            (0.124, 0.326),
        ]
    )
    m.panel("iron", edge, -0.022, 0.003)
    if b:
        line(
            m,
            "wood",
            [
                (0, -0.144, h - 0.121),
                (-0.095, -0.159, h + 0.037),
                (0.095, -0.159, h + 0.037),
                (0, -0.144, h - 0.121),
            ],
            0.023,
        )


def broom(m, b):
    h = 1.246 if b else 1.455
    m.cyl("trim", (0, 0, 0.173), (0, -0.144, h), 0.018, 7)
    vessel(
        m,
        "bread" if b else "sign",
        (0, 0, 0),
        [(0, 0.135), (0.15, 0.103), (0.327, 0.04), (0.37, 0.022)],
        ratio=0.593,
    )
    for z, r in ((0.226, 0.081), (0.313, 0.053)):
        m.cyl("fabric" if b else "wood", (0, 0, z), (0, 0, z + 0.023), r, 8)
    if not m.lod:
        for i in range(26):
            a = tau * i / 26
            m.cyl(
                "trim",
                (0.141 * cos(a), 0.087 * sin(a), m.rng.uniform(-0.018, 0.018)),
                (0.033 * cos(a), 0.02 * sin(a), 0.361),
                0.008,
                5,
            )


def brush(m, b):
    w = 0.277 if b else 0.339
    m.box("trim", (0, 0, 0.077), (w, 0.121, 0.047), 0.009)
    m.box("wood" if b else "sign", (0, 0, 0.032), (w - 0.019, 0.097, 0.063))
    line(
        m,
        "iron",
        [(-0.087, 0, 0.081), (-0.051, 0, 0.141), (0.051, 0, 0.141), (0.087, 0, 0.081)],
        0.012,
    )
    if not m.lod:
        for i in range(23):
            x = w * ((i + 0.5) / 23 - 0.5)
            m.cyl("bread", (x, 0.041, 0.053), (x, 0.06, 0), 0.006, 6)


def tools(m, b):
    w = 1.13 if b else 0.963
    for s in (-1, 1):
        m.box("wood", (s * w * 0.5, -0.029, 0.54), (0.066, 0.071, 1.08))
    m.box("trim", (0, -0.042, 0.833), (w, 0.074, 0.094))
    for i, func in enumerate((broom, shovel, rake)):
        start = len(m.verts)
        func(m, b)
        shift(m, start, ((i - 1) * w * 0.343, 0.143, 0), (0, 0, 0))


def rock(m, b, small=False):
    w = 0.151 if small else 0.67 if b else 0.533
    n = (9, 6, 4)[m.lod]
    a = m.rng.uniform(-0.131, 0.112)
    rows = []
    for z, s in ((0, 0.47), (0.221, 0.52), (0.424, 0.3), (0.492, 0.189)):
        row = []
        for i in range(n):
            t = tau * i / n
            radius = w * s * m.rng.uniform(0.947, 1.033)
            row.append(
                (
                    radius * cos(t) + z * a,
                    radius * sin(t) * 0.724,
                    w * z * m.rng.uniform(0.965, 1.029),
                )
            )
        rows.append(row)
    rings(m, "stone" if b else "quay", rows)


def rubble(m, b):
    for i in range((13, 7, 4)[m.lod]):
        start = len(m.verts)
        rock(m, b if i % 3 else not b, True)
        shift(
            m,
            start,
            (0.188 * (i % 5 - 2) + m.rng.uniform(-0.058, 0.055), i // 5 * 0.136, 0),
            (0, 0, m.rng.random() * tau),
        )


BUILDERS = {
    "laundry": laundry,
    "logs": logs,
    "firewood": lambda m, b: logs(m, b, True),
    "chopping_block": chopping_block,
    "rake": rake,
    "shovel": shovel,
    "broom": broom,
    "brush": brush,
    "tools": tools,
    "rock": rock,
    "rubble": rubble,
}
