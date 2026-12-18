"""闸背向北的河湾布景。西折再回转，以林地遮住背景端点。"""

from math import sin, cos, tau
from aotgen.core.geometry import Mesh, seeded
from aotgen.layout.elmtree import elm
from aotgen.layout.street_height import BASE
from aotgen.layout.waterfront_height import WATER_Z
from .channel import TAIL_DEPTH, TAIL_MARGIN, ribbon


def _blend(a, b, x):
    t = min(1.0, max(0.0, (x - a) / (b - a)))
    return t * t * (3.0 - 2.0 * t)


def _section(c, t):
    offset = -48 * _blend(12, 108, t) + 67 * _blend(105, 185, t)
    inset = _blend(4, 72, t) * (3.02 + 1.61 * sin(0.113 * t))
    return c.north + t, c.west + offset + inset, c.east + offset - inset


def _point(c, side, t, distance):
    y, left, right = _section(c, t)
    edge = left if side < 0 else right
    x = edge + side * distance
    if distance == 0:
        return (x, y, WATER_Z - 0.68)
    if distance == TAIL_MARGIN:
        return (
            (c.west - TAIL_MARGIN if side < 0 else c.east + TAIL_MARGIN),
            y,
            BASE - 0.006,
        )
    ripple = 0.53 * sin(x * 0.214 + y * 0.11) + 0.19 * cos(x * 0.55 + y * 0.281)
    swell = 0.74 * sin(x * 0.051 + t * 0.029) + 0.64 * cos(x * 0.039 - t * 0.082)
    dry = _blend(1, 5.8, distance)
    high = _blend(4, 21, distance)
    hill = (
        high
        * _blend(20, 116, t)
        * (4.8 + 2.8 * sin(x * 0.063 + t * 0.04) + 2.1 * cos(t * 0.086))
    )
    altitude = WATER_Z + 0.155 + dry * 1.14 + high * 1.62 + hill
    altitude += (0.24 + 0.68 * dry) * ripple + (dry * 0.4 + high * 1.08) * swell
    z = BASE - 0.006 + (altitude - BASE + 0.006) * _blend(0, 10, t)
    return x, y, z


def _banks(m, c, rows):
    widths = [
        0,
        0.17,
        1.3,
        2.4,
        3.76,
        5.8,
        8.92,
        13,
        19,
        28,
        38,
        51,
        70,
        98,
        121,
        TAIL_MARGIN,
    ]
    for side in (-1, 1):
        for a, b in zip(rows, rows[1:]):
            for i, (lo, hi) in enumerate(zip(widths, widths[1:])):
                tone = "oaklight"
                if i < 2:
                    tone = "quay" if a < 7 else "damp"
                elif i < 3 or a < 5:
                    tone = "stone"
                elif i > 6 and m.rng.random() < 0.29:
                    tone = "leaf"
                points = [
                    _point(c, side, t, d)
                    for t, d in ((a, lo), (a, hi), (b, hi), (b, lo))
                ]
                if side < 0:
                    points.reverse()
                m.poly(tone, points, [(0, 1, 2), (0, 2, 3)])
    for a, b in zip(rows, rows[1:]):
        bed = [_point(c, s, t, 0) for t, s in ((a, -1), (a, 1), (b, 1), (b, -1))]
        m.poly("damp", bed, [(0, 1, 2), (0, 2, 3)])
    y, left, right = _section(c, TAIL_DEPTH)
    m.face(
        "damp",
        [
            (left, y, WATER_Z - 0.68),
            (right, y, WATER_Z - 0.68),
            (right, y, BASE),
            (left, y, BASE),
        ],
    )


def _riparian(m, c):
    # 河滩上的浅石、挺水草和岸坡上的矮灌木，构成树下连续的低层轮廓。
    r = m.rng
    for side in (-1, 1):
        for _ in range(42 if m.lod else 99):
            t = r.uniform(2.5, 118.0)
            x, y, z = _point(c, side, t, r.uniform(0.17, 3.2))
            size = r.uniform(0.21, 1.35)
            m.ball(
                r.choice(["damp", "stone", "quay"]),
                (x, y, z - 0.128),
                (size, size * 1.37, size * 0.86),
                6,
                3,
            )
            if m.lod or t < 10:
                continue
            for j in range(r.randint(9, 22)):
                u, v = x + r.uniform(-0.6, 0.6), y + r.uniform(-0.6, 0.6)
                w = r.uniform(0.038, 0.086)
                h = r.uniform(0.47, 1.28)
                m.face(
                    r.choice(["oaklight", "oakleaf", "leaf2"]),
                    [
                        (u - w, v, z - 0.31),
                        (u + w, v, z - 0.31),
                        (u + r.uniform(-0.24, 0.24), v + 0.21, z + h),
                    ],
                )
        for _ in range(43 if m.lod else 94):
            t = r.uniform(10, 140)
            d = r.uniform(5.9, 31)
            x, y, z = _point(c, side, t, d)
            for _ in range(3):
                center = (
                    x + r.uniform(-1.8, 1.8),
                    y + r.uniform(-0.88, 0.88),
                    z + r.uniform(-0.52, 0.11),
                )
                size = r.uniform(1.1, 3.36)
                m.ball(
                    r.choice(["oakleaf", "oakshade", "oaklight"]),
                    center,
                    (size, size * 0.86, size * 0.89),
                    6,
                    3,
                )


def _grove(m, c):
    # 远景沿用榆树的二级枝冠，等比变换并重置纹理密度。
    sites = [
        (-1, 18, 7),
        (-1, 32, 9),
        (1, 24, 7),
        (1, 46, 6),
        (1, 66, 13),
        (-1, 56, 11),
        (1, 85, 26),
        (1, 77, 34),
        (-1, 26, 22),
        (-1, 33, 32),
        (1, 98, 15),
        (1, 119, 56),
        (1, 58, 28),
        (-1, 61, 22),
        (-1, 72, 36),
        (1, 81, 42),
        (1, 88, 8),
        (-1, 39, 13),
    ]
    trees = [elm(m.seed + i, 2) for i in range(3)]
    for index, (side, t, d) in enumerate(sites[:8] if m.lod else sites):
        x, y, z = _point(c, side, t, d)
        z -= 0.51
        tree = trees[index % len(trees)]
        angle = m.rng.random() * tau
        size = m.rng.uniform(0.66, 1.38)
        co, si = cos(angle) * size, sin(angle) * size
        start = len(m.verts)
        m.verts.extend(
            (x + co * u - si * v, y + si * u + co * v, z + size * w)
            for u, v, w in tree.verts
        )
        m.faces.extend(tuple(i + start for i in f) for f in tree.faces)
        m.keys.extend(tree.keys)
        ratio = size * 16.02 / (8 if m.lod else 1.99)
        m.uv.extend([(u * ratio, v * ratio) for u, v in loop] for loop in tree.uv)


def outflow(c, seed, lod):
    count = 64 if lod else 138
    sections = [TAIL_DEPTH * i / count for i in range(count + 1)]
    rows = [_section(c, t) for t in sections]
    yield "SM_Tailwater", ribbon(seed, lod, "SM_Tailwater", rows)
    slope = Mesh(seeded(seed, "SM_Tailbanks"), lod)
    _banks(slope, c, sections)
    _riparian(slope, c)
    yield "SM_Tailbanks", slope
    grove = Mesh(seeded(seed, "SM_Tailgrove"), lod)
    _grove(grove, c)
    yield "SM_Tailgrove", grove
