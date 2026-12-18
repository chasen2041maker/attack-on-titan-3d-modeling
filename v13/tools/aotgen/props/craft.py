"""木工、编织与陶土道具共用的截面、索具、褶布与板条构件。"""

from math import sin, cos, tau, pi, hypot
from aotgen.core.geometry import add, sub, mul, rotate


def shift(m, start, offset, rot=(0, 0, 0)):
    """将最近制作的零件作刚体变换，不改动纹理尺度。"""
    m.verts[start:] = [add(rotate(v, rot), offset) for v in m.verts[start:]]


def rings(m, key, rows, closed=True, loop=False):
    """同顶点数的环形截面间以三角面连接；外壁按逆时针排列。"""
    count = len(rows[0])
    faces = []
    for row in range(len(rows) - 1 + int(loop)):
        lo = row * count
        hi = (row + 1) % len(rows) * count
        for i in range(count):
            j = (i + 1) % count
            a, b, c, d = lo + i, lo + j, hi + j, hi + i
            faces.extend(((a, b, c), (a, c, d)))
    vertices = [p for r in rows for p in r]
    if closed and not loop:
        faces.append(tuple(reversed(range(count))))
        # 先给起伏的袋口和石块顶面加三角扇，避免将非平面的整圈投影到一个平面。
        top = rows[-1]
        if any(p[2] != top[0][2] for p in top):
            center = len(vertices)
            vertices.append(tuple(sum(axis) / count for axis in zip(*top)))
            faces.extend((hi + i, hi + (i + 1) % count, center) for i in range(count))
        else:
            faces.append(tuple(range(hi, hi + count)))
    m.poly(key, vertices, faces)


def vessel(m, key, origin, profile, n=None, ratio=1, loop=False):
    """截面按（高，半径）自下而上，空心容器可向内翻口后收底。"""
    x, y, z = origin
    n = n or (16, 9, 6)[m.lod]
    rows = [
        [
            (x + r * cos(i * tau / n), y + r * ratio * sin(i * tau / n), z + h)
            for i in range(n)
        ]
        for h, r in profile
    ]
    rings(m, key, rows, loop=loop)


def line(m, key, pts, r):
    """沿折线架设六边形索具，合并近水平曲线的端点。"""
    path = list(pts)
    for a, b in zip(path, path[1:]):
        d = mul(sub(b, a), min(0.18, r * 0.18 / hypot(*sub(b, a))))
        m.cyl(key, sub(a, d), add(b, d), r, 6 if not m.lod else 4)


def hoop(m, key, center, r, width, depth, axis=2, n=None):
    """金属轮带或桶箍，轴向用 0/1/2 表示 X/Y/Z。"""
    start = len(m.verts)
    vessel(
        m,
        key,
        (0, 0, 0),
        (
            (-0.5 * depth, r),
            (0.5 * depth, r),
            (0.5 * depth, r - width),
            (-0.5 * depth, r - width),
        ),
        n=n,
        loop=True,
    )
    shift(m, start, center, ((0, pi / 2, 0), (-pi / 2, 0, 0), (0, 0, 0))[axis])


def cloth(m, cols, rows, vertex, shade):
    """经纬采样生成织物，shade 可以为色名或按格指定织物。"""
    points = [
        vertex(i / cols, j / rows) for j in range(rows + 1) for i in range(cols + 1)
    ]
    offset = len(m.faces)
    faces = []
    keys = []
    for j in range(rows):
        for i in range(cols):
            a = j * (cols + 1) + i
            b = a + cols + 1
            keys.extend([shade(i, j) if callable(shade) else shade] * 2)
            faces.extend(((a, a + 1, b + 1), (a, b + 1, b)))
    m.poly(keys[0], points, faces)
    m.keys[offset:] = keys


def tray(m, x, y, z, w=0.62, d=0.41, h=0.14, wood="trim"):
    """薄板条筐，适合按底部中心衔接货物。"""
    m.box("wood", (x, y, z + 0.013), (w - 0.012, d - 0.012, 0.026))
    for s in (-1, 1):
        m.box(wood, (x + s * (w - 0.023) * 0.5, y, z + h * 0.5), (0.023, d, h))
        m.box(wood, (x, y + s * (d - 0.022) * 0.5, z + h * 0.5), (w - 0.046, 0.022, h))
        if not m.lod:
            for t in (-1, 1):
                m.box(
                    "wood",
                    (x + s * (w * 0.5 - 0.042), y + t * (d * 0.5 - 0.04), z + h * 0.57),
                    (0.037, 0.032, h * 1.14),
                )
                m.cyl(
                    "iron",
                    (x + s * (w * 0.5 - 0.041), y + t * d * 0.5, z + h * 0.62),
                    (
                        x + s * (w * 0.5 - 0.041),
                        y + t * (d * 0.5 + 0.004),
                        z + h * 0.62,
                    ),
                    0.005,
                    6,
                )
