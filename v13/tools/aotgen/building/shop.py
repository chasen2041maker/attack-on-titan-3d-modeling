"""首层药剂铺。三个 2.40 m 净开间，左右端柱各 0.15 m，临街方向为 +Y。"""

from math import cos, pi, sin

from .shop_door import doorway
from .shop_fittings import fittings
from .shop_inside import interior


def _post(m, x):
    end = abs(x) > 3
    width = 0.15 if end else 0.207
    m.box("stone3", (x, 4.421, 0.151), (width if end else 0.258, 0.35, 0.302), 0.014)
    m.box("stone", (x, 4.427, 0.319), (width if end else 0.273, 0.363, 0.067), 0.009)
    offset = 0.0 if end else m.rng.uniform(-0.007, 0.007)
    m.beam("wood", (x, 4.408, 0.351), (x + offset, 4.418, 3.299), width, 0.313, 0.013)
    if m.lod == 2:
        return
    # 榫口下留出肩线和木销。端柱包边不得外伸到相邻开间。
    for z, d, h in ((0.402, 0.351, 0.091), (2.676, 0.37, 0.105), (3.203, 0.383, 0.191)):
        m.box("wood2", (x, 4.427, z), (width if end else 0.25, d, h), 0.008)
    if not m.lod:
        for z in (0.482, 2.761, 3.08):
            m.box("oak", (x, 4.579, z), (width * 0.94, 0.046, 0.039), 0.006)
        for z in (0.581, 2.674, 3.214):
            y = 4.577 if z < 1 else 4.628
            m.cyl("dark", (x, 4.521, z), (x, y, z), 0.027, 8, 0.024)


def _plinth(m, side):
    x = side * 2.45
    m.box("mortar", (x, 4.356, 0.345), (2.30, 0.211, 0.688), 0.006)
    if m.lod == 2:
        m.box("stone", (x, 4.478, 0.336), (2.291, 0.13, 0.668))
    else:
        for row, count in enumerate((5, 4, 5)):
            start = x - 1.144
            for j in range(count):
                if j == count - 1:
                    end = x + 1.144
                else:
                    end = (
                        x
                        - 1.144
                        + (j + 1) * 2.288 / count
                        + m.rng.uniform(-0.078, 0.078)
                    )
                depth = m.rng.uniform(0.117, 0.164)
                z = 0.112 + row * 0.227 + m.rng.uniform(-0.003, 0.003)
                mat = m.rng.choice(
                    ("stone", "stone", "stone3" if row == 0 else "stone2")
                )
                m.box(
                    mat,
                    ((start + end) / 2, 4.411 + depth / 2, z),
                    (end - start - 0.012, depth, 0.215),
                    0.012,
                    (0, m.rng.uniform(-0.009, 0.009), 0),
                )
                start = end
    m.box("stone2", (x, 4.46, 0.735), (2.296, 0.391, 0.106), 0.011)
    m.box("wood", (x, 4.465, 0.824), (2.301, 0.469, 0.072), 0.008)
    if not m.lod:
        m.box("wood2", (x, 4.692, 0.842), (2.257, 0.042, 0.036), 0.005)
        for d in (-0.766, 0.766):
            m.beam(
                "wood",
                (x + d, 4.512, 0.494),
                (x + d, 4.651, 0.791),
                0.106,
                0.084,
                0.009,
            )


