"""沿街的木轮铺，外场装配、锯切，内排存枋并放置炉台。"""

from math import pi, sin
from avenue.streets.furnish import _drop
from aotgen.props.craft import hoop
from .fittings import post, lamp, wheel, pennants

POSTS = (-6.22, -2.08, 2.08, 6.22)
FRONT = -0.926
BACK = 2.949


def _oak(m):
    for i, x in enumerate(POSTS):
        for y in (FRONT, BACK):
            post(m, x, y, 3.523, 0.198)
            for s in [-1, 1]:
                if not 0 <= i + s < len(POSTS):
                    continue
                m.beam(
                    "trim",
                    (x, y, 2.261),
                    (x + s * 0.983, y, 3.461),
                    0.122,
                    0.136,
                    0.009,
                )
        m.box("wood", (x, 1.011, 3.472), (0.201, 4.629, 0.171), 0.012)
        m.box("wood", (x, 1.011, 4.278), (0.146, 0.154, 1.697), 0.012)
        for y in (-1.449, 3.489):
            m.beam("wood", (x, y, 3.573), (x, 1.011, 5.197), 0.187, 0.182, 0.013)
            m.beam(
                "trim",
                (x, y * 0.782 + 0.231, 3.475),
                (x, 1.011, 4.47),
                0.113,
                0.134,
                0.008,
            )
        if not m.lod:
            m.cyl("cast", (x - 0.127, 1.011, 3.45), (x + 0.127, 1.011, 3.45), 0.044, 8)
    for y in (FRONT, BACK):
        m.box("wood", (0, y, 3.427), (13.28, 0.233, 0.21), 0.011)
    m.box("plaster_ochre", (0, 3.045, 1.706), (12.426, 0.128, 3.538))
    m.box("quay", (0, 2.927, 0.316), (12.531, 0.158, 0.675), 0.007)
    for a, b in zip(POSTS, POSTS[1:]):
        m.beam("wood", (a, BACK, 0.506), (b, BACK, 3.39), 0.145, 0.136, 0.011)
    for s in (-1, 1):
        x = 6.19 * s
        m.box("trim", (x, 1.01, 0.562), (0.059, 3.882, 1.177))
        m.box("wood", (x, 1.01, 1.184), (0.173, 4.128, 0.144), 0.011)
        m.beam("wood", (x, FRONT, 1.906), (x, 0.2, 3.545), 0.127, 0.136)


def _roof(m):
    m.cyl("shingle", (-6.761, 1.011, 5.275), (6.761, 1.011, 5.275), 0.11)
    for i, y in enumerate([-1.484, 3.546]):
        rim = 3.689
        pts = [
            (-6.65, y, rim),
            (6.65, y, rim),
            (6.65, 1.011, 5.34),
            (-6.65, 1.011, 5.34),
        ]
        orient = 1 if i == 0 else -1
        m.face("tile", pts[::orient])
        m.face("wood", [(a, b, c - 0.117) for a, b, c in pts][::-orient])
        m.box("wood", (0, y, rim - 0.063), (13.43, 0.125, 0.168), 0.011)
        for x in [-6.65, 6.65]:
            m.beam("wood", (x, y, rim - 0.059), (x, 1.011, 5.26), 0.134, 0.18, 0.011)
        if m.lod:
            continue
        for j in range(1, 10):
            t = j / 10
            v = y * (1 - t) + 1.011 * t
            h = rim * (1 - t) + 5.34 * t
            m.box("shingle", (0, v, h), (13.302, 0.038, 0.048))
            if j % 2 == 0:
                m.box("trim", (0, v, h - 0.148), (13.23, 0.13, 0.114), 0.014)
        for j in range(46):
            x = (j - 22.5) * 0.289
            m.cyl(
                "shingle",
                (x, y + 0.087 * orient, rim + 0.049),
                (x, y - 0.087 * orient, rim - 0.063),
                0.055,
                7,
            )


