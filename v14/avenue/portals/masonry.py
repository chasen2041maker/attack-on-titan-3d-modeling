"""墙体构造层。以同一放样坐标排石、勒脚、施工缝、泄水口与压顶。"""

from math import ceil, cos, sin, pi

from aotgen.layout import waterfront_wall as v13
from .shell import fresh, SPRING, RISE, SLUICE_SPRING, SLUICE_RISE, GATE_HALF


def rotate_back(m, offset, t, axis=0):
    """把刚生成的构件绕竖轴转半周，保持朝向和法线。"""
    m.verts[offset:] = [(axis * 2 - x, t - y, z) for x, y, z in m.verts[offset:]]


def _cornices(m, s, a, b, back):
    start = len(m.verts)
    # 弧墙每段不超过 5 m，弦高在 9 mm 内；帽石比墙面多挑出 42 cm。
    n = ceil((b - a) / (4.98 if m.lod == 0 else 7.65))
    pitch = (b - a) / n
    for i in range(n):
        x = a + pitch * (i + 0.5)
        for z, h, w, key in [
            (1.035, 2.31, 0.32, "quay"),
            (2.24, 0.19, 0.39, "stone"),
            (s.top - 0.83, 0.38, 0.285, "curb"),
            (s.top - 0.237, 0.45, 0.42, "stone"),
        ]:
            m.box(key, (x, -w / 2 + 0.031, z), (pitch - 0.018, w + 0.062, h), 0)
        if m.lod == 0 or abs(x) < 55:
            for z in (14.04, 25.89, 37.75):
                m.box("curb", (x, -0.07, z), (pitch - 0.021, 0.204, 0.104), 0)
        if i % 4 == 1:
            _drain(m, x, s.top)
    if back:
        rotate_back(m, start, s.thickness, (a + b) * 0.5)


def _drain(m, x, top):
    m.box("wall", (x, -0.039, top / 2), (0.31, 0.33, top - 3), 0)
    m.box("stone", (x, -0.185, 1.19), (0.88, 0.63, 2.45), 0)
    m.box("curb", (x, -0.268, 2.47), (0.94, 0.65, 0.175), 0)
    m.box("stone", (x, -0.20, top - 1.97), (0.85, 0.72, 1.61), 0)
    m.box("dark", (x, -0.593, top - 2.01), (0.5, 0.1, 0.54), 0)
    m.box("curb", (x, -0.64, top - 2.31), (0.81, 1.36, 0.14), 0)
    if not m.lod:
        for dx in (-0.316, 0.316):
            m.box("stone", (x + dx, -0.70, top - 2.146), (0.14, 1.18, 0.20), 0)


def _ashlar(m, x0, x1, z0, z1):
    # 石面收口到灰缝深处，背后有连续的结构墙。边缘倾斜，缺角随石序变化。
    key = m.rng.choices(["wall", "curb", "stone"], [0.86, 0.08, 0.06])[0]
    y = -m.rng.uniform(0.024, 0.067)
    d = m.rng.uniform(0.015, 0.029)
    if not m.lod:
        base = [(x0, 0.003, z0), (x1, 0.003, z0), (x1, 0.003, z1), (x0, 0.003, z1)]
        table = [
            (x0 + d, y, z0 + d),
            (x1 - d, y, z0 + d),
            (x1 - d, y, z1 - d),
            (x0 + d, y, z1 - d),
        ]
        m.poly(
            key,
            base + table,
            [(4, 5, 6, 7), (0, 1, 5, 4), (1, 2, 6, 5), (2, 3, 7, 6), (3, 0, 4, 7)],
        )
    else:
        m.face(key, [(x0, y, z0), (x1, y, z0), (x1, y, z1), (x0, y, z1)])


def _blocks(m, a, b, z, h):
    rows = ceil((h - z) / 1.435)
    step = (h - z) / rows
    for j in range(rows):
        n = ceil((b - a) / m.rng.uniform(1.77, 1.98))
        pitch = (b - a) / n
        left = a
        for k in range(n + j % 2):
            right = min(b, a + pitch * (k + 1 - (j % 2) / 2))
            _ashlar(
                m,
                left + 0.008,
                right - 0.008,
                z + j * step + 0.009,
                z + (j + 1) * step - 0.009,
            )
            left = right


def facing(s, arc, lod):
    """近门两面均排独立砌石，远处分段泄水，弧墙终点让出拼接剖面。"""
    key = "KW_ArcFacing" if arc else "KW_MariaFacing"
    m = fresh(key, lod)
    limit = s.end - 2.4 if arc else s.near - 2.4
    runs = [(-limit, -GATE_HALF), (GATE_HALF, limit)]
    if not arc:
        runs = [runs[0], (GATE_HALF, s.water - s.whalf), (s.water + s.whalf, limit)]
    for back in (False, True):
        for a, b in runs:
            _cornices(m, s, a, b, back)
        start = len(m.verts)
        span = 42 if not lod else 16
        for a, b in [(-span, -GATE_HALF), (GATE_HALF, span)]:
            _blocks(m, a, b, 2.36, s.top - 1.135)
        _blocks(m, -GATE_HALF, GATE_HALF, 17.17, s.top - 1.135)
        m.box("curb", (0, -0.073, 25.89), (11.981, 0.208, 0.103), 0)
        m.box("curb", (0, -0.073, 37.75), (11.981, 0.208, 0.103), 0)
        for x in (-4, -0.0, 4):
            m.box("stone", (x, -0.171, s.top - 0.237), (3.982, 0.501, 0.45), 0)
            m.box("curb", (x, -0.098, s.top - 0.83), (3.982, 0.373, 0.38), 0)
        if back:
            rotate_back(m, start, s.thickness)
    return key, m


