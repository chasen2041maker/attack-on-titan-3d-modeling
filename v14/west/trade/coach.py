"""南门运输街。敞开的换车场与成排辕架保留中间通向马槽和车位的空地。"""

from math import pi, cos, sin, tau
from avenue.streets.furnish import _drop
from aotgen.props.craft import line, hoop
from .fittings import lamp, pennants, post, rail

BAYS = (-8.25, -4.125, 0, 4.125, 8.25)
FRONT = 1.9
BACK = 7.6


def _truss(m, x):
    for y, d in ((FRONT, 1), (BACK, -1)):
        post(m, x, y, 3.72, 0.229)
        m.beam("trim", (x, y, 2.31), (x, y + 1 * d, 3.46), 0.163, 0.156, 0.008)
        m.beam("wood", (x, y - 0.46 * d, 3.65), (x, 4.75, 5.852), 0.207, 0.173, 0.007)
        m.beam("wood", (x, y + 0.76 * d, 3.42), (x, 4.75, 5.388), 0.126, 0.142, 0.008)
    m.beam("wood", (x, 1.53, 3.43), (x, 7.97, 3.43), 0.223, 0.234, 0.012)
    m.beam("wood", (x, 4.75, 3.44), (x, 4.75, 5.832), 0.19, 0.23, 0.011)
    if m.lod:
        return
    for y in (FRONT, BACK, 4.75):
        m.cyl("cast", (x - 0.138, y, 3.423), (x + 0.138, y, 3.423), 0.034, 6)


def _eaves(m):
    """瓦面坡向和排瓦压缝按屋架跨度计算。"""
    m.cyl("shingle", (-8.82, 4.75, 5.999), (8.82, 4.75, 5.999), 0.14)
    for y, d in ((1.41, 1), (8.09, -1)):
        points = [
            (-8.68, y, 3.742),
            (8.68, y, 3.742),
            (8.68, 4.75, 6),
            (-8.68, 4.75, 6),
        ]
        m.face("roof", points[::d])
        m.face("wood", [(x, v, z - 0.11) for x, v, z in points][::-d])
        m.box("wood", (0, y, 3.68), (17.487, 0.145, 0.17), 0.008)
        for x in (-8.67, 8.67):
            m.beam("wood", (x, y, 3.671), (x, 4.75, 5.946), 0.153, 0.16, 0.008)
        if m.lod:
            continue
        for i in range(1, 12):
            f = i / 12
            v = y + 3.34 * d * f
            m.box("shingle", (0, v, 3.742 + 2.258 * f), (17.36, 0.045, 0.041))
        for i in range(1, 65):
            x = (i - 32.5) * 0.267
            m.cyl(
                "shingle",
                (x, y + 0.052 * d, 3.746),
                (x, y - 0.133 * d, 3.634),
                0.061,
                7,
            )


def _shelter(m):
    for x in BAYS:
        _truss(m, x)
    for y in [FRONT, BACK]:
        m.box("wood", (0, y, 3.54), (17.11, 0.234, 0.28), 0.011)
        for i, x in enumerate(BAYS):
            for direction in (-1, 1):
                if not 0 <= i + direction < len(BAYS):
                    continue
                m.beam(
                    "trim",
                    (x, y, 2.347),
                    (x + direction * 1.247, y, 3.516),
                    0.162,
                    0.156,
                    0.011,
                )
    for x in BAYS[1:-1]:
        m.box("trim", (x, 4.75, 0.613), (0.061, 5.64, 1.225))
        m.box("wood", (x, 4.75, 1.227), (0.154, 5.71, 0.14), 0.007)


def _stockade(m):
    rail(m, -8.31, 8.31, BACK + 0.072, 2.34)


def _beam(m, x):
    """入场引导木杆、风向旗与挂灯。"""
    post(m, x, -7.89, 4.41, 0.182)
    m.cyl("wood", (x, -7.89, 4.26), (x, -7.89, 5.644), 0.059, 10, 0.043)
    m.ball("brass", (x, -7.89, 5.651), (0.183, 0.183, 0.233), 8, 4)
    lamp(m, x, -7.89, 2.94)
    step = 4 if m.lod else 12
    for i in range(step):

        def pos(t, r):
            return (
                x + 1.43 * t,
                -7.89 + 0.129 * sin(t * 7),
                5.51 - 0.14 * t - r * (0.635 - 0.464 * t),
            )

        m.face(
            "ochre" if i * 6 // step == 1 else "crimson",
            [
                pos(i / step, 0),
                pos(i / step, 1),
                pos((i + 1) / step, 1),
                pos((i + 1) / step, 0),
            ],
        )


