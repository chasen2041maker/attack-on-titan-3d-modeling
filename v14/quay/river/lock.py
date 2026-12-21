"""北闸闸具、控制间、外挑检修廊。通过 Shape 与 03 批拱腹和闸墩对齐。"""

from math import pi, sin, cos, tau
from aotgen.core.geometry import Mesh, seeded
from aotgen.layout.waterfront_height import WATER_Z

from .shutter import blade, spandrel

LIFT_RATIO = 0.68
CHAIN_OFFSET = 1.071
CHAIN_Y = -2.433


def _wheel(m, x, y, z, r):
    # 在外沿与内圈之间留出辐条轮廓，外表包钢。轮上方接锁链。
    n = 36 if not m.lod else 18

    def pt(i, d, v):
        return (x + d * r * cos(tau * i / n), y + v, z + d * r * sin(tau * i / n))

    for d, w, mat in (
        (1, 0.85, "wood"),
        (1.033, 0.986, "iron"),
        (0.888, 0.849, "band"),
    ):
        depth = 0.126 if mat == "wood" else 0.141
        vertices = [
            pt(i, u, v)
            for i in range(n)
            for u, v in ((w, -depth), (d, -depth), (d, depth), (w, depth))
        ]
        faces = []
        for i in range(n):
            a = i * 4
            b = ((i + 1) % n) * 4
            for j in range(4):
                s = (j + 1) % 4
                faces.append((a + j, a + s, b + s, b + j))
        m.poly(mat, vertices, faces)
    m.cyl("cast", (x, y - 0.224, z), (x, y + 0.626, z), 0.222 * r, 20)
    m.cyl("brass", (x, y - 0.288, z), (x, y - 0.209, z), 0.143 * r, 10)
    for j in range(10):
        theta = j * tau / 10
        dx = r * cos(theta)
        dz = r * sin(theta)
        m.beam(
            "trim",
            (x + dx * 0.188, y, z + dz * 0.188),
            (x + dx * 0.922, y, z + dz * 0.922),
            0.107,
            0.16,
            0.009,
        )
        if not m.lod:
            u, v = x + dx * 0.922, z + dz * 0.922
            m.cyl("iron", (u, y - 0.116, v), (u, y - 0.181, v), 0.047, 8)


def _chain(m, x, y, low, high):
    if m.lod:
        m.cyl("iron", (x, y, low), (x, y, high), 0.064, 6)
        return
    count = round((high - low) / 0.208)
    step = (high - low) / count
    n = 10
    # 使用环面条带，让相邻链环相互垂直。每环只提交一次网格。
    for i in range(count):
        phase = 0.35 + i * pi * 0.5
        z = low + (i + 0.5) * step
        verts = []
        faces = []
        for j in range(n):
            a = j * tau / n
            for k in range(5):
                b = k * tau / 5
                u = (0.065 + 0.022 * cos(b)) * cos(a)
                w = (0.133 + 0.022 * cos(b)) * sin(a)
                v = 0.022 * sin(b)
                verts.append(
                    (
                        x + u * cos(phase) - v * sin(phase),
                        y + u * sin(phase) + v * cos(phase),
                        z + w,
                    )
                )
                p = j * 5 + k
                q = j * 5 + (k + 1) % 5
                faces.append((p, q, (q + 5) % (n * 5), (p + 5) % (n * 5)))
        m.poly("iron", verts, faces)


def _piles(m, x, y):
    # 闸墩的前沿支承和吃水线处防撞材，望向水道一侧设石面水尺。
    m.box("quay", (x, y, -0.36), (1.62, 3.233, 4.93), 0.071)
    m.box("stone", (x, y, 2.859), (1.508, 3.133, 1.597), 0.063)
    for z, w, h, key in [
        (WATER_Z + 0.18, 1.80, 0.33, "damp"),
        (0.06, 1.79, 0.27, "curb"),
        (3.68, 1.95, 0.455, "curb"),
    ]:
        m.box(key, (x, y, z), (w, 3.546, h), 0.028)
    for sign in (-1, 1):
        u = x + sign * 0.641
        m.box("wood", (u, y - 1.802, 0.108), (0.26, 0.308, 4.97), 0.023)
        for z in (-1.119, -0.068, 1.343, 2.389):
            m.box("iron", (u, y - 1.818, z), (0.292, 0.342, 0.167), 0.009)
        m.beam("wood", (u, y - 1.805, 2.505), (u, y - 1.204, 3.609), 0.246, 0.30, 0.016)
    v = y - 1.817
    m.box("cream", (x, v, 0.103), (0.409, 0.139, 3.916), 0.012)
    for j in range(19):
        z = WATER_Z + j * 0.191
        width = 0.32 if j % 5 == 0 else 0.188
        if j % 5 == 0 and not m.lod:
            m.box("iron", (x - 0.136, v - 0.085, z + 0.079), (0.051, 0.04, 0.159), 0)
        m.box(
            "crimson" if j % 5 == 0 else "cast",
            (x + (0.165 - width / 2), v - 0.085, z),
            (width, 0.043, 0.055),
            0,
        )


