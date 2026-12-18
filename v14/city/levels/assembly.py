"""以门面中点归格。同一栋楼的门面、院落和屋顶随同一格切换，绝不拆开或复制到相邻格。"""

from collections import defaultdict
from math import floor, isclose
import json

from aotgen.core.geometry import Mesh, seeded
from aotgen.core.sectors import label, origin
from .switch import Controller

GRID_WIDTH = 50
DETAIL = {"M": 1, "L": 2, "H": 0}
# 整条南北正街、桥头和码头两岸、临近可进入住宅的西集街。
AVENUES = frozenset(("gate_road", "gate_south", "bridge_road"))
HARBOR = frozenset(("quay_lane", "east_quay"))
HARBOR_ROWS = frozenset((1, 2))
MARKET = "market_west"
MIN_MARKET_FRONTAGES = 6
MAX_HIGH_BUILDINGS = 240
META = ("building_id", "lot_id", "facade_signature", "road_id", "floors", "ridge_m")


def _cell(lot, grid):
    return tuple(
        floor((value - base) / grid["cell_size_m"])
        for value, base in zip(
            lot["front_center_m"][:2], grid["bounds_m"][0], strict=True
        )
    )


def _priority(pair, rows):
    streets = [lot["road_id"] for lot, _ in rows]
    if not AVENUES.isdisjoint(streets):
        return 3
    if not HARBOR.isdisjoint(streets) and pair[1] in HARBOR_ROWS:
        return 2
    if streets.count(MARKET) >= MIN_MARKET_FRONTAGES:
        return 1
    return 0


def partitions(lots, rooms, grid):
    """按 50 米格与入口确定所有权，固定室内仅一份。楼号重复、坐标或室内缺失时中止。"""
    if grid["cell_size_m"] != GRID_WIDTH:
        raise ValueError("街区格宽与当前分档不符")
    groups = defaultdict(list)
    fixed = {}
    ids = set()
    for i, lot in enumerate(lots):
        key = lot["building_id"]
        if key in ids:
            raise ValueError("街区楼号重复 " + key)
        ids.add(key)
        pair = _cell(lot, grid)
        nxt = lots[i + 1] if i + 1 < len(lots) else None
        if key in rooms:
            fixed[key] = (pair, lot, nxt)
        else:
            groups[pair].append((lot, nxt))
    if set(fixed) != set(rooms):
        raise ValueError("常驻室内清单与楼号不符")
    budget = MAX_HIGH_BUILDINGS
    fine = set()
    rank = {k: _priority(k, v) for k, v in groups.items()}
    for pair in sorted(groups, key=lambda k: (-rank[k], k)):
        if rank[pair] and len(groups[pair]) <= budget:
            fine.add(pair)
            budget -= len(groups[pair])
    return dict(sorted(groups.items())), fixed, fine


def _model(district, lot, nxt, lod):
    part, _, ridge = district.building(lot, lod, nxt)
    if part.lod != lod or not isclose(ridge, lot["ridge_m"], abs_tol=0.0001):
        raise ValueError("分档屋脊不一致 " + lot["building_id"])
    if (
        part.placements
        or len(part.keys) != len(part.faces)
        or len(part.uv) != len(part.faces)
    ):
        raise ValueError("楼体未展开或 UV 与面不一致 " + lot["building_id"])
    return part


def combine(district, rows, name, lod):
    """合并独立楼体，不复制跨格主体。面区间半开，支持复核任一楼号的实际网格。"""
    model = Mesh(seeded(district.plan["seed"], name), lod)
    ranges = {}
    for lot, nxt in rows:
        part = _model(district, lot, nxt, lod)
        start = len(model.faces)
        offset = len(model.verts)
        model.verts.extend(part.verts)
        model.faces.extend(tuple(offset + i for i in f) for f in part.faces)
        model.keys.extend(part.keys)
        model.uv.extend(part.uv)
        ranges[lot["building_id"]] = [start, len(model.faces)]
    return model, ranges


