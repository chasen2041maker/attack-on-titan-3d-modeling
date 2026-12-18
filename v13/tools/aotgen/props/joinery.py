"""木作、钉合框架与铁匠打制的配件。"""

from math import cos, sin, tau
from .craft import hoop, line, vessel, shift
from .wheelwright import rim


def _feet(m, w, d, h, wood):
    for s in (-1, 1):
        x = (w / 2 - 0.108) * s
        for q in (-1, 1):
            m.beam(
                wood,
                (x + 0.04 * s, q * d * 0.438, 0.009),
                (x, q * d * 0.321, h - 0.043),
                0.079,
                0.083,
                0.008,
            )
        if m.lod < 2:
            m.box("wood", (x, 0, h * 0.379), (0.056, d * 0.86, 0.059))
    if m.lod < 2:
        m.box("trim", (0, 0, h * 0.382), (w - 0.155, 0.061, 0.066))


def bench(m, b):
    w = 1.81 if b else 1.477
    _feet(m, w, 0.393, 0.467, "wood")
    for s in (-1, 1):
        m.box("trim", (0, s * 0.097, 0.428), (w, 0.188, 0.079), 0.008)
        if b:
            m.beam(
                "wood",
                (s * (w / 2 - 0.106), -0.152, 0.389),
                (s * (w / 2 - 0.106), -0.227, 0.937),
                0.061,
            )
            m.box(
                "shutter_green",
                (0, -0.193 + s * 0.008, 0.758 + s * 0.094),
                (w, 0.053, 0.176),
                0.009,
                (0.112, 0, 0),
            )
        if not m.lod:
            for t in (-1, 1):
                x = t * (w / 2 - 0.106)
                m.cyl("iron", (x, s * 0.117, 0.45), (x, s * 0.117, 0.471), 0.009, 6)


def table(m, b):
    w = 1.812 if b else 1.458
    d = 0.913 if b else 0.796
    _feet(m, w, d, 0.85, "shutter_blue" if b else "wood")
    count = 5 if m.lod < 2 else 1
    for i in range(count):
        m.box(
            "trim",
            (0, d * ((i + 0.5) / count - 0.5), 0.818),
            (w, d / count - 0.006, 0.064),
            0.007,
        )
    for s in (-1, 1):
        m.box("wood", (0, s * d * 0.335, 0.734), (w - 0.137, 0.068, 0.14), 0.006)
        if not m.lod:
            m.beam("dark", (s * w * 0.194, 0, 0.79), (s * w * 0.414, 0, 0.334), 0.047)


def stool(m, b):
    r, h = (0.224, 0.548) if b else (0.182, 0.373)
    vessel(
        m,
        "sign",
        (0, 0, h - 0.055),
        [(0, r * 0.89), (0.009, r), (0.049, r), (0.055, r * 0.907)],
    )
    for i in range(3):
        a = i * tau / 3
        m.cyl(
            "wood",
            (r * cos(a), r * sin(a), 0.005),
            (r * 0.66 * cos(a), r * 0.66 * sin(a), h - 0.028),
            0.029,
            8,
            0.038,
        )
        if not m.lod:
            m.cyl(
                "dark",
                (r * 0.66 * cos(a), r * 0.66 * sin(a), h - 0.02),
                (r * 0.66 * cos(a), r * 0.66 * sin(a), h + 0.002),
                0.019,
                8,
            )


def trough(m, b):
    w = 1.948 if b else 1.63
    for s in (-1, 1):
        x = s * (w * 0.5 - 0.161)
        for q in (-1, 1):
            m.beam("wood", (x, q * 0.35, 0.014), (x, -q * 0.26, 0.697), 0.074)
        m.box(
            "trim", (0, s * 0.201, 0.553), (w, 0.054, 0.378), 0.008, (-s * 0.38, 0, 0)
        )
        start = len(m.verts)
        m.panel(
            "wood",
            [(-0.138, 0.363), (0.138, 0.363), (0.294, 0.724), (-0.294, 0.724)],
            -0.028,
            0.028,
        )
        shift(m, start, (s * (w / 2 - 0.034), 0, 0), (0, 0, tau / 4))
    m.box("dark", (0, 0, 0.371), (w, 0.259, 0.045))
    m.box("leaf2" if b else "bread", (0, 0, 0.576), (w - 0.143, 0.361, 0.127))
    if not m.lod:
        for i in range(59):
            x, y = m.rng.uniform(-w * 0.43, w * 0.43), m.rng.uniform(-0.146, 0.146)
            m.cyl(
                "leaf2" if i % 3 else "bread",
                (x, y, 0.62),
                (x + 0.076, y + 0.032, m.rng.uniform(0.666, 0.75)),
                0.005,
                4,
            )


