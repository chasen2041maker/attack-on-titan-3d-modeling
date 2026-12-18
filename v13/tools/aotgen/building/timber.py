"""上层住宅的木骨架、窗洞、手工百叶与外挑承托。"""

import math

CENTERS = (-2.4, 0, 2.4)


def _brace(m, x0, x1, z0, z1, y=4.506, w=0.123):
    # 两端留在榫口里，梁身略向外鼓出。
    mid = (
        (x0 + x1) / 2 + m.rng.uniform(-0.011, 0.011),
        y + 0.007,
        (z0 + z1) / 2 - 0.016,
    )
    mat = m.rng.choice(("wood", "wood", "wood2"))
    m.beam(mat, (x0, y, z0), mid, w, 0.117, 0.008)
    m.beam(mat, mid, (x1, y, z1), w * 0.97, 0.117, 0.008)


def _shutter(m, x, side, z, angle, color):
    co, si = math.cos(angle), math.sin(angle)

    def panel(key, d, h, w, depth, height, extra=0, bevel=0.003):
        m.box(
            key,
            (x + side * (d * co - extra * si), 4.635 + d * si + extra * co, z + h),
            (w, depth, height),
            bevel,
            (0, 0, side * angle),
        )

    panel(color, 0.24, 0, 0.48, 0.034, 1.29)
    if m.lod:
        return
    for i in range(4):
        panel(color, 0.061 + i * 0.119, 0, 0.112, 0.025, 1.284, 0.023, 0.005)
    for sign in (-1, 1):
        panel("wood2", 0.24, sign * 0.448, 0.495, 0.036, 0.091, 0.05)
        panel("iron", 0.144, sign * 0.448, 0.30, 0.018, 0.04, 0.078, 0.002)
        m.cyl(
            "iron",
            (x, 4.64, z + sign * 0.45 - 0.07),
            (x, 4.64, z + sign * 0.45 + 0.07),
            0.025,
            8,
        )

    def end(d, h):
        return (x + side * (d * co - 0.052 * si), 4.635 + d * si + 0.052 * co, z + h)

    m.beam("wood2", end(0.043, -0.404), end(0.43, 0.404), 0.073, 0.025, 0.003)


def _drape(m, x, z):
    # 开口向内退，让玻璃里同时看到窗帘和室内的深色墙。
    for sign in (-1, 1):
        vertices = []
        for i in range(13):
            for j, d in enumerate((0, 0.39, 1)):
                w = 0.13 + 0.22 * d + 0.053 * math.cos(d * math.tau)
                vertices.append(
                    (
                        x + sign * (0.47 - i * w / 12),
                        4.178 + 0.043 * math.sin(i * 2.45 + d),
                        z + 0.60 * d - 0.58 * (1 - d) + 0.008 * math.cos(i * 2),
                    )
                )
        m.poly(
            "linen",
            vertices,
            [
                tri
                for i in range(36)
                if i % 3 != 2
                for tri in ((i, i + 1, i + 4), (i, i + 4, i + 3))
            ],
        )


def _window(m, x, index, level):
    z = 1.53
    m.box("dark", (x, 4.06, z), (1.22, 0.068, 1.51))
    if not m.lod:
        _drape(m, x, z)
    m.box("glass" if m.lod < 2 else "dark", (x, 4.378, z), (1.04, 0.014, 1.243), 0.002)
    for sign in (-1, 1):
        m.box("wood", (x + sign * 0.563, 4.421, z), (0.109, 0.37, 1.614), 0.009)
        m.box("wood2", (x, 4.415, z + sign * 0.669), (1.085, 0.33, 0.105), 0.007)
    m.box("wood2", (x, 4.519, z), (0.062, 0.086, 1.251))
    m.box("wood", (x, 4.526, 0.781), (1.51, 0.454, 0.126), 0.016)
    m.box("wood2", (x, 4.569, 2.315), (1.357, 0.217, 0.119), 0.011)
    if m.lod == 2:
        return
    for d in (-0.21, 0.21):
        m.box("oak", (x, 4.413, z + d), (1.022, 0.057, 0.032), 0.002)
    for d in (-0.247, 0.247):
        m.box("wood2", (x + d, 4.401, z), (0.029, 0.056, 1.234), 0.002)
    for sign in (-1, 1):
        angle = (0.075, 0.42, 0.12, 0.20, 1.05, 0.13)[
            (3 * level + index + (sign > 0)) % 6
        ]
        _shutter(m, x + sign * 0.629, sign, z, angle, "teal" if level == 1 else "wood2")
    if m.lod == 0 and (index + level) % 2:
        m.instance("HerbBox", (x, 4.728, 0.87), (0, 0, 0), planter)


