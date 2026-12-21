"""按本批导览和实际取景选择精度，建筑与共享陈设分开装配。"""

from collections import defaultdict
from math import dist
import bpy
from aotgen.core.dressing import displayed
from aotgen.layout.street_height import _near
from avenue.environment import _import_prop, cell
from clay.build import read
from quay import lanes
from west import fair, homes
from west.walk.route import paths


def home_level(lot, path, walk):
    x, y, _ = lot["front_center_m"]
    d = _near(x, y, path)
    if walk:
        return (1 if d < 14 else 2) if d < 93 or x < 30 else None
    # 保持摄影方向上的近立面和作坊背墙，扩建的新街在远处仍保留门窗轮廓。
    near = x < -38 and (d < 8.9 or -290 < x < -263 and -51 < y < -19)
    if any(
        dist((x, y), pt) < 17
        for pt in ((-93, -96), (-152, -50), (-176, 125), (-282, -26), (-19, -144))
    ):
        return 0
    if near or d < 8.9 and -148 < y < -31 or dist((x, y), (-40, 91)) < 26:
        return 0
    if d < 42 or lot["archetype"] == "guild_hall" or abs(x - 130) < 32:
        return 1
    return 2


def houses(district, make_house=homes.house, select=home_level):
    path = paths(district.plan)
    lots = district.plan["lots"]
    inventory = read(district.folder / "facades.json")["records"]
    count = 0
    for lot, nxt in zip(lots, lots[1:] + [None]):
        lod = select(lot, path, district.walk)
        if lod is None:
            continue
        model, _, ridge = make_house(lot, lod, nxt)
        key = lot["building_id"]
        if abs(ridge - lot["ridge_m"]) > 0.0001:
            raise ValueError(key)
        center = lot["front_center_m"]
        section = cell(center, district.spec["sample_block"])
        obj = district.mesh(section, key, model, center)
        obj["aot_cell"] = section
        obj["front_digest"] = inventory[key]["digest"]
        obj["yard_style"] = lot.get("shed", "none")
        for field in (
            "building_id",
            "lot_id",
            "facade_signature",
            "road_id",
            "floors",
            "ridge_m",
        ):
            obj[field] = lot[field]
        count += 1
    district.scene["building_count"] = count


def margin(item):
    x, y, _ = item["xyz"]
    return (x < -36 or y < -36) and item["key"] in {
        "garden_wall",
        "shed",
        "orchard",
        "fence",
    }


def replaced_seals(lots):
    """旧样板店徽贴在挂板两侧。整合新木刻或改回民窗后，两处都不应悬空留徽。"""
    points = []
    for lot in lots:
        if not (lot.get("quiet_avenue") or lot.get("street_display") is False):
            continue
        x, y, _ = lot["front_center_m"]
        nx, ny = lot["street_normal_xy"]
        u = (lot["frontage_m"] - 0.014) / 2 - 0.305
        points.append((x + ny * u + nx * 0.65, y - nx * u + ny * 0.65))
    return points


def locations(district, catalog):
    items = read(district.source / "dressing.json")["items"]
    replaced = replaced_seals(district.plan["lots"])
    for i, item in enumerate(items):
        x, y, _ = item["xyz"]
        if item["key"] == "seal" and any(dist((x, y), p) < 0.002 for p in replaced):
            continue
        if lanes.displaced(item) or margin(item):
            continue
        fine = not district.walk and x < 1 and (8 < y < 110 or y < -20)
        if getattr(district, "landscape", False) and item["asset"].startswith("PR_"):
            fine = fine or dist((x, y), (54, 91)) < 21 or dist((x, y), (37, 51)) < 14
        if district.walk and not district.whole_city and x > 30:
            continue
        if not fine and not displayed(item, 1):
            continue
        yield i, item, int(not fine), "OriginalMarket"
    goods = list(fair.goods()) + list(
        fair.frontage(district.plan["lots"], district.walk)
    )
    if not district.walk or district.whole_city:
        goods.extend(
            (name, x, y, lanes.EAST_FLOOR, yaw)
            for name, x, y, yaw in lanes.placements()
        )
    for i, (name, x, y, z, yaw) in enumerate(goods, len(items)):
        record = dict(
            asset=name,
            xyz=[x, y, z],
            yaw=yaw,
            key=catalog[name]["key"],
            host="West" if x < 0 else "EastCourt",
            cell=cell((x, y), district.spec["sample_block"]),
        )
        lod = int(district.walk or x > 0 or x < -183 and name == "VG_Elm_A")
        yield i, record, lod, "WestMarket" if x < 0 else "BridgeMarket"


def furnish(district):
    base = district.source / "v13/assets"
    index = {row["asset"]: row for row in read(base / "street_library.json")["assets"]}
    batches = defaultdict(list)
    for i, record, lod, group in locations(district, index):
        batches[record["asset"], lod].append((i, record, group))
    for (name, lod), items in sorted(batches.items()):
        mesh = _import_prop(base, index[name], lod, district.palette, district.walk)
        for i, row, group in items:
            obj = bpy.data.objects.new(f"PR_{i:04}_{name}", mesh)
            obj.location = row["xyz"]
            obj.rotation_euler.z = row["yaw"]
            obj["aot_lod"] = f"LOD{lod}"
            obj["aot_cell"] = row["cell"]
            obj["aot_item"] = row["key"]
            obj["host"] = row["host"]
            obj["evidence"] = "推断"
            if row["key"] == "smoke":
                obj.visible_shadow = False
                obj.visible_diffuse = False
                obj.visible_glossy = False
            district.group(group).objects.link(obj)
    return sum(len(rows) for rows in batches.values())
