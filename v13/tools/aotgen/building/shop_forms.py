"""药剂铺的弧形线脚、铁花与回转器皿。坐标和全宽均以米计。"""

from math import cos, hypot, sin, tau

from ..core.geometry import cross, dot, sub


def _join(m, mat, rings, closed=False):
    """沿同序的多边形截面缝合，首尾开放的轨迹用端面封口。"""
    n = len(rings[0])
    size = len(rings) * n
    faces = []
    points = [v for ring in rings for v in ring]
    if not closed:
        faces.extend([list(reversed(range(n))), list(range(size - n, size))])
    for base in range(0, size if closed else size - n, n):
        for j in range(n):
            a = base + j
            b = base + (j + 1) % n
            c, d = (b + n) % size, (a + n) % size
            # 扭曲截面在相邻面上有不同的切线。按各自平面投影，保证倒角纹理密度。
            u, v, w = (sub(points[k], points[a]) for k in (b, c, d))
            if abs(dot(cross(u, v), w)) > 1e-12:
                faces.extend(((a, b, c), (a, c, d)))
            else:
                faces.append((a, b, c, d))
    m.poly(mat, points, faces)


def turned(m, mat, at, profile, n=10, phase=0):
    """从下向上按 (高度, 半径) 放样，截面错相可改变瓶身受光。"""
    x, y, z = at
    xy = [(cos(tau * j / n + phase), sin(tau * j / n + phase)) for j in range(n)]
    rings = [[(x + r * dx, y + r * dy, z + h) for dx, dy in xy] for h, r in profile]
    _join(m, mat, rings)


def tube(m, mat, points, plane, width, depth=None, *, closed=False, side=False, n=6):
    """在横向立面或侧面沿连续曲线弯制一根杆，避免逐段堆放圆柱端盖。"""
    depth = width if depth is None else depth
    rings = []
    for i, (u, v) in enumerate(points):
        before = points[i - 1] if closed or i else points[0]
        after = (
            points[(i + 1) % len(points)]
            if closed or i + 1 < len(points)
            else points[-1]
        )
        dx, dz = after[0] - before[0], after[1] - before[1]
        scale = width / (2 * hypot(dx, dz))
        section = []
        for j in range(n):
            c = scale * cos(tau * j / n)
            d = depth * sin(tau * j / n) / 2
            a, b = u + dz * c, v - dx * c
            section.append((plane - d, a, b) if side else (a, plane + d, b))
        rings.append(section)
    _join(m, mat, rings, closed)


def hoop(m, mat, u, plane, z, rx, rz, gauge, steps=16, *, side=False):
    """制作竖立的门环、铁链或管状包边。侧面构件的 u 沿纵深方向。"""
    path = [
        (u + rx * cos(tau * i / steps), z + rz * sin(tau * i / steps))
        for i in range(steps)
    ]
    tube(m, mat, path, plane, gauge, closed=True, side=side)


def plaque(m, mat, polygon, start, stop, bevel=0.0, *, side=False):
    """拉伸凸多边形并在两面压出窄斜边。侧向时使用 YZ 截面。"""
    us, vs = zip(*polygon)
    area = sum(u * vs[i - 1] - v * us[i - 1] for i, (u, v) in enumerate(polygon))
    # 正向 Y 和正向 X 观察时截面绕序正好相反。
    outer = list(reversed(polygon)) if (area < 0) != side else polygon
    layers = [(start, 0), (stop, 0)]
    if bevel and not m.lod:
        layers = [(start, bevel), (start + bevel, 0), (stop - bevel, 0), (stop, bevel)]
    cu = sum(us) / len(us)
    cv = sum(vs) / len(vs)
    rings = []
    for plane, inset in layers:
        su, sv = 2 * inset / (max(us) - min(us)), 2 * inset / (max(vs) - min(vs))
        ring = []
        for u, v in outer:
            a = u + (cu - u) * su
            b = v + (cv - v) * sv
            ring.append((plane, a, b) if side else (a, plane, b))
        rings.append(ring)
    _join(m, mat, rings)
