"""局部坐标单位米。丘顶、农庄与谷地位置为地形推定。"""

from math import sin, cos, hypot, exp, asin, pi, ceil
from aotgen.core.geometry import Mesh, seeded
from avenue.streets.pavement import ROAD_MIN_Y, ROAD_MAX_Y
from city.outskirts.fields import _avenue, ROAD, TRACKS, _panel, _tone, LIP
from city.outskirts.river import shore, BANK, bend, level
from quay.river.channel import TAIL_DEPTH, SAMPLES
from quay.river.outflow import _blend

OAK = (-61.0, 389.0)
FARM = (-211.0, 505.0)
CAMP = (74.0, -552.0)
SOUTH_LIMIT = 1610
NORTH_END = 1410
SPAN = 1540
WALK_NORTH = 1200
WALK_SOUTH = -1220
LANE = ROAD[-1]


def north_x(c, y):
    return _avenue(c, y - c.north) + 55 * _blend(814, 1320, y) * sin((y - 824) * 0.013)


def ridges(x, y):
    return (
        10.5
        + 4.18 * sin(0.019 * x + 0.004 * y)
        + 3.6 * cos(0.023 * y + 0.008 * x)
        + 1.44 * sin(0.048 * x - 0.029 * y)
        + 0.53 * cos(0.087 * y + 0.099 * x)
        + 0.17 * sin(0.142 * x + 0.17 * y)
    )


def plateau(x, y, center, sx, sy):
    return max(abs(x - center[0]) - sx, abs(y - center[1]) - sy, 0)


def upland(c, x, y):
    edge = abs(x - north_x(c, y))
    base = _blend(197, 302, y)
    dx, dy = x - OAK[0], y - OAK[1]
    blend = _blend(8, 77, hypot(dx, dy))
    height = 30.4 * exp(-((dx / 76) ** 2 + (dy / 78) ** 2))
    height += 6.2 * (1 - blend) + blend * ridges(x, y) * (
        0.4 + 0.60 * _blend(4, 45, edge)
    )
    height += _blend(520, 1230, max(abs(x), y)) * max(
        0, 46 + 29 * sin(x * 0.012 - y * 0.006) + 27 * cos(0.017 * y + 0.005 * x)
    )
    height += blend * 0.22 * sin(x * 0.21 + y * 0.11) * _blend(11, 42, edge)
    # 农庄使用同一块缓台，地基四周留出回坡，步道绕到台前。
    mix = 1 - _blend(0, 44, plateau(x, y, FARM, 35, 34))
    height = height * (1 - mix) + mix * 12.25
    return LIP + base * height


def south_x(d):
    return (
        _blend(6, 149, d) * (-36 + 31 * sin(0.018 * d))
        + 22 * _blend(125, 310, d)
        + _blend(330, 498, d) * (74 * sin(0.009 * d) + 21 * cos(0.014 * d))
    )


def downland(c, x, y):
    d = hypot(x, y - c.shape.center) - c.shape.far
    lane = abs(x - south_x(d))
    relief = ridges(x, y) + _blend(345, 1017, d) * (
        26 + 11 * sin(0.013 * x) + 18 * cos(0.017 * y - 0.008 * x)
    )
    v = (
        _blend(2, 143, d)
        * _blend(0, 101, c.shape.center - y)
        * (0.32 + 0.68 * _blend(4, 77, lane))
    )
    mix = 1 - _blend(0, 59, plateau(x, y, CAMP, 31, 28))
    return LIP + v * relief * (1 - mix) + mix * 7.9


def _road(m, a, b):
    for k, key in enumerate(TRACKS):
        _panel(m, key, [a[k], a[k + 1], b[k + 1], b[k]])