def _gallows(m):
    for x in (-4.66, 3.16):
        _beam(m, x)
    pennants(
        m,
        (-4.66, -7.89, 4.313),
        (3.16, -7.89, 4.313),
        0.638,
        12,
        ("crimson", "ochre", "crimson", "linen"),
    )
    for x in BAYS[1:4]:
        lamp(m, x, FRONT, 3.015)
    for a, b in zip(BAYS, BAYS[1:]):
        pennants(
            m,
            (a, FRONT - 0.13, 3.497),
            (b, FRONT - 0.13, 3.497),
            0.281,
            7,
            ("linen", "teal", "ochre"),
        )


def _hay(m):
    """后栏的干草捆与束绳。"""
    for x, y, z in [
        (5.59, 5.63, 0),
        (6.802, 5.615, 0),
        (6.1, 5.62, 0.817),
        (5.57, 3.641, 0),
        (6.82, 3.66, 0),
    ]:
        m.box("ochre", (x, y, z + 0.416), (1.2, 1.74, 0.834), 0.139)
        for v in (-0.57, 0.57):
            m.box("sign", (x, y + v, z + 0.415), (1.217, 0.063, 0.863), 0.016)
        if m.lod:
            continue
        for _ in range(29):
            u = x + m.rng.uniform(-0.5, 0.5)
            h = z + m.rng.uniform(0.088, 0.755)
            m.cyl(
                "bread",
                (u, y - 0.859, h),
                (u + 0.086, y - 0.892, h - 0.062),
                0.014,
                4,
                0.004,
            )


def _sling(m):
    for x in [-8.43, -5.54]:
        post(m, x, -5.62, 3.438)
    m.box("wood", (-6.98, -5.62, 3.454), (3.512, 0.198, 0.252), 0.008)
    for i in range(4):
        x = -8.04 + i * 0.687
        m.cyl("iron", (x, -5.62, 3.444), (x, -5.886, 3.444), 0.026, 6)
        line(
            m,
            "dark",
            [
                (
                    x + 0.195 * cos(i * tau / 16),
                    -5.824,
                    2.641 + 0.812 * sin(i * tau / 16),
                )
                for i in range(17)
            ],
            0.036,
        )
        hoop(m, "brass", (x, -5.843, 1.765), 0.106, 0.033, 0.035, axis=1, n=8)
        if m.lod:
            continue
        line(
            m,
            "trim",
            [
                (
                    x + 0.162 * cos(i * tau / 16),
                    -5.887,
                    2.856 + 0.578 * sin(i * tau / 16),
                )
                for i in range(17)
            ],
            0.023,
        )
        m.box("brass", (x, -5.831, 2.457), (0.385, 0.062, 0.068))
    for i, x in enumerate((-8, -6.25)):
        _drop(m, "trough", x, -6.45, 0, 0.047, "B" if i else "A")


def pieces(part):
    for name, builder in [
        ("Barn", _shelter),
        ("Stockade", _stockade),
        ("Eaves", _eaves),
        ("Signal", _gallows),
        ("Hay", _hay),
        ("Harness", _sling),
    ]:
        key, m = part(name)
        builder(m)
        yield key, m
    for i, (x, y, angle, b) in enumerate(
        [
            (-6.1, 4.861, pi + 0.073, "B"),
            (-1.76, 4.558, pi - 0.069, "A"),
            (2.12, 3.641, pi + 0.114, "B"),
            (-3.056, -3.866, pi + 0.093, "B"),
            (1.547, -3.053, pi - 0.292, "A"),
            (5.84, -1.508, pi + 0.312, "B"),
        ]
    ):
        key, m = part(f"Wagon{i:02}")
        _drop(
            m,
            "wagon",
            x,
            y,
            0,
            angle,
            b,
            "crimson" if i == 2 else "teal" if i == 0 else None,
        )
        yield key, m
    for name, items in [
        (
            "Load",
            [
                ("crates", 4.91, -6.14, 0.7),
                ("sacks", 6.44, -6.3, 0.055),
                ("sack", 4.98, -7.02, 0.069),
            ],
        ),
        (
            "LoadRack",
            [("barrel_stack", -6.26, -1.04, 0), ("rope", -7.32, -1.661, 0.17)],
        ),
        (
            "Casks",
            [
                ("cask", 8.11, -4.15, 0.61),
                ("barrel", 8.341, -5.612, 0.07),
                ("crate", 8.6, -6.667, 0.357),
            ],
        ),
        ("Shade", [("sapling", 8.27, -7.954, 0.059), ("weeds", 7.953, -8.29, 0.76)]),
        (
            "Board",
            [
                ("board", 5.324, -8.224, pi),
                ("weeds", 6.02, -8.065, 0.331),
                ("wheel", 6.472, -7.929, 0.61),
            ],
        ),
        (
            "Barrow",
            [("handcart", -9.041, -0.158, pi + 0.023), ("sacks", -8.751, -2.34, 0.131)],
        ),
    ]:
        key, m = part(name)
        for item, x, y, ang in items:
            _drop(m, item, x, y, 0, ang)
        yield key, m