def sprig(m, at, length, leaves=7, bloom=False):
    r = m.rng
    x, y, z = at
    a = r.random() * math.tau
    dx, dy = math.cos(a) * length * 0.46, math.sin(a) * length * 0.46
    p = (x + dx, y + dy, z + length)
    m.cyl("leaf", at, p, 0.003, 4, 0.001)
    for i in range(leaves):
        t = (i + 1) / leaves
        u = a + i * 2.4
        b, c = math.cos(u), math.sin(u)
        base = (x + t * dx, y + t * dy, z + t * length)
        w = (0.016 + 0.013 * r.random()) * (1.4 - t * 0.54)
        length = w * r.uniform(2.6, 4.4)

        def v(f, s, h):
            return (
                base[0] + b * length * f - c * s * w,
                base[1] + c * length * f + b * s * w,
                base[2] + h * w,
            )

        m.poly(
            r.choice(("leaf", "leaf2")),
            [
                base,
                v(0.4, 1, 0.32),
                v(1, 0, r.uniform(-1, 1.8)),
                v(0.42, -1, 0.12),
                v(0.43, 0, 0.78),
            ],
            [(0, 1, 4), (1, 2, 4), (2, 3, 4), (3, 0, 4)],
        )
    if bloom:
        for j in range(5):
            u = j * math.tau / 5
            b, c = 0.026 * math.cos(u), 0.026 * math.sin(u)
            m.face(
                "flower",
                [
                    p,
                    (p[0] + b - c * 0.59, p[1] + c + b * 0.59, p[2] + 0.024),
                    (p[0] + b + c * 0.59, p[1] + c - b * 0.59, p[2] + 0.019),
                ],
            )


def planter(m):
    m.box("wood", (0, 0, 0), (1.19, 0.231, 0.207), 0.012)
    for z in (-0.064, 0.042):
        m.box("oak", (0, 0.119, z), (1.207, 0.022, 0.098))
    for side in (-1, 1):
        m.box("iron", (side * 0.39, 0.137, 0), (0.038, 0.028, 0.219))
        m.box("iron", (side * 0.39, 0, -0.116), (0.039, 0.316, 0.029))
    for i in range(19):
        sprig(
            m,
            (-0.54 + i * 0.061, m.rng.uniform(-0.07, 0.081), 0.093),
            m.rng.uniform(0.083, 0.295),
            5,
            i % 3 != 0,
        )


