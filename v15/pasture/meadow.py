"""让短草、长草、穗梗和野花在同一条风向上弯曲，株高在局部斑块内连续。"""

from math import cos, pi, sin, tau
from random import Random

from aotgen.core.geometry import add, mul, seeded, sub, unit, cross

from .palette import BLADE, FRESH
from .sprig import blade, leaflet, mix, ray, ribbon

GRASS_HEIGHT = {"meadow": 0.395, "verge": 0.192, "flowers": 0.268}
NEAR_BLADES = {"meadow": 6, "verge": 5, "flowers": 4}
STALK_COUNT = {
    "meadow": (37, 22, 8),
    "verge": (46, 24, 8),
    "flowers": (33, 21, 8),
}


def _sites(seed):
    """每组九株保留一株代表。较远时仅省略其余植株，不重新排布。"""
    r = Random(seeded(seed, "sites"))
    phase = r.uniform(0, tau)
    lean = r.uniform(-0.82, 0.82)
    near = []
    mid = []
    far = []
    for i in range(15):
        for j in range(15):
            x = (i - 7 + r.uniform(-0.42, 0.42)) * 0.119
            y = (j - 7 + r.uniform(-0.42, 0.42)) * 0.119
            point = (x, y, r.uniform(-0.04, -0.026))
            wave = sin(x * 4.3 + phase + 1.28 * y) * cos(y * 3.2 - phase)
            h = (0.94 + 0.21 * wave) * r.uniform(0.82, 1.12)
            group = (
                far if (i % 3 == 1 and j % 3 == 1) else mid if i % 3 == j % 3 else near
            )
            group.append((r.getrandbits(32), point, h, lean + 0.29 * wave))
    for group in (near, mid, far):
        r.shuffle(group)
    return far + mid + near


def _grass(m, root, r, h, lean, count):
    side = r.random() * tau
    shade = r.choice(BLADE)
    for i in range(count):
        a = side + i * 2.39996 + r.uniform(-0.25, 0.25)
        base = add(root, ray(a, r.uniform(0.004, 0.031)))
        tilt = r.uniform(0.1, 0.92)
        height = h * (1 - 0.55 * tilt) * r.uniform(0.81, 1.13)
        bend = add(ray(a, tilt * 0.075), ray(lean, 0.052 * height / 0.35))
        top = add(base, (*bend[:2], height + 0.03))
        width = r.uniform(0.005, 0.013) * [1, 2.2, 4.6][m.lod]
        w = ray(a + pi / 2, width)
        tone = shade if r.random() < 0.5 else r.choice((*BLADE, "pg_sun"))
        if m.lod == 2:
            m.face(tone, [sub(base, w), add(base, w), top])
        elif m.lod == 1:
            leaflet(m, tone, base, sub(top, base), w)
        else:
            mid = add(base, (bend[0] * 0.3, bend[1] * 0.3, height * 0.63))
            blade(m, tone, base, mid, top, w)


def _pollen(m, tone, anchor, normal, across, along, radius):
    # 两圈花盘前低后高，沿花轴铺开，避免斜向迎光的花心变成尖锥。
    points = []
    for height, span in ((-0.035, 0.242), (0.105, 0.176)):
        base = add(anchor, mul(normal, height * radius))
        for i in range(8):
            a = tau * i / 8
            radial = add(mul(across, cos(a)), mul(along, sin(a)))
            points.append(add(base, mul(radial, span * radius)))
    points.append(add(anchor, mul(normal, 0.13 * radius)))
    faces = [(i, (i + 1) % 8, (i + 1) % 8 + 8, i + 8) for i in range(8)]
    faces.extend((i + 8, (i + 1) % 8 + 8, 16) for i in range(8))
    m.poly(tone, points, faces)


