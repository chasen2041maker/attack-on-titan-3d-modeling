"""木构节点、招幌、悬绳、立架与带压边的织物。"""

from math import sin, cos, pi, tau
from avenue.streets.furnish import _drop
from aotgen.props.craft import line, hoop, shift


def post(m, x, y, h, r=0.165):
    m.box("quay", (x, y, 0.168), (r + 0.158, r + 0.158, 0.346), 0.012)
    m.box("curb", (x, y, 0.36), (r + 0.19, r + 0.19, 0.065), 0.009)
    m.box("wood", (x, y, (h + 0.38) / 2), (r, r, h - 0.38), 0.009)
    for z in (0.465, h - 0.245):
        m.box("iron", (x, y, z), (r + 0.019, r + 0.019, 0.078), 0.006)
        if not m.lod:
            m.cyl("band", (x, y - r * 0.58, z), (x, y + r * 0.58, z), 0.02, 7)


def lamp(m, x, y, h):
    m.beam("iron", (x, y, h), (x, y - 0.65, h), 0.045)
    m.beam("iron", (x, y, h - 0.41), (x, y - 0.4, h), 0.035)
    m.cyl("brass", (x, y - 0.56, h), (x, y - 0.56, h - 0.147), 0.017, 6)
    _drop(m, "lantern", x, y - 0.56, h - 0.682, pi / 2, "A")


def pennants(m, a, b, sag, n, keys):
    """沿接近抛物线的悬绳挂双层三角旗。"""

    def curve(u):
        x, y, z = (p + (q - p) * u for p, q in zip(a, b))
        return x, y, z - 4 * sag * u * (1 - u)

    line(m, "sign", [curve(i / n) for i in range(n + 1)], 0.018)
    for i in range(n):
        v = curve((i + 0.50) / n)
        tail = (v[0] + 0.13, v[1] - 0.16, v[2] - 0.42 - 0.079 * sin(i))
        fold = (v[0] + 0.04, v[1] - 0.093, v[2] - 0.132)
        c = keys[i % len(keys)]
        m.face(c, [curve((i + 0.14) / n), tail, fold])
        m.face(c, [curve((i + 0.14) / n), fold, curve((i + 0.86) / n)])
        m.face(c, [curve((i + 0.86) / n), fold, tail])


def cloth(m, key, x, y, z, w, h, phase=0, pattern=True):
    """悬布沿侧边轻卷，在下缘增加压边和织带，阴影由实际褶皱产生。"""
    ucount, vcount = (8, 5) if m.lod else (24, 18)

    def point(i, j):
        u, v = i / ucount, j / vcount
        return (
            x + w * (u - 0.5) + 0.075 * v * sin(v * 3 + phase),
            y
            + 0.072 * sin(7 * pi * u + phase + v) * (0.17 + v)
            + 0.18 * v * v
            + 0.047 * sin(v * tau + phase),
            z - h * v - 0.078 * sin(pi * u) + 0.049 * sin(5 * pi * u + phase) * v,
        )

    for j in range(vcount):
        col = "linen" if pattern and j in {vcount - 2, 1} else key
        for i in range(ucount):
            a, b, c, d = (
                point(i, j),
                point(i, j + 1),
                point(i + 1, j + 1),
                point(i + 1, j),
            )
            if m.lod:
                m.face(col, [a, b, c])
                m.face(col, [a, c, d])
            else:
                m.face(col, [a, b, c, d])
    for i in (0, ucount):
        a, b, c = point(i, 0)
        m.box("brass", (a, b, c + 0.007), (0.041, 0.112, 0.133), 0.004)


def wheel(m, x, y, z, r, n=12, tilt=0):
    """弯木分段、包铁和榫卯辐条均按车轮的实长制作。"""
    start = len(m.verts)
    seg = 12 if m.lod else 36
    hoop(m, "wood", (0, 0, 0), r - 0.009, 0.082, 0.103, axis=1, n=seg)
    if m.lod:
        n = max(6, n // 2)
    else:
        hoop(m, "iron", (0, 0, 0), r, 0.015, 0.126, axis=1, n=seg)
    m.cyl("trim", (0, -0.2, 0), (0, 0.2, 0), r * 0.191, seg // 2)
    if not m.lod:
        m.cyl("iron", (0, -0.218, 0), (0, 0.225, 0), r * 0.135, seg // 2)
    if not m.lod:
        m.cyl("brass", (0, -0.236, 0), (0, -0.211, 0), r * 0.091, 8)
    for i in range(n):
        a = tau * i / n
        u, v = cos(a), sin(a)
        m.beam(
            "sign",
            (r * 0.18 * u, 0, r * 0.18 * v),
            ((r - 0.06) * u, 0, (r - 0.06) * v),
            0.049,
            0.071,
            0.005,
        )
        if m.lod:
            continue
        m.cyl(
            "band",
            ((r - 0.05) * u, -0.062, (r - 0.05) * v),
            ((r - 0.05) * u, 0.053, (r - 0.05) * v),
            0.016,
            7,
        )
    shift(m, start, (x, y, z), (0, 0, tilt))


def rail(m, x0, x1, y, h):
    """通风围栏，竖板在横梁后方搭接。"""
    count = round((x1 - x0) / 0.218)
    for i in range(count):
        x = x0 + (i + 0.5) * (x1 - x0) / count
        height = h + 0.046 * sin(i * 1.35)
        m.box(
            "trim" if i % 7 else "wood",
            (x, y, 0.5 * height),
            ((x1 - x0) / count - 0.022, 0.049, height),
            0.005,
        )
    for z in (0.22, h - 0.19):
        m.beam("wood", (x0, y - 0.071, z), (x1, y - 0.071, z), 0.093, 0.084, 0.008)
    posts = round((x1 - x0) / 2)
    for i in range(posts + 1):
        x = x0 + (x1 - x0) * i / posts
        m.box("wood", (x, y - 0.125, h / 2), (0.119, 0.129, h + 0.08), 0.008)
        m.box("iron", (x, y - 0.125, h + 0.036), (0.146, 0.149, 0.064), 0.004)


def trough(m, x, y, z, r, color):
    """木染桶，染液低于桶口；长柄浸入染液。"""
    n = 12 if m.lod else 24
    for i in range(n):
        a = tau * i / n
        m.box(
            "trim" if i % 3 else "wood",
            (x + r * cos(a), y + r * sin(a), z + 0.49),
            (0.056, 2 * pi * r / n, 0.98),
            0.005,
            (0, 0, a),
        )
    for h in (0.12, 0.73, 0.9):
        hoop(m, "iron", (x, y, z + h), r + 0.045, 0.025, 0.047, n=n)
    m.cyl(color, (x, y, z + 0.751), (x, y, z + 0.793), r - 0.011, n)
    m.cyl(
        "wood",
        (x - 0.03, y - 0.212, z + 0.748),
        (x + 0.372, y + 0.175, z + 1.581),
        0.033,
        8,
    )