def _front(m, level):
    for i, x in enumerate(CENTERS):
        tone = "plaster" if level == 1 else "ochre"
        m.box(tone, (x, 4.365, 0.425), (2.392, 0.27, 0.849), 0.009)
        m.box(tone, (x, 4.365, 2.616), (2.393, 0.27, 0.768), 0.009)
        for side in (-1, 1):
            m.box(tone, (x + side * 0.878, 4.365, 1.54), (0.639, 0.27, 1.393), 0.006)
            m.box("wood", (x + side * 0.57, 4.54, 1.52), (0.126, 0.12, 2.83), 0.008)
            if m.lod < 2:
                _brace(
                    m,
                    x + side * 1.16,
                    x + side * 0.57,
                    0.22 if level == 1 else 2.79,
                    1.91 if level == 1 else 1.20,
                )
                _brace(m, x, x + side * 0.55, 0.121, 0.657, 4.516, 0.091)
        _window(m, x, i, level)
    for index, x in enumerate((-3.60, -1.2, 1.2, 3.60)):
        m.box(
            "wood",
            (x, 4.46, 1.49),
            (0.221, 0.302, 2.94),
            0.013,
            (0, 0.003 * (-1) ** index, 0),
        )
    for z, w in ((0.091, 0.191), (0.71, 0.126), (2.34, 0.133), (2.905, 0.19)):
        for x in CENTERS:
            m.box(
                "wood" if w > 0.14 else "wood2",
                (x, 4.506, z),
                (2.395, 0.161, w),
                0.01,
                (0, m.rng.uniform(-0.004, 0.004), 0),
            )
    if m.lod:
        return
    for j in range(11):
        x = 0.703 * (j - 5)
        m.box("wood", (x, 4.289, 0.009), (0.154, 0.88, 0.182), 0.014)
        m.beam("wood2", (x, 3.998, -0.389), (x, 4.495, -0.07), 0.124, 0.139, 0.013)
        if abs(x) < 3.3:
            m.cyl("iron", (x, 4.715, 0.011), (x, 4.75, 0.011), 0.028, 8)
    m.box("wood2", (0, 4.608, 0.194), (7.53, 0.152, 0.052), 0.006)


def _sides(m, level, height):
    for sign in (-1, 1):
        x = sign * 3.75
        color = "plaster" if level != 2 else "ochre"
        extent = 8.49 if level == 0 else 8.71
        y0 = -4.5 + extent / 2
        m.box(color, (x - sign * 0.13, y0, height / 2), (0.25, extent, height), 0.016)
        if level == 0:
            m.box(
                color,
                (x - sign * 0.132, 4.114, height / 2),
                (0.25, 0.245, height),
                0.012,
            )
        for z in (0.156, 0.73, height - 0.135):
            m.box("wood", (x, y0, z), (0.105, extent, 0.181), 0.009)
        for i in range(5):
            y = -4.4 + i * 2.17
            m.box("wood", (x, y, height * 0.5), (0.15, 0.185, height - 0.013), 0.008)
            if i != 4 and m.lod < 2:
                ay = y if (i + level) % 2 else y + 2.12
                by = y + 2.12 if (i + level) % 2 else y
                m.beam(
                    "wood2", (x, ay, 0.78), (x, by, height - 0.20), 0.124, 0.127, 0.007
                )
                if i in (1, 2) and level > 0:
                    for side in (-1, 1):
                        m.box(
                            "dark",
                            (x + sign * 0.07, y + 1.08 + side * 0.205, 1.65),
                            (0.083, 0.38, 0.85),
                        )
                    for s in (-0.48, 0.48):
                        m.box(
                            "wood",
                            (x + sign * 0.125, y + 1.08 + s, 1.65),
                            (0.155, 0.09, 1.02),
                        )
                        m.box(
                            "wood",
                            (x + sign * 0.125, y + 1.08, 1.65 + s),
                            (0.152, 1.05, 0.091),
                        )
                    m.box(
                        "wood2", (x + sign * 0.12, y + 1.08, 1.65), (0.09, 0.062, 0.947)
                    )
        if level == 0:
            m.box("stone3", (x, y0, 0.32), (0.18, extent, 0.64), 0.022)
    m.box("ochre", (0, -4.382, height / 2), (6.999, 0.23, height), 0.006)
    for x in (-3.5, -1.22, 1.22, 3.5):
        m.box("wood", (x, -4.477, height / 2), (0.149, 0.135, height - 0.008), 0.009)
    for z in (0.16, height - 0.14):
        m.box("wood2", (0, -4.452, z), (7.4, 0.12, 0.16), 0.009)
    m.box("wood", (0, -0.11, height - 0.085), (7.25, 8.68, 0.167), 0.008)


def house_floor(m, level):
    _sides(m, level, 3 if level else 3.5)
    if level:
        _front(m, level)
    else:
        m.box("stone", (0, -1.4, 0.074), (7.1, 6.18, 0.148), 0.005)
