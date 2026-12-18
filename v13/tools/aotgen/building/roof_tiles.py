"""以刚体变换铺设陶瓦，并构造连续带微挠度的承瓦面。"""

from math import atan, cos, pi, sin

RUN = 4.05
EAVE_Z = 9.56
SLOPE = 1.30
RIDGE_Z = EAVE_Z + RUN * SLOPE
DORMER_Y = 2.42
STACK_X = 1.02
STACK_Y = -1.0
BACK = -3.87
FRONT = 5.94
COLUMNS = 36
COURSES = 21
TILE_WIDTH = (FRONT - BACK) / COLUMNS
TILE_LENGTH = 0.376
TILE_COLORS = ("roof", "roof4", "roof", "roof4", "roof", "roof3", "roof2")
SAG_M = 0.118
GUTTER_X = 4.15
OUTLET_Y = 5.25


def sag(y):
    """在单栋屋面范围内取屋脊挠度，输入纵向位置，返回向下的米数。"""
    return SAG_M * (1 - ((y - 1) / 5) ** 2) + 0.012 * sin(y * 1.25)


def deck(x, y):
    """返回未铺瓦时的屋面标高，X 可取两坡，超出檐口时作直线延长。"""
    return RIDGE_Z - abs(x) * SLOPE - sag(y) * (1 - 0.68 * abs(x) / RUN)


def _strip(m, mat, rings):
    # 断面按朝行进方向观察的顺时针排列，侧面共享顶点。
    n = len(rings[0])
    faces = [tuple(reversed(range(n)))]
    for i in range(len(rings) - 1):
        a = i * n
        for j in range(n):
            b, c = a + j, a + (j + 1) % n
            faces.append((b, c, c + n, b + n))
    faces.append(tuple(range((len(rings) - 1) * n, len(rings) * n)))
    m.poly(mat, [pt for ring in rings for pt in ring], faces)


def _pantile(m, mat, variant, edge):
    # 背面由望板和下一排的搭接段遮住，只在滴水边保留外露的瓦底。
    half = TILE_WIDTH / 2 + 0.001
    crest = (0.034, 0.029, 0.038)[variant]
    shape = [
        (half, 0.006),
        (0.106, crest - 0.003),
        (0.083, crest + 0.001),
        (0.058, crest - 0.004),
        (0.004, 0.001),
        (-half, 0.006),
    ]
    verts = []
    for x, bevel in ((-TILE_LENGTH, 0.0), (-0.003, 0.0), (0, 0.003)):
        for y, z in shape:
            chip = 0.013 if variant == 2 and y == half else 0
            stop = x + (
                0 if x == -TILE_LENGTH else 0.006 * (1 - (y / half) ** 2) - chip
            )
            lift = 0.015 + 0.024 * (x / TILE_LENGTH + 1)
            verts.append((stop, y * (1 - bevel / half), lift + z - bevel))
    n = len(shape)
    faces = [(i, i + 1, i + 1 + n, i + n) for i in range(2 * n - 1) if i != n - 1]
    verts.extend(
        [(verts[-1][0], -half + 0.003, 0.018), (verts[-n][0], half - 0.003, 0.018)]
    )
    faces.append(tuple(range(2 * n, 3 * n + 2)))
    if edge:
        verts.extend([(-TILE_LENGTH, -half, 0.003), (-TILE_LENGTH, half, 0.003)])
        a = 3 * n
        faces.extend(
            [
                (a, a + 2, a + 3, a + 1),
                (n - 1, a + 2, a, a - 1, 2 * n - 1),
                (0, n, 2 * n, a + 1, a + 3),
            ]
        )
    m.poly(mat, verts, faces)


def tile(m, point, pitch, yaw, mat, roll=0, edge=False):
    """在给定檐口坐标实例化单片瓦，坡度和朝向以弧度传递，按材质和截面复用。"""
    variant = m.rng.randrange(3)
    key = f"PanTile_{mat}_{variant}" + ("_Edge" if edge else "")
    m.instance(
        key,
        point,
        (roll, pitch, yaw),
        lambda child: _pantile(child, mat, variant, edge),
    )


