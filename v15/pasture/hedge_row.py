"""灌木沿低矮田埂错落生长。木质枝、对生小叶和红果围绕同一根系。"""

from math import pi, sin, tau
from random import Random

from aotgen.core.geometry import add, seeded

from .sprig import blade, leaflet, mix, ray, ribbon

TIPS = ("pg_fern", "pg_leaf", "pg_grass")
ROOTS = 7


def _shoot(m, r, root, direction, h, tone):
    length = r.uniform(0.07, 0.153)
    tip = add(root, ray(direction, length, h))
    ribbon(m, "pg_branch", root, tip, direction + pi / 2, 0.0061 * (1 + 1.85 * m.lod))
    if m.lod == 1:
        for i in range(2):
            azimuth = direction + pi * i
            start = mix(root, tip, 0.38 * i)
            middle = add(start, ray(azimuth, 0.063, 0.218))
            end = add(start, ray(azimuth, 0.100, 0.265))
            blade(m, tone, start, middle, end, ray(azimuth + pi / 2, 0.104))
        return
    for i in range(5):
        at = mix(root, tip, (i + 0.6) / 5)
        for side in (-1, 1):
            a = direction + i * 1.59 + side * 1.37
            axis = ray(a, r.uniform(0.073, 0.141), r.uniform(0.018, 0.095))
            across = ray(a + pi / 2, r.uniform(0.031, 0.056), r.uniform(-0.027, 0.027))
            tint = tone if i > 2 else r.choice(("pg_shade", "pg_fern"))
            leaflet(m, tint, at, axis, across, 0.012)


def _bough(m, r, base, knot, a, reach, h):
    root = mix(base, knot, r.uniform(0.32, 0.98))
    elbow = add(root, ray(a, reach * 0.51, h * 0.66 - root[2]))
    tone = r.choice(TIPS)
    if m.lod == 2:
        tip = add(root, ray(a, reach + 0.106, h - root[2]))
        across = ray(a + pi / 2, 0.179)
        blade(m, tone, root, elbow, tip, across)
        leaflet(
            m,
            "pg_fern",
            root,
            ray(a + 0.71, reach + 0.09, h - root[2] - 0.083),
            ray(a - 0.61, 0.182),
        )
        return
    if m.lod == 1:
        ribbon(m, "pg_branch", root, elbow, a + pi / 2, 0.021)
    else:
        m.cyl("pg_branch", root, elbow, 0.015, 4, 0.008)
    for i in range(3):
        angle = a + (i - 1) * 1.58
        _shoot(m, r, elbow, angle, h * 0.31 * r.uniform(0.74, 1.08), tone)
    if m.lod == 0 and r.random() < 0.58:
        stalk = add(elbow, ray(a, reach * 0.52, -0.054))
        ribbon(m, "pg_branch", elbow, stalk, a + pi / 2, 0.003)
        for i in range(3):
            center = add(stalk, ray(i * tau / 3, 0.014, -0.011 * i))
            m.ball("pg_fruit", center, (0.034, 0.032, 0.036), 5, 3)


def row(m):
    phase = m.rng.random() * tau
    for i in range(ROOTS):
        r = Random(seeded(m.seed, str(i)))
        x = (i - 3) * 0.211 + r.uniform(-0.021, 0.021)
        y = (-1) ** i * r.uniform(0.096, 0.162)
        base = (x, y, -0.033)
        knot = add(base, ray(r.random() * tau, 0.067, 0.528))
        if m.lod:
            ribbon(m, "pg_branch", base, knot, phase, 0.031)
        else:
            m.cyl("pg_branch", base, knot, 0.038, 6, 0.019)
        for j in range((4, 4, 3)[m.lod]):
            a = phase + i * 0.87 + j * 2.40
            height = 1.21 + 0.095 * sin(x * 3.36 + phase) - 0.083 * (j % 2)
            rng = Random(seeded(m.seed, f"{i}_{j}"))
            _bough(m, rng, base, knot, a, 0.234, height)
