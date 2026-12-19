"""起伏瓦顶与出檐，按屋脊和檐边两条曲线放样。"""

from math import ceil, pi, sin
from .joinery import SIDES, TILE


def _sag(y, depth, variant):
    u = y / depth
    return -0.072 * (1 - u * u) + 0.014 * sin(variant * 1.6 + pi * u)


def _flank(m, side, xmax, ymax, ridge, slope, variant, barn):
    """近景按瓦片重叠，远处保留坡面和檐口的连续轮廓。"""
    tone = ("shingle", "slate", "roof")[variant] if barn else TILE[variant]

    def point(x, y, shift=0):
        return (x * side, y, ridge - slope * x + _sag(y, ymax, variant) + shift)

    strips = (10, 6, 2)[m.lod]
    for i in range(strips):
        a, b = (ymax * (2 * (i + j) / strips - 1) for j in (0, 1))
        corners = [point(0, a), point(xmax, a), point(xmax, b), point(0, b)]
        m.face(tone, corners[::side])
        m.face(
            "wood",
            [
                point(0, a, -0.139),
                point(xmax, a, -0.139),
                point(xmax, b, -0.139),
                point(0, b, -0.139),
            ][::-side],
        )
        m.beam(
            "trim", point(xmax, a, -0.047), point(xmax, b, -0.047), 0.141, 0.225, 0.006
        )
        if m.lod < 2:
            m.beam(
                "wood",
                point(xmax + 0.021, a, -0.006),
                point(xmax + 0.021, b, -0.006),
                0.119,
                0.067,
                0.003,
            )
    for sign in SIDES:
        m.beam(
            "wood",
            point(0, sign * ymax, -0.051),
            point(xmax, sign * ymax, -0.051),
            0.188,
            0.145,
            0.008,
        )
    if m.lod == 2:
        return
    # 错缝陶瓦沿坡面向下搭接。各片的扬起高度略有差异。
    rows = ceil(xmax / 0.234)
    cols = ceil(2 * (ymax - 0.055) / 0.314)
    for i in range(rows):
        x = i * xmax / rows
        end = xmax * (i + 1) / rows
        if m.lod == 1:
            m.beam(
                tone, point(end, -ymax, 0.035), point(end, ymax, 0.035), 0.065, 0.067, 0
            )
            continue
        pitch = (2 * ymax - 0.116) / cols
        keys = [0] + [k + (0.5 if i % 2 else 0) for k in range(1, cols)] + [cols]
        for a, b in zip(keys, keys[1:]):
            y0 = -ymax + 0.058 + a * pitch + 0.004
            y1 = -ymax + 0.058 + b * pitch - 0.004
            r = end + m.rng.uniform(0.007, 0.024)
            h = m.rng.uniform(0.066, 0.085)
            tile = tone
            if m.rng.random() < 0.147:
                tile = "shingle" if tone != "slate" else "slate"
            roof = [
                point(x, y0, 0.012),
                point(r, y0, h),
                point(r, y1, h),
                point(x, y1, 0.012),
            ]
            m.face(tile, roof[::side])
            lip = [point(r, y0, 0.029), point(r, y1, 0.029), roof[2], roof[1]]
            m.face(tile, lip[::side])
    if not m.lod:
        for i in range(round(2 * ymax / 0.69)):
            y = -ymax + 0.286 + i * 0.69
            m.beam(
                "trim",
                point(xmax, y, -0.171),
                point(xmax - 0.894, y, -0.171),
                0.123,
                0.135,
                0.009,
            )


def gable(m, width, depth, eave, height, variant, barn):
    """创建两片带横向下垂的瓦坡、大头脊筒与椽尾。尺寸为半宽、半深、檐高和屋顶净高。"""
    slope = height / width
    for side in SIDES:
        _flank(
            m,
            side,
            width + 0.5,
            depth + 0.481,
            eave + height + 0.146,
            slope,
            variant,
            barn,
        )
    n = (ceil(depth * 4), 8, 2)[m.lod]
    reach = depth + 0.577
    z = eave + height + 0.215
    key = "slate" if barn and variant == 1 else TILE[variant]
    for i in range(n):
        a, b = (reach * ((i + j) * 2 / n - 1) for j in range(2))
        p = (0, a, z + _sag(a, reach, variant))
        q = (0, b + 0.022, z + _sag(b, reach, variant))
        m.cyl(key, p, q, 0.181, (10, 8, 5)[m.lod], 0.156)


def chimney(m, variant, ridge, slope):
    x, y = ((1.46, 1.73), (-1.47, -1.92), (1.83, -2.37))[variant]
    z = ridge - abs(x) * slope - 0.37
    top = ridge + 1.083
    m.box("stone", (x, y, (top + z) / 2), (0.78, 0.718, top - z), 0.014)
    m.box("trim", (x, y, top - 0.231), (0.825, 0.773, 0.098), 0.008)
    m.box("tile", (x, y, top + 0.041), (0.933, 0.831, 0.155), 0.013)
    if m.lod < 2:
        for dx in SIDES:
            m.cyl(
                "shingle",
                (x + dx * 0.2, y, top + 0.104),
                (x + dx * 0.2, y, top + 0.418),
                0.164,
                10,
                0.133,
            )
            m.cyl(
                "dark",
                (x + dx * 0.2, y, top + 0.411),
                (x + dx * 0.2, y, top + 0.427),
                0.108,
                10,
            )


def cap(m, variant):
    """井亭木脊与铺瓦。"""
    for s in SIDES:
        x = 1.571 * s
        base = 2.591
        top = 3.555
        angle = 0.55 * s
        key = TILE[variant]
        m.box(
            key,
            (0.5 * x, 0, (base + top) / 2),
            (1.852, 2.565, 0.108),
            0.006,
            (0, angle, 0),
        )
        for end in SIDES:
            m.beam(
                "trim",
                (0, end * 1.283, top - 0.013),
                (x, end * 1.283, base - 0.013),
                0.13,
                0.084,
                0.005,
            )
        if m.lod < 2:
            for j in range(1, 8):
                t = j / 7
                m.box(
                    key,
                    (x * t, 0, top + t * (base - top) + 0.044),
                    (0.123, 2.555, 0.069),
                    0.006,
                    (0, angle, 0),
                )
    m.cyl(TILE[variant], (0, -1.396, 3.567), (0, 1.396, 3.567), 0.102, 10)
