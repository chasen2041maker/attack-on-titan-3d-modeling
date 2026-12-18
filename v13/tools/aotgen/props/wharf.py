"""河港小件。使用错层堆放、绳结、凹袋口、钉头和货签区别存货。"""

from math import cos, sin, tau, pi
from .craft import line, shift, rings, hoop


def crate(m, b):
    w, d, h = (0.62, 0.475, 0.46) if b else (0.77, 0.535, 0.535)
    tone = "trim" if b else "wood"
    m.box(
        "dark" if not m.lod else tone, (0, 0, h / 2), (w - 0.038, d - 0.035, h - 0.01)
    )
    if m.lod == 2:
        return
    for s in (-1, 1):
        if not m.lod:
            for i in range(5):
                z = h * (i + 0.5) / 5
                m.box(
                    "wood" if i == 2 else "trim",
                    (0, s * d * 0.5, z),
                    (w, 0.036, h / 5 - 0.005),
                )
                m.box("wood", (s * w * 0.5, 0, z), (0.036, d - 0.036, h / 5 - 0.005))
            for i in range(3):
                m.box(tone, (0, (i - 1) * d / 3, h + 0.01), (w, d / 3 - 0.004, 0.029))
        for side in (-1, 1):
            u = w / 2 - 0.046
            m.box(tone, (u * side, s * (d / 2 + 0.023), h / 2), (0.087, 0.038, h))
            if not m.lod:
                for z in (0.04, h - 0.04):
                    m.cyl(
                        "iron",
                        (u * side, s * (d / 2 + 0.04), z),
                        (u * side, s * (d / 2 + 0.048), z),
                        0.008,
                        6,
                    )
        slope = -1 if b else 1
        m.beam(
            tone,
            (-w * 0.36, s * (d / 2 + 0.03), h * (0.5 + slope * 0.39)),
            (w * 0.36, s * (d / 2 + 0.03), h * (0.5 - slope * 0.39)),
            0.065,
            0.031,
        )
    if not m.lod:
        m.box(
            "chalk2",
            (0.12, d / 2 + 0.02, h * 0.75),
            (0.12, 0.009, 0.073),
            rot=(0, -0.12, 0),
        )


def crates(m, b):
    for i in range(3):
        start = len(m.verts)
        crate(m, b)
        shift(
            m,
            start,
            (
                (i - 1) * 0.86 if i < 2 else -0.079,
                0.01 * i,
                (0.484 if b else 0.559) if i == 2 else 0,
            ),
            (0, 0, (0.035, -0.06, 0.17)[i]),
        )


def chest(m, b, trunk=False):
    w, d, h = (0.98, 0.505, 0.48) if b else (0.821, 0.437, 0.39)
    mat = ("shutter_green" if b else "dark") if trunk else "wood"
    metal = "brass" if trunk else "iron"
    m.box(mat, (0, 0, h / 2), (w, d, h), 0.033)
    if trunk:
        points = [
            (d * 0.51 * cos(i * pi / 8), h + 0.122 * sin(i * pi / 8)) for i in range(9)
        ]
        start = len(m.verts)
        m.panel(mat, points, -w / 2, w / 2)
        shift(m, start, (0, 0, 0), (0, 0, pi / 2))
    else:
        m.box("trim", (0, 0, h + 0.045), (w + 0.035, d + 0.04, 0.09), 0.017)
    for s in (-1, 1):
        for y in (-d / 2, d / 2):
            m.box(metal, (s * w * 0.38, y, h * 0.52), (0.046, 0.025, h))
            if not m.lod:
                for z in (0.06, h - 0.04):
                    m.ball(
                        "brass",
                        (s * w * 0.38, y * 1.03, z),
                        (0.017, 0.017, 0.017),
                        6,
                        3,
                    )
        if not m.lod and trunk:
            line(
                m,
                metal,
                [
                    (
                        s * w * 0.38,
                        d * 0.51 * cos(i * pi / 8),
                        h + 0.123 * sin(i * pi / 8),
                    )
                    for i in range(9)
                ],
                0.017,
            )
    if m.lod < 2:
        m.box(metal, (0, d / 2 + 0.018, h - 0.062), (0.108, 0.021, 0.179))
        hoop(m, "iron", (0, d / 2 + 0.06, h - 0.105), 0.04, 0.014, 0.016, axis=1)