def _tag(obj, pair, ids, key, tier):
    obj["aot_cell"] = label(pair)
    obj["city_key"] = key
    obj["city_ids"] = " ".join(ids)
    obj["city_xy"] = list(pair)
    obj["city_lod"] = tier
    # 步行工程即使意外按下 F12 也只输出一档。此开关不参与运行时切换。
    obj.hide_render = tier != "M"


def _fixed(district, fixed, inventory, report):
    for key, (pair, lot, nxt) in fixed.items():
        model = _model(district, lot, nxt, DETAIL["M"])
        obj = district.mesh(label(pair), key, model, lot["front_center_m"])
        for field in META:
            obj[field] = lot[field]
        obj["front_digest"] = inventory[key]["digest"]
        obj["yard_style"] = lot.get("shed", "none")
        _tag(obj, pair, [key], key, "M")
        report["fixed"][key] = obj.name
        report["buildings"][key] = dict(
            cell=label(pair), fixed=True, levels={"M": obj.name}
        )


def _cell_meshes(district, pair, rows, fine, report):
    cell = label(pair)
    point = origin(pair, district.spec["sample_block"])
    center = [value + GRID_WIDTH / 2 for value in point[:2]]
    ids = [lot["building_id"] for lot, _ in rows]
    title = dict(xy=list(pair), center=center, ids=ids, levels={})
    report["cells"][cell] = title
    for tag, lod in DETAIL.items():
        if tag == "H" and pair not in fine:
            continue
        name = f"Block_{cell}_{tag}"
        model, ranges = combine(district, rows, name, lod)
        obj = district.mesh(cell, name, model, point)
        _tag(obj, pair, ids, cell, tag)
        title["levels"][tag] = dict(
            object=obj.name, faces=len(model.faces), ranges=ranges
        )
        del model
    levels = {k: row["object"] for k, row in title["levels"].items()}
    for key in ids:
        report["buildings"][key] = dict(cell=cell, fixed=False, levels=levels)


def _activate(district, report, grid):
    import bpy
    from mathutils import Vector

    scene = district.scene
    scene["city_size"] = grid["cell_size_m"]
    scene["city_origin"] = list(grid["bounds_m"][0])
    scene["city_houses"] = " ".join(sorted(report["buildings"]))
    scene["building_count"] = report["count"]
    layer = bpy.context.view_layer
    layer.update()
    controller = Controller(scene, layer)
    camera = scene.camera
    direction = camera.matrix_world.to_quaternion() @ Vector((0, 0, -1))
    first = controller.update(camera.location, direction, moving=False)
    layer.update()
    state = controller.audit()
    if state["visible"] != report["count"]:
        raise ValueError("首次显示未覆盖楼体清单")
    scene["city_lod_counts"] = json.dumps(first["level_counts"], sort_keys=True)
    report["initial"] = state
    report["start_cell"] = first["cell"]


def assemble(district):
    """为步行版装配分格楼体，激活起始视点，写出 levels.json。仅接受已完成室内装配的工程。"""
    if not district.walk:
        raise ValueError("步行分档不能用来替代离线精模")
    grid = district.spec["sample_block"]
    lots = district.plan["lots"]
    groups, fixed, fine = partitions(lots, district.rooms, grid)
    inventory = json.loads(
        (district.folder / "facades.json").read_text(encoding="utf8")
    )["records"]
    report = dict(
        count=len(lots),
        cell_size_m=grid["cell_size_m"],
        origin_m=grid["bounds_m"][0],
        cells={},
        fixed={},
        buildings={},
        high_cells=sorted(label(p) for p in fine),
        high_buildings=sum(len(groups[p]) for p in fine),
    )
    _fixed(district, fixed, inventory, report)
    for pair, rows in groups.items():
        _cell_meshes(district, pair, rows, fine, report)
        if len(report["cells"]) % 10 == 0:
            print("CITY_LEVELS", len(report["cells"]), "/", len(groups), flush=True)
    _activate(district, report, grid)
    text = json.dumps(report, sort_keys=True, ensure_ascii=False, indent=2)
    (district.folder / "levels.json").write_text(text + "\n", encoding="utf8")
    print(
        "CITY_READY",
        len(groups),
        report["high_buildings"],
        report["initial"],
        flush=True,
    )
    return report
