"""墙根菜圃。石井、屋脊木瓦、汲水辘轳、曲木花架与后院晾衣。"""

from math import sin, cos, tau, pi
from aotgen.props.craft import line, shift, hoop
from avenue.streets.furnish import _drop
from .fittings import rail, cloth, post


X, Y = -1.729, 0.732


def _well(m):
    n = 10 if m.lod else 18
    for row in range(4):
        r = 0.862 if row == 3 else 0.83
        h = 0.244
        for i in range(n):
            a = (i + 0.5 * (row % 2)) * tau / n
            angle = a + pi / 2
            c = (X + r * cos(a), Y + r * sin(a), h * row + 0.116)
            width = 2 * pi * r / n
            shade = "curb" if row == 3 else m.rng.choice(("stone", "quay", "damp"))
            m.box(
                shade,
                c,
                (width, 0.387 if row == 3 else 0.292, h - 0.009),
                0.014,
                (0, 0, angle),
            )
    for i in range(14):
        a = tau * i / 14
        c = (X + 1.11 * cos(a), Y + 1.11 * sin(a), 0.049)
        m.box("quay", c, (0.469, 0.307, 0.13), 0.016, (0, 0, a + pi / 2))
    m.cyl("water", (X, Y, 0.126), (X, Y, 0.133), 0.765, 24)
    for s in (-1, 1):
        x = X + s * 1.065
        post(m, x, Y, 3.229, 0.19)
        m.beam(
            "wood", (x, Y - 1.186, 3.094), (x, Y + 1.186, 3.094), 0.166, 0.151, 0.009
        )
        for d in (-1, 1):
            m.beam("trim", (x, Y, 2.322), (x, Y + 0.75 * d, 3.091), 0.123, 0.109, 0.008)
            m.beam("wood", (x, Y + 1.22 * d, 3.117), (x, Y, 4.076), 0.134, 0.149, 0.01)
    m.cyl("trim", (X - 1.516, Y, 4.141), (X + 1.516, Y, 4.141), 0.104, 12)


def _tiles(m):
    """剖薄的木瓦向下搭接，略有错缝，保留正脊。"""
    for d in (-1, 1):
        pts = [
            (X - 1.45, Y + d * 1.35, 3.112),
            (X + 1.45, Y + d * 1.35, 3.112),
            (X + 1.45, Y, 4.158),
            (X - 1.45, Y, 4.158),
        ]
        m.face("wood", pts[::-d])
        m.face("trim", [(x, y, z - 0.077) for x, y, z in pts][::d])
        m.box("trim", (X, Y + d * 1.35, 3.062), (2.954, 0.112, 0.143), 0.011)
        if m.lod:
            continue
        for i in range(6):
            for j in range(11):
                t = (i + 0.492) / 6
                x = X - 1.45 + (j + 0.5) * 2.9 / 11
                y = Y + d * (1.35 * (1 - t))
                h = 3.148 + 1.046 * t + m.rng.uniform(-0.009, 0.009)
                key = m.rng.choice(("tile", "shingle", "roof"))
                m.box(key, (x, y, h), (0.258, 0.350, 0.043), 0.004, (-d * 0.71, 0, 0))


def _pulley(m):
    m.cyl("wood", (X - 1.351, Y, 1.948), (X + 1.253, Y, 1.948), 0.134, 14)
    m.cyl("iron", (X - 1.57, Y, 1.948), (X + 1.311, Y, 1.948), 0.066, 10)
    for s in (-1, 1):
        x = X + s * 1.167
        m.cyl("iron", (x - 0.067, Y, 1.948), (x + 0.069, Y, 1.948), 0.187, 12)
    if not m.lod:
        for i in range(9):
            hoop(
                m,
                "sign",
                (X - 0.14 + i * 0.034, Y, 1.948),
                0.164,
                0.031,
                0.033,
                axis=0,
                n=14,
            )
    m.cyl("sign", (X + 0.11, Y - 0.137, 0.266), (X + 0.11, Y - 0.137, 1.972), 0.021, 7)
    m.beam(
        "iron",
        (X - 1.482, Y, 1.948),
        (X - 1.482, Y - 0.202, 1.578),
        0.071,
        0.059,
        0.006,
    )
    m.cyl(
        "trim", (X - 1.482, Y - 0.202, 1.578), (X - 1.846, Y - 0.202, 1.578), 0.046, 8
    )
    _drop(m, "bucket", X - 0.276, Y - 0.819, 0.97, 0.015)
    _drop(m, "laundry", X + 0.716, Y - 1.487, 0, -0.316)
    _drop(m, "weeds", X - 1.211, Y - 0.71, 0, 0.1)


