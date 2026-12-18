"""坡板、近处瓦口与檐沟。沿屋脊展开 U，V 轴顺着雨水流向。"""

from math import ceil, cos, sin


def _sag(t, amount):
    return -4 * amount * t * (1 - t)


def _surface(m, key, points, uv):
    start = len(m.verts)
    m.verts.extend(points)
    m.faces.append(tuple(range(start, start + len(points))))
    m.keys.append(key)
    m.uv.append(uv)


def _tiles(m, point, width, length, side):
    # 远处主体由法线表现瓦缝，几何瓦片只覆盖能看见断面的下檐。
    n = ceil(width / 0.242)
    span = width / n
    rows = 3 if m.close_roof else 1
    if not m.close_roof and m.lot["grade"] != "main":
        return
    for j in range(rows):
        bottom = length - j * 0.245
        for i in range(n):
            x = i * span + 0.001
            u = x + span - 0.003
            b = bottom + m.accents.uniform(-0.003, 0.008)
            h = m.accents.uniform(0.013, 0.024)
            a = bottom - 0.252
            v = m.accents.random()
            t = m.accents.random()
            corners = [
                point(x, a, 0.004),
                point(x, b, h),
                point(u, b, h),
                point(u, a, 0.004),
            ]
            _surface(
                m,
                "shingle",
                corners,
                [
                    (v, t),
                    (v, t + 0.13),
                    (v + span / 1.97, t + 0.13),
                    (v + span / 1.97, t),
                ],
            )
            _surface(
                m,
                "shingle",
                [corners[1], point(x, b, -0.01), point(u, b, -0.01), corners[2]],
                [
                    (v, t),
                    (v, t + 0.015),
                    (v + span / 1.97, t + 0.015),
                    (v + span / 1.97, t),
                ],
            )


def slope(m, key, center, size, angle):
    side = 1 if angle > 0 else -1
    angle = abs(angle)
    length, width, thick = size
    cx, cy, cz = center
    c, s = cos(angle), sin(angle)

    def point(u, v, dz):
        drop = _sag(u / width, m.drop)
        return (
            cx + side * c * (v - length / 2),
            cy + side * (u - width / 2),
            cz - s * (v - length / 2) + thick / (2 * c) + drop + dz,
        )

    count = max(4, round(width / 1.2)) if not m.lod else 2
    for i in range(count):
        a = i * width / count
        b = (i + 1) * width / count
        top = [point(a, 0, 0), point(a, length, 0), point(b, length, 0), point(b, 0, 0)]
        back = [(x, y, z - thick / c) for x, y, z in top]
        _surface(
            m,
            key,
            top,
            [
                (a / 1.97, 0),
                (a / 1.97, length / 1.97),
                (b / 1.97, length / 1.97),
                (b / 1.97, 0),
            ],
        )
        m.face("wood", back[::-1])
        for j in (0, 1, 2, 3):
            if (j == 0 and i > 0) or (j == 2 and i + 1 < count):
                continue
            k = (j + 1) % 4
            m.face("trim", [top[k], top[j], back[j], back[k]])
        if not m.lod:
            m.cyl("iron", point(a, length, -0.083), point(b, length, -0.083), 0.061, 7)
    if not m.lod:
        _tiles(m, point, width, length, side)


def long_board(m, key, center, size):
    """以短截面连续放样长梁，木材长向的纹路连续贯通，棱角留小倒角。"""
    w, d, h = size
    along_x = w > d
    length = max(w, d)
    radius = min(w, d) * 0.5
    r = min(radius, h * 0.5, 0.09) * 0.15
    profile = [
        (-radius + r, -h / 2),
        (radius - r, -h / 2),
        (radius, -h / 2 + r),
        (radius, h / 2 - r),
        (radius - r, h / 2),
        (-radius + r, h / 2),
        (-radius, h / 2 - r),
        (-radius, -h / 2 + r),
    ]
    steps = max(3, round(length / 1.35))
    drop = m.drop if not along_x else m.accents.uniform(0.007, 0.026)
    x, y, z = center
    u = m.accents.random()
    v = m.accents.random()
    prior = []
    for i in range(steps + 1):
        t = i / steps
        a = (t - 0.5) * length
        twist = 0.008 * sin(t * 5 + m.phase)
        ring = [
            (
                x + a if along_x else x - p,
                y + p if along_x else y + a,
                z + q + _sag(t, drop) + p * twist,
            )
            for p, q in profile
        ]
        if i:
            for j in range(8):
                k = (j + 1) % 8
                h0, h1 = profile[j], profile[k]
                dv = ((h1[0] - h0[0]) ** 2 + (h1[1] - h0[1]) ** 2) ** 0.5 / 1.97
                du = length / steps / 1.97
                _surface(
                    m,
                    key,
                    [prior[j], prior[k], ring[k], ring[j]],
                    [(u, v), (u, v + dv), (u + du, v + dv), (u + du, v)],
                )
            u += du
        else:
            m.face(key, ring[::-1])
        prior = ring
    m.face(key, prior)
