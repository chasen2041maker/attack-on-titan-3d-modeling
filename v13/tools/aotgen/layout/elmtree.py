"""巷口榆树。主枝按高度螺旋分布，再向冠层外缘分叉。"""

import math
from aotgen.core.geometry import Mesh, seeded, add, mul

TAU = math.tau
COLORS = ("oakshade", "oakleaf", "oaklight", "leaf2")


def ray(angle, span, z):
    return span * math.cos(angle), span * math.sin(angle), z


def _crown(m, bud, direction, top):
    r = m.rng
    for _ in range((64, 8, 3)[m.lod]):
        a = r.random() * TAU
        radial = r.random() ** 0.48
        center = add(
            bud, ray(a, 0.74 * radial, r.uniform(-0.51, 0.46) * (1.22 - 0.61 * radial))
        )
        ang = a * 0.54 + direction * 0.46 + r.uniform(-1.5, 1.5)
        size = r.uniform(0.073, 0.15) * (1, 2.3, 3.2)[m.lod]
        wing = ray(
            ang + math.pi / 2,
            size * r.uniform(0.42, 0.73),
            r.uniform(-0.38, 0.38) * size,
        )
        tip = ray(ang, size, r.uniform(-0.55, 0.68) * size)
        nodes = [
            add(center, mul(tip, -0.93)),
            add(center, wing),
            add(center, tip),
            add(center, mul(wing, -1)),
        ]
        tone = min(3, max(0, round(top + r.uniform(-1.6, 1.25) + center[2] * 0.043)))
        if m.lod or r.random() < 0.73:
            m.poly(COLORS[tone], nodes, [(0, 3, 2, 1)])
        else:
            nodes.append(add(center, (0.002, 0, size * 0.22)))
            m.poly(COLORS[tone], nodes, [(0, 3, 4), (3, 2, 4), (2, 1, 4), (1, 0, 4)])


def _limb(m, points, radii, count):
    for a, b, w, h in zip(points, points[1:], radii, radii[1:]):
        m.cyl("wood", a, b, w, count, h)


