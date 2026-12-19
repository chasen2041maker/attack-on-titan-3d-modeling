"""四簇林下蕨。叶轴先上升再下垂，成对羽片从基部向梢头逐渐缩短。"""

from math import pi, sin, tau
from random import Random
from itertools import product

from aotgen.core.geometry import add, seeded, sub, mul

from .palette import FRESH
from .sprig import blade, leaflet, ray, ribbon


def _sweep(root, bearing, h, span, t):
    return add(root, ray(bearing, span * t**1.32, h * t * (2.4 - 1.59 * t)))


def _frond(m, r, base, bearing, h, span):
    tone = r.choice(FRESH)
    count = (12, 6, 2)[m.lod]
    curve = [_sweep(base, bearing, h, span, i / count) for i in range(count + 1)]
    if m.lod == 2:
        blade(m, tone, base, curve[1], curve[-1], ray(bearing + pi / 2, 0.088))
        return
    for i, (a, b) in enumerate(zip(curve, curve[1:])):
        ribbon(
            m,
            "pg_grass",
            a,
            b,
            bearing + pi / 2,
            (0.003, 0.007)[m.lod] * (1 - 0.36 * i / count),
        )
        if i < count // 5:
            continue
        progress = (i - count // 5) / (count - count // 5)
        length = (0.064 + 0.072 * sin(pi * (progress + 0.12))) * (1 - progress * 0.76)
        width = length * (0.159, 0.54)[m.lod]
        for side in (-1, 1):
            delta = bearing + side * (1.27 - progress * 0.44)
            reach = length * r.uniform(0.84, 1.125)
            axis = add(ray(delta, reach, 0.017), mul(sub(b, a), 0.24))
            across = ray(delta + pi / 2, width, -0.2 * width)
            leaflet(m, tone, a, axis, across, 0 if m.lod else width * 0.36)
    leaflet(
        m,
        "pg_leaf",
        curve[-1],
        mul(sub(curve[-1], curve[-2]), 0.95),
        ray(bearing + pi / 2, 0.009),
    )


def dell(m):
    for dx, dy in product((-1, 1), repeat=2):
        rng = Random(seeded(m.seed, f"{dx}_{dy}"))
        base = (dx * rng.uniform(0.345, 0.405), dy * rng.uniform(0.33, 0.4), -0.035)
        angle = rng.random() * tau
        overall = rng.uniform(0.77, 1.02)
        for i in range((10, 5, 8)[m.lod]):
            r = Random(seeded(m.seed, f"{dx}_{dy}_{i}"))
            a = angle + i * 2.4 + r.uniform(-0.12, 0.12)
            h = (0.39 + 0.38 * (i % 4) / 3) * overall
            span = 0.53 - 0.18 * (i % 4) / 3
            _frond(m, r, base, a, h, span)
