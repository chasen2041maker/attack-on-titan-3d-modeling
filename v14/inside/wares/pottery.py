"""日用陶器与金属餐具。盘足、器腹、翻口和内壁均由真实轮廓回转而成。"""

from math import pi, sin, cos
from aotgen.props.craft import hoop, line, vessel

GLAZES = ("ceramic", "amber", "cream")


def body(m, shade, i, profile, *, origin=(0, 0, 0), n=20):
    """给定底到口的外轮廓，生成约五毫米的内翻口与金属色纹带。"""
    foot = profile[0][1]
    h, r = profile[-1]
    rows = profile + [(h + 0.002, r - 0.005), (h - 0.011, r - 0.008)]
    for z, radius in reversed(profile[1:-1]):
        if 0.012 < z < h - 0.014:
            rows.append((z, radius - 0.007))
    rows.append((0.009, foot * 0.83))
    vessel(m, shade, origin, rows, n=8 if m.lod else n)
    if not m.lod:
        x, y, z = origin
        hoop(
            m,
            ("brass", "silver", "teal")[i],
            (x, y, z + h - 0.002),
            r + 0.002,
            0.004,
            0.005,
            n=n,
        )


def _ear(m, s, r, z, h, w):
    steps = 5 if m.lod else 12
    line(
        m,
        "trim" if s == 0 else "ceramic",
        [
            (
                (s or 1) * (r + w * sin(j * pi / steps)),
                0,
                z + h * 0.5 * (1 + cos(j * pi / steps)),
            )
            for j in range(steps + 1)
        ],
        0.009,
    )


def _pitcher(m, i):
    h = 0.233 + 0.043 * i
    r = 0.082 + 0.009 * i
    body(
        m,
        GLAZES[i],
        i,
        [
            (0, 0.061),
            (0.017, 0.062),
            (0.029, 0.056),
            (0.315 * h, r),
            (0.55 * h, 0.96 * r),
            (0.74 * h, 0.62 * r),
            (0.89 * h, 0.56 * r),
            (h, 0.76 * r),
        ],
    )
    _ear(m, 1, 0.58 * r, 0.36 * h, h * 0.388, 0.079)
    m.beam(
        GLAZES[i],
        (-0.54 * r, 0, h * 0.906),
        (-0.99 * r, 0, h - 0.006),
        0.014,
        0.037,
        0.003,
    )


def _bowls(m, i):
    r = 0.107 + 0.014 * i
    for k in range(i + 2):
        origin = (0, 0, k * 0.029)
        profile = [
            (0, 0.052),
            (0.012, 0.052),
            (0.021, 0.063),
            (0.049, 0.8 * r),
            (0.085, 0.98 * r),
            (0.097, r),
        ]
        body(m, GLAZES[(i + k) % 3], i, profile, origin=origin, n=18)


def _jar(m, i):
    h = 0.251 + 0.055 * i
    r = 0.091 + 0.012 * i
    shade = ("tile", "amber", "ceramic")[i]
    body(
        m,
        shade,
        i,
        [
            (0, 0.066),
            (0.012, 0.066),
            (0.088 * h, 0.72 * r),
            (0.422 * h, r),
            (0.621 * h, 0.91 * r),
            (0.8 * h, 0.554 * r),
            (0.94 * h, 0.537 * r),
            (h, 0.633 * r),
        ],
    )
    for s in (-1, 1):
        _ear(m, s, 0.635 * r, 0.579 * h, 0.222 * h, 0.53 * r)
    vessel(
        m,
        shade,
        (0, 0, h),
        [
            (0, 0.66 * r),
            (0.013, 0.658 * r),
            (0.036, 0.014),
            (0.052, 0.023),
            (0.062, 0.021),
        ],
        n=8 if m.lod else 20,
    )
    hoop(m, "cream", (0, 0, h * 0.429), r + 0.002, 0.006, 0.017, n=9 if m.lod else 20)