def _sash(m, cx):
    # 两侧窗框压住洞口内沿，低处用大窗格展示器皿，上亮子另做菱形铅条。
    for s in (-1, 1):
        x = cx + s * 0.968
        m.box("wood2", (x, 4.41, 1.764), (0.118, 0.272, 1.808), 0.008)
        if m.lod < 2:
            m.box("wood", (x + s * 0.034, 4.536, 1.764), (0.074, 0.094, 1.807), 0.006)
            m.box("oak", (x - s * 0.032, 4.552, 1.764), (0.028, 0.038, 1.802), 0.005)
    m.box("wood", (cx, 4.424, 2.711), (2.061, 0.301, 0.131), 0.014)
    m.box("wood2", (cx, 4.428, 0.9), (1.847, 0.128, 0.08), 0.006)
    m.box("wood2", (cx, 4.441, 2.19), (1.881, 0.161, 0.082), 0.006)
    if not m.lod:
        for z in (0.936, 2.141, 2.239, 2.647):
            m.box("oak", (cx, 4.514, z), (1.84, 0.045, 0.023), 0.003)
    for offset in (-0.305, 0.305):
        m.box("wood2", (cx + offset, 4.443, 1.55), (0.064, 0.136, 1.243), 0.006)
        if not m.lod:
            m.box("oak", (cx + offset, 4.512, 1.552), (0.028, 0.027, 1.222), 0.004)
    if m.lod < 2:
        m.box("wood", (cx, 4.455, 1.646), (1.828, 0.095, 0.036), 0.004)
        m.box("wood2", (cx, 4.557, 2.791), (2.132, 0.162, 0.055), 0.006)
    if m.lod == 2:
        m.box("glass", (cx, 4.411, 1.789), (1.827, 0.006, 1.711))
        return
    for j, dx in enumerate((-0.607, 0, 0.607)):
        # 旧玻璃的法向略有差别，反光不会像连续镜面。
        for z, h in ((1.283, 0.706), (1.908, 0.503)):
            tilt = m.rng.uniform(-0.017, 0.017)
            m.box(
                "glass",
                (cx + dx, 4.423, z),
                (0.589, 0.004, h),
                0.0007,
                (tilt, 0, 0.009 * (j - 1)),
            )
    m.box("glass", (cx, 4.426, 2.436), (1.833, 0.005, 0.431), 0.0008)
    for i in range(1, 8):
        start = -0.916 + 0.229 * i
        for s in (-1, 1):
            y = 4.441 + 0.005 * s
            m.cyl(
                "iron",
                (cx + start - 0.229 * s, y, 2.223),
                (cx + start + 0.229 * s, y, 2.653),
                0.009,
                5,
            )


def _curtain(m, cx, side):
    # 收腰帷幔，上端布褶平行，向下被束带拉到窗旁再散开。
    points = []
    faces = []
    cols, rows = 14, 12
    for j in range(rows + 1):
        t = j / rows
        width = 0.093 + (0.435 if t < 0.67 else 0.253) * abs(1 - t / 0.67)
        for i in range(cols + 1):
            u = i / cols
            x = cx + side * (0.904 - width * u)
            y = 4.207 + 0.031 * cos(7 * pi * u) * (0.6 + width) + 0.025 * sin(t * pi)
            z = 2.159 - t * (1.173 - 0.064 * u + 0.018 * sin(7 * pi * u))
            points.append((x, y, z))
            if j > 0 and i > 0:
                k = len(points) - 1
                face = (k - cols - 2, k - cols - 1, k, k - 1)
                a, b, c, d = face if side < 0 else tuple(reversed(face))
                faces.extend(((a, b, c), (a, c, d)))
    m.poly("linen", points, faces)
    m.beam(
        "brass",
        (cx + side * 0.921, 4.242, 1.415),
        (cx + side * 0.778, 4.269, 1.368),
        0.029,
        0.016,
        0.002,
    )


def _window(m, side):
    cx = 2.4 * side
    _plinth(m, side)
    for dx, width in ((-0.992, 0.214), (1.035, 0.33)):
        m.box("ochre", (cx + side * dx, 4.363, 1.803), (width, 0.225, 1.889), 0.003)
    m.box("ochre", (side * 2.451, 4.376, 3.012), (2.297, 0.249, 0.549), 0.008)
    _sash(m, cx)
    if m.lod == 0:
        _curtain(m, cx, side)
    if m.lod == 2:
        return
    for s in (-1, 1):
        m.beam(
            "wood",
            (cx + s * 0.87, 4.508, 2.759),
            (cx + s * 0.44, 4.498, 3.3),
            0.128,
            0.127,
            0.009,
        )
        if m.lod == 0:
            m.cyl(
                "dark",
                (cx + s * 0.785, 4.542, 2.865),
                (cx + s * 0.785, 4.58, 2.865),
                0.018,
                7,
            )
    m.box("wood2", (cx, 4.493, 3.048), (0.118, 0.141, 0.479), 0.008)


def make(m):
    """向共享米制 Mesh 写入首层正面和浅室内。不含侧墙与背墙，接受 LOD0 至 LOD2。"""
    if m.lod not in (0, 1, 2):
        raise ValueError("店面只提供 LOD0、LOD1、LOD2")
    for side in (-1, 1):
        _post(m, side * 3.675)
        _post(m, side * 1.2)
        _window(m, side)
    m.box("ochre", (0, 4.371, 3.07), (2.198, 0.241, 0.44), 0.007)
    m.box("wood", (0, 4.417, 3.394), (7.498, 0.339, 0.212), 0.012)
    if m.lod < 2:
        m.box("wood2", (0, 4.581, 3.316), (7.492, 0.073, 0.061), 0.007)
    doorway(m)
    fittings(m)
    interior(m)
