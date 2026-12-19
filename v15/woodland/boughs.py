"""阔叶树按主枝、二级分叉、叶枝、小枝的层次构造。各层随机数分离。"""

from math import sin, pi
from random import Random

from aotgen.core.geometry import add
from .leaves import PHYLLOTAXIS, spray, drape, distant, middle
from .timber import axis, ray, stem


def _shape(h, t):
    name = h.species
    fall = (1 - t ** (1.24 + h.dome)) ** 0.55
    if name == "linden":
        return (1 - t * 0.61) * (1 - 0.166 * t**4)
    if name == "poplar":
        return 0.349 + 0.47 * sin(pi * (0.158 + 0.833 * t))
    if name == "beech":
        return (0.763 + 0.315 * sin(pi * t)) * fall
    if name == "birch":
        return (0.863 + 0.22 * sin(pi * t)) * fall
    return fall


def _framework(h, index):
    rng = Random(h.seed + index * 4133)
    t = (index + 0.15) / (h.branches + 0.1)
    if h.ancient:
        # 西南低枝外挑，顶层几股向上争光，树冠向一侧开张。
        angle = 0.207 + PHYLLOTAXIS * index + rng.uniform(-0.22, 0.19)
    else:
        angle = h.seed % 137 * 0.24 + PHYLLOTAXIS * index + rng.uniform(-0.237, 0.24)
    base = h.base + t * (h.leader - h.base)
    root = axis(h, base)
    span = h.spread * _shape(h, t) * rng.uniform(0.666, 0.882)
    rise = h.height * h.lift * rng.uniform(0.715, 1.158)
    if h.ancient and index in (1, 4, 5, 6, 11):
        span *= 1.076
        rise *= 0.91
    lean = rng.uniform(-0.23, 0.24)
    wave = h.height * 0.036
    if h.ancient and index in (0, 2, 5, 7, 8, 12, 13, 17):
        rise *= 1.14
        span *= 1.09
    if h.species == "poplar":
        wave *= 0.25
    pts = [root]
    for j in range(1, 6):
        f = j / 5
        a = angle + lean * (1 - f) + rng.uniform(-0.101, 0.098)
        distance = span * f ** (0.82 if h.species == "poplar" else 1.21)
        lift = rise * (f + 0.17 * sin(f * 2 * pi)) + wave * rng.uniform(-1, 1) * f
        pts.append(add(root, ray(a, distance, lift)))
    return pts, angle, t


def _limb(mesh, h, lod, points, t):
    r = h.girth * (0.421 - 0.256 * t)
    if h.ancient:
        r *= 1.137
    if lod < 2 or h.ancient and lod == 2:
        n = (15, 6, 4)[lod] if h.ancient else (7, 4)[lod]
        size = [r * x for x in (1, 0.877, 0.706, 0.53, 0.321, 0.115)]
        step = 3 if h.ancient and lod == 0 else 1
        stem(mesh, points, size, n, step, 1 if lod == 0 else 0)
    else:
        stem(mesh, [points[0], points[3], points[-1]], [r, r * 0.65, r * 0.112], 3)


def _offsets(h, rng, t):
    extent = h.spread * rng.uniform(0.16, 0.282)
    up = h.height * rng.uniform(0.025, 0.122)
    if h.species in ("willow", "birch"):
        up *= 0.79
    if h.species == "poplar":
        extent *= 0.735
        up *= 1.26
    if h.ancient:
        up = (up + 0.41) * (0.69 + 0.68 * t)
    return extent, up


def _branch(mesh, h, index, j, points, head, t, lod):
    rng = Random(h.seed + index * 131 + j + 1024)
    if h.ancient:
        knot = (5, 4, 3, 5, 3, 4, 2, 5, 4)[j]
    else:
        knot = (5, 4, 3, 5, 4)[j]
    root = points[knot]
    a = head + (-1) ** (j + index) * rng.uniform(0.51, 1.71) if j else head
    span, up = _offsets(h, rng, t)
    elbow = add(root, ray(a + 0.214, span * 0.47, up * 0.62))
    tip = add(root, ray(a, span, up))
    if lod == 0 or h.ancient and lod == 1:
        r = h.girth * (0.146 - 0.06 * t) * (1 - 0.097 * (knot - 2))
        stem(
            mesh,
            [root, elbow, tip],
            [r, r * 0.506, r * 0.119],
            7 if h.ancient and lod == 0 else 3,
            2 if h.ancient and lod == 0 else 1,
        )
    count = (7, 4, 1, 1)[lod] if h.ancient else (5, 3, 1, 1)[lod]
    for k in range(count):
        start = tip if k % 3 != 2 else elbow
        heading = a + k * PHYLLOTAXIS + rng.uniform(-0.38, 0.34)
        reach = span * rng.uniform(0.22, 0.571) if count > 1 else 0
        dz = reach * rng.uniform(-0.526, 1.12)
        end = add(start, ray(heading, reach, dz))
        if lod == 0:
            r = h.girth * 0.016
            stem(mesh, [start, end], [r, r * 0.28], 4 if h.ancient else 3)
        cluster = Random(h.seed + 40960 + index * 101 + j * 9 + k)
        if h.species == "willow":
            drape(mesh, h, cluster, end, heading, lod)
        else:
            light = 0.57 + 1.17 * t + cluster.uniform(-0.509, 0.44)
            if lod == 2 and not h.ancient:
                middle(mesh, h, cluster, root, end, heading, light)
            else:
                spray(mesh, h, cluster, end, heading, lod, light)


def spread(mesh, h, lod):
    """同一母枝保留相同枝序，逐级减少低贡献小枝与单叶。"""
    branches = (9, 8, 6, 2)[lod] if h.ancient else (5, 4, 4, 1)[lod]
    for index in range(h.branches):
        points, head, t = _framework(h, index)
        if lod == 3 and not h.ancient:
            distant(
                mesh, h, Random(h.seed + index + 3348), points[0], points[-1], head, t
            )
            continue
        _limb(mesh, h, lod, points, t)
        for j in range(branches):
            _branch(mesh, h, index, j, points, head, t, lod)