def _gate(m, c):
    offset = c.shape.whalf * LIFT_RATIO
    for side in (-1, 1):
        x = side * offset
        _piles(m, x, -1.041)
        for u in (x - 0.51, x + 0.51):
            m.box("wood", (u, -1.921, 6.295), (0.308, 0.443, 5.148), 0.022)
            for z in (4.312, 5.786, 7.92, 8.77):
                m.box("iron", (u, -1.921, z), (0.328, 0.468, 0.146), 0.004)
        m.box("iron", (x, -1.893, 8.90), (1.532, 0.611, 0.192), 0.01)
        m.box("wood", (x, -1.917, 7.516), (1.153, 0.414, 0.417), 0.014)
        m.box("cast", (x, -2.13, 7.516), (0.619, 0.17, 0.62), 0.024)
        _wheel(m, x, CHAIN_Y, 7.516, 1.078)
        hoist = x - side * CHAIN_OFFSET
        balance = x + side * CHAIN_OFFSET
        _chain(m, hoist, CHAIN_Y, 4.018, 7.513)
        _chain(m, balance, CHAIN_Y, 0.813, 7.513)
        m.cyl(
            "cast",
            (balance, CHAIN_Y, -0.522),
            (balance, CHAIN_Y, 0.867),
            0.242,
            12,
            0.219,
        )
        m.box("iron", (hoist, -1.808, 4.143), (0.206, 1.439, 0.202), 0.014)
        m.box("iron", (hoist, -2.423, 4.143), (0.367, 0.33, 0.264), 0.02)
    # 保留提升机构的固定面梁，闸叶在面梁后面的闸槽内升降。
    width = 2 * offset - 1.56
    for j in range(6):
        m.box("wood", (0, -1.027, 3.695 + 0.338 * j), (width, 0.327, 0.337), 0.016)
    for z in (3.65, 4.582, 5.412):
        m.box("iron", (0, -1.209, z), (width + 0.071, 0.132, 0.172), 0.009)
    for j in range(-4, 5):
        x = j * width / 8.31
        m.box("iron", (x, -1.331, 4.55), (0.167, 0.121, 2.056), 0.01)
        if not m.lod:
            for z in (3.65, 4.582, 5.412):
                m.cyl("band", (x, -1.392, z), (x, -1.461, z), 0.058, 8)
    # 侧孔关闭，中央通航状态由独立闸叶控制。
    for side in (-1, 1):
        w = c.shape.whalf - offset - 1.1
        x = side * (offset + 0.674 + w / 2)
        for i in range(11):
            m.box(
                "damp" if i < 4 else "wood",
                (x, -0.818, -1.795 + i * 0.551),
                (w + 0.08, 0.333, 0.545),
                0.012,
            )
        for dz in (-1, 0.71, 2.687, 3.616):
            m.box("iron", (x, -1.059, dz), (w + 0.17, 0.206, 0.187), 0.009)
        m.beam(
            "trim",
            (x - side * w * 0.407, -1.234, -1.23),
            (x + side * w * 0.407, -1.234, 3.397),
            0.283,
            0.163,
            0.012,
        )


def _gallery(m, c):
    # 检修走道位于闸梁之上，宽于中央航道。梁端埋入墙体。
    span = c.shape.whalf + 1.93
    center = -2.952
    offset = c.shape.whalf * LIFT_RATIO
    guides = [
        sign * offset + delta * CHAIN_OFFSET for sign in (-1, 1) for delta in (-1, 1)
    ]
    for i in range(7):
        # 提升链和配重链穿过同一列留槽，槽沿包铁。
        y = center + (i - 3) * 0.269
        start = -span
        if abs(y - CHAIN_Y) < 0.132:
            for x in guides:
                end = x - 0.134
                m.box(
                    "wood",
                    ((start + end) / 2, y, 5.646),
                    (end - start, 0.264, 0.126),
                    0.006,
                )
                for s in (-1, 1):
                    m.box("iron", (x + s * 0.173, y, 5.71), (0.09, 0.302, 0.037), 0.003)
                start = x + 0.134
        m.box(
            "wood", ((start + span) / 2, y, 5.646), (span - start, 0.264, 0.126), 0.006
        )
    for y in (-3.714, -2.18):
        m.box("trim", (0, y, 5.416), (span * 2, 0.27, 0.34), 0.009)
    for i in range(-8, 9):
        x = i * (span - 0.165) / 8
        m.box("wood", (x, -1.951, 5.147), (0.289, 4.163, 0.226), 0.011)
        if abs(x) > 10.55 or abs(x) < 8.68:
            m.beam("trim", (x, -0.29, 3.92), (x, -3.407, 5.11), 0.168, 0.18, 0.011)
        m.box("wood", (x, -3.785, 6.088), (0.117, 0.128, 1.49), 0.006)
        m.box("iron", (x, -3.804, 5.814), (0.149, 0.165, 0.234), 0.005)
        m.box("iron", (x, -3.785, 6.866), (0.177, 0.177, 0.076), 0.005)
        if i != -8 and not m.lod:
            for dx in (0.52, 1.027, 1.542):
                m.box("iron", (x + dx, -3.785, 6.211), (0.048, 0.048, 0.996), 0.003)
    for z in (6.013, 6.717):
        m.box("wood", (0, -3.785, z), (span * 2, 0.119, 0.12), 0.006)


