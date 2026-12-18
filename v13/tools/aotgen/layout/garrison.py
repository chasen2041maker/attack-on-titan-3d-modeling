"""驻屯兵团门徽。牌面用二维设计坐标，花瓣、叶脉、枝刺按法线方向起伏。"""

from math import cos, sin, pi, radians, hypot


CENTER_Z = 20.33
SCALE = 0.00524
ROSES = ((500, 193, 187, 0), (238, 534, 184, -0.34))
RINGS = ((0.012, 0.342, -51, 51), (0.342, 0.656, -24, 24), (0.656, 1, -11, 27))


def _shield(mesh, panel):
    outer = [(0, 1), (724, 1), (724, 744), (362, 915), (0, 744)]
    panel("edge", outer, 1.407, 0.10)
    panel("silver", [(3, 4), (721, 4), (721, 742), (362, 912), (3, 742)], 1.475, 1.398)
    panel(
        "field", [(14, 15), (710, 15), (710, 735), (362, 902), (14, 735)], 1.488, 1.46
    )
    panel(
        "silver", [(17, 18), (707, 18), (707, 733), (362, 898), (17, 733)], 1.502, 1.48
    )
    for side in (False, True):
        for k in (0, 1):
            dark = (
                [(40, 45), (347, 45), (347, 354), (40, 354)]
                if not k
                else [(40, 383), (347, 383), (347, 872), (40, 718)]
            )
            fill = (
                [(50, 54), (342, 54), (342, 348), (50, 348)]
                if not k
                else [(50, 389), (342, 389), (342, 858), (50, 711)]
            )
            for mat, pts, y in (("edge", dark, 1.509), ("field", fill, 1.517)):
                panel(mat, [(724 - x if side else x, z) for x, z in pts], y, y - 0.011)


def _curve(pt, t):
    u = 1 - t
    return tuple(
        a * u**3 + 3 * b * u * u * t + 3 * c * u * t * t + d * t**3
        for a, b, c, d in zip(*pt)
    )


def _twig(mesh, point, curve, amt, height, leaf=False):
    sections = (18, 12, 8)[mesh.lod]
    prior = None
    for j in range(sections + 1):
        t = j / sections
        x, y = _curve(curve, t)
        a, b = _curve(curve, t + 0.0005)
        scale = amt / hypot(a - x, b - y)
        scale *= (
            0.045 + sin(pi * t) ** 0.72
            if leaf
            else 0.15 + 0.85 * min(1, (1 - t) * 4 + 0.08)
        )
        dx, dy = (y - b) * scale, (a - x) * scale

        def p(u, v):
            return point(x + dx * u, y + dy * u, height + amt * SCALE * v)

        cross = [
            p(-1, 0),
            p(-0.43, 0.36),
            p(0, 0.17 if leaf else 0.45),
            p(0.48, 0.41),
            p(1, 0),
            p(0.91, -0.19),
            p(-0.91, -0.19),
        ]
        if prior:
            for i in range(len(cross)):
                k = (i + 1) % len(cross)
                mesh.face(
                    "silver" if i < 5 else "field",
                    [prior[i], prior[k], cross[k], cross[i]],
                )
        else:
            mesh.face("silver", cross[::-1])
        prior = cross
    mesh.face("silver", prior)


def _stemwork(mesh, point, panel):
    _twig(mesh, point, [(470, 525), (620, 678), (390, 813), (195, 906)], 11.6, 1.616)
    _twig(mesh, point, [(288, 752), (358, 815), (491, 888), (581, 896)], 12.4, 1.668)
    for pts in (
        [(211, 202), (250, 197), (277, 206), (298, 235)],
        [(433, 494), (458, 448), (478, 426), (533, 449)],
        [(668, 335), (667, 365), (687, 375), (714, 424)],
    ):
        _twig(mesh, point, pts, 28.5, 1.608, True)
    for x, y, angle in [
        (518, 524, -38),
        (470, 588, 167),
        (562, 632, 0),
        (464, 680, 207),
        (483, 776, 57),
        (359, 756, 178),
        (281, 777, 134),
    ]:
        a = radians(angle)
        shape = [
            (x + u * cos(a) - v * sin(a), y + u * sin(a) + v * cos(a))
            for u, v in ((-11, -13), (-11, 13), (18, 0))
        ]
        panel("field", shape, 1.570, 1.51)
        for p, q in zip(shape, shape[1:] + shape[:1]):
            mesh.face(
                "silver", [point(*p, 1.571), point(x, y, 1.613), point(*q, 1.571)]
            )


def _bud(center, point, r, angle, h):
    x, y, radius, turn = center
    # 三大瓣各分成几道弧形瓣缘。内圈以较大转角收进花心。
    a = angle + turn
    wave = abs(sin(4.5 * angle + 0.15)) ** 0.78
    rim = 0.931 + 0.110 * wave + 0.022 * cos(3 * angle - 1.13)
    factor = 1 + 0.047 * cos(3 * angle + 1.15)
    rho = radius * r * (factor + (rim - factor) * r**6)
    return point(x + rho * cos(a), y - 1.017 * rho * sin(a), h)


