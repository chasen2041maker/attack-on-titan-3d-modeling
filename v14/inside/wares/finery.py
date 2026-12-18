"""富户的餐边器物及家用烛台。钟盘与烛芯按近景可见尺度制作。"""

from math import cos, sin, tau
from aotgen.props.craft import hoop, line, vessel


def _wax(m, x, y, z, h):
    n = 8 if m.lod else 14
    m.cyl("brass", (x, y, z - 0.011), (x, y, z + 0.014), 0.027, n, 0.032)
    m.cyl("linen", (x, y, z + 0.007), (x, y, z + h), 0.019, n, 0.018)
    m.cyl("dark", (x, y, z + h), (x + 0.003, y, z + h + 0.013), 0.002, 5)
    if not m.lod:
        for k in range(3):
            a = 2.254 * k
            zz = z + h - 0.019 - k * 0.017
            dx = 0.018 * cos(a)
            dy = 0.018 * sin(a)
            m.cyl(
                "cream",
                (x + dx, y + dy, zz),
                (x + dx, y + dy, z + h - 0.004),
                0.0038,
                6,
            )


def _candle(m, i):
    h = 0.109 + 0.05 * i
    vessel(
        m,
        "brass",
        (0, 0, 0),
        [
            (0, 0.072),
            (0.012, 0.074),
            (0.018, 0.048),
            (0.032, 0.035),
            (0.07, 0.014),
            (h, 0.019),
            (h + 0.018, 0.049),
            (h + 0.031, 0.046),
        ],
        n=8 if m.lod else 18,
    )
    _wax(m, 0, 0, h + 0.027, 0.133 + 0.029 * i)
    hoop(m, "brass", (0.059, 0, 0.075), 0.051, 0.011, 0.015, 1, 10 if m.lod else 18)


def _branches(m, i):
    h = 0.24 + 0.034 * i
    vessel(
        m,
        "silver",
        (0, 0, 0),
        [
            (0, 0.066),
            (0.016, 0.072),
            (0.027, 0.046),
            (0.056, 0.026),
            (0.076, 0.029),
            (0.11, 0.016),
            (0.159, 0.027),
            (0.187, 0.016),
            (h, 0.024),
        ],
    )
    _wax(m, 0, 0, h, 0.141)
    n = 2 + i
    for j in range(n):
        a = tau * j / n
        x, y = 0.126 * cos(a), 0.126 * sin(a)
        path = [
            (0, 0, 0.157),
            (0.519 * x, 0.519 * y, 0.193),
            (0.793 * x, 0.793 * y, 0.187),
            (x, y, 0.218),
            (x, y, h - 0.016),
        ]
        line(m, "brass", path, 0.009)
        _wax(m, x, y, h - 0.016, 0.078 + 0.034 * j / n)


def _goblet(m, i):
    h = 0.178 + 0.032 * i
    r = 0.058 + 0.009 * i
    vessel(
        m,
        "silver",
        (0, 0, 0),
        [
            (0, 0.057),
            (0.009, 0.058),
            (0.019, 0.032),
            (0.033, 0.012),
            (0.067, 0.011),
            (0.081, 0.019),
            (0.097, 0.014),
            (0.658 * h, 0.597 * r),
            (0.84 * h, 0.89 * r),
            (h, r),
            (h, r - 0.006),
            (0.86 * h, 0.812 * r),
            (0.674 * h, 0.461 * r),
        ],
        n=8 if m.lod else 20,
    )
    hoop(m, "brass", (0, 0, h - 0.007), r + 0.001, 0.005, 0.012, n=8 if m.lod else 20)
    m.ball("wine", (0, 0, 0.077), (0.042, 0.042, 0.032), 8, 4)


def _clock(m, i):
    h = 0.197 + 0.062 * i
    r = 0.101 + 0.012 * i
    m.box("trim", (0, 0, 0.024), (0.292, 0.147, 0.048), 0.006)
    m.box("dark", (0, 0, 0.037 + h / 2), (0.222, 0.113, h), 0.01)
    for s in (-1, 1):
        x = 0.117 * s
        m.cyl("brass", (x, 0, 0.048), (x, 0, h), 0.014, 8, 0.022)
        for z in (0.068, h - 0.044):
            m.cyl("brass", (x, 0, z), (x, 0, z + 0.014), 0.025, 8)
    n = 12 if m.lod else 28
    m.cyl("brass", (0, 0.051, h), (0, -0.079, h), r + 0.014, n)
    m.cyl("chalk", (0, -0.077, h), (0, -0.083, h), r, n)
    hoop(m, "brass", (0, -0.082, h), r + 0.003, 0.005, 0.011, 1, n)
    for j in range(12):
        a = tau * j / 12
        u, v = sin(a), cos(a)
        m.beam(
            "dark",
            (0.76 * r * u, -0.084, h + 0.76 * r * v),
            (0.933 * r * u, -0.084, h + 0.933 * r * v),
            0.006,
            0.004,
            0.001,
        )
    for index, angle in enumerate((0.29 + i * 0.47, -1.247 + i * 0.22)):
        length = r * (0.59 + 0.139 * index)
        m.beam(
            "iron",
            (0, -0.09, h),
            (length * sin(angle), -0.09, h + length * cos(angle)),
            0.009,
            0.006,
            0.001,
        )
    m.ball("brass", (0, -0.092, h), (0.019, 0.017, 0.019))
    m.ball("brass", (0, 0, h + r + 0.023), (0.037, 0.037, 0.041))


def _case(m, i):
    w = 0.223 + 0.031 * i
    h = 0.093 + 0.023 * i
    m.box("wood", (0, 0, h / 2), (w, 0.157, h), 0.007)
    m.box("wine", (0, 0, h + 0.025), (w + 0.007, 0.17, 0.05), 0.009)
    m.box("brass", (0, 0, h + 0.046), (w + 0.015, 0.157, 0.011), 0.002)
    for s in (-1, 1):
        x = s * (w * 0.5 - 0.024)
        m.box("brass", (x, 0, h * 0.5 + 0.026), (0.017, 0.176, h + 0.057), 0.003)
        if not m.lod:
            for z in (0.032, h - 0.019, h + 0.026):
                m.ball("silver", (x, -0.09, z), (0.013, 0.011, 0.013), 6, 3)
    m.box("brass", (0, -0.088, h), (0.049, 0.016, 0.071), 0.004)
    m.ball("dark", (0, -0.097, h), (0.013, 0.011, 0.022))
    hoop(m, "brass", (0, 0, h + 0.058), 0.043, 0.007, 0.012, n=12)
    m.ball(
        ("ceramic", "amber", "rose")[i], (0, 0, h + 0.056), (0.078, 0.076, 0.024), 9, 4
    )


BUILDERS = {
    "candle": _candle,
    "candelabra": _branches,
    "goblet": _goblet,
    "jewel_case": _case,
    "mantel_clock": _clock,
}