def water_tub(m, b):
    w, d, h = (1.726, 0.787, 0.57) if b else (1.312, 0.675, 0.473)
    m.box("quay", (0, 0, 0.074), (w, d, 0.148), 0.029)
    for s in (-1, 1):
        m.box(
            "stone", (s * (w / 2 - 0.061), 0, h * 0.519), (0.122, d, h * 0.961), 0.017
        )
        m.box(
            "stone",
            (0, s * (d / 2 - 0.058), h * 0.519),
            (w - 0.232, 0.116, h * 0.961),
            0.016,
        )
        if not m.lod:
            m.box(
                "quay",
                (0, s * (d / 2 - 0.04), h * 0.84),
                (w + 0.018, 0.11, 0.067),
                0.012,
            )
    m.box("water", (0, 0, h * 0.796), (w - 0.227, d - 0.224, 0.032), 0.005)
    if b:
        m.box("stone", (0, -d * 0.39, 0.543), (0.371, 0.235, 1.086), 0.021)
        m.box("curb", (0, -d * 0.39, 1.135), (0.421, 0.28, 0.109), 0.022)
        m.cyl("brass", (0, -d * 0.39, 0.92), (0, -0.036, 0.92), 0.037, 10)
        m.cyl("brass", (0, -0.061, 0.92), (0, -0.061, 0.849), 0.033, 10)


def scale(m, b):
    beam = 0.56 if b else 0.455
    key = "brass" if b else "iron"
    m.box("wood", (0, 0, 0.037), (0.412, 0.238, 0.074), 0.009)
    m.cyl(key, (0, 0, 0.07), (0, 0, 0.619), 0.031, 9, 0.015)
    m.ball("brass", (0, 0, 0.619), (0.063, 0.063, 0.058))
    m.beam("iron", (-beam / 2, 0, 0.542), (beam / 2, 0, 0.603), 0.02)
    for s in (-1, 1):
        x, t = s * beam / 2, 0.242 + s * 0.029
        vessel(
            m,
            key,
            (x, 0, t),
            [
                (0, 0.064),
                (0.034, 0.121),
                (0.043, 0.125),
                (0.043, 0.116),
                (0.007, 0.052),
            ],
        )
        for i in range(3):
            a = i * tau / 3
            m.cyl(
                "iron",
                (x + 0.116 * cos(a), 0.116 * sin(a), t + 0.036),
                (x, 0, t + 0.329),
                0.003,
                4,
            )


