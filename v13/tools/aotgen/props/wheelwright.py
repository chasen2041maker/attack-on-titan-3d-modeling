"""轮匠铺的货运道具。车架纵向沿 Y，车轮轴向沿 X，空车辕朝前。"""

from math import cos, sin, tau, pi
from .craft import hoop, line, cloth
from .wharf import crate
from .craft import shift


def rim(m, b, p, r, spokes=12):
    x, y, z = p
    n = (24, 12, 8)[m.lod]
    if m.lod == 2:
        m.cyl("dark", (x - 0.041, y, z), (x + 0.041, y, z), r, 8)
        return
    hoop(m, "wood" if b else "trim", p, r - 0.009, 0.055, 0.066, axis=0, n=n)
    if not m.lod:
        hoop(m, "iron", p, r, 0.014, 0.071, axis=0, n=n)
    m.cyl("trim", (x - 0.093, y, z), (x + 0.093, y, z), r * 0.19, n // 2)
    m.cyl("iron", (x - 0.11, y, z), (x + 0.11, y, z), r * 0.132, n // 2)
    count = spokes if not m.lod else 6
    for i in range(count):
        a = i * tau / count + 0.195
        outer = (x, y + (r - 0.041) * cos(a), z + (r - 0.041) * sin(a))
        inner = (x, y + r * 0.187 * cos(a), z + r * 0.187 * sin(a))
        m.cyl(
            "trim" if b else "sign", inner, outer, 0.019, 6 if not m.lod else 4, 0.014
        )


def wheel(m, b):
    r = 0.49 if b else 0.418
    rim(m, b, (0, 0, r), r, 14 if b else 12)


def _carriage(m, b, w, d, h, depth):
    wood = "shutter_green" if b else "trim"
    m.box("wood", (0, 0, h), (w, d, 0.078), 0.012)
    rows = 3 if not m.lod else 1
    for s in (-1, 1):
        for i in range(rows):
            z = h + (i + 0.5) * depth / rows
            m.box(wood, (s * (w / 2 - 0.015), 0, z), (0.039, d, depth / rows - 0.012))
            m.box(
                wood,
                (0, s * (d / 2 - 0.02), z),
                (w - 0.071, 0.039, depth / rows - 0.012),
            )
        m.box("dark", (s * w * 0.343, 0, h - 0.068), (0.081, d + 0.155, 0.09))
        if m.lod == 2:
            continue
        for t in (-0.431, 0, 0.431):
            m.box(
                "wood",
                (s * (w / 2 + 0.025), d * t, h + depth * 0.477),
                (0.052, 0.068, depth + 0.16),
            )
            if not m.lod:
                m.cyl(
                    "iron",
                    (s * w * 0.5, d * t, h + depth * 0.83),
                    (s * (w * 0.5 + 0.061), d * t, h + depth * 0.83),
                    0.013,
                    7,
                )
    if not m.lod:
        for i in range(4):
            x = (i - 1.5) * w * 0.23
            m.box("iron", (x, -d / 2 - 0.014, h + 0.087), (0.042, 0.021, 0.167))
            m.cyl(
                "iron",
                (x - 0.034, -d / 2 - 0.031, h + 0.045),
                (x + 0.034, -d / 2 - 0.031, h + 0.045),
                0.02,
                7,
            )


def _canvas(m, h, d, w):
    def top(u, v):
        a = pi * u
        wave = sin(v * pi * 4) ** 2
        return (
            (w * 0.488 - 0.015 * wave) * cos(a),
            d * (v - 0.5),
            h + 0.376 + (0.641 - 0.04 * wave) * sin(a),
        )

    cols = (14, 8, 5)[m.lod]
    cloth(m, cols, (16, 8, 2)[m.lod], top, "linen")
    if not m.lod:
        for i in range(5):
            line(m, "trim", [top(k / cols, i / 4) for k in range(cols + 1)], 0.021)
        for u in (0, 1):
            for v in (0.125, 0.375, 0.625, 0.875):
                x, y, z = top(u, v)
                line(
                    m,
                    "trim",
                    [(x, y, z), (x * 1.17, y, z - 0.146), (x * 1.06, y, z - 0.39)],
                    0.006,
                )
        for v in (0, 1):
            cloth(
                m,
                cols,
                2,
                lambda u, t: (top(u, v)[0], top(u, v)[1], top(u, v)[2] - 0.094 * t),
                "linen2",
            )


def _freight(m, w, h):
    for i in range(3):
        start = len(m.verts)
        if i == 2:
            crate(m, True)
        else:
            m.box("trim", (0, 0, 0.28), (0.747, 0.521, 0.56), 0.014)
            for side in (-1, 1):
                m.box("wood", (0.32 * side, 0, 0.28), (0.067, 0.572, 0.567))
                m.beam(
                    "wood",
                    (-0.273, 0.274 * side, 0.03),
                    (0.273, 0.274 * side, 0.527),
                    0.065,
                    0.027,
                )
        shift(
            m,
            start,
            (
                -0.105 if i == 1 else 0.09,
                0.44 if i == 1 else -0.34,
                h + 0.04 + (0.559 if i == 2 else 0),
            ),
            (0, 0, 0.03 * i),
        )
    if not m.lod:
        for x in (-0.22, 0.22):
            line(
                m,
                "sign",
                [
                    (x, -1.083, h + 0.37),
                    (x, -0.564, h + 1.101),
                    (x, -0.203, h + 1.107),
                    (x, 0.694, h + 0.619),
                    (x, 1.096, h + 0.344),
                ],
                0.014,
            )


def wagon(m, b):
    w, d, h = 1.171, 2.22, 0.96
    for s in (-1, 1):
        y = s * 0.762
        r = 0.433 + 0.048 * (s < 0)
        m.cyl("iron", (-0.81, y, r), (0.81, y, r), 0.039, 9)
        for t in (-1, 1):
            rim(m, b, (t * 0.706, y, r), r)
            if not m.lod:
                m.box(
                    "wood",
                    (t * w * 0.357, y, (r + h) / 2 - 0.03),
                    (0.114, 0.197, h - r - 0.084),
                    0.011,
                )
                m.beam(
                    "iron",
                    (t * w * 0.36, y, r),
                    (t * w * 0.36, y - s * 0.365, h - 0.025),
                    0.038,
                )
    _carriage(m, b, w, d, h, 0.438)
    for s in (-1, 1):
        m.beam(
            "wood",
            (s * 0.34, 0.86, h - 0.093),
            (s * 0.47, 3.165, h - 0.288),
            0.073,
            0.079,
            0.007,
        )
        if not m.lod:
            m.cyl(
                "iron",
                (s * 0.464, 3.065, h - 0.28),
                (s * 0.476, 3.19, h - 0.291),
                0.052,
                8,
            )
    m.box("wood", (0, 1.21, h - 0.141), (1.12, 0.077, 0.067))
    if b:
        _canvas(m, h, d, w)
    else:
        _freight(m, w, h)


def handcart(m, b):
    h = 0.661 if b else 0.62
    r = h * 0.648
    _carriage(m, b, 0.758, 1.104, h, 0.346)
    m.cyl("iron", (-0.61, 0, r), (0.61, 0, r), 0.033, 8)
    for s in (-1, 1):
        rim(m, b, (s * 0.485, 0, r), r, 10)
        m.beam("wood", (s * 0.29, 0.35, h - 0.1), (s * 0.355, 1.53, h + 0.138), 0.047)
        m.box("dark", (s * 0.24, 0.31, h * 0.47), (0.054, 0.084, h * 0.94))
        m.box("wood", (s * 0.251, 0, (r + h) / 2), (0.082, 0.096, h - r))
        if not m.lod:
            m.cyl(
                "dark",
                (s * 0.355, 1.53, h + 0.138),
                (s * 0.362, 1.695, h + 0.167),
                0.031,
                8,
            )
    if b:
        for y in (-0.234, 0.105, 0.285):
            m.ball(
                "linen",
                (0.068, y, h + 0.204),
                (0.55, 0.336, 0.421),
                9 if not m.lod else 5,
                5 if not m.lod else 3,
            )


def wheelbarrow(m, b):
    rim(m, b, (0, -0.61, 0.272), 0.272, 9)
    m.cyl("iron", (-0.24, -0.61, 0.272), (0.24, -0.61, 0.272), 0.029, 8)
    for s in (-1, 1):
        m.beam("wood", (s * 0.156, -0.715, 0.224), (s * 0.271, 1.13, 0.723), 0.062)
        m.beam("wood", (s * 0.21, 0.469, 0.55), (s * 0.265, 0.594, 0.01), 0.06)
    m.box("wood", (0, 0.009, 0.455), (0.617, 0.91, 0.071))
    for s in (-1, 1):
        m.box(
            "trim" if b else "wood",
            (s * 0.3, 0, 0.602),
            (0.045, 0.951, 0.316),
            rot=(0, s * 0.179, 0),
        )
        m.box("sign", (0, s * 0.467, 0.602), (0.598, 0.038, 0.316))
    if b and m.lod < 2:
        for i in range(7):
            m.ball(
                "stone" if i % 2 else "quay",
                (m.rng.uniform(-0.11, 0.11), m.rng.uniform(-0.34, 0.34), 0.736),
                (0.23, 0.201, 0.168),
                7,
                3,
            )


def sled(m, b):
    w, d = (0.953, 1.648) if b else (0.773, 1.236)
    for s in (-1, 1):
        x = s * w * 0.403
        m.beam("dark", (x, -d * 0.52, 0.045), (x, d * 0.503, 0.045), 0.088)
        m.beam("wood", (x, d * 0.467, 0.045), (x, d * 0.639, 0.28), 0.085)
        for y in (-0.37, 0.37):
            m.box("wood", (x, d * y, 0.148), (0.087, 0.116, 0.207))
    count = 7 if not m.lod else 3
    for i in range(count):
        m.box(
            "trim",
            (0, d * ((i + 0.5) / count - 0.5), 0.28),
            (w, d / count - 0.021, 0.044),
        )
    line(
        m,
        "trim",
        [
            (-w * 0.403, d * 0.595, 0.262),
            (0, d * 0.79, 0.201),
            (w * 0.403, d * 0.595, 0.262),
        ],
        0.019,
    )


BUILDERS = {
    "wagon": wagon,
    "handcart": handcart,
    "wheelbarrow": wheelbarrow,
    "wheel": wheel,
    "sled": sled,
}
