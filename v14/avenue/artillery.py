"""希干希纳两处墙顶布景。保留两种视角的轨向，炮架为静态外观道具。"""

from math import cos, sin, tau, sqrt
from .portals.shell import Shape, fresh

ROOT = "WallArtillery"
INNER = "Inner_Longitudinal"
SOUTH = "South_Transverse"
CENTRES = (-6.0, 6.0)
SETBACK = 1.898


def _cast(m):
    # 炮身母线与宽窄不同的箍环。内缘后方用暗片收口。
    n = 20 if m.lod else 64
    contour = [
        (1.245, 0.055),
        (1.225, 0.109),
        (1.157, 0.126),
        (1.09, 0.088),
        (1.068, 0.09),
        (1.008, 0.253),
        (0.93, 0.337),
        (0.816, 0.407),
        (0.763, 0.415),
        (0.744, 0.449),
        (0.64, 0.449),
        (0.622, 0.407),
        (0.50, 0.396),
        (0.476, 0.42),
        (0.431, 0.42),
        (0.41, 0.393),
        (-0.22, 0.354),
        (-0.25, 0.38),
        (-0.32, 0.38),
        (-0.344, 0.345),
        (-0.428, 0.334),
        (-0.45, 0.347),
        (-0.494, 0.347),
        (-0.512, 0.331),
        (-1.464, 0.286),
        (-1.484, 0.302),
        (-1.57, 0.302),
        (-1.59, 0.28),
        (-2.103, 0.269),
        (-2.13, 0.292),
        (-2.22, 0.301),
        (-2.321, 0.327),
        (-2.43, 0.327),
        (-2.462, 0.304),
        (-2.462, 0.212),
        (-2.438, 0.19),
        (-2.03, 0.19),
    ]
    vertices = [
        (r * cos(tau * i / n), y, 1.70 + 0.069 * y + r * sin(tau * i / n))
        for y, r in contour
        for i in range(n)
    ]
    rows = len(contour) - 1
    for j in range(rows):
        faces = [(i, (i + 1) % n, n + (i + 1) % n, n + i) for i in range(n)]
        # 从尾到口，外法线指向径向，最后两段内折进入暗部。
        key = (
            "soot"
            if j >= rows - 2
            else "band"
            if j in (9, 13, 17, 21, 25, 31)
            else "cast"
        )
        m.poly(key, vertices[n * j : n * (j + 2)], faces)
    m.face("soot", vertices[-n:])
    m.face("cast", vertices[:n][::-1])