def _bloom(m, r, anchor, angle):
    color = "pg_petal" if r.random() < 0.79 else "pg_gold"
    radius = r.uniform(0.022, 0.044) * (1, 1.27, 1.7)[m.lod]
    if m.lod == 2:
        axis = ray(angle, radius, -radius * 0.26)
        leaflet(m, color, sub(anchor, axis), mul(axis, 2), ray(angle + pi / 2, radius))
        return
    petals = r.choice((5, 6, 7))
    normal = unit(ray(angle, r.uniform(0.32, 1.14), 1))
    across = unit(cross(normal, (0, 0, 1)))
    along = cross(normal, across)
    for i in range(petals):
        a = angle + i * tau / petals
        forward = add(mul(across, cos(a)), mul(along, sin(a)))
        side = mul(cross(normal, forward), radius * pi / petals * 0.86)
        rise = mul(normal, r.uniform(-0.16, 0.28) * radius)
        tip = add(anchor, add(mul(forward, radius), rise))
        if m.lod == 1:
            m.face(color, [anchor, sub(tip, side), add(tip, side)])
        else:
            points = [anchor]
            for t, width, cup in (
                (0.44, 0.586, -0.079),
                (0.736, 0.873, -0.043),
                (0.943, 0.57, 0.014),
            ):
                mid = add(mix(anchor, tip, t), mul(normal, radius * cup))
                half = mul(side, width)
                points.extend((sub(mid, half), add(mid, half)))
            points.append(tip)
            m.poly(
                color,
                points,
                [(0, 1, 2), (1, 3, 2), (2, 3, 4), (3, 5, 4), (4, 5, 6), (5, 7, 6)],
            )
    dot = "pg_gold" if color == "pg_petal" else "pg_husk"
    core = add(anchor, mul(normal, radius * 0.067))
    if m.lod:
        wide = mul(across, radius * 0.31)
        leaflet(m, dot, sub(core, wide), mul(wide, 2), mul(along, radius * 0.31))
    else:
        _pollen(m, dot, anchor, normal, across, along, radius)


def _panicle(m, r, anchor, angle):
    reach = r.uniform(0.018, 0.063)
    direction = ray(angle, reach, r.uniform(0.068, 0.118))
    if m.lod == 2:
        leaflet(m, "pg_sun", anchor, direction, ray(angle + pi / 2, 0.016))
        return
    tip = add(anchor, direction)
    ribbon(m, "pg_stalk", anchor, tip, angle + pi / 2, 0.0016)
    count = (8, 3)[m.lod]
    for i in range(count):
        fraction = i / count
        delta = angle + i * 2.4
        blade_dir = ray(delta, (1 - fraction) * 0.017, 0.027)
        rise = add(blade_dir, mul(direction, 0.22))
        tone = r.choice(("pg_awn", "pg_sun", "pg_lime"))
        at = mix(anchor, tip, fraction)
        leaflet(m, tone, at, rise, ray(delta + pi / 2, 0.0042 * (1 + m.lod)))


def _stalk(m, kind, site):
    seed, root, h, wind = site
    r = Random(seed)
    h *= GRASS_HEIGHT[kind] * r.uniform(1.11, 1.54)
    angle = wind + r.uniform(-1.14, 1.14)
    top = add(root, ray(angle, h * 0.205, h + 0.03))
    middle = add(root, ray(angle, h * 0.054, h * 0.55))
    if m.lod:
        ribbon(m, "pg_grass", root, top, angle + pi / 2, 0.004 * m.lod)
    else:
        ribbon(m, "pg_leaf", root, middle, angle + pi / 2, 0.0023)
        ribbon(m, "pg_grass", middle, top, angle + pi / 2, 0.0018)
        for j in range(3):
            a = angle + j * 2.4
            at = mix(root, middle, 0.3 + 0.3 * j)
            leaflet(
                m,
                r.choice(FRESH),
                at,
                ray(a, 0.066, 0.053),
                ray(a + pi / 2, 0.016),
                0.004,
            )
    if kind == "flowers":
        _bloom(m, r, top, angle)
    else:
        _panicle(m, r, top, angle)


def wild(m, kind):
    sites = _sites(m.seed)
    count = (NEAR_BLADES[kind], 3, 3)[m.lod]
    for seed, root, h, wind in sites[: (225, 75, 25)[m.lod]]:
        _grass(m, root, Random(seed), h * GRASS_HEIGHT[kind], wind, count)
    for site in sites[: STALK_COUNT[kind][m.lod]]:
        _stalk(m, kind, site)
