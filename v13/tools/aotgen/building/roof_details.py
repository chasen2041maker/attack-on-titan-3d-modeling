"""街侧老虎窗与带两根陶管的炉灶烟囱。"""

from math import atan, pi

from .roof_tiles import (
    DORMER_Y,
    SLOPE,
    STACK_X,
    STACK_Y,
    TILE_COLORS,
    TILE_WIDTH,
    deck,
    tile,
)

FRONT_X = 3.05
RIDGE = 13.50
DORMER_PITCH = 1.20
DEPTH = 8 * TILE_WIDTH
VERGE_X = 3.27
OVERHANG = 1.005


def _cheeks(m):
    # 窗洞保留木框内的实际进深，侧墙下端藏入主坡。
    y = DORMER_Y
    x = FRONT_X
    for side in (-1, 1):
        y0 = y + side * 0.793
        m.box("ochre", (2.402, y0, 11.682), (1.266, 0.112, 1.592))
        m.box("wood", (x, y0, 11.655), (0.158, 0.149, 1.50), 0.008)
        m.box("wood", (2.398, y0, 12.328), (1.428, 0.177, 0.123))
        m.beam("wood2", (2.071, y0, 12.293), (3.026, y0, 11.226), 0.137, 0.142)
        m.box("plaster", (x - 0.061, y + side * 0.667, 11.708), (0.106, 0.151, 1.544))
    m.box("dark", (x - 0.15, y, 11.712), (0.08, 1.369, 1.535))
    m.box("glass", (x - 0.045, y, 11.729), (0.02, 1.233, 1.122), 0.001)
    m.box("wood", (x, y, 11.16), (0.305, 1.727, 0.143), 0.008)
    m.box("wood", (x, y, 12.315), (0.174, 1.716, 0.151), 0.008)
    m.box("wood2", (x - 0.021, y, 11.059), (0.134, 1.47, 0.134))
    for offset in (-0.618, 0, 0.618):
        m.box("wood2", (x + 0.024, y + offset, 11.719), (0.153, 0.122, 1.131))
    if m.lod < 2:
        for offset in (-0.31, 0.31):
            m.box("wood2", (x + 0.008, y + offset, 11.719), (0.074, 0.039, 1.137))
        for z in (11.524, 11.894):
            m.box("wood2", (x + 0.013, y, z), (0.075, 1.209, 0.035))
        m.box("oak", (x + 0.138, y, 11.237), (0.119, 1.778, 0.036))


def _pediment(m):
    y = DORMER_Y
    x = FRONT_X
    pts = [(y - 0.83, 12.318), (y + 0.83, 12.318), (y, 13.418)]
    verts = [(a, b, h) for a in (x - 0.145, x + 0.013) for b, h in pts]
    m.poly(
        "plaster",
        verts,
        [(2, 1, 0), (3, 4, 5), (0, 1, 4, 3), (1, 2, 5, 4), (2, 0, 3, 5)],
    )
    m.box("wood", (x + 0.019, y, 12.851), (0.156, 0.144, 1.098))
    for s in (-1, 1):
        m.beam(
            "wood",
            (x + 0.056, y + s * 0.724, 12.331),
            (x + 0.056, y, 13.344),
            0.133,
            0.116,
        )
        m.beam(
            "wood2",
            (x + 0.037, y + s * 0.389, 12.35),
            (x + 0.037, y, 12.85),
            0.094,
            0.092,
        )
    if not m.lod:
        m.cyl("oak", (x + 0.053, y, 12.645), (x + 0.131, y, 12.645), 0.123, 12)
        m.cyl("iron", (x + 0.131, y, 12.645), (x + 0.149, y, 12.645), 0.065, 8)


