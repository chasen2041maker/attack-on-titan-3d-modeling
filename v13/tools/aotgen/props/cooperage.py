"""箍桶铺。木条沿桶身起伏，顶面盖板与桶沿留阶差。"""

from math import cos, sin, tau, pi
from .craft import shift, hoop, vessel, line


def _barrel(m, b, x, y, z, r, h, detail):
    count = (24, 12, 8)[detail]
    phi = tau / count
    frac = (0.82, 0.93, 1, 0.93, 0.82)
    heights = (0, 0.20, 0.5, 0.80, 1)
    if detail == 2:
        frac, heights = (0.82, 1, 0.82), (0, 0.5, 1)
    points = [
        (x + r * f * cos(i * phi), y + r * f * sin(i * phi), z + h * t)
        for f, t in zip(frac, heights)
        for i in range(count)
    ]
    rings = len(frac)
    shades = (
        ("trim", "wood", "wood", "trim", "wood", "wood")
        if b
        else ("wood", "wood", "dark", "wood", "wood", "trim")
    )
    faces = []
    start = len(m.faces)
    for i in range(count):
        for k in range(rings - 1):
            a = k * count + i
            c = k * count + (i + 1) % count
            faces.append((a, c, c + count, a + count))
    cap = "wood" if b else "trim"
    faces.extend(
        [tuple(range((rings - 1) * count, len(points))), tuple(reversed(range(count)))]
    )
    m.poly("wood", points, faces, (0, 0, 1))
    for i in range(count):
        j = start + i * (rings - 1)
        m.keys[j : j + rings - 1] = [shades[i % len(shades)]] * (rings - 1)
    m.keys[-2:] = [cap, "dark"]
    if detail == 2:
        return
    bands = (0.04, 0.24, 0.76, 0.96) if not detail else (0.1, 0.9)
    for t in bands:
        f = min(t, 1 - t)
        width = h * (0.041 if b else 0.034)
        radius = (0.82 + f * 0.55 if f < 0.2 else 0.93 + (f - 0.2) * 0.2333) * r + 0.008
        level = z + t * h
        m.cyl(
            "iron", (x, y, level - width / 2), (x, y, level + width / 2), radius, count
        )
        if not detail:
            for i in range(0, count, 4):
                u, v = cos(phi * i), sin(phi * i)
                m.cyl(
                    "iron",
                    (x + radius * u, y + radius * v, level),
                    (x + (radius + 0.004) * u, y + (radius + 0.004) * v, level),
                    0.006,
                    6,
                )
    if not detail:
        for i in range(-2, 3):
            dx = i * r * 0.27
            half = ((r * 0.82) ** 2 - dx * dx) ** 0.5
            m.cyl(
                "dark", (x + dx, y - half, z + h), (x + dx, y + half, z + h), 0.0019, 5
            )
        m.cyl(
            "trim",
            (x + 0.11, y + 0.03, z + h),
            (x + 0.11, y + 0.03, z + h + 0.006),
            0.032,
            12,
        )
        for i in range(count):
            a, w = i * phi, (i + 1) * phi
            p, q = [
                (x + r * 0.813 * cos(t), y + r * 0.813 * sin(t), z + h + 0.01)
                for t in (a, w)
            ]
            m.beam("dark", p, q, 0.021, 0.021, 0.001)


def barrel(m, b):
    r, h = (0.265, 0.739) if b else (0.31, 0.891)
    _barrel(m, b, 0, 0, 0, r, h, m.lod)


def cask(m, b):
    r, h = (0.327, 0.89) if b else (0.396, 1.03)
    for s in (-1, 1):
        m.box("wood", (0, s * h * 0.31, 0.06), (r * 2, 0.12, 0.12))
        for q in (-1, 1):
            m.box(
                "trim",
                (q * r * 0.68, s * h * 0.31, 0.158),
                (0.13, 0.122, 0.183),
                rot=(0, -q * 0.45, 0),
            )
    start = len(m.verts)
    _barrel(m, b, 0, 0, 0, r, h, m.lod)
    shift(m, start, (0, -0.5 * h, r + 0.091), (-pi * 0.5, 0, 0))
    if not m.lod:
        p = (0, h * 0.5, r * 0.58 + 0.091)
        x, y, z = p
        m.cyl("brass", p, (0, y + 0.13, z), 0.017)
        m.cyl("brass", (0, y + 0.114, z - 0.06), (0, y + 0.114, z + 0.05), 0.016)
        m.box("iron", (0, y + 0.114, z + 0.05), (0.084, 0.025, 0.019))


def barrel_stack(m, b):
    for i, (x, y, z) in enumerate(
        ((-0.305, 0, 0), (0.305, 0.04, 0), (-0.01, 0.013, 0.51))
    ):
        start = len(m.verts)
        _barrel(m, b, 0, 0, 0, 0.30, 0.71 + i * 0.035, m.lod)
        shift(m, start, (x, y - 0.35, z + 0.30), (-pi * 0.5, 0, 0))
    for s in (-1, 1):
        m.box("wood", (s * 0.542, 0, 0.06), (0.125, 0.68, 0.11), rot=(0, -s * 0.36, 0))


def bucket(m, b):
    r = 0.172 if b else 0.205
    h = 0.31 if b else 0.36
    vessel(
        m,
        "trim" if b else "wood",
        (0, 0, 0),
        [(0, r * 0.79), (h, r), (h, r - 0.019), (0.022, r * 0.79 - 0.019)],
    )
    if m.lod == 2:
        return
    for f in (0.12, 0.88):
        hoop(m, "iron", (0, 0, h * f), r * (0.79 + 0.21 * f) + 0.006, 0.011, 0.022)
    n = 13 if not m.lod else 6
    line(
        m,
        "iron",
        [
            (
                r * 1.02 * cos(i * pi / n),
                0.062 * sin(i * pi / n),
                h * 0.88 + 1.24 * r * sin(i * pi / n),
            )
            for i in range(n + 1)
        ],
        0.006,
    )


def basket(m, b):
    r = 0.28 if b else 0.22
    h = 0.26 if b else 0.32
    vessel(
        m,
        "sign",
        (0, 0, 0),
        [(0, r * 0.68), (h * 0.51, r * 0.93), (h, r), (h, r - 0.023), (0.04, r * 0.62)],
        ratio=0.8,
    )
    if not m.lod:
        for i in range(18):
            a = i * tau / 18
            path = [
                (k * r * cos(a), k * r * 0.8 * sin(a), z * h)
                for z, k in ((0.05, 0.72), (0.5, 0.94), (1, 1))
            ]
            line(m, "trim", path, 0.007)
        for z, k in (
            (0.21, 0.806),
            (0.33, 0.87),
            (0.54, 0.95),
            (0.67, 0.98),
            (0.81, 0.99),
            (0.99, 1.03),
        ):
            vessel(
                m,
                "bread",
                (0, 0, h * z),
                [
                    (-0.007, k * r),
                    (0.007, k * r),
                    (0.007, k * r - 0.014),
                    (-0.007, k * r - 0.014),
                ],
                ratio=0.8,
                loop=True,
            )
    n = (15, 7, 3)[m.lod]
    line(
        m,
        "trim",
        [
            (r * cos(i * pi / n), 0, h * 0.96 + r * sin(i * pi / n))
            for i in range(n + 1)
        ],
        0.012,
    )


BUILDERS = {
    "barrel": barrel,
    "cask": cask,
    "barrel_stack": barrel_stack,
    "bucket": bucket,
    "basket": basket,
}
