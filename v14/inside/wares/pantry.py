"""面包房的烘焙器具、蛋糕与家常汤碗。"""

from math import cos, sin, tau, sqrt
from aotgen.props.craft import vessel, hoop, line
from .pottery import body, GLAZES


def _board(m, i):
    m.box("sign", (0, 0.031, 0.014), (0.268, 0.285, 0.028), 0.006)
    m.box("sign", (0, -0.141, 0.016), (0.068, 0.107, 0.024), 0.005)
    m.cyl("dark", (0, -0.165, 0.021), (0, -0.165, 0.029), 0.012, 9)
    n = 2 if i == 1 else 1
    for j in range(n):
        x = (j - (n - 1) / 2) * 0.125
        rx = 0.111 / n
        ry = 0.097 + i * 0.012
        rz = 0.064 - 0.008 * i
        center = 0.026 + rz
        m.ball(
            "bread",
            (x, 0.03, center),
            (2 * rx, 2 * ry, 2 * rz),
            9 if m.lod else 20,
            5 if m.lod else 10,
        )
        for k in range(3 + i):
            y = ry * 0.28 * (k - 1 - i * 0.5)
            points = []
            steps = 4 if m.lod else 10
            for a in range(steps + 1):
                t = (a / steps - 0.5) * 1.209
                v = y / ry + 0.144 * t
                z = rz * sqrt(1 - t * t - v * v)
                points.append((x + rx * t, 0.03 + ry * v, center + z - 0.001))
            line(m, "cream", points, 0.005 if n == 1 else 0.003)
    if not m.lod:
        for _ in range(12):
            m.ball(
                "bread",
                (m.rng.uniform(-0.12, 0.12), m.rng.uniform(-0.103, -0.093), 0.031),
                (0.009, 0.008, 0.005),
                5,
                3,
            )


def _tart(m, i):
    r = 0.107 + 0.018 * i
    vessel(
        m,
        "trim",
        (0, 0, 0),
        [(0, 0.84 * r), (0.011, r + 0.014), (0.018, r + 0.012), (0.016, r)],
        n=10 if m.lod else 20,
    )
    vessel(
        m,
        "bread",
        (0, 0, 0.014),
        [
            (0, 0.78 * r),
            (0.052, r),
            (0.061, r - 0.004),
            (0.061, r - 0.013),
            (0.049, r - 0.014),
        ],
        n=10 if m.lod else 24,
    )
    m.cyl(
        ("apple", "wine", "amber")[i],
        (0, 0, 0.058),
        (0, 0, 0.072),
        r - 0.012,
        10 if m.lod else 24,
    )
    for s in (-1, 1):
        for j in range(5 + i):
            y = (j - (4 + i) / 2) * r * 0.203
            m.box(
                "bread",
                (0, y, 0.074 + s * 0.002),
                (2 * sqrt((r - 0.007) ** 2 - y * y), 0.011, 0.006),
                0.002,
                (0, 0, s * 0.449),
            )
    if not m.lod:
        for k in range(16 + 3 * i):
            a = tau * k / (16 + 3 * i)
            m.ball(
                "bread",
                ((r - 0.004) * cos(a), (r - 0.004) * sin(a), 0.073),
                (0.028, 0.028, 0.018),
                6,
                3,
            )


def _sieve(m, i):
    r = 0.124 + 0.013 * i
    n = 8 if m.lod else 20
    hoop(m, "sign", (0, 0, 0.044), r, 0.007, 0.088, n=n)
    hoop(m, "trim", (0, 0, 0.014), r + 0.003, 0.008, 0.014, n=n)
    count = 4 + i if m.lod else 10 + 2 * i
    for axis in range(2):
        for k in range(-count, count + 1):
            t = r * k / (count + 1)
            v = sqrt((r - 0.003) ** 2 - t * t)
            a = (t, -v) if axis else (-v, t)
            b = (t, v) if axis else (v, t)
            m.cyl(
                "iron",
                (*a, 0.012 + axis * 0.002),
                (*b, 0.012 + axis * 0.002),
                0.0016,
                4,
            )
    m.box("wood", (0, -r, 0.063), (0.064, 0.027, 0.035), 0.004)


def _butter(m, i):
    r = 0.113 + 0.012 * i
    vessel(
        m,
        GLAZES[i],
        (0, 0, 0),
        [
            (0, 0.071),
            (0.012, r),
            (0.041, r + 0.008),
            (0.041, r - 0.003),
            (0.021, r - 0.009),
        ],
        n=8 if m.lod else 20,
    )
    for k in range(2 + i):
        m.box(
            "ochre", (0, (k - (i + 1) / 2) * 0.036, 0.049), (0.137, 0.035, 0.054), 0.006
        )
    m.box(
        "cream",
        (0.039, 0.03, 0.079),
        (0.044, 0.037, 0.008),
        0.001,
        (0.073, 0.04, 0.452),
    )
    m.cyl("brass", (-0.095, 0.08, 0.046), (-0.12, -0.128, 0.067), 0.008, 8)
    m.box(
        "silver", (-0.091, 0.093, 0.046), (0.026, 0.079, 0.005), 0.002, (0, 0, -0.097)
    )


def _potage(m, i):
    r = 0.106 + 0.011 * i
    body(
        m,
        GLAZES[i],
        i,
        [(0, 0.062), (0.018, 0.067), (0.044, 0.876 * r), (0.092, r), (0.099, r)],
    )
    m.cyl("bread", (0, 0, 0.071), (0, 0, 0.086), r - 0.008, 10 if m.lod else 20)
    for k in range(5 + i):
        x = 0.041 * cos(k * 2.4)
        y = 0.048 * sin(k * 2.4)
        m.box(
            ("cream", "apple", "ochre")[k % 3],
            (x, y, 0.085),
            (0.026, 0.019, 0.017),
            0.003,
            (0.127, k * 0.31, k),
        )
    m.ball("wood", (0, -0.065, 0.092), (0.049, 0.073, 0.018))
    m.cyl("trim", (0, -0.079, 0.091), (0.082, -0.206, 0.147), 0.008, 7, 0.011)


BUILDERS = {
    "bread_board": _board,
    "tart": _tart,
    "flour_sieve": _sieve,
    "butter_dish": _butter,
    "potage": _potage,
}
