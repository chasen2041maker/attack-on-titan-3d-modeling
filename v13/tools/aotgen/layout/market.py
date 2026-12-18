"""白模集市。以三角撑、退台石井与遮篷的形制建立行人尺度。"""

from math import cos, sin, pi, tau, atan2
from aotgen.core.geometry import Mesh, seeded
from aotgen.layout.street_height import SQUARE_Z


def _course(m, z, h, inner, outer, shift, mat):
    n = (18, 12, 9)[m.lod]
    for i in range(n):
        start = (i + shift) * tau / n + 0.006
        end = (i + 1 + shift) * tau / n - 0.006
        arc = [
            (r * cos(a), r * sin(a), k)
            for k in (z, z + h)
            for a, r in ((start, inner), (start, outer), (end, outer), (end, inner))
        ]
        m._prism(mat, arc, 4)


def _pail(m, x, y, z):
    m.cyl("wood", (x, y, z), (x, y, z + 0.32), 0.15, 12, 0.19)
    for level, r in ((0.036, 0.16), (0.29, 0.192)):
        m.cyl("iron", (x, y, z + level), (x, y, z + level + 0.03), r, 12)
    for i in range(6):

        def at(j):
            return (x + 0.189 * cos(pi * j / 6), y, z + 0.3 + 0.195 * sin(pi * j / 6))

        m.cyl("iron", at(i), at(i + 1), 0.014, 5)


def _canopy(m):
    # 双坡小瓦顶，留出可读的木制卷扬机和摇柄。
    for s in (-1, 1):
        m.box("wood", (s * 0.916, 0, 1.843), (0.158, 0.189, 2.18), 0)
        m.box("trim", (s * 0.916, 0, 2.69), (0.247, 2.049, 0.18), 0)
        m.box("roof", (0, s * 0.574, 3.07), (2.89, 1.405, 0.108), 0, (-s * 0.539, 0, 0))
        for v in (-1, 1):
            m.beam(
                "wood",
                (s * 0.916, 0, 2.016),
                (s * 0.916, v * 0.767, 2.667),
                0.091,
                0.114,
                0,
            )
            m.beam(
                "trim",
                (s * 1.21, 0, 3.347),
                (s * 1.21, v * 1.154, 2.645),
                0.112,
                0.101,
                0,
            )
    m.box("trim", (0, 0, 3.467), (3.064, 0.214, 0.159), 0)
    m.cyl("wood", (-1.12, 0, 1.82), (1.22, 0, 1.82), 0.091, 12)
    if m.lod == 2:
        return
    m.beam("iron", (1.17, 0, 1.82), (1.17, 0.25, 1.61), 0.05, 0.06, 0)
    m.cyl("wood", (1.144, 0.25, 1.61), (1.46, 0.25, 1.61), 0.043, 9)
    for j in range(8):
        m.cyl(
            "fabric",
            (j * 0.043 - 0.175, 0, 1.82),
            (j * 0.043 - 0.136, 0, 1.82),
            0.142,
            12,
        )
    m.cyl("wood", (0.12, 0.119, 0.342), (0.12, 0.119, 1.82), 0.018, 7)
    if not m.lod:
        _pail(m, -0.38, -0.874, 1.02)
        for i in range(7):
            for s in (-1, 1):
                m.beam(
                    "trim",
                    ((i - 3) * 0.423, 0, 3.481),
                    ((i - 3) * 0.423, s * 1.17, 2.778),
                    0.035,
                    0.037,
                    0,
                )


def _well(m):
    _course(m, -0.02, 0.181, 0.693, 1.291, 0, "trim")
    for i in range(3):
        _course(m, 0.163 + 0.229 * i, 0.226, 0.71, 1.02, i % 2 * 0.5 + 0.5, "stone")
    _course(m, 0.851, 0.169, 0.613, 1.143, 0, "trim")
    m.cyl("dark", (0, 0, 0.01), (0, 0, 0.095), 0.717, 20)
    _canopy(m)
    return [(1.29 * cos(i * tau / 12), 1.29 * sin(i * tau / 12)) for i in range(12)]


