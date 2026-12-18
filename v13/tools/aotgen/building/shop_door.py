"""药剂铺入口。拱顶、门板与小窥窗共用同一局部坐标。"""

from math import cos, pi, sin, sqrt

from .shop_forms import hoop, plaque, tube

_SPRING = 1.99
_PORTHOLE = 1.69


def _arc(rx, rz, segments, z=_SPRING):
    return [
        (rx * cos(i * pi / segments), z + rz * sin(i * pi / segments))
        for i in range(segments + 1)
    ]


def _opening(m):
    # 门扇退入墙内。拱券背后的灰泥填到大梁下沿，避免在窗洞后铺整幅背板。
    segments = (13, 9, 5)[m.lod]
    arch = _arc(0.72, 0.48, segments)
    for a, b in zip(arch, arch[1:]):
        m.panel("ochre", [a, b, (b[0], 2.855), (a[0], 2.855)], 4.25, 4.492)
    for s in (-1, 1):
        m.box("ochre", (s * 0.91, 4.371, 1.434), (0.383, 0.244, 2.852), 0.006)
        m.box("wood", (s * 0.682, 4.402, 1.075), (0.079, 0.297, 1.84), 0.007)
        m.box("wood2", (s * 0.705, 4.549, 1.088), (0.037, 0.058, 1.833), 0.005)
        if m.lod == 0:
            m.box("oak", (s * 0.664, 4.557, 1.08), (0.016, 0.018, 1.828), 0.003)
    for a, b, c, d in zip(
        arch, arch[1:], _arc(0.641, 0.394, segments), _arc(0.641, 0.394, segments)[1:]
    ):
        plaque(m, "wood", [a, b, d, c], 4.251, 4.554)
    if m.lod < 2:
        tube(m, "wood2", _arc(0.7, 0.453, 26), 4.553, 0.052)
        tube(m, "oak", _arc(0.666, 0.423, 26), 4.554, 0.019)


def _masonry(m):
    # 接缝刻意错开，突出拱脚与锁石，弧顶保持相同的净空。
    for s in (-1, 1):
        count = (6, 4, 1)[m.lod]
        for i in range(count):
            z = (i + 0.5) * 1.874 / count
            front = m.rng.uniform(4.564, 4.591)
            w = m.rng.uniform(0.219, 0.25)
            mat = m.rng.choice(("stone", "stone", "stone2", "stone3"))
            m.box(
                mat,
                (s * (0.724 + w / 2), (front + 4.30) / 2, z),
                (w, front - 4.30, 1.874 / count - 0.009),
                0.012,
            )
        m.box("stone2", (s * 0.856, 4.445, 1.942), (0.318, 0.363, 0.128), 0.012)
        m.box("stone", (s * 0.86, 4.42, 1.851), (0.282, 0.349, 0.06), 0.007)
        m.box("stone3", (s * 0.86, 4.443, 0.118), (0.298, 0.35, 0.232), 0.015)
    blocks = (13, 9, 5)[m.lod]
    for i in range(blocks):
        key = i == blocks // 2
        outer = 0.98 + m.rng.uniform(-0.011, 0.013)
        high = 0.792 if key else outer - 0.254
        a, b = (i + 0.018) * pi / blocks, (i + 0.982) * pi / blocks
        corners = [
            (0.716 * cos(a), _SPRING + 0.47 * sin(a)),
            (outer * cos(a), _SPRING + high * sin(a)),
            (outer * cos(b), _SPRING + high * sin(b)),
            (0.716 * cos(b), _SPRING + 0.47 * sin(b)),
        ]
        face = 4.658 if key else m.rng.uniform(4.571, 4.599)
        plaque(
            m, "stone2" if key or i % 3 == 0 else "stone", corners, 4.32, face, 0.011
        )
    m.box("stone2", (0, 4.602, 0.08), (1.439, 0.815, 0.16), 0.017)
    if not m.lod:
        m.box("stone", (0.016, 4.996, 0.072), (1.362, 0.046, 0.087), 0.008)


