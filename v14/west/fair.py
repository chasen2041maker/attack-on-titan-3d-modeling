"""西集的石泉与雨棚，以及沿街窗台和空地的细部。"""

from math import cos, sin, pi, tau, atan2
from aotgen.core.geometry import Mesh, seeded
from aotgen.layout import finish
from aotgen.layout.street_height import BASE
from avenue.streets.furnish import _drop
from .roads import FAIR_FLOOR

FOUNTAIN = (-178.28, 121.18)
STANDS = (
    (-174.89, 122.81, 3.20, "B", "teal"),
    (-171.42, 122.88, 3.01, "A", "ochre"),
    (-167.48, 121.88, 2.83, "B", "crimson"),
    (-191.78, 121.50, 3.48, "A", "teal"),
)


def _fountain(m):
    x, y = FOUNTAIN
    # 刻石八角水池，矮柱和四只向外抛水的铜嘴。
    m.cyl("stone", (x, y, BASE - 0.064), (x, y, 0.056), 1.67, 8, 1.62)
    m.cyl("damp", (x, y, 0.051), (x, y, 0.168), 1.41, 8)
    m.cyl("water", (x, y, 0.169), (x, y, 0.427), 1.175, 8)
    for i in range(8):
        a = (i + 0.5) * tau / 8
        for material, r, z, w, h in [
            ("quay", 1.187, 0.341, 0.235, 0.46),
            ("curb", 1.186, 0.59, 0.29, 0.096),
        ]:
            m.box(
                material,
                (x + r * cos(a), y + r * sin(a), z),
                (w, 0.971, h),
                0.017,
                (0, 0, a),
            )
    for key, z, r, q, top in [
        ("stone", 0.10, 0.47, 0.42, 0.68),
        ("curb", 0.68, 0.47, 0.44, 0.79),
        ("stone", 0.79, 0.35, 0.278, 1.88),
        ("quay", 1.88, 0.404, 0.415, 2.013),
        ("curb", 2.013, 0.44, 0.256, 2.139),
        ("brass", 2.139, 0.095, 0.076, 2.28),
    ]:
        m.cyl(key, (x, y, z), (x, y, top), r, 8, q)
    m.ball("brass", (x, y, 2.35), (0.135, 0.135, 0.202), 10, 5)
    for i in range(4):
        u, v = cos(i * pi / 2), sin(i * pi / 2)
        m.cyl(
            "brass",
            (x + 0.19 * u, y + 0.19 * v, 1.545),
            (x + 0.573 * u, y + 0.573 * v, 1.50),
            0.061,
            10,
            0.051,
        )
        m.cyl(
            "iron",
            (x + 0.534 * u, y + 0.534 * v, 1.506),
            (x + 0.582 * u, y + 0.582 * v, 1.5),
            0.068,
            10,
        )
        p = x + 0.57 * u, y + 0.57 * v, 1.501
        for j in range(1, 13):
            t = j / 12
            q = (
                x + (0.57 + 0.324 * t) * u,
                y + (0.57 + 0.324 * t) * v,
                1.501 - 0.06 * t - 1.03 * t * t,
            )
            m.cyl("water", p, q, 0.023 - 0.009 * t, 6)
            p = q


def _bunting(m):
    xs = (-176.18, -169.35, -165.44)
    for i, x in enumerate(xs):
        m.cyl("wood", (x, 120.25, BASE), (x, 120.25, 4.54), 0.063, 9, 0.043)
        m.cyl("iron", (x, 120.25, 4.43), (x, 120.25, 4.59), 0.051, 8)
        m.ball("brass", (x, 120.25, 4.625), (0.064, 0.064, 0.099), 8, 4)
    for left, right in zip(xs, xs[1:]):
        p = left, 120.25, 4.46
        for j in range(16):
            t = (j + 1) / 16
            q = left + (right - left) * t, 120.25, 4.46 - 2.82 * t * (1 - t)
            m.cyl("wood", p, q, 0.013, 5)
            if j % 2 == 0:
                xm = (q[0] + p[0]) / 2
                m.face(
                    m.rng.choice(["ochre", "crimson", "teal", "linen"]),
                    [p, (xm + 0.072, 120.315, p[2] - 0.52), q],
                )
            p = q


