"""市场货品，包含陶壶轮廓、叶脉、面包割痕与带鳍的淡水鱼。"""

from functools import partial
from math import pi, sin, cos, tau
from .craft import tray, shift, vessel, line
from aotgen.core.geometry import add


def sprig(m, key, p, angle, length, width, rise):
    """带折脊的一片尖叶。长度在水平面上量取，升高可为负。"""
    x, y, z = p
    a, b = cos(angle), sin(angle)
    cx, cy, cz = x + a * length * 0.45, y + b * length * 0.45, z + rise * 0.63
    m.poly(
        key,
        [
            p,
            (cx - b * width, cy + a * width, cz),
            (cx, cy, cz + 0.39 * width),
            (cx + b * width, cy - a * width, cz),
            (x + a * length, y + b * length, z + rise),
        ],
        [(0, 2, 1), (0, 3, 2), (1, 2, 4), (2, 3, 4)],
    )


def fruit(m, key, b, x, y, z):
    p = x, y, z
    n = (8, 5, 4)[m.lod]
    if key == "apples":
        m.ball(
            ("apple" if b else m.rng.choice(("apple", "apple", "fabric", "leaf2"))),
            p,
            (0.082, 0.088, 0.079),
            n,
            4,
        )
    elif key == "pears":
        vessel(
            m,
            "leaf2" if b else "bread",
            p,
            [
                (-0.054, 0.022),
                (-0.024, 0.042),
                (0.007, 0.039),
                (0.043, 0.021),
                (0.059, 0.012),
            ],
            n,
        )
    elif key == "pumpkins":
        count = 7 if not m.lod else 4
        for i in range(count):
            a = i * tau / count
            m.ball(
                "bread" if b else "leaf2",
                (x + 0.034 * cos(a), y + 0.034 * sin(a), z),
                (0.102, 0.102, 0.134),
                n,
                4,
            )
    else:
        m.ball("leaf2" if b else "leaf", p, (0.154, 0.143, 0.121), n, 4)
        for i in range(6):
            sprig(
                m,
                ("leaf", "leaf2")[i % 2],
                (x, y, z - 0.032),
                tau * i / 6,
                0.103,
                0.054,
                0.074,
            )
    if not m.lod and key != "cabbages":
        h = {"apples": 0.038, "pears": 0.059, "pumpkins": 0.065}[key]
        stem = (x, y, z + h - 0.012)
        m.cyl("wood", stem, (x + 0.009, y, stem[2] + 0.037), 0.006, 5, 0.004)
        sprig(
            m,
            "leaf",
            add(stem, (0.007, 0, 0.022)),
            m.rng.uniform(0, tau),
            0.044,
            0.013,
            0.018,
        )


def fruits(m, b, key):
    large = key in ("pumpkins", "cabbages")
    nx, ny = (3, 2) if large else (5, 3)
    tray(m, 0, 0, 0, 0.625, 0.431, 0.087, wood="wood" if b else "trim")
    for i in range(nx):
        for j in range(ny):
            x = (i - (nx - 1) * 0.5) * (0.179 if large else 0.102)
            y = (j - (ny - 1) * 0.5) * (0.184 if large else 0.115)
            z = 0.10 if large else 0.079
            if m.lod == 2:
                m.ball(
                    "apple" if key == "apples" else "leaf2" if b else "bread",
                    (x, y, z),
                    (0.155, 0.155, 0.137) if large else (0.099, 0.103, 0.094),
                    4,
                    3,
                )
            else:
                fruit(
                    m,
                    key,
                    b,
                    x + m.rng.uniform(-0.007, 0.007),
                    y + m.rng.uniform(-0.007, 0.007),
                    z,
                )
    if not large and m.lod < 2:
        for x in (-0.153, -0.051, 0.051, 0.153):
            fruit(m, key, b, x, 0.051, 0.149)


def fish(m, b, tall=False):
    h = 0.225 if tall else 0.062
    tray(m, 0, 0, 0, 0.581, 0.409, h, wood="dark" if b else "trim")
    if tall:
        m.box("stone", (0, 0, h - 0.034), (0.527, 0.362, 0.052))
    for i in range(4):
        start = len(m.verts)
        n = (10, 6, 4)[m.lod]
        m.ball("ceramic" if b else "field", (0, 0, 0), (0.311, 0.078, 0.069), n, 4)
        m.poly(
            "shutter_blue",
            [
                (-0.115, 0, 0.002),
                (-0.228, -0.044, 0),
                (-0.218, 0.044, 0.01),
                (-0.04, 0.039, 0),
                (-0.09, 0.069, 0),
                (0.042, 0.037, 0),
            ],
            [(0, 2, 1), (3, 5, 4)],
        )
        if not m.lod:
            m.ball("silver", (0.092, 0, 0.027), (0.019, 0.018, 0.011), 7, 3)
            m.ball("dark", (0.092, 0.001, 0.032), (0.011, 0.011, 0.005), 6, 3)
            m.ball("stone", (0.015, -0.019, 0.012), (0.18, 0.038, 0.039), 8, 4)
        shift(
            m,
            start,
            (0.026, (i - 1.5) * 0.084, h + 0.018),
            (0, 0, 0.046 if i % 2 else pi - 0.024),
        )


