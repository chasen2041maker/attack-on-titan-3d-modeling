"""弧外草场和北面围田，主路、土辙与两侧草甸共用同一层网格。"""

from math import asin, cos, pi, sin
from aotgen.core.geometry import Mesh, seeded
from avenue.streets.pavement import ROAD_MIN_Y, ROAD_MAX_Y
from quay.river.outflow import _blend
from quay.river.channel import TAIL_DEPTH
from .river import ROWS, STRIDE, JOIN_STEPS, shore


LIP = -0.049
EXTENT = 838
ROAD = (-5.67, -4.24, -1.45, -0.93, 0.93, 1.45, 4.24, 5.67)
TRACKS = ("ridge", "ride", "track", "ride", "track", "ride", "ridge")
GRASSES = ("lea", "hollow", "hay", "sward", "sward", "lea", "orchard", "rye", "hay")


def _a(x, y):
    return (
        10.2
        + 4.16 * sin(x * 0.023 + y * 0.009)
        + 3.7 * cos(x * 0.012 - y * 0.032)
        + 1.53 * sin(x * 0.056 + y * 0.037)
        + 0.58 * cos(y * 0.099)
        + 0.8 * sin(x * 0.11 - y * 0.074)
    )


def _road(m, a, b):
    for j, key in enumerate(TRACKS):
        points = [a[j], a[j + 1], b[j + 1], b[j]]
        _panel(m, key, points)


def _panel(m, key, pts):
    a, b, c = pts[:3]
    flip = (b[0] - a[0]) * (c[1] - a[1]) < (c[0] - a[0]) * (b[1] - a[1])
    m.poly(key, pts[::-1] if flip else pts, [(0, 1, 2), (0, 2, 3)])


def _portion(j, n, h):
    if j in (0, n):
        return j / n
    return (
        j + 0.379 * sin(0.51 * j + h * 0.016) + 0.21 * sin(0.177 * j - h * 0.044)
    ) / n


def _tone(row, col, zone):
    # 田界随沟槽弯曲，长短不等的地块由不同作物分隔。
    a = (col + zone * 3) // (4 + zone % 3)
    b = (row + int(4 * sin(a * 1.933))) // (6 + (a % 4))
    code = (a * 167 + b * 271 + zone * 19) % len(GRASSES)
    if row < 2:
        return "sward"
    return GRASSES[code]


def _seam(m, c, j, side, a, b, tone):
    """旧岸每六排接一个缓坡。三角扇使用每一枚实际岸顶，不留 T 形开边。"""
    if j >= JOIN_STEPS // STRIDE:
        _panel(m, tone, [a[0], a[1], b[1], b[0]])
        return
    points = [
        shore(c, TAIL_DEPTH * (j * STRIDE + k) / JOIN_STEPS, side)
        for k in range(STRIDE + 1)
    ]
    middle = STRIDE // 2
    for k in range(STRIDE):
        inner = a[1] if k < middle else b[1]
        pts = [points[k], inner, points[k + 1]]
        m.face(tone, pts[::side])
    m.face(tone, [points[middle], a[1], b[1]][::side])


def _parcel(m, lines, zone, c=None, side=0):
    hedges = []
    for j, (a, b) in enumerate(zip(lines, lines[1:])):
        for k in range(len(a) - 1):
            tone = _tone(j, k, zone)
            if side and k == 0:
                _seam(m, c, j, side, a, b, "lea")
                continue
            _panel(m, tone, [a[k], a[k + 1], b[k + 1], b[k]])
            if j < 3 or k < 1:
                continue
            if _tone(j, k - 1, zone) != tone and (k + zone * 7) % 3 == 1:
                hedges.append((a[k], b[k]))
            if _tone(j - 1, k, zone) != tone and (j + zone) % 4 == 2:
                hedges.append((a[k], a[k + 1]))
    return hedges


def _south(c):
    shape = c.shape
    edge = shape.far - 0.48
    first = shape.center - ROAD_MIN_Y
    length = EXTENT - first
    return [edge, first] + [first + length * i / 45 for i in range(1, 46)]