def _fence(m):
    for x0, x1, y in [
        (-4.316, -2.26, -4.069),
        (0.334, 4.25, -4.069),
        (-4.295, 4.295, 5.371),
    ]:
        rail(m, x0, x1, y, 1.292 if y > 0 else 0.796)


def _sides(m):
    for s in (-1, 1):
        start = len(m.verts)
        rail(m, -4.07, 5.277, 0, 1.064)
        shift(m, start, (s * 4.294, 0, 0), (0, 0, pi / 2))
    _drop(m, "broom", -0.053, 4.963, 0, 0.066)
    _drop(m, "rake", 0.487, 4.878, 0, 0.221)


def _arbor(m):
    """葡萄木以三段折弧过梁，格栅及时令小花垂向菜畦。"""
    for x in (0.768, 3.861):
        for y in (-1.926, 0.536):
            post(m, x, y, 2.834, 0.121)
            side = 1 if x < 2 else -1
            m.beam(
                "wood", (x, y, 2.132), (x + side * 0.669, y, 2.831), 0.087, 0.1, 0.006
            )
        m.box("trim", (x, -0.712, 2.834), (0.129, 3.278, 0.14), 0.006)
    for j in range(7):
        y = -2.17 + j * 0.491
        for s in (-1, 1):
            m.beam(
                "wood",
                (2.312 + s * 1.81, y, 2.842),
                (2.312 + s * 0.815, y, 3.259),
                0.112,
                0.076,
                0.005,
            )
        m.box("wood", (2.312, y, 3.256), (1.66, 0.103, 0.091), 0.007)
    for z in (0.414, 1.288, 2.174):
        m.box("trim", (3.863, -0.637, z), (0.081, 2.463, 0.05), 0.004)
    for x in (0.768, 3.861):
        for y in (-1.926, 0.536):
            pts = [
                (x + 0.126 * sin(0.842 * i), y + 0.116 * cos(0.842 * i), i * 0.251)
                for i in range(12)
            ]
            line(m, "oakshade", pts, 0.037)
            _drop(m, "weeds", x - 0.195, y - 0.193, 0, 0.018)


def _blossom(m, x, y, z):
    """沿棚顶与侧架长出小朵重瓣蔷薇。"""
    if m.lod:
        m.ball("flower", (x, y, z), (0.123, 0.111, 0.127), 5, 3)
        return
    for i in range(5):
        a = i * tau / 5
        s = sin(a)
        c = cos(a)
        pts = [
            (x, y, z),
            (x + 0.033 * c - 0.04 * s, y - 0.011, z + 0.033 * s + 0.04 * c),
            (x + 0.072 * c, y - 0.044, z + 0.072 * s),
            (x + 0.033 * c + 0.04 * s, y - 0.011, z + 0.033 * s - 0.04 * c),
        ]
        m.poly("petal" if i % 2 else "flower", pts, [(0, 2, 1), (0, 3, 2)])
    m.ball("ochre", (x, y - 0.018, z), (0.049, 0.044, 0.044), 5, 3)


def _leaves(m, x, y, z, size):
    a = m.rng.uniform(0, tau)
    u, v = cos(a) * size, sin(a) * size
    points = [
        (x, y, z),
        (x + u * 0.67 - v * 0.39, y + v * 0.67 + u * 0.39, z + 0.025),
        (x + u, y + v, z + 0.033),
        (x + u * 0.64 + v * 0.39, y + v * 0.64 - u * 0.39, z + 0.066),
        (x + u * 0.51, y + v * 0.51, z + 0.095),
    ]
    m.poly(
        m.rng.choice(("leaf", "leaf2", "oakleaf", "oaklight", "oakshade")),
        points,
        [(0, 4, 1), (1, 4, 2), (2, 4, 3), (3, 4, 0)],
    )