def carrots(m, b):
    tray(m, 0, 0, 0, 0.62, 0.422, 0.071)
    for i in range(8 if not m.lod else 5):
        start = len(m.verts)
        m.cyl(
            "bread" if b else "fabric", (-0.142, 0, 0), (0.094, 0, 0), 0.006, 7, 0.032
        )
        for j in range(4 if not m.lod else 1):
            sprig(
                m,
                "leaf2" if j % 2 else "leaf",
                (0.091, 0, 0.001),
                (j - 1.5) * 0.33,
                0.144,
                0.016,
                0.048,
            )
        shift(
            m,
            start,
            (0, (i % 5 - 2) * 0.066, 0.071 + i // 5 * 0.06),
            (0, 0, m.rng.uniform(-0.115, 0.115)),
        )


def bakery(m, b):
    tray(m, 0, 0, 0, 0.6, 0.43, 0.092, wood="sign")
    for i in range(6):
        x, y = (i % 3 - 1) * 0.179, (i // 3 - 0.5) * 0.186
        start = len(m.verts)
        m.ball(
            "bread",
            (0, 0, 0),
            (0.166, 0.12 if b else 0.153, 0.103),
            (14, 8, 5)[m.lod],
            (7, 4, 3)[m.lod],
        )
        if not m.lod:
            for a in (-0.54, 0, 0.54):
                line(
                    m,
                    "chalk2",
                    [
                        (
                            0.073 * a + 0.008 * sin(t),
                            0.052 * sin(t),
                            0.05 * cos(t) * (1 - a * a) ** 0.5,
                        )
                        for t in (-0.68, -0.39, 0, 0.39, 0.68)
                    ],
                    0.0036,
                )
        shift(m, start, (x, y, 0.083), (0, 0, -0.42 if b else 0.28))


def cheese(m, b):
    tray(m, 0, 0, 0, 0.61, 0.412, 0.063)
    for i in range(3):
        x, y = ((-0.126, -0.043), (0.11, 0.035), (-0.126, -0.043))[i]
        z = 0.025 if i < 2 else 0.115
        vessel(
            m,
            "bread" if b else "chalk2",
            (x, y, z),
            [(0, 0.089), (0.01, 0.103), (0.077, 0.103), (0.09, 0.092)],
        )
        if not m.lod:
            m.cyl(
                "chalk2" if b else "linen",
                (x, y, z + 0.084),
                (x, y, z + 0.092),
                0.084,
                18,
            )
            for j in range(5):
                dx = m.rng.uniform(-0.049, 0.049)
                dy = m.rng.uniform(-0.049, 0.049)
                m.cyl(
                    "bread",
                    (x + dx, y + dy, z + 0.091),
                    (x + dx, y + dy, z + 0.093),
                    0.006,
                    6,
                )


def pottery(m, b, bottle):
    tray(m, 0, 0, 0, 0.623, 0.403, 0.102)
    n = (12, 7, 5)[m.lod]
    for i in range(6):
        x, y = (i % 3 - 1) * 0.184, (i // 3 - 0.5) * 0.167
        if bottle:
            silhouette = [
                (0, 0.045),
                (0.014, 0.054),
                (0.177, 0.054),
                (0.215, 0.022),
                (0.288, 0.019),
                (0.291, 0.027),
                (0.313, 0.027),
            ]
            color = "shutter_green" if b else "ceramic"
            m.cyl("sign", (x, y, 0.326), (x, y, 0.357), 0.018, 7)
        else:
            silhouette = [
                (0, 0.043),
                (0.021, 0.062),
                (0.093, 0.078),
                (0.16, 0.05),
                (0.171, 0.065),
                (0.186, 0.062),
                (0.186, 0.045),
                (0.069, 0.046),
            ]
            color = ("ceramic", "chalk2", "roof")[(i + int(b)) % 3]
            if not m.lod:
                line(
                    m,
                    "ceramic",
                    [
                        (
                            x + 0.044 + 0.041 * sin(a * pi / 8),
                            y,
                            0.15 + 0.051 * cos(a * pi / 8),
                        )
                        for a in range(9)
                    ],
                    0.011,
                )
        vessel(m, color, (x, y, 0.026), silhouette, n)


def sheaf(m, b, herb=False):
    height = (0.42 if b else 0.344) if herb else (0.951 if b else 0.787)
    n = (32, 14, 6)[m.lod]
    for i in range(n):
        a = i * tau / n
        h = height * m.rng.uniform(0.82, 1.058)
        top = (0.158 * cos(a), 0.157 * sin(a), h)
        mid = (0.042 * cos(a), 0.042 * sin(a), height * 0.41)
        line(
            m,
            "leaf" if herb else "trim",
            [(0.101 * cos(a), 0.101 * sin(a), 0), mid, top],
            0.006 if not m.lod else 0.014,
        )
        if herb:
            for j in (-1, 1):
                sprig(m, "leaf2" if b else "leaf", top, a + j, 0.113, 0.022, 0.059)
        else:
            m.ball(
                "bread" if b else "chalk2",
                top,
                (0.034, 0.034, 0.164),
                6 if not m.lod else 4,
                3,
            )
    m.cyl(
        "linen" if b else "fabric",
        (0, 0, height * 0.39),
        (0, 0, height * 0.44),
        0.063,
        10,
    )


BUILDERS = {
    k: partial(fruits, key=k) for k in ("apples", "pears", "cabbages", "pumpkins")
}
BUILDERS.update(
    fish=fish,
    fish_box=partial(fish, tall=True),
    carrots=carrots,
    bread=bakery,
    cheese=cheese,
    bottles=partial(pottery, bottle=True),
    pots=partial(pottery, bottle=False),
    wheat=sheaf,
    herbs=partial(sheaf, herb=True),
)
