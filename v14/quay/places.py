"""保留已验收的西岸陈设，消除样板东缘用于掩盖留白的墙和棚。"""

from collections import defaultdict
import bpy
from aotgen.building import finished
from aotgen.core.dressing import displayed
from clay.build import read
from avenue.environment import _import_prop, cell
from .lanes import placements, displaced, EAST_FLOOR, home_level


def houses(district):
    lots = district.plan["lots"]
    count = 0
    for lot, nxt in zip(lots, lots[1:] + [None]):
        lod = home_level(lot, district.walk)
        if lod is None:
            continue
        model, _, ridge = finished.house(lot, lod, nxt)
        if abs(ridge - lot["ridge_m"]) > 0.0001:
            raise ValueError(lot["building_id"])
        center = lot["front_center_m"]
        key = cell(center, district.spec["sample_block"])
        obj = district.mesh(key, lot["building_id"], model, center)
        obj["aot_cell"] = key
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


def locations(district, catalog):
    items = read(district.source / "dressing.json")["items"]
    for i, item in enumerate(items):
        x, y, _ = item["xyz"]
        if displaced(item):
            continue
        near = abs(x) <= 34 or x >= 81 or (x >= 55 and 8 < y < 58)
        if district.walk and (x < 62 or not displayed(item, 1)):
            continue
        if not district.walk and not near and not displayed(item, 1):
            continue
        yield i, item, 1 if district.walk or not near else 0, "OriginalMarket"
    for i, (name, x, y, yaw) in enumerate(placements(), len(items)):
        record = dict(
            asset=name,
            xyz=[x, y, EAST_FLOOR],
            yaw=yaw,
            key=catalog[name]["key"],
            host="EastCourt",
            cell=cell((x, y), district.spec["sample_block"]),
        )
        if district.walk and not displayed(dict(record, zone="street"), 1):
            continue
        yield i, record, district.lod, "BridgeMarket"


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
