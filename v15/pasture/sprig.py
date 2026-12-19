"""叶片、秆和枝的几何基元。每个面各自投影 UV，细窄分枝不共用整株包围盒。"""

from math import cos, sin

from aotgen.core.geometry import add, sub, mul


def ray(azimuth, reach, height=0.0):
    return reach * cos(azimuth), reach * sin(azimuth), height


def mix(a, b, t):
    return add(a, mul(sub(b, a), t))


def ribbon(m, tone, a, b, angle, half):
    """窄杆从 a 到 b，宽度为 half 的两倍，向端点逐渐收细。"""
    w = ray(angle, half)
    v = mul(w, 0.75)
    m.face(tone, [sub(a, w), add(a, w), add(b, v), sub(b, v)])


def blade(m, tone, a, b, tip, left):
    """宽叶沿 a 与 b 的连线向外生长，到 tip 收为尖，叶鞘保留较窄基部。"""
    w = mul(left, 0.64)
    points = [sub(a, w), add(a, w), add(b, left), sub(b, left), tip]
    m.poly(tone, points, [(0, 1, 2), (0, 2, 3), (3, 2, 4)])


def leaflet(m, tone, base, axis, side, fold=0.0):
    """在侧枝上做一片梭形叶。指定 fold 时沿中脉起脊。"""
    mid = add(base, mul(axis, 0.48))
    ring = [base, sub(mid, side), add(base, axis), add(mid, side)]
    if not fold:
        m.face(tone, ring)
        return
    points = [*ring, add(mid, (0, 0, fold))]
    m.poly(tone, points, [(i, (i + 1) % 4, 4) for i in range(4)])
