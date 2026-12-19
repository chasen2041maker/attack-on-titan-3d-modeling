"""八条沿 X 方向的麦垄。保留麦秆的垂弯和穗部交错的小穗及芒。"""

from math import pi, sin, tau
from random import Random

from aotgen.core.geometry import add, mul, seeded, sub

from .sprig import blade, leaflet, mix, ray, ribbon

ROWS = 8
STEMS = 15
STRAW = ("pg_sun", "pg_stalk", "pg_husk")


def _ear(m, r, base, axis, a, tone):
    across = a + pi / 2
    if m.lod:
        width = (0, 0.023, 0.053)[m.lod]
        leaflet(m, tone, base, axis, ray(across, width))
        if m.lod == 1:
            end = add(base, mul(axis, 1.2))
            m.face("pg_awn", [add(base, ray(a, width)), add(base, ray(a, -width)), end])
        return
    ribbon(m, tone, base, add(base, axis), across, 0.005)
    for j in range(9):
        joint = add(base, mul(axis, j / 9))
        size = 1 - 0.42 * j / 9
        direction = a + j * pi * 0.882
        kernel = add(mul(axis, 0.245), ray(direction, size * 0.016))
        width = ray(direction + pi / 2, 0.0092 * size)
        leaflet(m, tone if j % 3 else "pg_awn", joint, kernel, width)
        tail = add(joint, mul(kernel, 0.83))
        fil = mul(width, 0.16)
        tip = add(tail, add(mul(axis, r.uniform(0.24, 0.43)), ray(direction, 0.006)))
        m.face("pg_awn", [sub(tail, fil), add(tail, fil), tip])


def _stem(m, r, base, h, lean, variant):
    h = h * r.uniform(0.88, 1.095)
    a = lean + r.uniform(-0.74, 0.74)
    arch = r.uniform(0.045, 0.113)
    joint = add(base, ray(a, arch * 0.16, 0.57 * h))
    tip = add(base, ray(a, arch, h))
    axis = ray(a, arch * 0.45, r.uniform(0.091, 0.148))
    tone = r.choice(
        (STRAW[variant], "pg_husk", "pg_awn" if variant == 2 else "pg_husk")
    )
    straw = r.choice((STRAW[variant], "pg_stalk", "pg_sun"))
    if m.lod:
        ribbon(m, straw, base, tip, a + pi / 2, (0, 0.010, 0.024)[m.lod])
        if m.lod == 1:
            ribbon(m, straw, base, tip, a, 0.0068)
            leaflet(
                m,
                straw,
                mix(base, tip, 0.24),
                ray(a, 0.124, 0.212),
                ray(a + pi / 2, 0.017),
            )
        at = mix(base, tip, 0.53)
        leaflet(m, straw, at, ray(a + pi, 0.115, 0.195), ray(a + pi / 2, 0.021 * m.lod))
    else:
        for d in (a, a + pi / 2):
            ribbon(m, straw, base, joint, d, 0.0037)
            ribbon(m, straw, joint, tip, d, 0.0031)
        for i in range(3):
            b = a + i * 2.4
            stem = mix(base, joint, 0.36 + i * 0.30)
            middle = add(stem, ray(b, 0.065, h * 0.19))
            end = add(stem, ray(b, 0.137, h * r.uniform(0.1, 0.34)))
            blade(m, straw, stem, middle, end, ray(b + pi / 2, 0.0118))
    _ear(m, r, tip, axis, a, tone)


def field(m, variant):
    """种植时各档共用同一套行距、穗根和株高，仅按间距筛掉次要麦秆。"""
    wind = m.rng.uniform(-0.95, 0.95)
    phase = m.rng.uniform(0, tau)
    for j in range(0, ROWS, 2 if m.lod == 2 else 1):
        for i in range(0, STEMS, 1 + m.lod):
            r = Random(seeded(m.seed, f"{j}_{i}"))
            x = (i - 7 + r.uniform(-0.33, 0.33)) * 0.112
            y = (j - 3.5 + r.uniform(-0.175, 0.175)) * 0.221
            root = (x, y, -r.uniform(0.024, 0.043))
            height = 0.79 + 0.092 * sin(phase + 2.8 * x + 1.3 * y)
            _stem(m, r, root, height, wind, variant)