def _handwheel(m, side):
    x = side * 0.934
    y, z = 0.62, 1.19
    n = 16 if m.lod else 40
    m.cyl("iron", (x * 0.65, y, z), (x, y, z), 0.063, 12)
    points = [
        (x, y + 0.261 * cos(tau * i / n), z + 0.261 * sin(tau * i / n))
        for i in range(n)
    ]
    for i, (p, q) in enumerate(zip(points, points[1:] + points[:1])):
        m.cyl("band", p, q, 0.022, 7)
        if i % (n // 4) == 0:
            m.cyl("iron", (x, y, z), p, 0.018, 6)
    m.cyl("brass", (x, y, z), (x + side * 0.043, y, z), 0.053, 12)
    m.cyl("wood", points[0], (x + side * 0.15, y + 0.261, z), 0.029, 10)


def _bracket(m, sign):
    x = 0.462 * sign
    m.box("iron", (x, 0.01, 1.07), (0.206, 1.75, 0.146), 0.018)
    for idx, (lo, hi) in enumerate(
        [(-0.745, 0.83), (-0.598, 0.58), (-0.426, 0.323), (-0.361, 0.267)]
    ):
        m.box(
            "wood",
            (x, (lo + hi) * 0.5, 1.203 + idx * 0.14),
            (0.209, hi - lo, 0.142),
            0.012,
        )
    for y in [-0.28, 0.202]:
        m.box("band", (x + sign * 0.107, y, 1.39), (0.035, 0.092, 0.648), 0.008)
    m.cyl("iron", (0, -0.041, 1.69), (0.62 * sign, -0.041, 1.69), 0.171, 24)
    m.cyl("band", (0.62 * sign, -0.041, 1.69), (0.69 * sign, -0.041, 1.69), 0.113, 16)
    m.cyl("brass", (0.69 * sign, -0.041, 1.69), (0.711 * sign, -0.041, 1.69), 0.065, 8)
    if m.lod:
        return
    for y, z in [
        (-0.28, 1.20),
        (-0.28, 1.43),
        (0.2, 1.2),
        (0.2, 1.53),
        (0.475, 1.28),
        (-0.49, 1.25),
    ]:
        m.cyl("iron", (0.56 * sign, y, z), (0.617 * sign, y, z), 0.033, 8)
    _handwheel(m, sign)


def _carriage(m, south):
    for side in (-1, 1):
        x = 0.747 * side
        m.box("iron", (x, 0, 0.511), (0.183, 2.23, 0.17), 0.009)
        for y in [-0.84, 0.84]:
            m.cyl("cast", (x - 0.112, y, 0.358), (x + 0.112, y, 0.358), 0.191, 18)
            m.cyl("band", (x - 0.133, y, 0.358), (x - 0.102, y, 0.358), 0.217, 18)
            m.cyl("band", (x + 0.102, y, 0.358), (x + 0.133, y, 0.358), 0.217, 18)
            m.cyl("iron", (x - 0.17, y, 0.358), (x + 0.17, y, 0.358), 0.092, 10)
    if south:
        m.verts = [(y, -x, z) for x, y, z in m.verts]
    for i in range(10):
        m.box("wood", (0, 0.208 * (i - 4.5), 0.625), (2.147, 0.201, 0.128), 0.009)
    for side in [-1, 1]:
        m.box("iron", (side * 1.033, 0, 0.634), (0.099, 2.14, 0.17), 0.009)
        m.box("iron", (0, side * 1.04, 0.635), (2.047, 0.089, 0.161), 0.009)
    for z, r, r2, h, key in [
        (0.678, 1.014, 1.014, 0.102, "band"),
        (0.78, 0.958, 0.889, 0.162, "cast"),
        (0.942, 0.934, 0.934, 0.086, "iron"),
    ]:
        m.cyl(key, (0, 0, z), (0, 0, z + h), r, 24 if m.lod else 48, r2)
    if not m.lod:
        for i in range(24):
            a = tau * i / 24
            x, y = 0.866 * cos(a), 0.866 * sin(a)
            m.cyl("band", (x, y, 1.023), (x, y, 1.064), 0.037, 6)
            m.cyl(
                "iron",
                (x * 1.128, y * 1.128, 0.777),
                (x * 1.128, y * 1.128, 0.814),
                0.029,
                6,
            )
    for sign in [-1, 1]:
        _bracket(m, sign)
    _cast(m)


def _track(m, length):
    steps = round(length / 0.52)
    for i in range(steps):
        y = length * (0.5 - (i + 0.5) / steps)
        m.box("wood", (0, y, 0.032), (2.31, 0.177, 0.064), 0.009)
        for sign in (-1, 1):
            if not m.lod:
                for offset in (0.113, -0.113):
                    x = sign * 0.747 + offset
                    m.box("iron", (x, y, 0.085), (0.078, 0.104, 0.046), 0.007)
                    m.cyl("band", (x, y, 0.097), (x, y, 0.126), 0.024, 6)
    for side in (-1, 1):
        for z, width, depth, key in [
            (0.078, 0.17, 0.032, "iron"),
            (0.114, 0.054, 0.061, "iron"),
            (0.151, 0.11, 0.032, "band"),
        ]:
            for i in range(steps):
                y = length * (0.5 - (i + 0.5) / steps)
                m.box(key, (side * 0.747, y, z), (width, length / steps, depth), 0)
        for end in (-1, 1):
            m.box(
                "iron",
                (side * 0.747, end * (length * 0.5 - 0.15), 0.261),
                (0.14, 0.21, 0.195),
                0.015,
            )


def _gear(m, sign):
    # 带护角的木箱，给平台增加常见尺寸的参照物。
    for i in range(2):
        x, y = sign * (2.066 + i * 0.28), 1.92 + i * 0.84
        m.box("dark", (x, y, 0.304), (1.0, 0.698, 0.60), 0.01)
        for n in range(5):
            m.box("wood", (x + (n - 2) * 0.202, y, 0.626), (0.197, 0.727, 0.049), 0.004)
            for s in (-1, 1):
                m.box(
                    "wood",
                    (x + (n - 2) * 0.202, y + s * 0.358, 0.31),
                    (0.197, 0.035, 0.607),
                    0.003,
                )
        for s in (-1, 1):
            m.box("wood", (x + s * 0.511, y, 0.306), (0.037, 0.71, 0.61), 0.004)
            m.box("iron", (x + s * 0.367, y, 0.654), (0.063, 0.77, 0.022), 0.004)
            for t in (-1, 1):
                m.box(
                    "iron",
                    (x + s * 0.367, y + t * 0.382, 0.322),
                    (0.063, 0.019, 0.644),
                    0.003,
                )
        m.box("iron", (x, y - 0.389, 0.516), (0.138, 0.024, 0.178), 0.01)


def models(spec, lod):
    """每件道具以本地米制生成，返回所属集合、标识、几何及世界位置。"""
    shape = Shape.load(spec)
    for group in (INNER, SOUTH):
        south = group == SOUTH
        radius = shape.far - SETBACK
        center_y = shape.center - radius if south else shape.front(0) + SETBACK
        if south:
            tracks = fresh("CrossRail", lod)
            _track(tracks, 36)
            tracks.verts = [
                (y, shape.center - sqrt((radius + x) ** 2 - y * y), z + shape.top)
                for x, y, z in tracks.verts
            ]
            yield group, "Rail_South", tracks, (0, center_y, shape.top)
        for x in CENTRES:
            tag = ("South" if south else "Inner") + ("_West" if x < 0 else "_East")
            y = (
                shape.center - sqrt(radius**2 - x * x)
                if south
                else shape.front(x) + SETBACK
            )
            if not south:
                tracks = fresh("LongRail", lod)
                _track(tracks, 13.5)
                origin = (x, shape.center, shape.top)
                # 内轨从靠近门缘处开始，车架居中在两根钢轨之间。
                tracks.verts = [
                    (x + u, v + shape.center - 0.69, w + shape.top)
                    for u, v, w in tracks.verts
                ]
                yield group, "Rail_" + tag, tracks, origin
            body = fresh(tag, lod)
            _carriage(body, south)
            if not lod:
                _gear(body, 1 if x > 0 else -1)
            sine = x / radius if south else 0
            cosine = sqrt(1 - sine**2)
            body.verts = [
                (x + u * cosine - v * sine, y + u * sine + v * cosine, w + shape.top)
                for u, v, w in body.verts
            ]
            yield group, "Cannon_" + tag, body, (x, y, shape.top)
