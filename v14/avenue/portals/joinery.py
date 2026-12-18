"""两座晨间开启的木门。沿门洞侧墙折叠，门外、门内都能看见原盾徽。"""

from math import pi, cos, sin

from aotgen.layout import garrison
from .shell import fresh
from .masonry import rotate_back


def _stud(m, side, y, z):
    x = side * 5.298
    m.cyl("iron", (x, y, z), (x - 0.033 * side, y, z), 0.051, 8, 0.037)


def _ring(m, side, end):
    x = side * 5.25
    m.box("iron", (side * 5.39, end, 1.94), (0.14, 0.313, 0.39), 0.004)
    m.cyl("brass", (side * 5.31, end, 1.908), (x, end, 1.908), 0.071, 8)
    pts = [
        (x, end + 0.182 * cos(i * pi / 10), 1.733 + 0.181 * sin(i * pi / 10))
        for i in range(20)
    ]
    for p, q in zip(pts, pts[1:] + pts[:1]):
        m.cyl("iron", p, q, 0.028, 6)


def _leaf(m, side, start):
    # 六米一扇；宽度和合页轴位置以折起后的门扇位置表示。
    span = 5.988
    n = 16 if not m.lod else 10
    center = start + span / 2
    m.box("dark", (side * 5.742, center, 4.75), (0.112, span, 9.365), 0.008)
    for i in range(n):
        y = start + (i + 0.5) * span / n
        key = "wood" if i % 4 != 2 else "trim"
        m.box(key, (side * 5.585, y, 4.717), (0.268, span / n - 0.009, 9.258), 0.012)
    for y in (start + 0.135, start + span - 0.135):
        m.box("trim", (side * 5.418, y, 4.731), (0.103, 0.22, 9.302), 0.016)
    for low, high in [(0.72, 3.04), (3.51, 5.95), (6.43, 8.755)]:
        m.beam(
            "wood",
            (side * 5.416, start + 0.22, low),
            (side * 5.416, start + span - 0.22, high),
            0.172,
            0.11,
            0,
        )
    for z in (0.49, 3.274, 6.189, 8.995):
        m.box("iron", (side * 5.349, center, z), (0.108, span + 0.09, 0.235), 0.01)
        m.cyl(
            "iron",
            (side * 5.54, start, z - 0.362),
            (side * 5.54, start, z + 0.362),
            0.185,
            12,
        )
        m.box("iron", (side * 5.696, start - 0.247, z), (0.502, 0.219, 0.59), 0.009)
        if not m.lod:
            for i in range(12):
                _stud(m, side, start + 0.319 + i * 0.498, z)
            for dz in (-0.275, 0.275):
                m.cyl(
                    "brass",
                    (side * 5.54, start, z + dz),
                    (side * 5.54, start, z + dz + 0.04),
                    0.2,
                    14,
                )
    if not m.lod:
        _ring(m, side, start + span - 0.48)


def _torch(m, x):
    # 悬臂、灯罩、压条及玻璃分格。灯光由日照决定。
    m.box("iron", (x, -1.91, 4.45), (0.304, 0.20, 1.124), 0.012)
    m.beam("dark", (x, -1.876, 4.963), (x, -3.201, 4.963), 0.152, 0.165, 0.008)
    m.beam("iron", (x, -1.916, 4.173), (x, -2.706, 4.968), 0.109, 0.102, 0)
    y = -2.944
    m.cyl("iron", (x, y, 4.903), (x, y, 4.491), 0.034, 6)
    m.cyl("brass", (x, y, 4.211), (x, y, 4.58), 0.469, 6, 0.089)
    m.cyl("amber", (x, y, 3.532), (x, y, 4.223), 0.278, 6, 0.356)
    m.cyl("iron", (x, y, 3.492), (x, y, 3.598), 0.369, 6)
    for i in range(6):
        dx, dy = cos(pi * i / 3), sin(pi * i / 3)
        m.cyl(
            "iron",
            (x + 0.282 * dx, y + 0.282 * dy, 3.528),
            (x + 0.355 * dx, y + 0.355 * dy, 4.259),
            0.031,
            6,
        )


def _plaque(m):
    # 双玫瑰盾徽位于 20.33 m。金属角码与托座只在徽章外沿。
    m.box("stone", (0, -0.353, 20.522), (4.783, 0.808, 5.245), 0.045)
    for s in (-1, 1):
        x = s * 2.143
        m.box("quay", (x, -0.85, 20.612), (0.229, 0.381, 4.995), 0.016)
        for z in (18.52, 20.58, 22.676):
            m.box("iron", (x, -1.03, z), (0.264, 0.105, 0.285), 0.016)
            m.cyl("brass", (x, -1.04, z), (x, -1.194, z), 0.079, 8, 0.055)
        _torch(m, s * 8.77)
    m.box("curb", (0, -0.697, 23.172), (4.855, 1.565, 0.201), 0.023)
    m.box("curb", (0, -0.566, 17.868), (4.847, 1.151, 0.163), 0.019)
    if not m.lod:
        for s in (-1, 1):
            for j in range(4):
                x = s * (3.470 + 0.903 * j)
                m.box("stone", (x, -0.232, 20.125), (0.702, 0.554, 3.81), 0.025)
                m.box("quay", (x, -0.48, 20.125), (0.45, 0.262, 3.31), 0.025)
                m.box("curb", (x, -0.553, 20.125), (0.244, 0.238, 3.183), 0.019)


def carpentry(s, lod):
    m = fresh("wood", lod)
    for side in (-1, 1):
        _leaf(m, side, (s.thickness - 5.988) / 2)
    _plaque(m)
    start = len(m.verts)
    _plaque(m)
    rotate_back(m, start, s.thickness)
    return m


def emblem(s, lod, arc, back):
    """按门心切平面刚性放置，不对玫瑰网格施加弯曲变形或镜像。"""
    m = fresh("KW_Garrison", lod)
    garrison.crest(m, 0)
    if back:
        rotate_back(m, 0, s.thickness)
    sign = -1 if arc else 1
    y0 = s.center - s.radius + s.thickness / 2 if arc else s.center - s.thickness / 2
    m.verts = [(sign * x, y0 + sign * y, z) for x, y, z in m.verts]
    return m