def _dormer_slope(m, side):
    y = DORMER_Y
    x0, x1 = VERGE_X - DEPTH, VERGE_X
    edge = y + side * OVERHANG
    z = RIDGE - DORMER_PITCH * OVERHANG
    m.beam("wood", (x1, y, RIDGE - 0.099), (x1, edge, z - 0.099), 0.125, 0.148)
    m.beam(
        "wood2",
        (x1 + 0.079, y, RIDGE + 0.007),
        (x1 + 0.079, edge, z + 0.007),
        0.055,
        0.077,
    )
    m.beam("wood2", (x1, edge, z - 0.08), (1.99, edge, z - 0.08), 0.119, 0.141)
    ends = [(x0, y, RIDGE), (x1, y, RIDGE), (x1, edge, z), (x0, edge, z)]
    if side < 0:
        ends.reverse()
    m.face("roof3" if m.lod else "wood", ends)
    m.face("wood", [(x, y0, h - 0.033) for x, y0, h in ends[::-1]])
    if m.lod:
        return
    for col in range(8):
        x = x1 - TILE_WIDTH * (col + 0.5)
        for row in range(5):
            offset = OVERHANG * (1 - row / 5)
            point = (x, y + side * offset, RIDGE - offset * DORMER_PITCH)
            if point[2] < deck(x, point[1]) - 0.43:
                continue
            tile(
                m,
                point,
                atan(DORMER_PITCH),
                side * pi / 2,
                m.rng.choice(TILE_COLORS),
                edge=row == 0 or col == 0,
            )
    # 斜天沟贴着两坡交线，引水到正坡。
    m.beam("iron", (1.028, y, 13.549), (1.962, edge, 12.37), 0.109, 0.117)
    for k in (0.192, 0.49, 0.874):
        cy = y + side * k
        z = RIDGE - k * DORMER_PITCH - 0.111
        m.cyl("iron", (x1 + 0.053, cy, z), (x1 + 0.086, cy, z), 0.018, 7)


def dormer(m):
    """构造东坡老虎窗。m 与主屋面共享材质、实例库和随机种子。"""
    _cheeks(m)
    _pediment(m)
    for side in (-1, 1):
        _dormer_slope(m, side)
    count = 6 if not m.lod else 1
    for k in range(count):
        x = VERGE_X + 0.079 - k * DEPTH / count
        m.cyl(
            "roof",
            (x - DEPTH / count - 0.02, DORMER_Y, RIDGE - 0.021),
            (x, DORMER_Y, RIDGE - 0.021),
            0.118,
            10,
            0.131,
        )
    if not m.lod:
        # 端瓦包住两坡交角，切断天光从接缝漏进三角楣的路径。
        m.cyl(
            "roof3",
            (3.305, DORMER_Y, RIDGE - 0.049),
            (3.419, DORMER_Y, RIDGE - 0.049),
            0.148,
            16,
            0.156,
        )
        m.cyl(
            "roof",
            (3.416, DORMER_Y, RIDGE - 0.049),
            (3.434, DORMER_Y, RIDGE - 0.049),
            0.13,
            16,
            0.113,
        )
        m.cyl(
            "iron",
            (3.433, DORMER_Y, RIDGE - 0.049),
            (3.446, DORMER_Y, RIDGE - 0.049),
            0.028,
            8,
        )


def _flashing(m):
    # 铅皮包脚跟随主坡。较高的烟囱背坡接缝负责分水。
    x, y = STACK_X, STACK_Y
    for s in (-1, 1):
        px = x + s * 0.446
        height = deck(px, y)
        m.box("iron", (px, y, height + 0.144), (0.077, 0.934, 0.43))
        if not m.lod:
            m.box("iron", (px, y, height + 0.349), (0.086, 0.957, 0.043))
            for offset in (-0.39, 0.0, 0.39):
                m.cyl(
                    "iron",
                    (px, y + offset, height + 0.293),
                    (px + s * 0.054, y + offset, height + 0.293),
                    0.017,
                    8,
                )
        m.box(
            "iron",
            (px + s * 0.075, y, deck(px + s * 0.075, y) + 0.148),
            (0.31, 1.057, 0.027),
            rot=(0, atan(SLOPE), 0),
        )
        m.beam(
            "iron",
            (x - 0.46, y + s * 0.449, deck(x - 0.46, y) + 0.174),
            (x + 0.46, y + s * 0.449, deck(x + 0.46, y) + 0.174),
            0.268,
            0.082,
        )
        if not m.lod:
            m.box(
                "iron",
                (x, y + s * 0.483, deck(x, y) + 0.139),
                (1.651, 0.209, 0.026),
                rot=(0, atan(SLOPE), 0),
            )


