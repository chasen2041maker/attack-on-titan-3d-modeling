"""仓库账桌上的印、签、秤砣和账簿。"""

from math import sin, cos
from aotgen.props.craft import vessel, hoop, line
from .books import binding


def _ledger(m, i):
    w = 0.211 + 0.027 * i
    h = 0.057 + 0.014 * i
    d = 0.281 + 0.031 * i
    binding(m, i, w, d, h)
    for k in range(i + 1):
        y = d * (k - i * 0.5) * 0.244
        m.box("trim", (-0.009, y, h * 0.5), (w + 0.058, 0.034, h + 0.013), 0.003)
        m.box("brass", (0.018, y, h + 0.006), (0.054, 0.047, 0.009), 0.002)
    m.box("linen", (0.009, 0.337 * d, h + 0.002), (0.113, 0.045, 0.005), 0)
    if not m.lod:
        for j in range(4):
            m.box(
                "dark",
                (0.012, d * 0.337 + (j - 1.5) * 0.007, h + 0.005),
                (0.069 + 0.014 * sin(j), 0.002, 0.002),
                0,
            )


def _stamp(m, i):
    r = 0.038 + 0.009 * i
    m.box("trim", (0, 0, 0.016), (0.232, 0.146, 0.032))
    m.box("wine", (-0.056, 0, 0.032), (0.091, 0.113, 0.018), 0.002)
    vessel(
        m,
        "brass",
        (0.052, 0, 0.03),
        [(0, r), (0.017, r), (0.035, 0.018), (0.045, 0.014)],
        n=8 if m.lod else 16,
    )
    h = 0.124 + 0.026 * i
    vessel(
        m,
        "wood",
        (0.052, 0, 0.068),
        [
            (0, 0.022),
            (0.024, 0.016),
            (0.733 * h, 0.036),
            (0.911 * h, 0.031),
            (h, 0.022),
        ],
        n=8 if m.lod else 16,
    )
    hoop(m, "brass", (0.052, 0, 0.062 + h), 0.033, 0.005, 0.011, n=8 if m.lod else 16)


def _weights(m, i):
    n = 3 + i
    w = 0.057 * n + 0.021
    m.box("wood", (0, 0, 0.026), (w, 0.123, 0.052), 0.006)
    for j in range(n):
        x = (j - (n - 1) / 2) * 0.057
        h = 0.056 + 0.018 * j
        r = 0.017 + 0.002 * j
        vessel(
            m,
            "brass",
            (x, 0, 0.051),
            [
                (0, r),
                (0.76 * h, 0.944 * r),
                (0.829 * h, 0.62 * r),
                (0.913 * h, 0.65 * r),
                (h, 0.813 * r),
            ],
            n=8 if m.lod else 16,
        )
        if not m.lod:
            m.box("chalk2", (x, -0.062, 0.028), (0.035, 0.004, 0.023), 0)
            m.box("dark", (x, -0.064, 0.029), (0.009 + j * 0.003, 0.002, 0.003), 0)


def _tags(m, i):
    count = 5 + i * 3
    for k in range(count):
        a = 0.146 * sin(k * 0.74)
        m.box("chalk2", (0, 0, 0.003 + 0.004 * k), (0.123, 0.174, 0.004), 0, (0, 0, a))
    h = 0.004 * count + 0.003
    m.cyl("brass", (0, 0.067, h - 0.003), (0, 0.067, h + 0.004), 0.009, 7)
    m.box("rose", (0, -0.047, h), (0.044, 0.036, 0.004), 0)
    for j in range(3 + i):
        m.box("dark", (0, 0.038 - 0.01 * j, h), (0.066 + j * 0.005, 0.002, 0.002), 0)
    n = 9 if m.lod else 22
    line(
        m,
        "trim",
        [
            (
                0.051 * sin(6.28 * k / n),
                0.067 + 0.047 * (1 - cos(6.28 * k / n)),
                h + 0.004,
            )
            for k in range(n + 1)
        ],
        0.003,
    )


BUILDERS = {"ledger": _ledger, "stamp": _stamp, "weights": _weights, "labels": _tags}
