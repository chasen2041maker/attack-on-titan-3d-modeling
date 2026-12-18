"""单栋试拍的石板地面、排水、街边种植和药铺器具。"""

import math
from .timber import sprig


def drain(m):
    for side in (-1, 1):
        path = [
            (4.15, 5.25, 9.25),
            (4.15, 5.25, 9.05),
            (3.89, 5.25, 8.82),
            (3.89, 5.25, 6.62),
            (3.89, 4.74, 6.18),
            (3.89, 4.74, 3.65),
            (3.89, 4.175, 3.115),
            (3.89, 4.175, 0.48),
            (3.98, 4.53, 0.25),
        ]
        points = [(x * side, y, z) for x, y, z in path]
        for p, q in zip(points, points[1:]):
            m.cyl("iron", p, q, 0.065, 12 if not m.lod else 7)
            if not m.lod:
                m.ball("iron", q, (0.134, 0.134, 0.134), 10)
        for y, z in [
            (4.175, 0.69),
            (4.175, 2.78),
            (4.74, 3.86),
            (4.74, 5.95),
            (5.25, 7.02),
            (5.25, 8.65),
        ]:
            m.cyl(
                "iron",
                (side * 3.89, y, z - 0.03),
                (side * 3.89, y, z + 0.03),
                0.079,
                12,
            )
            m.box("iron", (side * 3.81, y, z), (0.20, 0.047, 0.04))


def pot(m):
    for z0, z1, r0, r1 in (
        (0, 0.043, 0.169, 0.19),
        (0.043, 0.272, 0.19, 0.25),
        (0.272, 0.353, 0.25, 0.215),
        (0.353, 0.39, 0.215, 0.208),
        (0.39, 0.425, 0.22, 0.232),
    ):
        m.cyl("roof2", (0, 0, z0), (0, 0, z1), r0, 36, r1)
    m.cyl("dirt", (0, 0, 0.422), (0, 0, 0.431), 0.201, 32)
    for j in range(28):
        r = m.rng
        sprig(
            m,
            (r.uniform(-0.119, 0.119), r.uniform(-0.115, 0.115), 0.428),
            r.uniform(0.118, 0.55),
            8,
            j % 3 == 1,
        )


def cask(m):
    r = m.rng
    for j in range(18):
        angle = j * math.tau / 18
        mid = (0.289 * math.cos(angle), 0.289 * math.sin(angle))
        m.box(
            r.choice(["wood2", "wood2", "oak"]),
            (*mid, 0.4),
            (0.035, 0.096, 0.798 + r.uniform(-0.01, 0.01)),
            0.005,
            (0, 0, angle),
        )
    m.cyl("dark", (0, 0, 0.012), (0, 0, 0.772), 0.282, 18)
    for z in (0.066, 0.24, 0.58, 0.735):
        m.cyl("iron", (0, 0, z), (0, 0, z + 0.046), 0.319, 24)
    for j in range(-3, 4):
        m.box(
            "wood2",
            (j * 0.074, 0, 0.775),
            (0.071, 2 * math.sqrt(0.27**2 - (j * 0.074) ** 2), 0.032),
        )
    for x, y in (
        (-0.135, -0.08),
        (-0.015, -0.10),
        (0.107, -0.09),
        (0.123, 0.045),
        (-0.065, 0.086),
    ):
        radius = r.uniform(0.032, 0.047)
        z = 0.92 + r.random() * 0.125
        m.cyl("bottle", (x, y, 0.791), (x, y, z), radius, 20)
        m.cyl("bottle", (x, y, z), (x, y, z + 0.046), radius, 20, 0.017)
        m.cyl("bottle", (x, y, z + 0.046), (x, y, z + 0.101), 0.017, 20)
        m.cyl("oak", (x, y, z + 0.101), (x, y, z + 0.113), 0.014, 13)


def _tuft(m):
    r = m.rng
    for i in range(83):
        x, y = r.uniform(-0.32, 0.32), r.uniform(-0.32, 0.32)
        h = r.uniform(0.08, 0.365)
        a = r.random() * math.tau
        dx, dy = h * 0.48 * math.cos(a), h * 0.48 * math.sin(a)
        w = r.uniform(0.004, 0.012)
        m.poly(
            r.choice(["leaf", "leaf2", "leaf", "leaf2", "leaf2", "leaf2"]),
            [
                (x - w, y, 0.0),
                (x + w, y, 0.0),
                (x + dx * 0.27 + w, y + dy * 0.27, h * 0.62),
                (x + dx * 0.27 - w, y + dy * 0.27, h * 0.62),
                (x + dx, y + dy, h * 0.91),
            ],
            [(0, 1, 2, 3), (3, 2, 4)],
        )
        if i == 0:
            sprig(m, (x, y, 0.025), r.uniform(0.145, 0.392), 4, r.random() < 0.3)