def _ewer(m, i):
    h = 0.155 + 0.031 * i
    r = 0.085 + 0.006 * i
    shade = GLAZES[i]
    body(
        m,
        shade,
        i,
        [
            (0, 0.056),
            (0.018, 0.061),
            (0.368 * h, r),
            (0.633 * h, r),
            (0.897 * h, 0.701 * r),
            (h, 0.579 * r),
        ],
    )
    _ear(m, 1, 0.672 * r, 0.198 * h, 0.461 * h, 0.082)
    m.cyl(shade, (-0.053, 0, h * 0.49), (-0.117, 0, h * 0.766), 0.036, 10, 0.023)
    m.cyl(shade, (-0.106, 0, h * 0.72), (-0.139, 0, h * 1.083), 0.025, 10, 0.016)
    m.cyl("dark", (-0.136, 0, h * 1.06), (-0.14, 0, h * 1.089), 0.01, 8)
    vessel(
        m,
        shade,
        (0, 0, h),
        [(0, 0.059), (0.013, 0.051), (0.022, 0.011), (0.038, 0.015), (0.047, 0.013)],
        n=8 if m.lod else 20,
    )


def _mug(m, i):
    h = 0.119 + 0.024 * i
    r = 0.049 + 0.012 * i
    body(
        m,
        GLAZES[i],
        i,
        [
            (0, r * 0.769),
            (0.01, r * 0.886),
            (0.024, r * 0.882),
            (0.724 * h, r),
            (0.939 * h, r * 0.956),
            (h, r),
        ],
    )
    _ear(m, 1, r * 0.85, 0.196 * h, 0.582 * h, 0.051)
    m.cyl("trim", (0, 0, h - 0.028), (0, 0, h - 0.02), r - 0.008, 8 if m.lod else 20)


def _spoons(m, i):
    h = 0.124 + 0.022 * i
    vessel(
        m,
        "sign",
        (0, 0, 0),
        [(0, 0.056), (0.016, 0.064), (h, 0.074), (h, 0.063), (0.019, 0.054)],
        n=8 if m.lod else 20,
    )
    hoop(m, "iron", (0, 0, h - 0.017), 0.076, 0.005, 0.012, n=8 if m.lod else 20)
    for k in range(i + 3):
        x = (k - (i + 2) * 0.5) * 0.051
        y = 0.042 * (-1) ** k
        top = 0.301 + 0.014 * cos(k + i)
        m.cyl("trim", (0, 0, 0.031), (x, y, top), 0.009, 6, 0.013)
        m.ball(
            "sign",
            (x, y, top),
            (0.048, 0.019, 0.078),
            7 if m.lod else 14,
            4 if m.lod else 7,
        )


def _salt(m, i):
    h = 0.098 + 0.028 * i
    r = 0.085 + 0.012 * i
    body(
        m,
        "tile",
        i,
        [
            (0, 0.054),
            (0.011, 0.061),
            (0.515 * h, r),
            (0.83 * h, 0.972 * r),
            (h, 0.882 * r),
        ],
    )
    m.ball(
        "chalk",
        (0, 0, h - 0.018),
        (r * 1.69, r * 1.68, 0.047),
        8 if m.lod else 16,
        4 if m.lod else 6,
    )
    if not m.lod:
        for k in range(29):
            a = k * 2.4
            dist = 0.047 * (0.5 + 0.5 * cos(k))
            m.box(
                "cream",
                (dist * cos(a), dist * sin(a), h + 0.002),
                (0.011, 0.014, 0.009),
                0.001,
                (a, 0, a),
            )
    m.beam("sign", (-0.002, 0.006, h), (0.115, 0.016, h + 0.117), 0.016, 0.014)
    m.ball("wood", (0.109, 0.017, h + 0.113), (0.032, 0.031, 0.043))


BUILDERS = {
    "pitcher": _pitcher,
    "bowls": _bowls,
    "jar": _jar,
    "ewer": _ewer,
    "mug": _mug,
    "spoons": _spoons,
    "salt_crock": _salt,
}
