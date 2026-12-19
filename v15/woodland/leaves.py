"""叶柄从当年生小枝两侧交替长出。朝向、卷曲和深浅按局部小枝独立采样。"""

from math import cos, sin, sqrt, atan2, hypot

from aotgen.core.geometry import add
from .timber import along, ray, stem, triangle


COLORS = ("oakshade", "oakleaf", "oaklight", "leaf2")
PHYLLOTAXIS = 2.399963229728653


def tone(rng, light):
    return COLORS[max(0, min(3, round(light + rng.uniform(-1.07, 1.02))))]


def _offset(base, along, span, rise, ext, width, curve):
    return (
        base[0] + along[0] * ext + span[0] * width + rise[0] * curve,
        base[1] + along[1] * ext + span[1] * width + rise[1] * curve,
        base[2] + along[2] * ext + span[2] * width + rise[2] * curve,
    )


def _rib(m, p, v, w, n, tone):
    # 两端嵌入叶面，中段抬起的中央脉与叶面没有共面面积。
    k = len(m.verts)
    m.verts.extend(
        [
            _offset(p, v, w, n, 0.08, 0, 0),
            _offset(p, v, w, n, 0.46, 0.014, 0.006),
            _offset(p, v, w, n, 0.972, 0, 0),
            _offset(p, v, w, n, 0.46, -0.014, 0.006),
        ]
    )
    mat = COLORS[min(3, COLORS.index(tone) + 1)]
    triangle(m, mat, k, k + 3, k + 1)
    triangle(m, mat, k + 1, k + 3, k + 2)


def _fold(m, mat, p, v, w, n, vein):
    k = len(m.verts)
    m.verts.extend(
        [
            p,
            _offset(p, v, w, n, 0.29, -0.84, -0.061),
            _offset(p, v, w, n, 0.624, -1, -0.072),
            add(p, v),
            _offset(p, v, w, n, 0.648, 0.94, -0.038),
            _offset(p, v, w, n, 0.35, 0.936, -0.049),
        ]
    )
    for j in range(1, 5):
        triangle(m, mat, k, k + j, k + j + 1)
    if vein:
        _rib(m, p, v, w, n, mat)


def blade(mesh, mat, p, direction, pitch, bank, length, ratio, fold=False, vein=False):
    """以叶柄为局部原点，生成单片双面叶。小枝与针叶可复用有向叶簇。"""
    a, b = cos(direction), sin(direction)
    dx, dy = cos(pitch), sin(pitch)
    u, v = cos(bank), sin(bank)
    f = (a * dx * length, b * dx * length, dy * length)
    span = length * ratio * 0.5
    w = ((-b * u - a * dy * v) * span, (a * u - b * dy * v) * span, dx * v * span)
    if fold:
        n = (
            (b * v - a * dy * u) * length,
            (-a * v - b * dy * u) * length,
            dx * u * length,
        )
        _fold(mesh, mat, p, f, w, n, vein)
        return
    k = len(mesh.verts)
    mesh.verts.extend(
        [
            p,
            _offset(p, f, w, w, 0.429, -1, 0),
            add(p, f),
            _offset(p, f, w, w, 0.48, 1, 0),
        ]
    )
    scale = (1.99, 8, 16.02)[mesh.lod]
    s = mesh.rng_uv.random()
    t = mesh.rng_uv.random()
    h = length / scale
    r = span / scale
    mesh.faces.append((k, k + 1, k + 2, k + 3))
    mesh.keys.append(mat)
    mesh.uv.append(((s, t), (s + 0.429 * h, t - r), (s + h, t), (s + 0.48 * h, t + r)))


def _spur(mesh, h, rng, root, head, length, light, index):
    theta = head + PHYLLOTAXIS * index + rng.uniform(-0.36, 0.36)
    distance = length * rng.uniform(1.7, 3.29)
    tip = add(root, ray(theta, distance, distance * rng.uniform(-0.93, 1.21)))
    stem(mesh, [root, tip], [0.0041, 0.00123], 3)
    for j in range(12):
        base = along(root, tip, (j + 1) / 12)
        a = theta + (-1) ** j * rng.uniform(0.51, 1.48)
        blade(
            mesh,
            tone(rng, light + 0.17 * j / 12),
            base,
            a,
            rng.uniform(-0.81, 0.62),
            rng.uniform(-1.045, 1.044),
            length * rng.uniform(0.58, 1.13),
            h.leaf_width * rng.uniform(0.7, 1.15),
            True,
            j % 5 == 1,
        )


def spray(mesh, h, rng, tip, head, lod, light):
    """枝梢叶簇。主树的近景单叶带中脉，远处按投影面积合并为向外舒展的叶簇。"""
    if h.ancient and lod == 0:
        for j in range(6):
            _spur(mesh, h, rng, tip, head, 0.301, light, j)
        return
    if h.ancient:
        count = (0, 17, 13, 5)[lod]
        size = (0, 1.047, 1.94, 3.06)[lod]
        radius = (0, 0.526, 1.05, 0.905)[lod]
    else:
        count = round(h.density * (21, 8, 4.65, 5.1)[lod])
        radius = (0.105, 0.12, 0.235, 0.384)[lod] * h.spread
        size = (0.087, 0.174, 0.314, 0.446)[lod] * h.spread
        size *= sqrt(0.54 / h.leaf_width)
        if h.species in ("birch", "linden"):
            size *= (1.34, 1.26, 1.09, 1.04)[lod]
            radius *= 1.1
        if h.species == "poplar":
            size *= (2.21, 1.88, 1.56, 1.39)[lod]
            radius *= 1.57
    for i in range(count):
        angle = head + PHYLLOTAXIS * i + rng.uniform(-0.38, 0.38)
        r = radius * rng.random() ** 0.5
        anchor = add(tip, ray(angle, r * 0.67, rng.uniform(-0.86, 0.86) * radius))
        a = angle + rng.uniform(-1.13, 1.13)
        bank = rng.uniform(-1.12, 1.12)
        angle_v = rng.uniform(-1, 0.66) + (0.44 if h.species == "poplar" else 0)
        if h.species == "birch":
            angle_v -= 0.23
        blade(
            mesh,
            tone(rng, light),
            anchor,
            a,
            angle_v,
            bank,
            size * rng.uniform(0.59, 1.27),
            h.leaf_width * rng.uniform(0.776, 1.27),
        )


