"""北闸在主墙内侧设双层闸槽。上楣与两侧挡板封实，主闸可以整体提升。"""

from aotgen.layout.waterfront_height import WATER_Z
from avenue.portals.shell import SLUICE_SPRING, SLUICE_RISE

BLADE = "SM_Sluice_Blade"
SEAL = "SM_Sluice_Spandrel"
BOTTOM = WATER_Z - 1.52
TOP = 3.68
OPEN_EDGE = 3.526
LIFT = OPEN_EDGE - BOTTOM
HALF = 9.14


def spandrel(m, c):
    """固定挡水墙藏在闸梁后，封闭拱肩和侧孔，内沿与升降板重叠。"""
    r = c.shape.whalf
    peak = SLUICE_SPRING + SLUICE_RISE + 0.035
    w = r - HALF + 0.15
    for sign in (-1, 1):
        x = sign * (r + 0.043 - w / 2)
        m.box("quay", (x, 0.927, (BOTTOM + peak) / 2), (w, 0.585, peak - BOTTOM), 0)
        m.box("iron", (sign * (HALF + 0.123), 0.029, 0.164), (0.247, 0.39, 6.992), 0.01)
    height = peak - OPEN_EDGE
    m.box("quay", (0, 0.958, peak - height / 2), (HALF * 2, 0.68, height), 0)
    # 拱下为可见石砌挡墙，横向灰缝与竖向分块相互错开。
    for i in range(8):
        z = OPEN_EDGE + (i + 0.5) * height / 8
        for j in range(16):
            x = (j - 7.5 + 0.5 * (i % 2)) * 1.92
            m.box(
                "stone" if (j + i * 3) % 7 == 2 else "quay",
                (x, 0.556, z),
                (1.906, 0.1, height / 8 - 0.021),
                0.008,
            )


def blade(m, c):
    """整块芯板无贯通板缝，沉至渠底下 4 cm。前后包木、铁箍和防撞木共用一次升程。"""
    if c.shape.whalf * 0.68 - HALF < 0.68:
        raise ValueError("闸叶宽度与分水墩不匹配")
    height = TOP - BOTTOM
    m.box("trim", (0, 0.118, (TOP + BOTTOM) / 2), (2 * HALF, 0.212, height), 0)
    for sign in (-1, 1):
        for i in range(20):
            z = BOTTOM + (i + 0.5) * height / 20
            material = "damp" if z < WATER_Z + 0.25 else "wood"
            m.box(
                material,
                (0, 0.118 + sign * 0.148, z),
                (2 * HALF - 0.022, 0.095, height / 20 - 0.008),
                0.01,
            )
        for i in range(10):
            x = (i - 4.5) * (2 * HALF - 0.53) / 9
            m.box(
                "iron",
                (x, 0.118 + sign * 0.237, (TOP + BOTTOM) / 2),
                (0.148, 0.098, height),
                0.006,
            )
            if not m.lod:
                for z in (-2.86, -1.196, 0.71, 2.668, 3.537):
                    m.cyl(
                        "band",
                        (x, 0.118 + sign * 0.37, z),
                        (x, 0.118 + sign * 0.431, z),
                        0.053,
                        8,
                    )
        for z in (-2.86, -1.196, 0.71, 2.668, 3.537):
            m.box(
                "cast",
                (0, 0.118 + sign * 0.325, z),
                (2 * HALF - 0.064, 0.096, 0.157),
                0.006,
            )
        for i in range(-4, 5):
            x = i * (2 * HALF - 0.53) / 9
            m.beam(
                "trim",
                (x - 0.931, 0.118 + sign * 0.231, 0.673 if i % 2 else 2.702),
                (x + 0.931, 0.118 + sign * 0.231, 2.702 if i % 2 else 0.673),
                0.144,
                0.119,
                0.008,
            )


def configure(district):
    """在两种整城档中独立收纳闸板，并保存实际提升行程。"""
    group = district.groups["Sluice"]
    obj = group.objects[BLADE]
    district.group("SluiceBlade").objects.link(obj)
    group.objects.unlink(obj)
    obj["lift_m"] = LIFT
    obj["state_hint"] = "闭闸 Z 为 0，沿 Z 正向抬起 lift_m 到通航位"
    obj.lock_location = (True, True, False)
    obj.lock_rotation = (True, True, True)
    obj.lock_scale = (True, True, True)
    obj["bed_m"] = WATER_Z - 1.48
    obj["mean_water_m"] = WATER_Z
    obj["gate_center_m"] = district.spec["district"]["canal"]["center_x_m"]