def _vines(m, rows):
    for j in rows:
        count = 7 if m.lod else 36
        points = []
        for i in range(count + 1):
            t = i / count
            x = 0.567 + t * 3.515
            y = -2.15 + j * 0.491 + 0.188 * sin(16 * t + 0.75 * j)
            z = 3.295 - max(0, abs(x - 2.312) - 0.816) * 0.43 + 0.083 * cos(28 * t)
            points.append((x, y, z))
            for k in range(1 if m.lod else 4):
                _leaves(m, x, y, z, m.rng.uniform(0.19, 0.338))
            if (i + 2 * j) % 4 == 0:
                _blossom(m, x, y, z)
        line(m, "oakshade", points, 0.021)


def _trails(m):
    for x0, y0 in ((0.799, -1.927), (3.823, -1.927), (0.755, 0.524), (3.941, 0.524)):
        count = 10 if m.lod else 24
        points = []
        for i in range(count):
            h = i * 2.793 / count
            x = x0 + 0.177 * cos(h * 4.8)
            y = y0 + 0.177 * sin(h * 4.8)
            points.append((x, y, h))
            for _ in range(1 if m.lod else 5):
                _leaves(m, x, y, h, m.rng.uniform(0.127, 0.267))
            if i % 3 == 0:
                _blossom(m, x, y, h)
        line(m, "oakshade", points, 0.016)


def _allotment(m):
    for row in range(3):
        y = 1.655 + row * 1.188
        m.box("rut", (2.31, y, 0.082), (3.13, 0.903, 0.223), 0.059)
        for d in [-1, 1]:
            m.box("trim", (2.31, y + 0.466 * d, 0.118), (3.174, 0.045, 0.278), 0.007)
        for i in range(8):
            x = 0.967 + i * 0.373
            m.ball("leaf2", (x, y, 0.275), (0.296, 0.253, 0.285), 6, 3)
            for _ in range(2 if m.lod else 8):
                _leaves(m, x, y, 0.214, 0.23)
            if row == 0 and not m.lod:
                for d in [-1, 1]:
                    m.ball(
                        "apple",
                        (x + 0.064 * d, y - 0.098, 0.354),
                        (0.106, 0.099, 0.116),
                        6,
                        3,
                    )


def _wash(m):
    for x in (-3.807, -0.879):
        post(m, x, 3.517, 2.573, 0.105)
    line(
        m,
        "sign",
        [
            (-3.807 + 2.928 * t / 12, 3.517, 2.433 - 0.32 * sin(pi * t / 12))
            for t in range(13)
        ],
        0.021,
    )
    for i, key in enumerate(["linen", "teal", "cream", "fabric"]):
        x = -3.397 + 0.712 * i
        t = (x + 3.807) / 2.928
        cloth(
            m,
            key,
            x,
            3.518,
            2.44 - 0.32 * sin(pi * t),
            0.636,
            0.927 + 0.146 * sin(i),
            i,
            False,
        )
    _drop(m, "bench", -2.446, 4.483, 0, -0.047)
    _drop(m, "water_tub", -2.428, 2.873, 0, 0.084)
    _drop(m, "laundry", -0.654, 2.793, 0, 0.04)
    _drop(m, "chopping_block", -3.51, 2.343, 0, 0.107)


def pieces(part):
    for name, builder in [
        ("Well", _well),
        ("Tiles", _tiles),
        ("Winch", _pulley),
        ("Paling", _fence),
        ("Sides", _sides),
        ("Trellis", _arbor),
        ("Vine", lambda m: _vines(m, range(3))),
        ("VineBack", lambda m: _vines(m, range(3, 6))),
        ("Rose", _trails),
        ("Plot", _allotment),
        ("Laundry", _wash),
    ]:
        key, m = part(name)
        builder(m)
        yield key, m
    for name, items in [
        ("Tree", [("sapling", -3.414, -2.432, 0), ("weeds", -3.751, -2.721, 0.485)]),
        (
            "Porch",
            [
                ("bench", 2.463, -0.346, 0.035),
                ("basket", 2.743, -1.169, 0.257),
                ("stool", 1.562, -0.976, 0.038),
            ],
        ),
        (
            "Wood",
            [
                ("firewood", 3.655, -3.572, 0),
                ("firewood", 2.704, -3.544, 0),
                ("coop", 1.414, -3.032, 0.143),
            ],
        ),
        (
            "Barrow",
            [
                ("wheelbarrow", -0.786, -2.876, -0.427),
                ("shovel", 0.493, -3.637, 0.475),
                ("weeds", 0.106, -4.067, 0),
            ],
        ),
    ]:
        key, m = part(name)
        for item, x, y, ang in items:
            _drop(m, item, x, y, 0, ang)
        yield key, m