def _brick(m, mat, point, size, axis, sign):
    # 灰缝实体一直延伸到距砖面约一厘米。只构造外壁、侧口与迎光斜角。
    x, y, z = point
    dx, dy, dz = (d / 2 for d in size)
    half = (dy, dx)[axis]
    depth = (dx, dy)[axis]
    verts = []
    for d, b in ((-depth, 0), (depth - 0.005, 0), (depth, 0.005)):
        for along, high in ((-1, -1), (1, -1), (1, 1), (-1, 1)):
            u = along * (half - b)
            offset = (sign * d, sign * u) if not axis else (-sign * u, sign * d)
            verts.append((x + offset[0], y + offset[1], z + high * (dz - b)))
    faces = [(8, 9, 10, 11)]
    for i in range(8):
        j = i + 1 if i % 4 != 3 else i - 3
        faces.append((i, j, j + 4, i + 4))
    m.poly(mat, verts, faces)


def _brick_courses(m):
    x, y = STACK_X, STACK_Y
    height = 0.097
    for row in range(20):
        z = 13.052 + (row + 0.5) * height
        long = row % 2 == 0
        # 交替砌筑，短边两砖、长边三砖，两侧边角不重叠。
        for s in (-1, 1):
            for col in range(3):
                a = (col - 1) * 0.284
                b = s * (0.352 + m.rng.uniform(-0.005, 0.005))
                px, py = (x + a, y + b) if long else (x + b, y + a)
                if z < deck(px, py) - 0.23:
                    continue
                size = (0.273, 0.143, 0.087) if long else (0.143, 0.273, 0.087)
                mat = m.rng.choice(
                    ("brick", "brick", "brick", "brick", "roof", "roof4")
                )
                _brick(m, mat, (px, py, z), size, int(long), s)
            for col in (-1, 1):
                a = col * 0.14
                b = s * (0.354 + m.rng.uniform(-0.004, 0.004))
                px, py = (x + b, y + a) if long else (x + a, y + b)
                if z < deck(px, py) - 0.23:
                    continue
                size = (0.143, 0.27, 0.085) if long else (0.27, 0.143, 0.085)
                _brick(m, "brick", (px, py, z), size, int(not long), s)


def _pots(m):
    x, y = STACK_X, STACK_Y
    for side in (-1, 1):
        a = x + side * 0.204
        top = 15.86 + side * 0.049
        mat = "roof" if side > 0 else "roof3"
        m.cyl("brick", (a, y, 15.21), (a, y, 15.43), 0.199, 12, 0.155)
        m.cyl(mat, (a, y, 15.39), (a, y, top), 0.154, 14, 0.141)
        m.cyl("dark", (a, y, top), (a, y, top + 0.006), 0.114, 14)
        if not m.lod:
            for b, r in (
                (15.366, 0.188),
                (15.455, 0.167),
                (top - 0.092, 0.157),
                (top - 0.051, 0.171),
            ):
                m.cyl("brick", (a, y, b), (a, y, b + 0.047), r, 14, r - 0.003)


def chimney(m):
    """生成东坡砖砌烟囱，包含压顶、防水包边和双烟道。输入 m 为本级 Mesh。"""
    x, y = STACK_X, STACK_Y
    m.box(
        "mortar" if not m.lod else "brick", (x, y, 13.815), (0.823, 0.827, 2.382), 0.008
    )
    if not m.lod:
        _brick_courses(m)
    for z, width, h, mat in (
        (14.927, 0.927, 0.10, "brick"),
        (15.036, 0.985, 0.139, "roof3"),
        (15.158, 1.042, 0.132, "stone"),
        (15.241, 0.933, 0.064, "brick"),
    ):
        m.box(mat, (x, y, z), (width, width, h), 0.012)
    if m.lod < 2:
        _flashing(m)
    _pots(m)
