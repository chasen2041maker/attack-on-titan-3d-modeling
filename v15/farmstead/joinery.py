"""共用门窗、铁件与原位转向。"""

from math import cos, sin, pi
from contextlib import contextmanager

TIMBER = ("trim", "wood", "trim")
INFILL = ("plaster", "cream", "plaster_ochre")
SHUTTER = ("shutter_green", "shutter_blue", "wood")
TILE = ("tile", "shingle", "roof")
SIDES = (-1, 1)


@contextmanager
def turn(m, yaw):
    """以竖轴旋转新增构件。UV 始终沿局部木纹，物体无需非等比缩放。"""
    start = len(m.verts)
    yield
    c, s = cos(yaw), sin(yaw)
    for i in range(start, len(m.verts)):
        x, y, z = m.verts[i]
        m.verts[i] = (c * x - s * y, s * x + c * y, z)


def window(m, x, y, z, variant, shutters=False, narrow=False):
    """沿局部负 Y 开窗。z 指窗台上沿，支撑与玻璃均有深度。"""
    w, h = (0.58, 0.96) if narrow else (0.93, 1.36)
    cz = z + h / 2
    m.box("dark", (x, y - 0.032, cz), (w + 0.16, 0.09, h + 0.17), 0.012)
    m.box("glass", (x, y - 0.086, cz), (w, 0.03, h), 0)
    m.box("stone", (x, y - 0.104, z - 0.057), (w + 0.34, 0.24, 0.12), 0.014)
    if m.lod == 2:
        return
    for side in SIDES:
        m.box("wood", (x + side * w * 0.5, y - 0.114, cz), (0.078, 0.105, h + 0.07))
        m.box("wood", (x, y - 0.114, cz + side * h * 0.5), (w + 0.089, 0.108, 0.076))
        if shutters:
            angle = side * (0.11, 0.25, 0.045)[variant]
            pos = x + side * (0.74 * w + 0.062)
            m.box(
                SHUTTER[variant],
                (pos, y - 0.166, cz),
                (0.46 * w, 0.056, h),
                0.007,
                (0, 0, angle),
            )
            if not m.lod:
                for height in (-0.37, 0.37):
                    m.box(
                        "trim",
                        (pos, y - 0.204, cz + height * h),
                        (0.43 * w, 0.036, 0.071),
                        0.003,
                        (0, 0, angle),
                    )
    m.box("trim", (x, y - 0.116, cz), (0.039, 0.046, h))
    m.box("trim", (x, y - 0.129, cz + 0.12), (w, 0.041, 0.047))
    if not m.lod and not narrow:
        m.box("trim", (x, y - 0.122, cz - 0.304), (w, 0.041, 0.035))
        m.box("wood", (x, y - 0.142, z + h + 0.097), (w + 0.37, 0.25, 0.107), 0.008)


def door(m, x, y, base, variant, width=1.13, height=2.12, wide=False):
    """门洞朝负 Y，底部与地面接触，门扇上有斜撑、横闩及铁铰。"""
    cz = base + height / 2
    m.box("dark", (x, y - 0.017, cz), (width + 0.16, 0.083, height + 0.11), 0.009)
    n = (8 if wide else 6) if not m.lod else 1
    color = "wood" if wide or variant != 1 else "shutter_green"
    for i in range(n):
        xx = x + width * ((i + 0.5) / n - 0.5)
        m.box(
            color,
            (xx, y - 0.075, cz),
            (width / n - 0.007, 0.068, height - 0.058),
            0.003,
        )
    for side in SIDES:
        m.box(
            "trim",
            (x + side * (width / 2 + 0.071), y - 0.079, cz),
            (0.144, 0.19, height + 0.103),
            0.01,
        )
    m.box(
        "trim",
        (x, y - 0.092, base + height + 0.086),
        (width + 0.396, 0.206, 0.178),
        0.011,
    )
    if m.lod == 2:
        return
    panels = 2 if wide else 1
    for k in range(panels):
        w = width / panels
        xx = x + (k - 0.5 * (panels - 1)) * w
        sign = 1 if k == 0 else -1
        m.beam(
            "trim",
            (xx - 0.45 * w * sign, y - 0.133, base + 0.244),
            (xx + 0.45 * w * sign, y - 0.133, base + height - 0.244),
            0.108,
            0.06,
        )
        for side in SIDES:
            z = cz + side * (height / 2 - 0.193)
            m.box("trim", (xx, y - 0.135, z), (w - 0.04, 0.068, 0.123), 0.007)
            if not m.lod:
                m.box(
                    "iron",
                    (xx - sign * w * 0.361, y - 0.177, z),
                    (w * 0.35, 0.025, 0.078),
                    0.006,
                )
        m.cyl(
            "iron",
            (xx + 0.36 * w * sign, y - 0.107, base + 1.015),
            (xx + 0.36 * w * sign, y - 0.244, base + 1.015),
            0.055,
            8,
        )


def hoop(m, material, x, y, z, radius, width, thickness, n, axis=2):
    """矩形截面的空心箍，可绕竖轴或水平车轴。"""
    verts = []
    for i in range(n):
        a = i * 2 * pi / n
        for r, d in (
            (radius, -width / 2),
            (radius, width / 2),
            (radius - thickness, width / 2),
            (radius - thickness, -width / 2),
        ):
            q = (cos(a) * r, sin(a) * r, d)
            u, v, w = q if axis == 2 else (q[2], q[0], q[1])
            verts.append((x + u, y + v, z + w))
    faces = []
    for i in range(n):
        low = i * 4
        high = ((i + 1) % n) * 4
        for k in range(4):
            j = (k + 1) % 4
            faces.append((low + k, high + k, high + j, low + j))
    m.poly(material, verts, faces)