def _wing(c, r, side, n):
    d = r - c.shape.far
    shift = _blend(20, 173, d) * (-56 + 37 * sin(d * 0.025)) + 27 * _blend(167, 271, d)
    start = asin((shift + side * ROAD[-1]) / r)

    def point(angle):
        x = r * sin(angle)
        y = c.shape.center - r * cos(angle)
        v = _blend(4, 147, d) * _blend(0, 71, c.shape.center - y)
        v *= 0.19 + 0.81 * _blend(6, 90, abs(x - shift))
        z = LIP + v * _a(x, y)
        return x, y, z

    row = []
    for j in range(n + 1):
        u = _portion(j, n, d)
        row.append(point(start + (side * pi / 2 - start) * u))
    road = [point(asin((shift + x) / r)) for x in ROAD]
    return row, road


def south(c, seed):
    """以门洞为中心延展车辙，横断面均在弧形外墙之外。"""
    mesh = Mesh(seeded(seed, "BD_Downland"), 2)
    hedges = []
    for side in (-1, 1):
        land = []
        tracks = []
        for r in _south(c):
            row, road = _wing(c, r, side, 83)
            land.append(row)
            tracks.append(road)
        hedges += _parcel(mesh, land, 4 + side)
        for prev, nxt in zip(land, land[1:]):
            a, b = prev[-1], nxt[-1]
            _panel(mesh, "sward", [a, b, (b[0], c.north, LIP), (a[0], c.north, LIP)])
        if side > 0:
            for a, b in zip(tracks[1:], tracks[2:]):
                _road(mesh, a, b)
    return mesh, hedges


def _avenue(c, t):
    h = t - (ROAD_MAX_Y - c.north)
    return (
        -79 * _blend(0, 118, h)
        - 95 * _blend(78, 279, h)
        + 83 * _blend(259, 432, h)
        + 26 * _blend(14, 93, h) * sin(h * 0.031)
    )


def _uphill(c, t, x):
    lane = abs(x - _avenue(c, t))
    v = _blend(0, 86, t) * (0.52 + 0.48 * _blend(7, 83, lane))
    return LIP + _a(x, c.north + t) * v


def _north_wing(c, t, side, n):
    x, y, z = shore(c, t, side)
    limit = _avenue(c, t) + ROAD[-1] if side < 0 else EXTENT
    if side < 0 and x < limit + 7:
        raise ValueError(("北路逼近河岸", t, x, limit))
    points = [(x, y, z)]
    for j in range(1, n + 1):
        u = _portion(j, n, t)
        xx = x + (limit - x) * u
        f = _blend(0, 0.761, u)
        zz = z + (_uphill(c, t, xx) - z) * f
        points.append((xx, y, zz))
    return points


def north(c, seed):
    """北岸两块田地由原河湾隔开。近岸贴合原排坐标，远处保持路面平缓。"""
    m = Mesh(seeded(seed, "BD_Upland"), 2)
    hedges = []
    for side in (-1, 1):
        rows = [_north_wing(c, t, side, 13 if side < 0 else 47) for t in ROWS]
        hedges += _parcel(m, rows, 3 + side, c, side)
    western = []
    paths = []
    for t in ROWS:
        edge = _avenue(c, t)
        y = c.north + t

        def point(x):
            return x, y, _uphill(c, t, x)

        western.append(
            [
                point(edge + ROAD[0] - (EXTENT + edge + ROAD[0]) * _portion(k, 58, t))
                for k in range(59)
            ]
        )
        paths.append([point(edge + r) for r in ROAD])
    hedges += _parcel(m, western, 8)
    for j, (a, b) in enumerate(zip(paths, paths[1:])):
        if b[0][1] <= ROAD_MAX_Y:
            continue
        if a[0][1] < ROAD_MAX_Y:
            a = [(x, ROAD_MAX_Y, -0.047) for x, _, _ in a]
        _road(m, a, b)
    return m, hedges