def _paving(m):
    # 采用平铺的世界投影，店前台基和车场遮罩均不随地块宽度缩放。
    for x0, y0, x1, y1 in (
        (-180.5, 117.44, -164.2, 126.30),
        (-197.9, 118.9, -190.2, 124.8),
        (-28.8, -161.2, -7.12, -141.1),
        (-96.99, -109.9, -87.88, -91.2),
    ):
        z = FAIR_FLOOR
        m.face("paving", [(x0, y0, z), (x1, y0, z), (x1, y1, z), (x0, y1, z)])
    # 南弧墙脚转入酿造街，两条斜路外角之间铺设低于路拱的扇形接头。
    x, y = -289.0, -25.0
    for i in range(20):
        a, b = i * tau / 20, (i + 1) * tau / 20
        m.face(
            "paving",
            [
                (x, y, -0.033),
                (x + 1.62 * cos(a), y + 1.62 * sin(a), -0.033),
                (x + 1.62 * cos(b), y + 1.62 * sin(b), -0.033),
            ],
        )
    finish.assign("SM_Streets", m)


def features(seed, lod):
    for name, build in [
        ("Pump", _fountain),
        ("Garlands", _bunting),
        ("Pavement", _paving),
    ]:
        mesh = Mesh(seeded(seed, name), lod)
        build(mesh)
        yield "Fair_" + name, mesh
    for i, (x, y, angle, version, color) in enumerate(STANDS):
        mesh = Mesh(seeded(seed, "Stalls" + str(i)), lod)
        _drop(mesh, "stall", x, y, FAIR_FLOOR, angle, version, color)
        yield f"Fair_Stall_{i}", mesh


def goods():
    """建筑库中的共享道具用原比例放置，一楼主门留空。"""
    for name, x, y, a in (
        ("VG_Elm_A", -194.9, 121.4, 0.91),
        ("VG_Elm_A", -167.1, 128.55, 1.46),
        ("VG_Sapling_B", -188.6, 124.8, 2.5),
        ("PR_Bench_B", -194.72, 119.66, 0.3),
        ("PR_Crates_A", -173.4, 122.55, 1.72),
        ("PR_Sacks_B", -170.81, 121.43, 0.8),
        ("PR_Handcart_A", -172.7, 120.09, 1.85),
        ("PR_Bucket_A", -176.8, 120.02, 1.88),
        ("PR_Barrel_B", -166.1, 120.09, 0.83),
        ("PR_Barrel_A", -166.69, 119.93, 1.14),
        ("PR_Basket_A", -175.75, 121.61, 0.03),
        ("PR_Crate_B", -169.86, 122.11, 0.33),
        ("VG_Sapling_A", -180.01, 123.53, 0.33),
        ("VG_Weeds_A", -179.67, 123.25, 1.51),
        ("VG_Weeds_B", -165.38, 120.29, 1.49),
        ("VG_Weeds_A", -194.12, 121.16, 0.264),
        ("VG_Weeds_A", -168.04, 128.9, 0.88),
        ("PR_BarrelStack_A", -193.52, 122.8, 3.6),
    ):
        yield name, x, y, FAIR_FLOOR, a


def frontage(lots, walk):
    """按实际开间交错放置柴垛、盆植及杂草，避免占用入口和相邻人行线。"""
    small = [
        "PR_Planter_A",
        "PR_Planter_B",
        "PR_Bucket_A",
        "PR_Firewood_B",
        "PR_Cask_B",
    ]
    for lot in lots[120:]:
        x, y, _ = lot["front_center_m"]
        if x >= -40 or lot["grade"] == "main":
            continue
        nx, ny = lot["street_normal_xy"]
        angle = atan2(-nx, ny)
        seed = seeded(845, lot["building_id"])
        if seed % 7 == 0:
            continue
        width = lot["frontage_m"]
        door = lot["design"]["entry"]
        direction = 1 if door < lot["design"]["bays"] / 2 else -1
        u = direction * (width / 2 - 0.61)
        gap = 0.34
        a, b = x + ny * u + gap * nx, y - nx * u + gap * ny
        if lot["grade"] == "alley" and lot["archetype"] == "workshop":
            continue
        if seed % 3 == 1:
            yield small[(seed // 7) % len(small)], a, b, BASE, angle
        elif not walk:
            yield (
                "VG_Weeds_A" if seed % 2 else "VG_Weeds_B",
                a,
                b,
                BASE,
                angle + seed % 10,
            )
        if (
            lot["road_id"] in ("market_west", "brewers", "commons", "drapers", "willow")
            and seed % 5 == 0
        ):
            h = lot["design"]["levels"][0] + 0.846
            ext = lot["design"]["extension"] + 0.15
            bays = lot["design"]["bays"]
            if lot["design"].get("blind") and seed % bays == 1:
                continue
            if lot["front"]["upper"] in ("oriel", "gallery") and seed % bays == (
                0 if door else bays - 1
            ):
                continue
            center = (seed % bays - (bays - 1) * 0.5) * width / bays
            yield (
                "PR_FlowerBox_A" if seed % 2 else "PR_FlowerBox_B",
                x + ny * center + nx * ext,
                y - nx * center + ny * ext,
                h,
                angle,
            )