def _grass(m):
    r = m.rng
    for s in (-1, 1):
        for i in range(1080):
            y = r.uniform(-6, 25)
            x = (
                r.uniform(0, 9)
                + 6
                + 0.77 * math.sin(y * 0.724)
                + 0.35 * math.sin(y * 2.11)
            )
            if y > 8:
                x -= min(2, (y - 8) * 0.45)
            m.instance(
                f"Tuft_{i % 11}",
                (s * x, y, r.uniform(-0.219, -0.069) + 0.046 * math.sin(x * 1.95 + y)),
                (0, 0, r.random() * math.tau),
                _tuft,
            )
        for i in range(260):
            y = r.uniform(1, 24)
            x = (
                (6.14 if y < 8 else max(4.18, 6.14 - 0.45 * (y - 8)))
                + r.uniform(-0.58, 1.58)
                + 0.55 * math.sin(y * 0.724)
            )
            m.instance(
                f"Tuft_{i % 11}",
                (s * x, y, r.uniform(-0.30, -0.115)),
                (0, 0, r.random() * math.tau),
                _tuft,
            )
        for i in range(29):
            y = r.uniform(-4, 3.94)
            m.instance(
                f"Tuft_{i % 11}",
                (s * 3.93, y, -0.097),
                (0, 0, r.random() * math.tau),
                _tuft,
            )


def doorstep(m):
    m.box("dirt", (0, 7.5, -0.151), (32, 34, 0.25), 0.01)
    r = m.rng
    if m.lod == 2:
        return
    for j in range(82):
        y = 4.35 + j * 0.246
        width = 6.53 + 0.50 * math.sin(y * 0.724) - min(2, max(0, y - 8) * 0.45)
        x = -width + r.uniform(-0.46, 0)
        while x < width:
            length = r.uniform(0.275, 0.55)
            z = r.uniform(-0.084, -0.067) - 0.012 * max(0, abs(x) - width + 1)
            mat = r.choice(["cobble", "cobble", "stone3", "stone", "cobble", "stone2"])
            m.box(
                mat,
                (x + length / 2, y, z),
                (length - 0.012, 0.231, 0.14),
                r.uniform(0.013, 0.026),
                (
                    r.uniform(-0.022, 0.022),
                    r.uniform(-0.016, 0.016),
                    r.uniform(-0.028, 0.028),
                ),
            )
            x += length
    for side in (-1, 1):
        for i in range(6):
            x = side * (3.765 + 0.466 * i)
            for j in range(14):
                m.box(
                    "stone",
                    (x + 0.23, 4.03 - 0.643 * j, -0.061),
                    (0.452, 0.627, 0.121),
                    0.022,
                    (0, 0.01, r.uniform(-0.007, 0.007)),
                )
    if m.lod:
        return
    _grass(m)
    for x, y, angle in (
        (-3.42, 5.03, 0.85),
        (-2.8, 4.95, 2.1),
        (3.04, 5.12, 0.32),
        (1.63, 4.922, -0.3),
    ):
        m.instance("HerbPot", (x, y, 0), (0, 0, angle), pot)
    for x, y in ((3.71, 5.22), (-3.82, 5.66)):
        m.instance("DispensaryCask", (x, y, 0), (0, 0, x), cask)
    for i in range(67):
        x = r.choice([-1, 1]) * r.uniform(1.31, 4.35)
        sprig(
            m, (x, 4.762 + r.uniform(-0.073, 0.073), -0.015), r.uniform(0.038, 0.137), 4
        )
    for i in range(360):
        x, y = r.uniform(-6, 6), r.uniform(4.7, 11)
        s = r.uniform(0.005, 0.028)
        m.ball(
            r.choice(["stone3", "dirt", "stone2"]),
            (x, y, -0.003),
            (s * 1.4, s, s * 0.72),
            5,
            2,
        )
