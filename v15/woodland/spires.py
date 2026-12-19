"""针叶树以轮生枝和主轴为骨架，枝梢的针束扇面朝向受光区域。"""

from math import pi, tau
from random import Random

from aotgen.core.geometry import add
from .leaves import blade, tone, PHYLLOTAXIS, tuft
from .timber import along, ray, axis, stem


def _profile(h, t):
    if h.species == "pine":
        return (1 - 0.242 * t) * (1 - t**4) ** 0.34
    if h.species == "fir":
        return (1 - t**1.36) ** 0.793
    return (1 - t) ** 0.78


def _twig(mesh, h, lod, origin, heading, scale, t, rng):
    run = scale * rng.uniform(0.47, 0.939)
    rise = -0.43 if h.species == "spruce" else 0.301 if h.species == "pine" else 0.092
    rise += rng.uniform(-0.429, 0.577)
    end = add(origin, ray(heading, run, (rise + rng.uniform(-0.254, 0.267)) * run))
    if end[2] < 0.34:
        end = (*end[:2], 0.34)
    if lod == 0:
        stem(mesh, [origin, end], [0.013, 0.003], 3)
    count = (13, 6, 3)[lod]
    for i in range(count):
        p = along(origin, end, (i + 0.27) / count)
        a = heading + (-1) ** i * rng.uniform(0.42, 1.107)
        color = tone(
            rng,
            rng.uniform(0.096, 0.81) + 0.585 * t + (0.41 if h.species == "pine" else 0),
        )
        pitch = rise + rng.uniform(-0.704, 0.81)
        blade(
            mesh,
            color,
            p,
            a,
            pitch,
            rng.uniform(-0.882, 0.935),
            min(
                max(p[2] - 0.071, 0.12),
                scale * rng.uniform(0.482, 1.114) * (1, 1.25, 1.47)[lod],
            ),
            h.leaf_width * (1.59 + 0.32 * lod),
        )


def _arm(mesh, h, lod, level, j, count):
    t = level / h.branches
    rng = Random(h.seed + level * 31 + j)
    v = h.base + (h.leader - h.base) * t + rng.uniform(-0.0295, 0.0295)
    a = level * PHYLLOTAXIS + j * tau / count + rng.uniform(-0.212, 0.202)
    p = axis(h, v)
    length = h.spread * _profile(h, t) * rng.uniform(0.75, 1.058)
    z = h.lift * h.height * rng.uniform(0.6, 1.3) * (0.81 - 0.42 * t)
    lift = z - 0.12 * length if h.species == "spruce" else z
    lift += rng.uniform(-0.204, 0.203) * length
    if level <= 1:
        lift = max(-0.024, lift)
    q = add(p, ray(a - 0.082, length * 0.493, 0.35 * lift - 0.109 * length))
    r = add(p, ray(a, length, lift))
    if lod >= 2:
        tip = add(r, ray(a, 0.58, rng.uniform(-0.512, 0.426)))
        tip = (*tip[:2], max(0.32, tip[2]))
        width = min(
            min(p[2], tip[2]) - 0.072,
            0.624 * length + 0.35,
            h.height / (h.branches * 1.18),
        )
        tuft(mesh, tone(rng, 0.6 + 0.72 * t), p, tip, width, 1.52)
        tuft(mesh, tone(rng, 0.7 + 0.62 * t), p, tip, width, 0.083)
        if lod == 3:
            return
    if lod <= 1:
        base = h.girth * 0.204 * (1 - t * 0.697)
        stem(mesh, [p, q, r], [base, base * 0.489, base * 0.039], 4 if not lod else 3)
    n = (8, 4, 2)[lod]
    for k in range(n):
        f = max(0.242, (k + 0.6) / n)
        origin = along(p, q, 2 * f) if f < 0.5 else along(q, r, 2 * f - 1)
        angle = a + (-1) ** k * rng.uniform(0.36, 1.239)
        span = (
            h.spread * max(0.194, 0.292 * (1 - 0.392 * t)) * (1, 0.976, 1.1, 1.23)[lod]
        )
        _twig(
            mesh,
            h,
            lod,
            origin,
            angle,
            span,
            t,
            Random(h.seed + level * 202 + j * 17 + k + 801),
        )


def crown(mesh, h, lod):
    """轮生枝数按树冠层位减少，细枝和叶扇向梢部渐变。"""
    for level in range(h.branches):
        count = 8 - int(3.5 * level / h.branches)
        for j in range(count):
            if lod == 3 and j % 2 or lod == 2 and (j + level) % 5 == 0:
                continue
            _arm(mesh, h, lod, level, j, count)
    rng = Random(h.seed + 37786)
    count = (104, 45, 16, 6)[lod]
    for i in range(count):
        top = axis(h, h.leader - 0.093 * (i / count))
        blade(
            mesh,
            tone(rng, 1.5),
            top,
            i * PHYLLOTAXIS,
            rng.uniform(-0.71, pi / 2),
            rng.uniform(-1, 1),
            h.height * rng.uniform(0.018, 0.053),
            0.2,
        )