def coop(m, b):
    w, d, h = (1.101, 0.714, 0.678) if b else (0.868, 0.611, 0.559)
    for z in (0.037, h - 0.021):
        m.box("wood", (0, 0, z), (w, d, 0.057), 0.009)
    for s in (-1, 1):
        for q in (-1, 1):
            m.box(
                "wood",
                (s * (w / 2 - 0.035), q * (d / 2 - 0.035), h / 2),
                (0.063, 0.064, h),
            )
        n = (12, 7, 3)[m.lod]
        for i in range(n):
            x = w * ((i + 1) / (n + 1) - 0.5)
            m.cyl(
                "trim",
                (x, s * d * 0.463, 0.039),
                (x, s * d * 0.463, h),
                0.012 if not m.lod else 0.019,
                6,
            )
        for i in range(n // 2):
            y = d * ((i + 1) / (n // 2 + 1) - 0.5)
            m.cyl("trim", (s * w * 0.479, y, 0.039), (s * w * 0.479, y, h), 0.013, 6)
        if not m.lod:
            m.box("dark", (0, s * d * 0.466, h * 0.343), (w - 0.044, 0.041, 0.036))
            m.box(
                "trim", (s * w * 0.195, d * 0.501, h * 0.5), (0.029, 0.026, h - 0.089)
            )
    if b:
        hoop(m, "iron", (0, 0, h + 0.086), 0.133, 0.021, 0.023, axis=1)
    if not m.lod:
        m.box("wood", (0, d * 0.501, h * 0.730), (w * 0.416, 0.033, 0.038))


def saw_horse(m, b):
    w = 1.507 if b else 1.167
    for x in (-w * 0.437, w * 0.437):
        for s in (-1, 1):
            m.beam(
                "wood",
                (x + s * 0.041, 0.372 * s, 0.014),
                (x + s * 0.041, -s * 0.269, 1.029),
                0.082,
            )
        m.cyl("iron", (x - 0.112, 0, 0.613), (x + 0.112, 0, 0.613), 0.029, 8)
    m.box("trim", (0, 0, 0.578), (w, 0.11, 0.139))
    if b:
        m.cyl("wood", (-w * 0.558, 0, 0.816), (w * 0.533, 0, 0.816), 0.125, 12, 0.105)


def spindle(m, b):
    r = 0.316 if b else 0.252
    _feet(m, 0.73, 0.338, 0.372, "wood")
    m.box("trim", (0, 0, 0.355), (0.733, 0.284, 0.071))
    for s in (-1, 1):
        m.box("wood", (0.094, s * 0.106, 0.562), (0.064, 0.046, 0.451))
        m.box("wood", (-0.292, s * 0.079, 0.51), (0.035, 0.027, 0.249))
    start = len(m.verts)
    rim(m, b, (0, 0, 0), r)
    shift(m, start, (0.094, 0, 0.721), (0, 0, tau / 4))
    m.cyl("linen", (-0.292, -0.078, 0.601), (-0.292, 0.078, 0.601), 0.056, 9)
    line(
        m,
        "linen",
        [
            (-0.292, 0, 0.654),
            (0.09, 0, 0.721 + r),
            (0.09, 0, 0.721 - r),
            (-0.292, 0, 0.553),
        ],
        0.004,
    )
    if not m.lod:
        m.box("trim", (0, 0.076, 0.108), (0.264, 0.291, 0.045), rot=(0.222, 0, 0))
        m.beam("wood", (0.125, 0.174, 0.126), (0.073, 0.163, 0.678), 0.02)


def washboard(m, b):
    h, w = (0.842, 0.402) if b else (0.717, 0.339)
    m.box("wood", (0, 0, h / 2), (w, 0.028, h))
    for s in (-1, 1):
        m.box("trim", (s * w * 0.452, 0.023, h / 2), (0.052, 0.062, h))
    n = (17, 11, 5)[m.lod]
    for i in range(n):
        m.box(
            "iron" if b else "sign",
            (0, 0.023, h * (0.046 + 0.754 * i / n)),
            (0.9 * w, 0.042, 0.026),
        )
    shift(m, 0, (0, 0, 0), (0.238, 0, 0))


def fence(m, b, screen=False):
    w = 1.496 if b else 1.935
    h = 1.763 if screen else 0.853
    for s in (-1, 1):
        m.box("dark", (s * w * 0.486, 0, h * 0.517), (0.094, 0.104, h * 1.034))
        m.box("wood", (0, 0, h * (0.471 + s * 0.301)), (w, 0.061, 0.071))
    n = 16 if screen else 10
    if m.lod == 2:
        n = 8
    for i in range(n):
        x = w * ((i + 0.5) / n - 0.5) * 0.912
        height = h * m.rng.uniform(0.927, 1)
        tone = "sign" if screen else "shutter_green" if b else "trim"
        m.box(
            tone,
            (x, 0.06, height / 2),
            (w / n * (0.89 if screen else 0.651), 0.046, height),
            0.005,
            rot=(0, m.rng.uniform(-0.017, 0.017), 0),
        )
        if not m.lod and not screen:
            m.panel(
                tone,
                [
                    (x - w / n * 0.31, height - 0.005),
                    (x + w / n * 0.31, height - 0.005),
                    (x, height + 0.086),
                ],
                0.037,
                0.083,
            )
            for z in (0.17, 0.772):
                m.cyl("iron", (x, 0.079, z * h), (x, 0.093, z * h), 0.007, 6)
    if screen:
        for s in (-1, 1):
            m.box("trim", (w * 0.478 * s, 0, 0.064), (0.087, 0.63, 0.128))


BUILDERS = {
    "bench": bench,
    "table": table,
    "stool": stool,
    "trough": trough,
    "water_tub": water_tub,
    "scale": scale,
    "coop": coop,
    "saw_horse": saw_horse,
    "spindle": spindle,
    "washboard": washboard,
    "fence": fence,
    "screen": lambda m, b: fence(m, b, True),
}