def _main_tiles(m, side):
    for col in range(COLUMNS):
        y = BACK + (col + 0.5) * TILE_WIDTH
        pitch = atan(SLOPE - sag(y) * 0.68 / RUN)
        roll = side * (sag(y - 0.1) - sag(y + 0.1)) / 0.2 * cos(pitch)
        for row in range(COURSES):
            x = RUN * (1 - row / COURSES)
            if side > 0 and 1.92 < x < 2.97 and abs(y - DORMER_Y) < 0.65:
                continue
            mat = m.rng.choice(TILE_COLORS)
            if side > 0 and abs(y - STACK_Y) < 0.67 and x < 1.65:
                mat = m.rng.choice(("roof3", "roof3", "roof", "roof4"))
            elif side > 0 and (y - 4.45) ** 2 + (x - 2.68) ** 2 < 0.51:
                mat = m.rng.choice(("roof2", "roof4", "roof2", "roof"))
            point = (
                side * (x + m.rng.uniform(-0.004, 0.004)),
                y,
                deck(x, y) + m.rng.uniform(-0.003, 0.003),
            )
            tile(
                m,
                point,
                pitch,
                (0 if side > 0 else pi) + m.rng.uniform(-0.004, 0.004),
                mat,
                roll + m.rng.uniform(-0.01, 0.01),
                edge=row == 0,
            )


def _deck_surface(m, side, samples):
    # 覆盖面底部是可从下方看到的檐板。瓦片压在面板上，外缘留滴水鼻。
    rings = []
    for y in samples:
        x = RUN - 0.088
        inner = deck(0, y)
        outer = deck(x, y)
        ring = [
            (0, y, inner),
            (side * x, y, outer),
            (side * x, y, outer - 0.116),
            (0, y, inner - 0.116),
        ]
        rings.append(ring if side > 0 else ring[::-1])
    _strip(m, "wood" if not m.lod else "roof", rings)


def _ridge_cap(m, material, end):
    # 墙头两片保留可见内壁，中央的承插搭接仅保留外轮廓和边缘。
    rings = []
    steps = 8
    for x, r in (
        (-0.22, 0.154),
        (0.145, 0.164),
        (0.156, 0.182),
        (0.19, 0.182),
        (0.196, 0.173),
    ):
        outer = [
            (x, r * cos(i * pi / steps), r * sin(i * pi / steps))
            for i in range(steps + 1)
        ]
        inner = [
            (x, 0.134 * cos(i * pi / steps), 0.134 * sin(i * pi / steps))
            for i in reversed(range(steps + 1))
        ]
        rings.append(outer + inner if end else outer)
    if end:
        _strip(m, material, rings)
        return
    rings.append(inner[::-1])
    n = steps + 1
    faces = [
        (i, i + 1, i + n + 1, i + n)
        for i in range((len(rings) - 1) * n)
        if i % n != steps
    ]
    m.poly(material, [pt for ring in rings for pt in ring], faces)


def _ridge(m):
    if m.lod:
        m.beam("roof3", (0, BACK, deck(0, BACK)), (0, 1, deck(0, 1)), 0.23)
        m.beam("roof3", (0, 1, deck(0, 1)), (0, FRONT, deck(0, FRONT)), 0.23)
        return
    count = 26
    length = (FRONT - BACK) / count
    for index in range(count):
        y = BACK + (index + 0.5) * length
        tilt = atan((sag(y + 0.1) - sag(y - 0.1)) / 0.2)
        mat = m.rng.choice(("roof", "roof4", "roof", "roof3"))
        end = index in (0, count - 1)
        m.instance(
            "RidgePan_" + mat + ("_End" if end else ""),
            (0, y, deck(0, y) - 0.058),
            (0, tilt, pi / 2),
            lambda child, material=mat, lip=end: _ridge_cap(child, material, lip),
        )


def _lighter_rows(m, side, samples):
    # 中景保留每排瓦的下沿阴影和垂度，不复制高精瓦片。
    for row in range(COURSES):
        x = RUN * (1 - row / COURSES)
        rings = []
        for y in samples:
            z = deck(x, y)
            ring = [
                (side * (x - 0.213), y, z + 0.284),
                (side * x, y, z + 0.047),
                (side * x, y, z - 0.004),
            ]
            rings.append(ring if side > 0 else ring[::-1])
        _strip(m, "roof4" if row % 5 == 1 else "roof", rings)


def make_cover(m):
    """按模型级别生成双坡覆盖层、瓦面和脊瓦。m 需提供网格和实例生成接口。"""
    segments = (14, 6, 3)[m.lod]
    samples = [BACK + (FRONT - BACK) * i / segments for i in range(segments + 1)]
    for side in (-1, 1):
        _deck_surface(m, side, samples)
        if m.lod == 0:
            _main_tiles(m, side)
        elif m.lod == 1:
            _lighter_rows(m, side, samples)
    _ridge(m)
