"""林缘野灌木。根部单点萌蘖，枝条由内向外展开，梢部疏散。"""

from math import pi, tau, cos, sin
from random import Random

from aotgen.core.geometry import Mesh, add, seeded
from pasture.sprig import mix, ray, ribbon, leaflet


def spray(m, rng, base, angle, width, height):
    tip = add(base, ray(angle, width, height))
    if not m.lod:
        m.cyl("pg_branch", base, tip, 0.005, 4, 0.002)
    for i in range((11, 6, 3)[m.lod]):
        a = angle + (-1) ** i * rng.uniform(0.74, 1.35)
        p = mix(base, tip, rng.uniform(0.18, 1))
        size = (0.108, 0.166, 0.24)[m.lod] * rng.uniform(0.75, 1.17)
        up = size * rng.uniform(-0.2, 0.52)
        tone = rng.choice(("pg_leaf", "pg_fern", "pg_shade", "pg_leaf"))
        leaflet(
            m,
            tone,
            p,
            ray(a, size, up),
            ray(a + pi / 2, 0.38 * size, 0.024 * sin(a)),
            0.01 if not m.lod else 0,
        )


def shrub(variant, lod):
    """按三个变体和 0 至 2 档构造单株野灌木，索引越界抛出 ValueError。"""
    if variant not in range(3) or lod not in range(3):
        raise ValueError((variant, lod))
    seed = seeded(845, f"WildBriar_{variant}")
    m = Mesh(seed, lod)
    for i in range((13, 10, 7)[lod]):
        rng = Random(seeded(seed, str(i)))
        a = 2.39996 * i + rng.uniform(-0.24, 0.24)
        r = rng.uniform(0.18, 0.88)
        h = (1.25, 0.88, 1.52)[variant] * (1.15 - 0.47 * r) * rng.uniform(0.81, 1.16)
        base = ray(a, 0.095, -0.065)
        end = ray(a, r, h)
        if not lod:
            m.cyl("pg_branch", base, end, 0.017, 5, 0.005)
        else:
            ribbon(m, "pg_branch", base, end, a + pi / 2, 0.014)
        for j in range((10, 5, 2)[lod]):
            angle = a + tau * j * 0.382 + 0.5 * cos(i)
            spray(
                m,
                rng,
                mix(base, end, rng.uniform(0.46, 1)),
                angle,
                rng.uniform(0.17, 0.33),
                rng.uniform(0.06, 0.19),
            )
    return m