def _sill(m, s, c, half, rise, spring, base):
    # 旧版拱券保留原石块分缝，城门与水闸采用不同跨径。
    n = 33 if base < 0 else 23
    v13._arch_ring(m, c, half, spring, rise, 1.16, 0.87, n, "stone")
    v13._arch_ring(m, c, half + 1.16, spring, rise + 1.16, 0.28, 1.02, 19, "curb")
    for side in (-1, 1):
        col = c + side * (half + 0.57)
        count = ceil((spring - base) / 0.875)
        dz = (spring - base) / count
        for i in range(count):
            key = "stone" if i % 3 else "curb"
            m.box(
                key,
                (col, -0.431, base + dz * (i + 0.5)),
                (1.155, 0.977, dz - 0.013),
                0.029,
            )
        m.box("curb", (col, -0.477, spring - 0.25), (1.63, 1.341, 0.41), 0.026)


def _lining(m, s):
    # 拱腹按拱轴划分为拱环，拱脚与竖向贴面衔接。
    slices = 32 if not m.lod else 18
    count = ceil(s.thickness / (1.64 if not m.lod else 3.7))
    step = s.thickness / count
    for i in range(count):
        a = i * step + 0.016
        b = (i + 1) * step - 0.016
        r = GATE_HALF - (0.22 if i in (0, count - 1, count // 2) else 0.117)
        for j in range(slices):
            f = (j + 0.008) * pi / slices
            g = (j + 0.992) * pi / slices

            def pt(q, y, d):
                return (-d * cos(q), y, SPRING + d * sin(q))

            points = [
                pt(angle, y, d)
                for d in (r, GATE_HALF + 0.039)
                for angle, y in ((f, a), (f, b), (g, b), (g, a))
            ]
            m.poly(
                "stone" if (i + j) % 3 else "quay",
                points,
                [(0, 1, 2, 3), (0, 4, 5, 1), (1, 5, 6, 2), (2, 6, 7, 3), (3, 7, 4, 0)],
            )
        for side in (-1, 1):
            for k in range(10):
                m.box(
                    "curb" if k % 3 else "quay",
                    (
                        side * (r + GATE_HALF + 0.025) / 2,
                        (a + b) / 2,
                        (k + 0.5) * SPRING / 10,
                    ),
                    (GATE_HALF - r + 0.025, b - a, SPRING / 10 - 0.011),
                    0,
                )


def _crown(m):
    # 上部悬挑托臂和折线冠石。保留门徽中央轮廓。
    for j in range(-6, 7):
        u = 1.455 * j
        m.box("stone", (u, -1.035, 24.12), (1.437, 2.32, 0.633), 0.025)
        m.box("curb", (u, -1.182, 24.661), (1.437, 2.649, 0.434), 0.029)
        m.box("wall", (u, -0.634, 25.12), (1.44, 1.53, 0.54), 0.024)
        m.box("stone", (u, -0.801, 25.531), (1.457, 1.924, 0.277), 0.019)
        m.panel(
            "stone",
            [
                (u - 0.242, 22.88),
                (u + 0.242, 22.88),
                (u + 0.308, 23.78),
                (u - 0.308, 23.78),
            ],
            -1.39,
            0.042,
        )
        m.box("curb", (u, -0.915, 23.655), (0.765, 1.982, 0.253), 0.014)


def gate_stone(s, lod):
    m = fresh("portal", lod)
    _lining(m, s)
    for back in (False, True):
        start = len(m.verts)
        _sill(m, s, 0, GATE_HALF, RISE, SPRING, 0)
        mark = len(m.keys)
        v13._gate_piers(m, 0, GATE_HALF, s.top, True)
        m.keys[mark:] = ["curb" if k == "trim" else k for k in m.keys[mark:]]
        _crown(m)
        if back:
            rotate_back(m, start, s.thickness)
    return m


def sluice(s, lod):
    """保留原来北门的闸梁和分水墩；不向南侧另开水道。"""
    m = fresh("sluice", lod)
    t = s.thickness
    for back in (False, True):
        start = len(m.verts)
        _sill(m, s, s.water, s.whalf, SLUICE_RISE, SLUICE_SPRING, -3.0)
        for side in (-1, 1):
            x = s.water + side * (s.whalf + 2.41)
            m.box("wall", (x, -0.49, 5.98), (2.71, 1.47, 17.7), 0)
            m.box("curb", (x, -0.59, 14.91), (3.16, 2.15, 0.46), 0)
        m.box("stone", (s.water, -0.47, 13.52), (2 * s.whalf + 5, 1.31, 0.55), 0)
        m.box("stone", (s.water, -0.16, s.top - 0.262), (2 * s.whalf, 0.51, 0.50), 0)
        if back:
            rotate_back(m, start, t, s.water)
    for side in (-1, 1):
        x = s.water + side * s.whalf * 0.68
        m.box("wall", (x, t / 2, 2.91), (1.06, t - 0.58, 11.76), 0)
        m.box("curb", (x, t / 2, 3.68), (1.53, t - 0.33, 0.47), 0)
    m.box("stone", (s.water, t / 2, 4.23), (s.whalf * 2, t - 0.86, 0.72), 0)
    m.box("curb", (s.water, t / 2, 4.68), (s.whalf * 2, t - 0.57, 0.25), 0)
    return m