def sack(m, b):
    h, r = (0.62, 0.229) if b else (0.74, 0.247)
    count = (18, 8, 6)[m.lod]
    sections = [
        (0, 0.72),
        (0.09, 0.968),
        (0.39, 1),
        (0.75, 0.86),
        (0.88, 0.245),
        (0.94, 0.22),
        (1, 0.38),
    ]
    if m.lod:
        sections = [sections[i] for i in (0, 2, 3, 4, 6)]
    rows = []
    for z, k in sections:
        row = []
        for i in range(count):
            a = tau * i / count
            q = r * k * (1 + (0.035 + 0.061 * z**3) * cos(6 * a + z * 2))
            row.append(
                (
                    q * cos(a) + 0.072 * z * z,
                    q * 0.80 * sin(a),
                    h * z + 0.012 * z * sin(a * 3),
                )
            )
        rows.append(row)
    rings(m, "linen" if b else "chalk2", rows)
    if m.lod < 2:
        hoop(m, "trim", (0.061, 0, h * 0.905), 0.066, 0.023, 0.021)
    if not m.lod:
        line(
            m,
            "trim",
            [
                (0.06, 0.05, h * 0.9),
                (0.10, 0.084, h * 0.88),
                (0.136, 0.159, h * 0.75),
                (0.125, 0.191, h * 0.59),
            ],
            0.005,
        )
        m.box(
            "linen2" if b else "fabric",
            (0.05, r * 0.766, h * 0.53),
            (0.126, 0.014, 0.118),
            rot=(-0.1, 0.31, 0),
        )


def sacks(m, b):
    for i, (x, y) in enumerate(((-0.26, 0.13), (0.26, 0.082), (0.03, -0.335))):
        start = len(m.verts)
        sack(m, b if i != 1 else not b)
        shift(m, start, (x, y, 0), (0, 0, (-0.26, 0.46, 0.81)[i]))


def bale(m, b):
    w, d, h = (0.90, 0.515, 0.58) if b else (1.1, 0.63, 0.68)
    for i in range(3):
        m.box(
            "linen2" if b and i == 1 else "linen",
            (0, 0, h * (i + 0.5) / 3),
            (w - 0.01 * i, d - 0.012 * i, h / 3),
            0.044,
            rot=(0, 0, 0.014 * i),
        )
    for s in (-1, 1):
        m.box("trim", (s * w * 0.32, 0, h / 2), (0.026, d + 0.033, h + 0.023))
        if not m.lod:
            m.box("wood", (0, s * d * 0.28, h / 2), (w + 0.025, 0.034, h + 0.027))
            m.ball(
                "sign", (s * w * 0.32, d * 0.52, h * 0.53), (0.064, 0.045, 0.069), 6, 3
            )


def rope(m, b):
    count = (87, 30, 11)[m.lod]
    turns = (5.1, 3, 2)[m.lod]
    pts = []
    for i in range(count + 1):
        t = i / count
        a = t * tau * turns
        r = 0.112 + (0.210 if b else 0.151) * t
        pts.append((r * cos(a), r * sin(a), 0.021 + 0.008 * cos(3 * a)))
    x, y, z = pts[-1]
    pts.extend([(x - 0.12, y + 0.17, 0.029), (x - 0.28, y + 0.22, 0.018)])
    line(m, "trim" if b else "sign", pts, (0.017, 0.031, 0.052)[m.lod])


def net(m, b):
    w = 1.37 if b else 1.84
    h = 1.42 if b else 1.13

    def pt(u, v):
        return (
            w * u,
            0.061 * cos(tau * (u + v / 2)),
            v * h - 0.226 * sin(u * pi) + 0.032 * cos(tau * u),
        )

    n = (13, 7, 4)[m.lod]
    for i in range(n + 1):
        line(m, "trim", [pt(i / n, j / n) for j in range(n + 1)], 0.004)
        line(m, "wood", [pt(j / n, i / n) for j in range(n + 1)], 0.004)
    if not m.lod:
        for i in range(8):
            m.ball("sign", pt(i / 7, 1), (0.093, 0.052, 0.065), 6, 3)


def ladder(m, b):
    width = 0.426 if b else 0.53
    height = 2.68 if b else 3.47
    for s in (-1, 1):
        m.beam("wood", (width * 0.5 * s, 0.52, 0), (width * 0.41 * s, 0, height), 0.069)
    n = 10 if b else 13
    for i in range(1, n):
        t = i / n
        m.box(
            "trim",
            (0, 0.52 * (1 - t), height * t),
            (width * (1 - 0.18 * t), 0.065, 0.049),
        )


def anchor(m, b):
    h = 1.0 if b else 0.77
    m.cyl("iron", (0, 0, 0.09), (0, 0, h), 0.056, 8, 0.037)
    m.cyl("wood", (-0.36, 0, h - 0.102), (0.36, 0, h - 0.102), 0.043)
    hoop(m, "iron", (0, 0, h + 0.066), 0.092, 0.022, 0.026, axis=1)
    for s in (-1, 1):
        path = [
            (0, 0, 0.102),
            (0.14 * s, 0, 0.156),
            (0.246 * s, 0, 0.24),
            (0.31 * s, 0, 0.36),
        ]
        line(m, "iron", path, 0.037)
        m.panel(
            "iron",
            [(0.203 * s, 0.32), (0.326 * s, 0.52), (0.372 * s, 0.269)],
            -0.037,
            0.037,
        )


BUILDERS = {
    "crate": crate,
    "crates": crates,
    "chest": chest,
    "trunk": lambda m, b: chest(m, b, True),
    "sack": sack,
    "sacks": sacks,
    "bale": bale,
    "rope": rope,
    "net": net,
    "ladder": ladder,
    "anchor": anchor,
}