def _petal(mesh, center, point, ring, wedge):
    low, high, phase, twist = RINGS[ring]
    columns = (24, 14, 9)[mesh.lod]
    rows = (9, 6, 4)[mesh.lod]
    start = wedge * 2 * pi / 3 + radians(phase)
    base = 1.659 - ring * 0.018
    prior = None
    for k in range(rows + 1):
        f = min(1.0, k / (rows - 0.48))
        r = low + (high - low) * f
        edge = sin(f * pi) ** 0.58
        row = []
        for j in range(columns + 1):
            t = 0 if j == 0 else (j - 0.52) / (columns - 0.52)
            ang = start + t * 2 * pi / 3 + radians(twist) * (1 - cos(pi * f)) * 0.5
            swell = (0.033 + 0.070 * edge) * (max(0, sin(t * pi)) ** 0.36)
            ridge = base + swell + 0.016 * edge - 0.030 * f
            if not k or k == rows:
                ridge = base - 0.012 * f
            row.append(_bud(center, point, r, ang, ridge))
        if prior:
            for j in range(columns):
                seam = j == 0 or k == rows
                main = "wine" if (ring + wedge) % 3 == 1 else "rose"
                mesh.face(
                    "edge" if seam else main,
                    [prior[j], row[j], row[j + 1], prior[j + 1]],
                )
        prior = row
    if ring == 2:
        for a, b in zip(prior, prior[1:]):
            mesh.face("wine", [a, (a[0], -1.508, a[2]), (b[0], -1.508, b[2]), b])


def crest(mesh, x):
    """将四色盾面和两组九瓣玫瑰绘入给定网格。x 为米制内门中线。"""

    def point(u, v, relief):
        return (x + (u - 362) * SCALE, -relief, CENTER_Z + (458 - v) * SCALE)

    def panel(key, path, front, back):
        vertices = [point(a, b, 0) for a, b in path]
        mesh.panel(key, [(a, c) for a, _, c in vertices], -front, -back)

    _shield(mesh, panel)
    _stemwork(mesh, point, panel)
    for center in ROSES:
        a, b, r, _ = center
        mesh.cyl("wine", point(a, b, 1.51), point(a, b, 1.587), r * SCALE * 0.82, 30)
        for ring in range(len(RINGS)):
            for petal in range(3):
                _petal(mesh, center, point, ring, petal)


def unfold(mesh, lod, budget):
    """沿 Blender 选定的四边形对角线摊平浮雕，防止卷瓣处的投影在斜面上收缩。"""
    from collections import defaultdict
    from math import sqrt
    from mathutils import Vector

    tiles = defaultdict(list)
    mesh.calc_loop_triangles()
    for tri in mesh.loop_triangles:
        if len(mesh.polygons[tri.polygon_index].vertices) == 4:
            tiles[tri.polygon_index].append(set(tri.loops))
    uv = mesh.uv_layers["UV0"].data

    def co(loop):
        return mesh.vertices[mesh.loops[loop].vertex_index].co

    for index, (face_a, face_b) in tiles.items():
        a, b = sorted(face_a & face_b)
        (c,) = face_a - face_b
        (d,) = face_b - face_a
        delta = co(b) - co(a)
        axis = delta.normalized()
        factor = 1 / 1.99
        if lod:
            desired = budget["mid"] * 1.055 if lod == 1 else budget["far"][1] * 0.90
            repeat = mesh.materials[mesh.polygons[index].material_index]["uv_repeat"]
            factor = desired / (2048 * repeat)
        # 采用双精度面积公式，避免在狭长的边缘面上把高度舍入成零。
        u = uv[a].uv.copy()
        forward = (uv[b].uv - u).normalized()
        perpendicular = Vector((-forward.y, forward.x))
        if (uv[c].uv - u).dot(perpendicular) < 0:
            perpendicular.negate()
        uv[b].uv = u + forward * (delta.length * factor)
        for loop, sign in ((c, 1), (d, -1)):
            arm = co(loop) - co(a)
            height = sqrt(sum(v * v for v in arm.cross(axis)))
            uv[loop].uv = (
                u + (forward * axis.dot(arm) + perpendicular * (sign * height)) * factor
            )


def smooth_relief(mesh):
    """按同坐标法线方向合并弧面光照。大夹角保留盾边硬折线，UV 不受影响。"""
    from collections import defaultdict
    from mathutils import Vector

    nearby = defaultdict(list)
    by_face = []
    for poly in mesh.polygons:
        normal = poly.normal.copy()
        poly.use_smooth = True
        for index in poly.vertices:
            key = tuple(round(c, 5) for c in mesh.vertices[index].co)
            nearby[key].append(normal)
            by_face.append((key, normal))
    blended = []
    for key, base in by_face:
        normal = sum((v for v in nearby[key] if base.dot(v) > 0.50), Vector((0, 0, 0)))
        blended.append(normal.normalized())
    mesh.normals_split_custom_set(blended)
    mesh.update()
