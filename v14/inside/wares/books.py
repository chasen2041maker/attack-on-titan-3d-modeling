"""纸、羽毛和皮革。纸页、书脊、压纹与封签分别建形。"""

from math import sin, pi
from aotgen.props.craft import cloth, hoop, line

COVERS = ("shutter_green", "wine", "wood")


def binding(m, i, w, d, h):
    """在本地原点放置精装书，封面开缝在右侧。"""
    material = COVERS[i]
    m.box("chalk2", (0, 0, h * 0.5), (w - 0.022, d - 0.027, h - 0.017), 0.003)
    for z in (0.004, h - 0.004):
        m.box(material, (0, 0, z), (w, d, 0.009), 0.002)
    m.cyl(
        material,
        (-w / 2 + 0.005, -d * 0.5, h * 0.5),
        (-w / 2 + 0.005, d * 0.5, h * 0.5),
        h * 0.503,
        7 if m.lod else 14,
    )
    if not m.lod:
        for j in range(4 + i):
            y = d * ((j + 1) / (5 + i) - 0.5)
            hoop(
                m,
                "brass",
                (-w * 0.5 + 0.005, y, h * 0.5),
                h * 0.53,
                0.003,
                0.008,
                axis=1,
                n=10,
            )
        for z in (0.017, h - 0.015):
            m.box("cream", (w * 0.5 - 0.011, 0, z), (0.003, d - 0.036, 0.002), 0)


def _book(m, i):
    w = 0.175 + i * 0.038
    d = 0.264 + i * 0.047
    h = 0.041 + 0.01 * i
    binding(m, i, w, d, h)
    for s in (-1, 1):
        m.box("brass", (s * (w / 2 - 0.029), 0, h), (0.004, d - 0.051, 0.003), 0)
        m.box("brass", (0, s * (d / 2 - 0.026), h), (w - 0.057, 0.004, 0.003), 0)
        for side in (-1, 1):
            m.box(
                "brass",
                (s * (w / 2 - 0.019), side * (d / 2 - 0.02), h),
                (0.036, 0.037, 0.004),
                0,
            )
    hoop(m, "brass", (0, 0.031, h), 0.047, 0.004, 0.006, n=12 if m.lod else 24)
    for j in range(2 + i):
        m.box("brass", (0, -0.056 - j * 0.016, h), (0.092 - j * 0.012, 0.004, 0.003), 0)


def _scroll(m, i):
    h = 0.257 + 0.034 * i
    r = 0.038 + 0.011 * i
    n = 8 if m.lod else 18
    m.cyl("chalk2", (0, -h * 0.5, r), (0, h * 0.5, r), r, n)
    for s in (-1, 1):
        y = s * h * 0.5
        m.cyl("trim", (0, y, r), (0, y + s * 0.028, r), 0.021, 8, 0.014)
        m.ball("brass", (0, y + s * 0.025, r), (0.034, 0.027, 0.033), 7, 4)
        if not m.lod:
            hoop(m, "cream", (0, y, r), r * 0.719, 0.003, 0.004, 1, 16)
    for k in range(1 + i):
        hoop(m, "wine", (0, 0.024 * (k - i / 2), r), r + 0.004, 0.005, 0.019, 1, n)
    m.cyl("rose", (0, 0, 2 * r + 0.003), (0, 0, 2 * r + 0.014), 0.024, 12)
    m.box("brass", (0, 0, 2 * r + 0.014), (0.008, 0.025, 0.003))


def _ink(m, i):
    m.box("trim", (0, 0, 0.016), (0.213, 0.16, 0.032), 0.006)
    for s in (-1, 1):
        x = 0.051 * s
        m.cyl("dark", (x, 0, 0.03), (x, 0, 0.089), 0.041, 8, 0.037)
        m.cyl("brass", (x, 0, 0.084), (x, 0, 0.101), 0.027, 8)
        m.cyl("dark", (x, 0, 0.1), (x, 0, 0.102), 0.019, 8)
    n = 8 if m.lod else 24
    length = 0.222 + 0.038 * i

    def shaft(t):
        return 0.051 + 0.111 * t**1.4, 0.091 * t, 0.087 + length * t

    line(m, "sign", [shaft(j / n) for j in range(n + 1)], 0.003)

    def vane(u, v):
        x, y, z = shaft(0.27 + 0.729 * v)
        dx = (u - 0.5) * 0.067 * sin(v * 3.124 + 0.007)
        return x + dx, y - 0.006 * abs(u - 0.5), z + 0.024 * abs(u - 0.5)

    cloth(m, 2, n, vane, ("curtain", "linen", "cream")[i])
    if not m.lod:
        for j in range(2, n - 1, 2):
            for s in (0, 1):
                m.cyl("chalk2", vane(0.5, j / n), vane(s, j / n + 0.014), 0.00083, 5)


def _quarto(m, i):
    w = 0.138 + 0.009 * i
    d = 0.214 + 0.046 * i

    def point(s, u, v):
        return (
            s * (0.003 + w * u),
            d * (v - 0.5),
            0.032 + 0.022 * sin(u * pi * 0.96) + 0.008 * u,
        )

    for s in (-1, 1):
        m.box(COVERS[i], (s * w * 0.5, 0, 0.006), (w + 0.009, d + 0.009, 0.012))
        m.box("chalk2", (s * w * 0.5, 0, 0.024), (w, d, 0.028))
        cloth(m, 7 if m.lod else 20, 4, lambda u, v: point(s, u, v), "cream")
        for k in range(7 + i):
            y = 0.795 - 0.067 * k
            t = 0.598 + 0.221 * sin(18 * k + i)
            line(
                m,
                "dark" if k else "wine",
                [
                    tuple(
                        v + (j == 2) * 0.001
                        for j, v in enumerate(point(s, 0.12 + t * n / 4, y))
                    )
                    for n in range(5)
                ],
                0.0014,
            )
    m.box("wine", (0, -0.071, 0.036), (0.012, d * 0.785, 0.005), 0.001)


BUILDERS = {"codex": _book, "scroll": _scroll, "inkwell": _ink, "quarto": _quarto}