def _land(m, prev, row, j, zone):
    for k in range(len(row) - 1):
        a, b = prev[k : k + 2]
        d, e = row[k : k + 2]
        tone = _tone(j // 2, k // 2, zone) if k > 1 else "sward"
        if hypot(a[0] - OAK[0], a[1] - OAK[1]) < 47 + 11 * sin(
            a[0] * 0.064 + a[1] * 0.11
        ):
            tone = "sward"
        if plateau(*a[:2], FARM, 34, 24) < 1 or plateau(*a[:2], CAMP, 20, 20) < 0.1:
            tone = "ride"
        _panel(m, tone, [a, b, e, d])


def _interval(start, end, max_step):
    count = ceil((end - start) / max_step)
    return [start + (end - start) * i / count for i in range(1, count + 1)]


def _north_rows(c, walk):
    count = 64 if walk else 138
    t0 = c.north + TAIL_DEPTH
    return sorted(
        {c.north + TAIL_DEPTH * i / count for i in range(count + 1)}
        | {ROAD_MAX_Y}
        | set(_interval(t0, 449, 2.1))
        | set(_interval(449, 574, 3.6))
        | set(_interval(574, 861, 7.8))
        | set(_interval(861, NORTH_END, 13))
    )


def north(c, seed, walk):
    m = Mesh(seeded(seed, "Northland"), 2)
    last = None
    for j, y in enumerate(_north_rows(c, walk)):
        x = north_x(c, y)

        def p(xx):
            return (xx, y, upland(c, xx, y))

        left = [p(x + d) for d in ROAD]
        west = [p(x - LANE - (SPAN + x - LANE) * (i / 68) ** 1.69) for i in range(69)]
        banks = [shore(c, y - c.north, sign) for sign in (-1, 1)]
        inner = []
        east = []
        for a in range(62):
            k = a / 61
            q = x + LANE + k * (banks[0][0] - x - LANE)
            if q < x + LANE - 1e-4:
                raise ValueError(("北门道路与河道冲突", y))
            mix = _blend(0.72, 1, k)
            inner.append((q, y, upland(c, q, y) * (1 - mix) + mix * banks[0][2]))
            u = banks[1][0] + (SPAN - banks[1][0]) * k
            mix = _blend(0, 0.17, k)
            east.append((u, y, upland(c, u, y) * mix + (1 - mix) * banks[1][2]))
        if last:
            if last[0][0][1] >= ROAD_MAX_Y:
                _road(m, last[0], left)
            for i, strip in enumerate((west, inner, east), 1):
                _land(m, last[i], strip, j, i)
        last = left, west, inner, east
    return m


def stream(c, seed, walk):
    m = Mesh(seeded(seed, "NorthFork"), 2)
    old = None
    n = SAMPLES[int(walk)]
    for y in _north_rows(c, walk):
        t = y - c.north
        if t < TAIL_DEPTH - 1e-6:
            continue
        _, a, b = bend(c, t)
        water = [
            (x, y, level(x, y)) for x in [a + (b - a) * i / n for i in range(n + 1)]
        ]
        banks = [[shore(c, t, side, d) for d in BANK] for side in (-1, 1)]
        if old:
            for i in range(n):
                _panel(m, "water", [old[0][i], old[0][i + 1], water[i + 1], water[i]])
            for s in (0, 1):
                for i in range(len(BANK) - 1):
                    before = old[1][s]
                    now = banks[s]
                    key = "damp" if i < 2 else "hollow" if i < 6 else "lea"
                    _panel(m, key, [before[i], before[i + 1], now[i + 1], now[i]])
            _panel(m, "damp", [old[1][0][0], old[1][1][0], banks[1][0], banks[0][0]])
        old = water, banks
    return m


def _south_rows(c):
    first = c.shape.center - ROAD_MIN_Y
    return (
        [c.shape.far - 0.48, first]
        + _interval(first, 832, 5.6)
        + _interval(832, SOUTH_LIMIT, 12)
    )


def _wing(c, r, side):
    shift = south_x(r - c.shape.far)
    begin = asin((shift + side * LANE) / r)

    def site(a):
        x, y = r * sin(a), c.shape.center - r * cos(a)
        return x, y, downland(c, x, y)

    return [site(begin + (side * pi / 2 - begin) * (i / 87) ** 1.48) for i in range(88)]


def south(c, seed):
    m = Mesh(seeded(seed, "OuterVale"), 2)
    last = None
    for j, r in enumerate(_south_rows(c)):
        road = []
        for width in ROAD:
            x = south_x(r - c.shape.far) + width
            y = c.shape.center - (r * r - x * x) ** 0.5
            road.append((x, y, downland(c, x, y)))
        wings = [_wing(c, r, d) for d in (-1, 1)]
        if last:
            if j > 1:
                _road(m, last[0], road)
            for i, strip in enumerate(wings, 1):
                _land(m, last[i], strip, j, 4 + i)
                a, b = last[i][-1], strip[-1]
                _panel(m, "sward", [a, b, (b[0], c.north, LIP), (a[0], c.north, LIP)])
        last = road, *wings
    return m


def trace(c):
    """返回接入原路线的引导折线。两个门槛与城内道路相接。"""
    north_path = [(0, 196)] + [
        (north_x(c, y), y) for y in _north_rows(c, False) if 201 <= y <= WALK_NORTH
    ]
    south_path = [(0, -202)]
    for r in _south_rows(c)[1:]:
        x = south_x(r - c.shape.far)
        y = c.shape.center - (r * r - x * x) ** 0.5
        if y > WALK_SOUTH:
            south_path.append((x, y))
    return north_path, south_path