def _staves(m):
    # 剖开中间四片木板，圆洞背面能直接看到室内光线。
    edges = [-0.648, -0.52, -0.39, -0.247, -0.126, 0, 0.126, 0.247, 0.38, 0.515, 0.648]
    if m.lod == 2:
        edges = [-0.648, -0.445, -0.22, 0, 0.22, 0.445, 0.648]
    for i, (left, right) in enumerate(zip(edges, edges[1:])):
        x0, x1 = left + 0.0015, right - 0.0015
        top0 = _SPRING + 0.399 * sqrt(1 - (x0 / 0.65) ** 2)
        top1 = _SPRING + 0.399 * sqrt(1 - (x1 / 0.65) ** 2)
        mat = "wood2" if i % 4 != 1 else "wood"
        face = m.rng.uniform(4.408, 4.413)
        low0 = low1 = 0.162
        if m.lod < 2 and abs(x0) < 0.247 and abs(x1) < 0.247:
            h0, h1 = (sqrt(0.25**2 - x**2) for x in (x0, x1))
            plaque(
                m,
                mat,
                [(x0, low0), (x1, low1), (x1, _PORTHOLE - h1), (x0, _PORTHOLE - h0)],
                4.334,
                face,
                0.003,
            )
            low0, low1 = _PORTHOLE + h0, _PORTHOLE + h1
        plaque(
            m, mat, [(x0, low0), (x1, low1), (x1, top1), (x0, top0)], 4.334, face, 0.003
        )
    for z in (0.353, 1.112, 1.952):
        m.box("wood", (0, 4.308, z), (1.252, 0.077, 0.115), 0.006)
    m.box("wood", (0, 4.423, 0.236), (1.277, 0.047, 0.108), 0.007)
    if m.lod == 0:
        m.box("oak", (0, 4.444, 0.289), (1.274, 0.019, 0.024), 0.003)
        for i in range(10):
            m.cyl(
                "iron",
                (0.572 - i * 0.127, 4.445, 0.24),
                (0.572 - i * 0.127, 4.459, 0.24),
                0.014,
                7,
                0.007,
            )


def _oculus(m):
    z = _PORTHOLE
    m.cyl("glass" if m.lod < 2 else "bottle", (0, 4.38, z), (0, 4.417, z), 0.225, 24)
    hoop(m, "wood", 0, 4.416, z, 0.233, 0.233, 0.095, 24)
    if m.lod == 2:
        return
    hoop(m, "brass", 0, 4.442, z, 0.199, 0.199, 0.023, 24)
    hoop(m, "oak", 0, 4.451, z, 0.256, 0.256, 0.02, 24)
    for slope in (-1, 1):
        for offset in (-0.105, 0, 0.105):
            a = offset / sqrt(2)
            b = sqrt(0.199**2 - offset**2) / sqrt(2)
            y = 4.429 + 0.004 * slope
            m.cyl(
                "iron",
                (a - b, y, z - slope * (a + b)),
                (a + b, y, z - slope * (a - b)),
                0.008,
                6,
            )
    if m.lod == 0:
        for i in range(12):
            x0, z0 = 0.23 * cos(i * pi / 6), z + 0.23 * sin(i * pi / 6)
            m.cyl("brass", (x0, 4.45, z0), (x0, 4.473, z0), 0.011, 7, 0.005)


def _hinge(m, z):
    # 左侧门轴，铁叶渐细。分支卷曲贴在竖板上。
    outline = [
        (0.644, z - 0.047),
        (0.644, z + 0.047),
        (0.094, z + 0.024),
        (0.028, z),
        (0.094, z - 0.024),
    ]
    plaque(m, "iron", outline, 4.405, 4.439, 0.003)
    m.cyl("iron", (0.624, 4.449, z - 0.09), (0.624, 4.449, z + 0.09), 0.025, 9)
    if m.lod:
        return
    for x in (0.555, 0.412, 0.263, 0.114):
        m.cyl("brass", (x, 4.436, z), (x, 4.451, z), 0.013, 7, 0.007)
    for s in (-1, 1):
        path = [
            (0.45, z),
            (0.39, z + s * 0.049),
            (0.335, z + s * 0.089),
            (0.293, z + s * 0.103),
            (0.253, z + s * 0.099),
            (0.229, z + s * 0.077),
            (0.232, z + s * 0.052),
            (0.258, z + s * 0.046),
            (0.272, z + s * 0.068),
        ]
        tube(m, "iron", path, 4.418, 0.021, 0.024)
        m.cyl(
            "iron",
            (0.624, 4.449, z + s * 0.079),
            (0.624, 4.449, z + s * 0.097),
            0.032,
            9,
        )


def _lock(m):
    x, z = -0.433, 1.122
    m.box("iron", (x, 4.424, z), (0.174, 0.041, 0.306), 0.013)
    m.cyl("brass", (x, 4.438, z + 0.055), (x, 4.503, z + 0.055), 0.047, 10, 0.031)
    hoop(m, "brass", x, 4.506, z - 0.014, 0.065, 0.077, 0.019)
    if m.lod == 0:
        for u in (-0.063, 0.063):
            for v in (-0.126, 0.126):
                m.cyl(
                    "brass", (x + u, 4.44, z + v), (x + u, 4.454, z + v), 0.01, 7, 0.007
                )
        m.cyl("brass", (x, 4.444, z - 0.086), (x, 4.452, z - 0.086), 0.039, 10)
        m.cyl("dark", (x, 4.451, z - 0.079), (x, 4.455, z - 0.079), 0.009, 8)
        plaque(
            m,
            "dark",
            [(x, z - 0.077), (x - 0.009, z - 0.107), (x + 0.009, z - 0.107)],
            4.451,
            4.454,
        )


def doorway(m):
    """在 2.4 m 中开间放置 1.30 m 净宽的拱门，门槛顶面离街面 0.16 m。"""
    _opening(m)
    _masonry(m)
    _staves(m)
    _oculus(m)
    for z in (0.488, 1.135, 1.96):
        _hinge(m, z)
    _lock(m)