def _wheel_sign(m):
    # 店招用轮毂与黄铜铆结固定在檐柱上，悬挂点之间的重量由斜撑承担。
    x = POSTS[2]
    m.beam("iron", (x, FRONT, 3.354), (x, -2.656, 3.354), 0.091, 0.097, 0.009)
    m.beam("iron", (x, FRONT, 2.69), (x, -1.652, 3.354), 0.054)
    for y in (-2.291, -1.751):
        m.cyl("cast", (x, y, 3.364), (x, y, 3.011), 0.021, 6)
    wheel(m, x, -2.021, 2.681, 0.451, 10, pi / 2)
    for x in [POSTS[0], POSTS[1], POSTS[-1]]:
        lamp(m, x, FRONT, 3.126)
    pennants(
        m,
        (2.19, FRONT - 0.134, 3.416),
        (6.24, FRONT - 0.134, 3.416),
        0.296,
        7,
        ("ochre", "fabric", "linen"),
    )


def _press(m):
    """轮匠的木轴装配架；定位销、曲柄手柄和案板上的车钉。"""
    y = -2.362
    for x in (-0.68, 0.68):
        m.box("wood", (x, y, 0.106), (0.186, 1.538, 0.214), 0.015)
        m.box("trim", (x, y + 0.24, 0.881), (0.154, 0.191, 1.596), 0.016)
        m.beam("trim", (x, y + 0.193, 0.899), (x, y - 0.531, 0.151), 0.132, 0.111, 0.01)
    m.box("wood", (0, y + 0.246, 1.291), (1.751, 0.189, 0.293), 0.019)
    m.cyl("iron", (0, y - 0.586, 1.278), (0, y + 0.438, 1.278), 0.066, 12)
    wheel(m, 0, y - 0.151, 1.278, 1.073, 16)
    m.beam(
        "cast", (0, y - 0.537, 1.278), (0.258, y - 0.537, 1.141), 0.068, 0.056, 0.008
    )
    m.cyl("trim", (0.258, y - 0.509, 1.141), (0.258, y - 0.804, 1.141), 0.038, 12)
    for x in (-0.68, 0.68):
        m.cyl("iron", (x, y + 0.39, 1.317), (x, y + 0.119, 1.317), 0.04, 8)
    for i in range(2):
        wheel(
            m,
            -2.227 - 0.49 * i,
            -2.461 - 0.268 * i,
            0.683 - 0.116 * i,
            0.683 - 0.116 * i,
            12,
            -0.34 + i * 0.15,
        )
    _drop(m, "chopping_block", 1.406, -2.971, 0, 0.412)


def _wood(m):
    # 锯架与未切开的橡木坯。
    for x in (3.391, 5.233):
        _drop(m, "saw_horse", x, -2.78, 0, pi / 2)
    m.cyl("wood", (2.811, -2.789, 1.189), (5.898, -2.789, 1.189), 0.189, 12, 0.159)
    m.cyl("sign", (2.79, -2.789, 1.189), (2.817, -2.789, 1.189), 0.168, 12)
    for r in (0.069, 0.128):
        hoop(m, "trim", (2.789, -2.789, 1.189), r, 0.008, 0.009, axis=0)
    for i in range(6):
        for j in range(3):
            x = -4.184 + 0.026 * sin(i + j)
            m.box(
                "wood" if (j + i) % 2 else "trim",
                (x, 1.8 + 0.356 * j, 0.127 + 0.211 * i),
                (3.506, 0.351, 0.21),
                0.01,
            )
    if m.lod:
        return
    for _ in range(97):
        x = m.rng.uniform(2.557, 5.632)
        y = m.rng.uniform(-3.684, -2.109)
        m.box(
            "sign",
            (x, y, 0.014),
            (0.124, 0.044, 0.021),
            0,
            (0.16, 0.05, m.rng.random() * pi),
        )


