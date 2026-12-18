"""织造小件，纱线、帽钉与卷带的细节层次随预览档切换。"""

from math import pi, cos, sin, tau
from aotgen.props.craft import line, hoop, shift, vessel

TEXTILES = ("crimson", "linen2", "sky", "linen", "teal")


def _spool(m, i):
    h = 0.153 + 0.038 * i
    r = 0.048 + 0.013 * i
    m.cyl("wood", (0, 0, 0), (0, 0, h), 0.026, 9)
    for z in (0.011, h - 0.011):
        m.cyl(
            "sign", (0, 0, z - 0.011), (0, 0, z + 0.011), r + 0.016, 9 if m.lod else 20
        )
    m.cyl("dark", (0, 0, h - 0.001), (0, 0, h + 0.001), 0.011, 7)
    vessel(
        m,
        TEXTILES[i],
        (0, 0, 0),
        [
            (0.02, r),
            (0.037, r * 1.024),
            (h * 0.51, 0.976 * r),
            (h - 0.036, 1.012 * r),
            (h - 0.02, r),
        ],
    )
    if not m.lod:
        height = (h - 0.05) / 15
        for k in range(16):
            hoop(
                m,
                TEXTILES[i] if k % 8 else "linen",
                (0, 0, 0.025 + k * height),
                r + 0.003,
                0.006,
                height * 0.743,
                n=12,
            )
    line(
        m,
        TEXTILES[i],
        [
            (r, 0, h * 0.45),
            (r + 0.017, -0.025, 0.031),
            (0.068, -0.054, 0.003),
            (0.106, -0.096, 0.003),
            (0.081, -0.157, 0.003),
        ],
        0.003,
    )


def _roll(m, i):
    r = 0.064 + 0.009 * i
    h = 0.163 + 0.045 * i
    vessel(
        m,
        TEXTILES[i + 1],
        (0, 0, 0),
        [(0, r), (h, r), (h, 0.025), (0, 0.025)],
        n=9 if m.lod else 20,
        loop=True,
    )
    for k in range(i + 2):
        z = h * (k + 1) / (i + 3)
        hoop(m, "linen", (0, 0, z), r + 0.004, 0.008, 0.019, n=8 if m.lod else 20)
    if not m.lod:
        for j in range(4):
            hoop(m, "linen", (0, 0, h), 0.034 + j * 0.009, 0.003, 0.002, n=14)
    m.box(TEXTILES[i + 1], (r, -0.082, h * 0.5), (0.005, 0.174, h), 0.001)
    m.box("brass", (r, -0.152, h * 0.5), (0.011, 0.018, h * 0.69), 0.003)
    shift(m, 0, (0, 0, 0), (0, pi / 2, 0))


def _shears(m, i):
    h = 0.146 + 0.026 * i
    spread = 0.044 + 0.024 * i
    for s in (-1, 1):
        z = 0.021 + 0.005 * s
        m.beam("field", (0, -0.017, z), (s * spread, h, z), 0.024, 0.006, 0.002)
        m.beam(
            "silver",
            (s * spread * 0.12, -0.012, z + 0.002),
            (s * spread * 1.12, h - 0.004, z + 0.001),
            0.006,
            0.007,
            0.001,
        )
        m.beam("brass", (0, 0, z), (s * 0.046, -0.078, z), 0.017, 0.011, 0.003)
        hoop(
            m,
            "brass",
            (s * 0.051, -0.11, z),
            0.041,
            0.012,
            0.015,
            n=10 if m.lod else 20,
        )
    m.cyl("iron", (0, 0, 0.004), (0, 0, 0.043), 0.014, 9)
    m.box("dark", (0, 0, 0.043), (0.018, 0.003, 0.003), 0, (0, 0, 0.47))


def _cushion(m, i):
    r = 0.079 + 0.019 * i
    vessel(
        m,
        "trim",
        (0, 0, 0),
        [(0, 0.69 * r), (0.014, 0.86 * r), (0.021, r), (0.039, r), (0.041, 0.85 * r)],
        n=8 if m.lod else 20,
    )
    m.ball(
        TEXTILES[i],
        (0, 0, 0.069),
        (1.89 * r, 1.89 * r, 0.113),
        9 if m.lod else 20,
        5 if m.lod else 10,
    )
    for k in range(4 + i):
        a = tau * k / (4 + i)
        line(
            m,
            "linen",
            [
                (
                    0.936 * r * cos(a) * cos(pi * j / 12),
                    0.936 * r * sin(a) * cos(pi * j / 12),
                    0.069 + 0.058 * sin(pi * j / 12),
                )
                for j in range(7)
            ],
            0.002,
        )
    for j in range(7 + i * 2):
        a = j * 2.4
        spread = 0.57 + 0.14 * cos(j + i)
        x = r * spread * cos(a)
        y = r * spread * sin(a)
        top = 0.157 + 0.035 * cos(j * 4.181)
        m.cyl("silver", (0.53 * x, 0.53 * y, 0.08), (x, y, top), 0.0016, 5)
        m.ball(
            ("brass", "apple", "silver")[j % 3],
            (x, y, top),
            (0.012, 0.012, 0.012),
            6,
            3,
        )


BUILDERS = {
    "thread_reel": _spool,
    "trim_roll": _roll,
    "shears": _shears,
    "pin_cushion": _cushion,
}
