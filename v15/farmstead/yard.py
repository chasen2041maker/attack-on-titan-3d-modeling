"""院落用的小物件。草茎顺坡弯折，轮缘、井口和木桶皆为中空截面。"""

from math import cos, sin, tau

from .joinery import SIDES, SHUTTER, TIMBER, hoop
from .roofs import cap


def _wheel(m, x, y, r):
    z = r - 0.023
    n = (24, 16, 12)[m.lod]
    hoop(m, "wood", x, y, z, r, 0.092, 0.083, n, 0)
    if m.lod < 2:
        hoop(m, "iron", x, y, z, r + 0.012, 0.102, 0.023, n, 0)
    count = (12, 10, 6)[m.lod]
    for i in range(count):
        a = tau * i / count
        m.beam(
            "wood",
            (x, y + 0.073 * cos(a), z + 0.073 * sin(a)),
            (x, y + (r - 0.048) * cos(a), z + (r - 0.048) * sin(a)),
            0.053,
            0.062,
            0.004 if m.lod == 0 else 0,
        )
    m.cyl("trim", (x - 0.123, y, z), (x + 0.123, y, z), 0.111, n // 2)
    m.cyl("iron", (x - 0.149, y, z), (x + 0.149, y, z), 0.066, n // 2)


def cart(m, variant):
    """双轮运草车。车辕在负 Y 侧，车轮中心在货斗中部。"""
    y = 0.737
    rail = (1.413, 1.643, 1.521)[variant]
    radius = (0.649, 0.683, 0.667)[variant]
    m.cyl("trim", (-0.937, y, radius - 0.023), (0.937, y, radius - 0.023), 0.084, 8)
    for s in SIDES:
        _wheel(m, s * 0.874, y, radius)
        m.beam(
            "wood",
            (s * 0.52, -2.257, 0.059),
            (s * 0.432, 0.13, 0.749),
            0.093,
            0.101,
            0.009,
        )
        m.box("trim", (s * 0.432, 0.822, 0.746), (0.124, 2.7, 0.133), 0.01)
        for j in range(3):
            z = 0.986 + (rail - 0.986) * j / 2
            m.box(
                "wood" if j < 2 else SHUTTER[variant],
                (s * (0.59 + 0.032 * j), 0.814, z),
                (0.068, 2.678, 0.142),
                0.009,
            )
            if m.lod == 2:
                break
        for i in range(4):
            yy = 1.225 + 0.839 * (i - 2)
            m.beam(
                "trim",
                (s * 0.614, yy, 0.832),
                (s * 0.743, yy, rail + 0.213),
                0.074,
                0.085,
                0.007,
            )
            if m.lod == 0:
                m.box(
                    "iron", (s * 0.731, yy, rail + 0.144), (0.084, 0.093, 0.072), 0.002
                )
    for i in range(8 if not m.lod else 1):
        step = 0.16 if not m.lod else 1.28
        m.box(
            "wood",
            (-0.64 + step * (i + 0.5), 0.833, 0.845),
            (step - 0.006, 2.709, 0.075),
            0.007,
        )
    m.box("wood", (0, 2.157, 1.132), (1.224, 0.078, 0.477), 0.006)
    m.box("trim", (0, -0.488, 1.026), (1.312, 0.084, 0.332), 0.009)
    m.box("wood", (0, -0.493, 1.251), (1.446, 0.29, 0.113), 0.012)
    if m.lod == 2:
        m.ball("bread", (0, 0.814, 1.293), (1.262, 2.711, 1.351), 6, 4)
    for i in range(3 if m.lod < 2 else 0):
        m.ball(
            "bread",
            (0, 0.807 + 0.581 * (i - 1), 1.292),
            (1.169, 1.221, 1.09 + 0.174 * ((i + variant) % 3)),
            (9, 6, 5)[m.lod],
            (5, 4, 3)[m.lod],
        )
    if m.lod == 0:
        for i in range(493):
            x = m.rng.uniform(-0.46, 0.46)
            yy = m.rng.uniform(-0.071, 1.745)
            angle = m.rng.random() * tau
            p = (x, yy, 1.901 - x * x - 0.111 * (yy - 0.82) ** 2)
            dx, dy = cos(angle), sin(angle)
            m.face(
                m.rng.choice(("bread", "bread", "sign")),
                [
                    p,
                    (x + 0.017 * dy, yy - 0.017 * dx, p[2]),
                    (x + 0.278 * dx, yy + 0.255 * dy, p[2] + 0.095),
                ],
            )
    for yy in (0.288, 1.511):
        last = None
        for x, z in (
            (-0.704, 0.815),
            (-0.633, 1.534),
            (-0.328, 1.946),
            (0.255, 1.954),
            (0.672, 1.53),
            (0.702, 0.815),
        ):
            curr = (x, yy, z)
            if last:
                m.cyl("trim", last, curr, 0.023, 6)
            last = curr


def fence(m, variant):
    """长三米的围栏段，沿 X 拼接。"""
    for side in SIDES:
        x = side * 1.413
        z = (1.054, 0.972, 1.123)[variant] + side * 0.021
        m.box("trim", (x, 0, (z - 0.23) / 2), (0.154, 0.151, z + 0.23), 0.014)
        if m.lod < 2:
            m.cyl("wood", (x, 0, z - 0.012), (x, 0, z + 0.098), 0.086, 6, 0.019)
    for j in range(2 + (variant == 2)):
        z = 0.316 + j * (0.269 if variant == 2 else 0.492)
        m.beam(
            "wood", (-1.493, -0.092, z), (1.491, -0.092, z + 0.059), 0.129, 0.083, 0.007
        )
        if not m.lod:
            for s in SIDES:
                m.cyl(
                    "iron",
                    (s * 1.413, -0.117, z + 0.032 + s * 0.022),
                    (s * 1.413, -0.143, z + 0.032 + s * 0.022),
                    0.022,
                    7,
                )
    if variant != 2:
        k = 1 if variant else -1
        m.beam(
            "wood",
            (-k * 1.391, 0.087, 0.269),
            (k * 1.391, 0.087, 0.901),
            0.094,
            0.075,
            0.005,
        )


def _straw(m, rings, h, a, z, span, pitch):
    def point(offset, down, out):
        angle = a + offset + pitch * down
        t = (z - down) / h
        r = rings[0][1]
        for (p, r0), (q, r1) in zip(rings, rings[1:]):
            if t <= q:
                r = r0 + (r1 - r0) * (t - p) / (q - p)
                break
        return ((r + out) * cos(angle), (r + out) * sin(angle), z - down)

    key = m.rng.choice(("bread", "bread", "bread", "sign"))
    width = m.rng.uniform(0.012, 0.029)
    root = point(0, 0, -0.036)
    a1 = point(width, span * 0.435, 0.035)
    a2 = point(-width, span * 0.435, 0.035)
    end = point(0, span, m.rng.uniform(0.028, 0.112))
    m.poly(key, [root, a1, a2, end], [(0, 2, 1), (1, 2, 3)])


def haystack(m, variant):
    """绕木桩收尖的晒草堆。不同档使用相同高度和束腰位置。"""
    n = (19, 13, 9)[m.lod]
    h = (3.67, 3.172, 3.45)[variant]
    m.cyl("trim", (0, 0, -0.249), (0, 0, h + 0.356), 0.101, 8, 0.063)
    rings = [
        (-0.055, 1.049),
        (0.227, 1.295),
        (0.393, 1.32),
        (0.511, 1.301),
        (0.641, 1.222),
        (0.791, 0.887),
        (0.924, 0.47),
        (1, 0.108),
    ]
    for (a, r1), (b, r2) in zip(rings, rings[1:]):
        m.cyl("bread", (0, 0, h * a), (0, 0, h * b), r1, n, r2)
        count = (274, 38, 0)[m.lod]
        for i in range(count):
            t = m.rng.random()
            z = h * (a + t * (b - a))
            if z < 0.315:
                continue
            _straw(
                m,
                rings,
                h,
                tau * (i + m.rng.random()) / count,
                z,
                m.rng.uniform(0.213, min(0.469, z)),
                m.rng.uniform(-0.143, 0.194),
            )
    if m.lod < 2:
        for step in range(5):
            angle = tau * step / 5 + 0.131 * variant
            x, y = cos(angle), sin(angle)
            p = (0.071 * x, 0.071 * y, h + 0.078)
            for rr, t in (
                (0.524, 0.924),
                (0.945, 0.793),
                (1.361, 0.561),
                (1.387, 0.341),
            ):
                q = (rr * x, rr * y, h * t)
                m.cyl("wood", p, q, 0.028, 6)
                p = q
            m.ball("stone", p, (0.196, 0.19, 0.224), 6, 3)


def _windlass(m, variant):
    m.cyl("wood", (-1.214, 0, 1.827), (1.245, 0, 1.827), 0.114, 12)
    m.box("iron", (1.229, 0, 1.628), (0.045, 0.07, 0.439), 0.009)
    m.cyl("wood", (1.229, 0, 1.416), (1.229, 0.283, 1.416), 0.046, 8)
    z = 0.825 + variant * 0.093
    m.cyl("wood", (0, -0.133, 1.845), (0, -0.133, z + 0.46), 0.024, 6)
    hoop(m, "wood", 0, -0.133, z + 0.162, 0.214, 0.316, 0.031, 12)
    for level in (z + 0.077, z + 0.291):
        hoop(m, "iron", 0, -0.133, level, 0.226, 0.044, 0.022, 12)
    for s in SIDES:
        m.beam(
            "iron", (s * 0.213, -0.133, z + 0.262), (0, -0.133, z + 0.477), 0.026, 0.021
        )
    if not m.lod:
        for i in range(9):
            hoop(m, "sign", -0.259 + i * 0.058, 0, 1.827, 0.145, 0.046, 0.038, 12, 0)


def well(m, variant):
    """石砌圆井有井架、滑轮轴、绳索和提桶。"""
    n = (22, 16, 10)[m.lod]
    hoop(m, "quay", 0, 0, 0.302, 0.935, 1.079, 0.211, n)
    hoop(m, "stone", 0, 0, 0.867, 1.044, 0.191, 0.376, n)
    m.cyl("dark", (0, 0, 0.061), (0, 0, 0.117), 0.738, n)
    if not m.lod:
        for j in range(3):
            for i in range(13):
                angle = (i + (j % 2) * 0.5) * tau / 13
                x, y = cos(angle) * 0.924, sin(angle) * 0.924
                m.box(
                    "stone" if (i + j) % 3 else "curb",
                    (x, y, 0.143 + j * 0.249),
                    (0.101, 0.446, 0.243),
                    0.017,
                    (0, 0, angle),
                )
    for s in SIDES:
        m.box(TIMBER[variant], (s * 1.075, 0, 1.366), (0.179, 0.23, 3.127), 0.009)
        m.box("stone", (s * 1.075, 0, 0.103), (0.301, 0.338, 0.373), 0.013)
        m.beam("wood", (1.074 * s, 0, 2.269), (s * 0.482, 0, 2.894), 0.13, 0.09)
    m.box("trim", (0, 0, 2.861), (2.4, 0.158, 0.171), 0.006)
    cap(m, variant)
    if m.lod < 2:
        _windlass(m, variant)


OBJECTS = {"cart": cart, "fence": fence, "haystack": haystack, "well": well}