def _canopy(m):
    # 枝序固定，枝芽和叶簇分别取随机数，切换层级时树冠不漂移。
    import random

    r = random.Random(m.seed + 6)
    for idx in range(29):
        phase = idx * 2.39996 + r.uniform(-0.23, 0.23)
        t = idx / 29
        base = (0.19 - 0.58 * t, 0.04 + 0.16 * t, 2.38 + 4.91 * t)
        extent = (4.2 - 2.54 * t**2) * r.uniform(0.79, 1.08)
        elbow = add(base, ray(phase - 0.20, extent * 0.34, 0.87))
        mid = add(base, ray(phase + 0.08, extent * 0.61, 1.37))
        end = add(base, ray(phase, extent, 1.66 + 1.12 * t))
        size = 0.237 - 0.124 * t
        _limb(
            m,
            [base, elbow, mid, end],
            [size, size * 0.68, 0.062, 0.019],
            (9, 6, 5)[m.lod],
        )
        for j in range(6):
            start = [elbow, mid, end][j // 2]
            if j % 2 and j >= 3:
                start = add(start, ray(phase, 0.06, -0.05))
            ang = phase + (-1 if j % 2 else 1) * r.uniform(0.6, 1.78)
            tip = add(
                start, ray(ang, r.uniform(0.76, 1.1), r.uniform(-0.39, 1.14) + t * 0.57)
            )
            if m.lod < 2:
                m.cyl("wood", start, tip, 0.034, 5, 0.009)
            for k in range(5):
                head = ang + k * TAU / 5
                leaf = add(
                    tip, ray(head, r.uniform(0.21, 0.62), r.uniform(-0.32, 0.66))
                )
                if not m.lod:
                    m.cyl("trim", tip, leaf, 0.011, 4, 0.003)
                _crown(m, leaf, head, 0.89 + 0.63 * t + r.uniform(-0.42, 0.35))


def _bark(m):
    profile = [
        (-0.10, 0.77),
        (0.24, 0.581),
        (0.79, 0.48),
        (1.39, 0.435),
        (2.17, 0.442),
        (2.66, 0.475),
        (3.38, 0.417),
        (4.25, 0.33),
        (5.51, 0.276),
        (7.91, 0.102),
    ]
    n = (48, 18, 10)[m.lod]
    rings = []
    for i, (z, r) in enumerate(profile):
        x = 0.18 * math.sin(0.89 * z) - 0.051 * max(0, z - 2.32)
        y = 0.065 * math.sin(0.97 * z) + 0.026 * z
        for j in range(n):
            a = j * TAU / n + 0.068 * math.sin(z + j * 0.42) + z * 0.063
            radius = r * (
                1
                + 0.078 * math.sin(j * 1.22)
                + 0.066 * math.cos(13 * a - z)
                + 0.027 * math.cos(8 * a + z)
            )
            rings.append(add((x, y, z), ray(a, radius, 0)))
        if i:
            for k in range(n):
                p = (i - 1) * n + k
                q = (i - 1) * n + (k + 1) % n
                m.poly(
                    "dark" if k % 7 == 1 else "wood",
                    [rings[p], rings[q], rings[q + n], rings[p + n]],
                    [(0, 1, 2), (2, 3, 0)],
                )


def elm(seed, lod):
    """返回巷口榆树，米制，层级 0 到 2。"""
    m = Mesh(seeded(seed, "elm"), lod)
    main = [
        (0, 0, 0),
        (0.13, -0.05, 0.76),
        (0.19, 0.04, 2.22),
        (-0.08, 0.12, 4.94),
        (-0.43, 0.2, 8.2),
    ]
    _bark(m)
    for k in range((19, 9, 6)[lod]):
        a = TAU * k / (19, 9, 6)[lod]
        b = ray(a, m.rng.uniform(0.89, 1.61), 0.043)
        _limb(
            m,
            [b, ray(a + 0.22, 0.41, 0.29), add(main[1], ray(a, 0.33, 0.61))],
            [0.042, 0.165, 0.061],
            6,
        )
    _canopy(m)
    return m


def orchard(seed, lod):
    """低矮院墙上的绿篱和攀援枝叶。"""
    m = Mesh(seeded(seed, "hedge"), lod)
    r = m.rng
    m.box("stone", (0, 0, 0.709), (4.88, 0.4, 1.441), 0.027)
    for i in range(5):
        m.box(
            "curb",
            (i * 0.98 - 1.96, 0, 1.473 + r.uniform(-0.012, 0.012)),
            (0.969, 0.483, 0.129),
            0.018,
        )
    for i in range((26, 11, 6)[lod]):
        x = r.uniform(-2.24, 2.24)
        y = r.uniform(-0.31, 0.31)
        z = r.uniform(1.6, 2.45)
        if not lod:
            m.cyl("wood", (x - 0.24, 0, 1.31), (x, y, z), 0.027, 5, 0.009)
        m.ball(r.choice(("oakshade", "oakleaf")), (x, y, z), (0.85, 0.83, 0.83), 5, 3)
        for j in range((95, 17, 6)[lod]):
            a = r.random() * TAU
            pos = add((x, y, z), ray(a, r.uniform(0.26, 0.55), r.uniform(-0.49, 0.49)))
            q = r.uniform(0.072, 0.17) * (1, 1.44, 2)[lod]
            m.face(
                r.choice(COLORS[:3]),
                [
                    add(pos, ray(a, q, 0.06)),
                    add(pos, ray(a + 2.1, q, 0.14)),
                    add(pos, ray(a + 4.19, q, -0.06)),
                ],
            )
    return m


def shed(seed, lod):
    """西侧院落的窄进深木工作棚，卷帘与工具架朝巷内。"""
    m = Mesh(seeded(seed, "shed"), lod)
    m.box("stone", (0, 0, 0.26), (5.81, 3.67, 0.53), 0.022)
    m.box("cream", (0, -0.39, 2.01), (5.71, 2.76, 3.48), 0.014)
    for i in range(5):
        x = (i - 2) * 1.38
        for y in (-1.76, 1.11, 1.82):
            m.box("dark", (x, y, 2.1), (0.177, 0.18, 4.1), 0.011)
            if y > 1.4:
                m.beam("wood", (x, y, 3.06), (x, -0.17, 4.16), 0.16)
        if i < 4:
            m.beam("trim", (x + 0.1, 1.12, 2.76), (x + 0.94, 1.12, 3.58), 0.13)
            m.box("wood", (x + 0.69, 1.15, 1.38), (1.2, 0.113, 1.96))
            for j in (0.68, 2.08):
                m.box("dark", (x + 0.69, 1.25, j), (1.32, 0.124, 0.11))
            if lod == 0:
                for j in range(7):
                    m.box("trim", (x + 0.19 + j / 6, 1.21, 1.41), (0.016, 0.02, 1.83))
    for s in (-1, 1):
        xx = s * 2.86
        m.poly(
            "cream",
            [(xx, -1.9, 3.72), (xx, 1.9, 3.72), (xx, 0, 5.94)],
            [(0, 1, 2) if s > 0 else (0, 2, 1)],
        )
        m.box("dark", (xx, 0, 3.74), (0.176, 4.13, 0.22), 0.012)
        m.box("wood", (xx, 0, 4.78), (0.16, 0.157, 2.18), 0.011)
        for side in (-1, 1):
            m.beam("dark", (xx, side * 2.05, 3.7), (xx, 0, 5.98), 0.172)
            m.beam("wood", (xx, side * 1.12, 3.76), (xx, 0, 4.88), 0.109)
        m.box("dark", (0, s * 1.88, 3.78), (6.08, 0.218, 0.29), 0.011)
        m.box(
            "slate", (0, 1.028 * s, 4.88), (6.4, 3.04, 0.171), 0.025, (-s * 0.79, 0, 0)
        )
        if lod == 0:
            for j in range(11):
                m.box(
                    "tile",
                    (0, s * (0.14 + j * 0.195), 5.878 - j * 0.196),
                    (6.41, 0.086, 0.071),
                    0.011,
                )
    m.box("dark", (0, 0, 5.99), (6.52, 0.28, 0.28))
    return m


def garden_wall(seed, lod):
    """用带压顶的灰泥墙连接作坊和小院。"""
    m = Mesh(seeded(seed, "garden_wall"), lod)
    m.box("stone", (0, 0, 0.369), (4.92, 0.366, 0.78), 0.022)
    m.box("cream", (0, 0, 1.82), (4.91, 0.29, 2.18), 0.011)
    for x in (-2.31, 2.31):
        m.box("stone", (x, 0, 1.49), (0.286, 0.48, 3.04), 0.019)
        m.box("slate", (x, 0, 3.07), (0.351, 0.56, 0.14), 0.019)
    for side in (-1, 1):
        m.box(
            "slate",
            (0, 0.127 * side, 2.99),
            (4.91, 0.365, 0.09),
            0.011,
            (-side * 0.51, 0, 0),
        )
    if lod == 0:
        for k in range(19):
            m.box("tile", ((k - 9) * 0.254, 0, 3.101), (0.245, 0.161, 0.108), 0.017)
    return m