def _merchant(m, w):
    m.box("wood", (0, 0.501, 0.466), (w - 0.216, 0.743, 0.939), 0)
    m.box("trim", (0, 0.489, 0.961), (w - 0.091, 0.858, 0.096), 0)
    if m.lod == 2:
        return
    for i in range(4):
        x = (i - 1.5) * (w - 0.29) * 0.25
        m.box("wood", (x, 0.499, 1.071), ((w - 0.36) * 0.246, 0.636, 0.149), 0)
        if m.lod:
            continue
        for j in range(6):
            a = x + (j % 3 - 1) * 0.162
            b = 0.5 + (j // 3 - 0.5) * 0.161
            h = m.rng.uniform(0.125, 0.192)
            m.ball("leaf" if i % 2 else "stone", (a, b, 1.15), (0.159, 0.15, h), 5, 3)
    for i in range(6):
        m.box(
            "wood",
            ((i - 2.5) * (w - 0.27) / 6, 0.88, 0.49),
            ((w - 0.31) / 6, 0.034, 0.825),
            0,
        )


def _cloth(m, w, pitch):
    bands = 9 if not m.lod else 5
    strips = 5 if not m.lod else 2

    def surface(u, v):
        x = (u / bands - 0.5) * (w + 0.29)
        t = v / strips
        height = (
            2.979 - pitch * t - 0.117 * sin(pi * t) - 0.102 * cos(x * pi / (w + 0.29))
        )
        return x, -1.168 + 2.41 * t, height

    for i in range(bands):
        key = "fabric" if i % 2 else "trim"
        for j in range(strips):
            m.face(
                key,
                [
                    surface(i, j),
                    surface(i + 1, j),
                    surface(i + 1, j + 1),
                    surface(i, j + 1),
                ],
            )
        a, b = surface(i, strips), surface(i + 1, strips)
        pts = [a]
        for j in range(5):
            x = a[0] + (b[0] - a[0]) * j / 4
            pts.append(
                (
                    x,
                    a[1] + 0.017,
                    a[2] + (b[2] - a[2]) * j / 4 - 0.128 - 0.092 * sin(pi * j / 4),
                )
            )
        m.face(key, [*pts, b][::-1])


def _stall(m, w, pitch):
    for sign in (-1, 1):
        a = sign * (w - 0.117) / 2
        m.box("wood", (a, -0.884, 1.467), (0.105, 0.105, 2.945), 0)
        m.box("wood", (a, 0.919, 1.457 - pitch / 2), (0.106, 0.106, 2.926 - pitch), 0)
        m.beam("trim", (a, -1.082, 2.897), (a, 1.123, 2.918 - pitch), 0.106, 0.091, 0)
        if m.lod < 2:
            m.beam(
                "wood",
                (a, 0.914, 2.347 - pitch),
                (a - sign * 0.593, 0.914, 2.867 - pitch),
                0.079,
                0.06,
                0,
            )
            m.beam("wood", (a, -0.856, 0.078), (a, 0.892, 1.715), 0.069, 0.085, 0)
    m.box("wood", (0, 0.915, 2.837 - pitch), (w + 0.128, 0.078, 0.11), 0)
    m.box("wood", (0, -0.884, 2.801), (w + 0.104, 0.124, 0.137), 0)
    _cloth(m, w, pitch)
    _merchant(m, w)
    return [(-w / 2, -0.961), (w / 2, -0.961), (w / 2, 0.974), (-w / 2, 0.974)]


def _place(m, origin, xy, width, pitch):
    start = len(m.verts)
    theta = atan2(xy[0], -xy[1]) if width else -0.483
    c, s = cos(theta), sin(theta)

    def to_world(x, y):
        return (origin[0] + xy[0] + c * x - s * y, origin[1] + xy[1] + s * x + c * y)

    polygon = _stall(m, width, pitch) if width else _well(m)
    m.verts[start:] = [(*to_world(x, y), z + SQUARE_Z) for x, y, z in m.verts[start:]]
    return [to_world(x, y) for x, y in polygon]


def market(spec, seed, lod):
    """按市场中心布置井和五座篷摊，保留道路中心线和公共建筑入口。"""
    m = Mesh(seeded(seed, "SM_Market"), lod)
    origin = spec["sample_block"]["market"]["center_m"]
    sites = (
        ((0, 0), 0, 0),
        ((-6.29, -1.58), 3.246, 0.552),
        ((-7.91, 3.44), 3.688, 0.598),
        ((-4.42, 6.41), 3.257, 0.452),
        ((7.86, 0.37), 3.455, 0.537),
        ((5.43, 5.43), 3.218, 0.479),
    )
    solids = [_place(m, origin, *site) for site in sites]
    yield "SM_Market", m, solids
