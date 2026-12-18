"""延伸石桥以东的路面到既有街段。岸线及对应标高来自同一套米制规格。"""

from math import hypot
from aotgen.core.geometry import Mesh, seeded
from aotgen.layout import finish, streets
from aotgen.layout.waterfront_height import RAMP_LIMIT, bridge_profile
from aotgen.layout.street_height import crown, BASE
from clay.geometry import roads, SEED

EAST_FLOOR = -0.057
NEAR = frozenset(
    {
        "east_bank",
        "quay_lane",
        "bridge_road",
        "bridge_east",
        "east_quay",
        "east_common",
        "fisher",
        "upper_road",
        "market_road",
    }
)
GATES = frozenset({"gate_road", "gate_south", "gate_north"})


def _level(model, key, x0, y0, x1, y1, z):
    model.face(key, [(x0, y0, z), (x1, y0, z), (x1, y1, z), (x0, y1, z)])


def east_square(spec, lod):
    """为桥东出口铺货栈前地面，石材与东岸原有底板保持相同世界投影。"""
    model = Mesh(seeded(SEED, "WarehouseCourt"), lod)
    x0, y1 = spec["sample_block"]["bounds_m"][1]
    for i in range(4):
        _level(
            model,
            "cobble",
            x0,
            y1 - 200 + 50 * i,
            x0 + 50,
            y1 - 150 + 50 * i,
            EAST_FLOOR,
        )
    finish.assign("SM_Canal", model)
    return model


def join_bridge(spec, plan, lod):
    x, y, _, _ = bridge_profile(spec)
    start = x + RAMP_LIMIT
    road = next(r for r in plan["roads"] if r["id"] == "bridge_east")
    end, cy = road["points_m"][0]
    if end <= start or abs(cy - y) > 1e-6:
        raise ValueError("石桥与东岸道路中心线不符")
    model = Mesh(seeded(SEED, "BridgeEnd"), lod)
    half = crown(road["width_m"])
    for side in (-1, 1):

        def point(t, d, z):
            return (start + t * (end - start), y + d, z)

        streets._crown(model, point, half, side)
    finish.assign("SM_Streets", model)
    return model


def bank_end(spec, plan, lod):
    """末端两米将路拱逐渐放平，与通往水闸的缓坡在同一排顶点相接。"""
    road = next(r for r in plan["roads"] if r["id"] == "east_bank")
    x, y = road["points_m"][-1]
    wall = spec["district"]
    slope_end = wall["inner_gate_m"][1] - wall["wall_thickness_parameter_m"] / 2 - 2.91
    if slope_end <= y + 2:
        raise ValueError("北岸收口过短")
    target = BASE * (1 - 2 / (slope_end - y))
    model = Mesh(seeded(SEED, "QuayEnd"), lod)
    half = crown(road["width_m"])
    nx, ny = road["points_m"][-2]
    span = hypot(y - ny, x - nx)
    normal = (-(y - ny) / span, (x - nx) / span)
    scale = normal[0] - normal[1] * (x - nx) / (y - ny)
    for sign in (-1, 1):

        def point(t, d, z):
            return (
                x + d * scale,
                y + t * 2,
                BASE if z == BASE else z * (1 - t) + target * t,
            )

        streets._crown(model, point, half, sign)
    finish.assign("SM_Streets", model)
    return model


def district_roads(spec, plan, lod):
    for key, model in roads(spec, plan):
        name = key.removeprefix("ST_")
        if name in GATES:
            continue
        if lod and not any(30 < x < 258 and y > -80 for x, y, _ in model.verts):
            continue
        if name in NEAR and model.lod != lod:
            # 旧路网在创建网格时已按中档 8 米重复铺图。先恢复近档局部坐标，
            # 再由 finish.assign 统一铺装顶面的世界投影，避免影响相邻路段的石板间距。
            if (model.lod, lod) != (1, 0):
                raise ValueError("未知道路贴图档位")
            ratio = 8.0 / 1.99
            model.uv = [[(u * ratio, v * ratio) for u, v in ring] for ring in model.uv]
            model.lod = lod
        finish.assign("SM_Streets", model)
        yield key, model
    yield "RH_BridgeLink", join_bridge(spec, plan, lod)
    yield "RH_EastCourt", east_square(spec, lod)
    yield "RH_UpperLink", bank_end(spec, plan, lod)


def home_level(lot, walk):
    """按观看路线而非单一径向距离保留沿街细节，返回空值代表步行版裁去的远区。"""
    x, y, _ = lot["front_center_m"]
    along = 86 <= x <= 177 and -4 < y < 171
    crossing = 65 <= x <= 218 and abs(y - 27.282) < 26
    if walk:
        if x < 28 or x > 254 or y < -75:
            return None
        return 1 if along or crossing else 2
    if abs(x) < 18 or along or crossing:
        return 0
    close = abs(x) < 68 or (48 < x < 232 and y > -69)
    return 1 if close or lot["archetype"] == "guild_hall" else 2


def placements():
    """街角的榆树冠朝向空地，棚摊与拴车位留在步行路缘之外。"""
    return (
        ("VG_Elm_A", 177.14, 20.13, 1.14),
        ("VG_Sapling_B", 183.3, 34.92, 1.86),
        ("VG_Sapling_A", 169.42, 20.26, 2.69),
        ("PR_Stall_A", 170.3, 33.38, 0.052),
        ("PR_Stall_B", 173.7, 33.61, 0.14),
        ("PR_Stall_A", 177.4, 33.86, 0.01),
        ("PR_Crate_A", 168.75, 33.95, 0.12),
        ("PR_Barrel_B", 171.87, 34.61, 0.82),
        ("PR_Basket_B", 172.1, 33.54, 0.4),
        ("PR_Basket_A", 171.98, 32.82, 0.24),
        ("PR_FishBox_A", 175.3, 33.25, -0.07),
        ("PR_FishBox_B", 175.19, 34.08, 0.12),
        ("PR_Barrel_A", 178.95, 33.66, 0.98),
        ("PR_Handcart_B", 180.23, 34.18, -0.27),
        ("PR_Cask_B", 181.52, 34.7, -0.2),
        ("PR_Bench_A", 177.69, 21.77, 3.21),
        ("PR_Barrel_B", 176.36, 21.93, 0.68),
        ("PR_Bucket_A", 178.97, 21.53, 1.32),
        ("PR_Wagon_B", 184.29, 22.96, 1.73),
        ("PR_Bale_A", 182.46, 21.12, -0.38),
        ("PR_Bale_B", 183.6, 21.05, 0.25),
        ("PR_Sack_A", 185.31, 21.02, -0.66),
        ("PR_Handcart_A", 171.53, 21.63, -1.25),
        ("VG_Weeds_A", 176.36, 20.4, 1.73),
        ("VG_Weeds_B", 177.34, 19.41, 0.86),
        ("VG_Weeds_A", 183.94, 34.48, 0.34),
        ("VG_Weeds_B", 183.34, 35.23, 2.03),
        ("VG_Hedge_A", 172.83, 17.08, 0.05),
        ("VG_Hedge_A", 181.36, 36.96, 0.05),
    )


def displaced(item):
    x, y, _ = item["xyz"]
    if 146 < x < 153 and 156 < y < 161 and item["asset"].startswith("VG_Weeds_"):
        return True
    placeholder = item["asset"].startswith(
        ("PR_GardenWall_", "PR_Shed_", "VG_Hedge_", "VG_Sapling_")
    )
    return (x > 144 and placeholder) or (
        x > 138
        and 62 <= y <= 118
        and item["key"] in {"reeds", "rubble", "trash", "weeds", "rock"}
    )