def _tools(m):
    _drop(m, "tools", 1.034, 2.579, 0, pi)
    _drop(m, "tools", -1.041, 2.579, 0, pi, "B")
    _drop(m, "counter", 0, 0.147, 0, pi, "A")
    for i in range(5):
        x = -0.663 + 0.214 * i
        m.cyl("wood", (x, 0.22, 0.88), (x, 0.47, 1.02), 0.036, 9)
        m.cyl("silver", (x, 0.427, 0.993), (x, 0.61, 1.094), 0.023, 7)
    for z in [1.372, 2.381]:
        for x in (-1.411, 0, 1.411):
            m.cyl("iron", (x, 2.921, z), (x, 2.413, z), 0.054, 8)
    _drop(m, "stool", -1.11, -0.262, 0)
    _drop(m, "stool", 1.346, 1.205, 0)
    _drop(m, "broom", 1.779, 2.143, 0, -0.661)


def _furnace(m):
    """墙缝和金属炉门。炉口用暗炭填满，壁面连续至屋顶。"""
    x = 4.248
    for i in range(4):
        m.box("stone", (x, 1.12, i * 0.21 + 0.106), (2.118, 1.681, 0.209), 0.016)
    for s in (-1, 1):
        m.box("stone", (x + 0.819 * s, 1.12, 1.305), (0.462, 1.621, 0.983), 0.019)
        m.box("iron", (x + 0.819 * s, 0.314, 1.629), (0.461, 0.062, 0.118), 0.006)
    m.box("soot", (x, 1.613, 1.324), (1.194, 0.17, 0.99))
    for i in range(8):
        width = 2.19 - i * 0.169
        m.box(
            "dark" if i == 0 else "stone",
            (x, 1.143, 1.839 + i * 0.143),
            (width, width * 0.871, 0.145),
            0.006,
        )
    m.box("stone", (x, 1.143, 4.554), (0.87, 0.874, 3.48), 0.017)
    m.box("curb", (x, 1.143, 6.139), (1.062, 1.058, 0.159), 0.011)
    m.box("soot", (x, 1.143, 6.294), (0.698, 0.698, 0.027))
    for i in range(9 if m.lod else 33):
        m.ball(
            "dark" if i % 4 else "wine",
            (x + m.rng.uniform(-0.491, 0.491), m.rng.uniform(0.43, 1.28), 0.869),
            (0.248, 0.226, 0.149),
            6,
            3,
        )
    _drop(m, "bucket", 4.737, -0.26, 0, 0.162)
    _drop(m, "trough", 4.371, -1.377, 0, 0.07, "A")


def pieces(part):
    for name, builder in [
        ("Frame", _oak),
        ("Tiles", _roof),
        ("ShopSign", _wheel_sign),
        ("Axle", _press),
        ("Lumber", _wood),
        ("Workbench", _tools),
        ("Forge", _furnace),
    ]:
        key, m = part(name)
        builder(m)
        yield key, m
    for i, x in enumerate([-5.046, -3.815]):
        key, m = part(f"Rack{i}")
        wheel(m, x, 0.717, 0.542, 0.542, 10, -0.055)
        wheel(m, x, 0.203, 0.517, 0.517, 12, 0.226)
        wheel(m, x, -0.317, 0.558, 0.558, 12, -0.32)
        if i == 0:
            m.box("wood", (-4.385, 0.127, 0.197), (3.319, 0.104, 0.323), 0.008)
        yield key, m
    for name, items in [
        (
            "Cart",
            [("handcart", -6.775, -1.327, 0.341), ("logs", -5.225, -2.386, 0.277)],
        ),
        (
            "Scrap",
            [
                ("firewood", 7.623, 0.485, 0.222),
                ("logs", 7.663, 1.431, 0),
                ("wheelbarrow", 7.334, -2.115, 0.096),
            ],
        ),
        ("Tree", [("sapling", -7.461, 1.449, 0), ("weeds", -7.761, 1.232, 0.117)]),
    ]:
        key, m = part(name)
        for item, x, y, ang in items:
            _drop(m, item, x, y, 0, ang)
        yield key, m