def _lamp(m, x, y, z, mat):
    m.cyl("iron", (x, y, z - 0.311), (x, y, z + 0.256), 0.23, 8)
    m.cyl(mat, (x, y, z - 0.252), (x, y, z + 0.193), 0.244, 8)
    m.cyl("cast", (x, y, z + 0.193), (x, y, z + 0.4), 0.325, 8, 0.069)
    m.cyl("brass", (x, y, z + 0.4), (x, y, z + 0.534), 0.068, 8, 0.043)
    if not m.lod:
        for i in range(8):
            dx = 0.232 * cos(i * pi / 4)
            dy = 0.232 * sin(i * pi / 4)
            m.cyl(
                "iron",
                (x + dx, y + dy, z - 0.274),
                (x + dx, y + dy, z + 0.212),
                0.026,
                6,
            )


def _houses(m, c):
    for side in (-1, 1):
        x = side * (c.shape.whalf - 1.096)
        # 观察间倚墙架在侧闸上方，薄瓦坡顶向外出挑，门窗朝向检修走道。
        m.box("plaster_ochre", (x, -1.478, 7.033), (3.182, 2.561, 2.66), 0.025)
        for d in (-1, 1):
            m.box("trim", (x + d * 1.562, -1.49, 7.359), (0.184, 2.721, 3.29), 0.012)
            m.box("wood", (x + d * 1.566, -2.824, 7.397), (0.191, 0.191, 3.367), 0.01)
            m.beam(
                "wood",
                (x + d * 0.741, -2.813, 5.782),
                (x + d * 1.46, -2.813, 6.68),
                0.128,
                0.142,
                0.009,
            )
            m.box(
                "shutter_green",
                (x + d * 1.136, -2.858, 7.482),
                (0.427, 0.116, 1.214),
                0.011,
            )
            for h in (6.979, 7.985):
                m.box("iron", (x + d * 1.136, -2.926, h), (0.433, 0.066, 0.091), 0.004)
        m.box("glass", (x, -2.78, 7.482), (1.514, 0.119, 1.184), 0.009)
        for d in (-0.809, -0.405, 0, 0.405, 0.809):
            m.box("wood", (x + d, -2.866, 7.482), (0.076, 0.125, 1.4), 0.005)
        for h in (6.882, 7.482, 8.085):
            m.box("wood", (x, -2.867, h), (1.766, 0.139, 0.078), 0.005)
        for z in (5.902, 6.79, 8.326):
            m.box("wood", (x, -2.838, z), (3.349, 0.191, 0.162), 0.01)
        m.box("wood", (x, -1.594, 8.588), (3.43, 3.02, 0.487), 0.012)
        for d in (-1, 1):
            m.box("wood", (x + d * 1.34, -2.856, 8.417), (0.213, 1.373, 0.15), 0.009)
            m.beam(
                "wood",
                (x + d * 1.34, -2.827, 7.794),
                (x + d * 1.34, -3.407, 8.407),
                0.138,
                0.132,
                0.008,
            )
        m.box("slate", (x, -1.623, 9.073), (4.034, 4.065, 0.168), 0.009, (0.366, 0, 0))
        for j in range(8 if not m.lod else 4):
            y = -3.52 + j * (0.473 if not m.lod else 0.943)
            m.box(
                "iron",
                (x, y, 9.146 + (y + 1.623) * 0.384),
                (4.115, 0.108, 0.078),
                0.006,
                (0.366, 0, 0),
            )
        for d in (-1, 1):
            m.beam(
                "trim",
                (x + d * 2, -3.55, 8.335),
                (x + d * 2, 0.22, 9.786),
                0.155,
                0.172,
                0.007,
            )
        # 信号灯与水尺均属引导视线的布景，颜色和位置为画面推断。
        lamp_x = side * c.shape.whalf * LIFT_RATIO
        m.box("cast", (lamp_x, -3.262, 3.207), (0.244, 0.976, 0.22), 0.018)
        _lamp(m, lamp_x, -3.658, 3.605, "crimson" if side < 0 else "teal")
        m.box("cast", (x, -3.79, 6.816), (0.435, 0.434, 0.134), 0.009)
        _lamp(m, x, -3.79, 7.181, "amber")


def lock(channel, seed, lod):
    for kind, builder in [
        ("Lift", _gate),
        ("Gallery", _gallery),
        ("Watch", _houses),
        ("Blade", blade),
        ("Spandrel", spandrel),
    ]:
        name = "SM_Sluice_" + kind
        m = Mesh(seeded(seed, name), lod)
        builder(m, channel)
        m.verts = [
            channel.shape.point(False, channel.shape.water + x, y, z)
            for x, y, z in m.verts
        ]
        yield name, m