def drape(mesh, h, rng, start, angle, lod):
    """柔柳的垂枝从枝梢直落，近地留空，沿垂枝交替长出上扬和下垂的细长叶。"""
    span = h.height * rng.uniform(0.162, 0.449)
    span = min(span, start[2] - 0.56)
    middle = add(start, ray(angle, 0.253, -span * 0.39))
    tip = add(start, ray(angle + rng.uniform(-1, 1), 0.25, -span))
    if lod == 0:
        stem(mesh, [start, middle, tip], [0.009, 0.005, 0.0021], 3)
    n = (24, 10, 6, 6)[lod]
    size = (0.55, 1.02, 1.93, 2.825)[lod] * (h.height / 12.5)
    for i in range(n):
        t = i / n
        p = (
            along(start, middle, t / 0.39)
            if t < 0.39
            else along(middle, tip, (t - 0.39) / 0.61)
        )
        pitch = rng.uniform(-1.45, -0.37)
        length = min(size * rng.uniform(0.73, 1.24), p[2] * 0.91)
        blade(
            mesh,
            tone(rng, 1.66 - t * 0.45),
            p,
            angle + PHYLLOTAXIS * i,
            pitch,
            rng.uniform(-0.91, 0.91),
            length,
            h.leaf_width * (1.29 + 0.34 * lod),
        )


def tuft(mesh, mat, start, end, span, bank):
    """远景保持挂点和枝条纵轴。宽度为横向半幅，两面绕轴交叉。"""

    x, y, z = (v - u for u, v in zip(start, end, strict=True))
    length = hypot(x, y, z)
    if not length:
        raise ValueError("叶簇挂点与顶点重合")
    horizontal = hypot(x, y)
    turn = atan2(y, x)
    blade(mesh, mat, start, turn, atan2(z, horizontal), bank, length, 2 * span / length)


def distant(mesh, h, rng, root, tip, head, t):
    """最远档枝条为同根的薄片。叶簇从枝上向外扩展并交错遮挡。"""
    width = h.girth * (0.52 - 0.28 * t)
    off = ray(head + 1.571, width)
    k = len(mesh.verts)
    mesh.verts.extend(
        [
            add(root, off),
            add(root, tuple(-x for x in off)),
            add(root, (0, 0, width)),
            add(root, (0, 0, -width)),
            tip,
        ]
    )
    triangle(mesh, "wood", k, k + 1, k + 4)
    triangle(mesh, "wood", k + 2, k + 3, k + 4)
    radius = h.spread * (0.31 - 0.09 * t)
    if h.species == "poplar":
        radius *= 1.39
    base = along(root, tip, 0.36)
    end = add(tip, ray(head, 0.42 * radius, h.height * 0.082))
    tuft(mesh, tone(rng, 0.561 + t), base, end, radius, 1.45)
    tuft(mesh, tone(rng, 0.71 + t), base, end, radius, 0.129)
    for j in (-1, 1):
        middle = along(root, tip, 0.61)
        reach = add(
            end,
            ray(head + j * 1.13, radius * 1.26, h.height * rng.uniform(-0.096, 0.062)),
        )
        if h.species == "willow":
            reach = add(
                tip, ray(head + j * 1.05, radius, h.height * rng.uniform(-0.37, -0.221))
            )
            middle = tip
        tuft(
            mesh,
            tone(rng, 0.73 + t),
            middle,
            reach,
            radius * 0.89,
            rng.uniform(-1.55, 1.55),
        )
    top = add(tip, ray(head + 0.21, radius * 0.86, h.height * 0.148))
    tuft(
        mesh,
        tone(rng, 1.18 + t),
        along(root, tip, 0.67),
        top,
        radius * 0.931,
        rng.uniform(-0.719, 0.714),
    )


def middle(mesh, h, rng, root, tip, head, light):
    """中远档从分叉点出发，2 张中心交叉片补间，3 张末梢片向外舒展。"""
    radius = h.spread * 0.165
    if h.species == "poplar":
        radius *= 1.47
    end = add(tip, ray(head, radius * 0.65, radius * 0.25))
    tuft(mesh, tone(rng, light), root, end, radius * 0.84, 1.42)
    tuft(mesh, tone(rng, light), root, end, radius * 0.87, 0.042)
    for j in range(3):
        branch = along(root, tip, rng.uniform(0.45, 0.9))
        run = ray(
            head + PHYLLOTAXIS * j,
            radius * rng.uniform(0.76, 1.14),
            radius * rng.uniform(-1.11, 1.15),
        )
        tuft(
            mesh,
            tone(rng, light),
            branch,
            add(tip, run),
            radius * 0.79,
            rng.uniform(-1.507, 1.507),
        )
