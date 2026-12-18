"""通过 Blender 冷启动复核第 07、08 批工程。读取保存时的视图层，不执行漫游计时器。"""

from collections import Counter
from pathlib import Path
import json
import sys

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "v13/tools"))

from aotgen.core.sectors import label
from grid import cell_xy
from inside import wares

STAGES = ("V14-07", "V14-08")
CITY_SIZE = 966
FLOORS = 10
BY_LEVEL = {"H": "LOD0", "M": "LOD1", "L": "LOD2"}
POSE_EPS = 0.00005


def _check(ok, label):
    if not ok:
        raise ValueError(label)


def _read(path):
    return json.loads(path.read_bytes())


def _bounds(ranges, ids, n):
    """分格内每一面必须能反查到唯一的楼号。"""
    _check(
        len(ids) == len(set(ids)) and set(ranges) == set(ids) and n > 0,
        ("楼号索引", ids),
    )
    cursor = 0
    for key, (start, end) in sorted(ranges.items(), key=lambda item: item[1][0]):
        _check(
            type(start) is int and type(end) is int and start == cursor < end <= n,
            (key, start, end, cursor),
        )
        cursor = end
    _check(cursor == n, ("面范围不完整", cursor, n))


def _source(lots, facades, grid):
    """从地块坐标独立重算归属格，避免直接从分格清单推导预期。"""
    keys = {lot["building_id"] for lot in lots}
    _check(len(keys) == len(lots) == CITY_SIZE and keys == set(facades), "全区楼号不全")
    address = {}
    for lot in lots:
        key = lot["building_id"]
        x, y, _ = lot["front_center_m"]
        address[key] = label(cell_xy(x, y, grid))
        row = facades[key]
        _check(abs(row["roof_ridge_m"] - lot["ridge_m"]) < 0.0011, key)
        for neighbor in row["neighbors"]:
            _check(row["digest"] != facades[neighbor]["digest"], (key, neighbor))
        for neighbor in row["near_sheds"]:
            _check(row["shed"] != facades[neighbor]["shed"], (key, neighbor))
    unique = len({r["digest"] for r in facades.values()})
    _check(unique >= 0.9 * len(keys), unique)
    return address, unique


def _index(levels, address, rooms):
    """检查每个组合楼块的面区段、反查表和固定室内的归属。"""
    by_id = levels["buildings"]
    fixed = levels["fixed"]
    _check(len(address) == levels["count"] and set(by_id) == set(address), "楼号反查表")
    _check(set(fixed) == set(rooms), "常驻室内清单")
    mapped = {}
    covered = Counter(fixed.keys())
    for key, cell in levels["cells"].items():
        ids = cell["ids"]
        _check(key == label(cell["xy"]) and len(ids) > 0, key)
        _check({"M", "L"} <= set(cell["levels"]) <= set(BY_LEVEL), (key, "分档"))
        for level, row in cell["levels"].items():
            name = row["object"]
            _check(name not in mapped, ("重复对象", name))
            _bounds(row["ranges"], ids, row["faces"])
            mapped[name] = (key, level, ids, row)
        covered.update(ids)
    _check(covered == Counter(address.keys()), "组合楼块与常驻房屋的楼号必须一一覆盖")
    for key, cell in address.items():
        entry = by_id[key]
        _check(entry["cell"] == cell and entry["fixed"] == (key in fixed), key)
        if key in fixed:
            expected = {"M": fixed[key]}
        else:
            record = levels["cells"][cell]
            _check(key in record["ids"], (key, cell))
            expected = {level: r["object"] for level, r in record["levels"].items()}
        _check(entry["levels"] == expected, (key, expected, entry["levels"]))
    return mapped


def _array(rows, key, n=1, dtype=np.int32):
    values = np.empty(len(rows) * n, dtype=dtype)
    rows.foreach_get(key, values)
    return values.reshape(-1, n) if n != 1 else values


def _site_check(points, lot):
    """楼体投影应包围临街中点，且几何须覆盖首层到檐口。"""
    key = lot["building_id"]
    x, y, z = lot["front_center_m"]
    low, high = points.min(axis=0), points.max(axis=0)
    _check(
        np.all(low[:2] <= np.array([x, y]) + 0.65)
        and np.all(high[:2] >= np.array([x, y]) - 0.65),
        (key, "临街中点", low, high),
    )
    _check(low[2] <= z + 0.35 and high[2] >= z + 5, (key, "垂直范围", low[2], high[2]))


def _section(obj, row, lots):
    """由实际网格多边形索引读出逐楼顶点，核对平面位置和高度。"""
    mesh = obj.data
    _check(row["faces"] == len(mesh.polygons), obj.name)
    starts = _array(mesh.polygons, "loop_start")
    indices = _array(mesh.loops, "vertex_index")
    verts = _array(mesh.vertices, "co", 3, np.float32)
    transform = np.asarray(obj.matrix_world, dtype=np.float32)
    points = verts @ transform[:3, :3].T + transform[:3, 3]
    for key, (start, end) in row["ranges"].items():
        stop = starts[end] if end < len(starts) else len(indices)
        _site_check(points[indices[starts[start] : stop]], lots[key])


def _tags(scene, mapped, levels, lots):
    """与保存后的对象属性双向比对，避免陈旧格或整个重复的组合网格混入。"""
    fixed = levels["fixed"]
    expected = set(mapped) | set(fixed.values())
    _check(
        {o.name for o in scene.objects if o.get("city_ids")} == expected, "分格对象名"
    )
    _check(
        {o.name for o in scene.objects if o.get("building_id")} == set(fixed.values()),
        "独立首层",
    )
    active = Counter()
    available = Counter()
    for name, (cell, lod, ids, row) in mapped.items():
        obj = scene.objects[name]
        _check(
            obj.type == "MESH" and obj["aot_cell"] == cell and obj["city_lod"] == lod,
            name,
        )
        _check(
            obj["aot_lod"] == BY_LEVEL[lod]
            and obj["city_ids"].split() == ids
            and obj["city_key"] == cell
            and list(obj["city_xy"]) == levels["cells"][cell]["xy"]
            and obj.hide_render == (lod != "M"),
            name,
        )
        _section(obj, row, lots)
        available[lod] += 1
        if obj.visible_get():
            active[cell] += 1
    _check(active == Counter(levels["cells"].keys()), "一格须恰有一档可见")
    for key, name in fixed.items():
        obj = scene.objects[name]
        _check(obj["building_id"] == key and obj["city_ids"].split() == [key], key)
        _check(obj["aot_cell"] == levels["buildings"][key]["cell"], key)
        _check(
            obj.visible_get() and obj["aot_lod"] == "LOD1" and obj["city_lod"] == "M",
            key,
        )
    return dict(
        cells=len(active),
        fixed=len(fixed),
        objects=len(mapped),
        levels=available,
        face_ranges=sum(len(r["ranges"]) for _, _, _, r in mapped.values()),
    )


def _saved_state(scene, levels, grid, visible):
    """冷启动的逐楼可见档位、场景标签和落盘清单必须一致。"""
    counts = {k: visible["buildings"][name]["homes"] for k, name in BY_LEVEL.items()}
    state = levels["initial"]
    _check(
        state["level_counts"] == counts == json.loads(scene["city_lod_counts"]), counts
    )
    _check(
        state["visible"] == sum(counts.values())
        and state["missing"] == state["duplicates"] == 0,
        state,
    )
    _check(scene["city_size"] == levels["cell_size_m"] == grid["cell_size_m"], "格宽")
    _check(
        np.allclose(scene["city_origin"], grid["bounds_m"][0], atol=POSE_EPS, rtol=0),
        "格原点",
    )
    _check(
        Counter(scene["city_houses"].split()) == Counter(levels["buildings"].keys()),
        "已装配楼号",
    )
    fine = {key for key, row in levels["cells"].items() if "H" in row["levels"]}
    count = sum(len(levels["cells"][key]["ids"]) for key in fine)
    _check(
        set(levels["high_cells"]) == fine and levels["high_buildings"] == count,
        "高精格清单",
    )
    return dict(high_cells=len(fine), high_buildings=count, level_counts=counts)


def _total():
    return dict(mesh_objects=0, polygons=0, triangles=0)


def _add(bucket, mesh):
    count = len(mesh.polygons)
    bucket["mesh_objects"] += 1
    bucket["polygons"] += count
    bucket["triangles"] += len(mesh.loops) - 2 * count


def _visible(objects, address):
    """基于当前视图层汇总可显示网格面数，不将此项当作相机视锥内的像素可见面。"""
    lod = {level: _total() for level in [*BY_LEVEL.values(), "other"]}
    buildings = {level: dict(**_total(), homes=0) for level in BY_LEVEL.values()}
    all_meshes = _total()
    coverage = Counter()
    for obj in objects:
        if (
            obj.type != "MESH"
            or not obj.visible_get()
            or obj.display_type in {"WIRE", "BOUNDS"}
        ):
            continue
        level = obj.get("aot_lod")
        _add(all_meshes, obj.data)
        _add(lod[level if level in lod else "other"], obj.data)
        ids = obj.get("city_ids", obj.get("building_id", "")).split()
        if not ids:
            continue
        _check(level in buildings, obj.name)
        _add(buildings[level], obj.data)
        buildings[level]["homes"] += len(ids)
        coverage.update(ids)
    _check(
        coverage == Counter(address.keys()),
        (
            "当前视图楼号缺失或重复",
            sorted(
                key
                for key in set(coverage) | set(address)
                if coverage[key] != 1 or key not in address
            ),
        ),
    )
    return dict(**all_meshes, lod=lod, buildings=buildings)


class _IndividualHomes:
    """旧的逐栋校验器只读取独立楼体数量，代理避免改写实际场景。"""

    def __init__(self, scene, count):
        self.scene = scene
        self.objects = scene.objects
        self.count = count

    def __getitem__(self, key):
        return self.count if key == "building_count" else self.scene[key]


def _pose(obj, description):
    xyz, target, lens, _ = description
    _check(obj.type == "CAMERA" and obj.data.lens == lens, obj.name)
    _check(np.allclose(obj.location, xyz, atol=POSE_EPS, rtol=0), obj.name)
    forward = np.asarray(target, dtype=float) - np.asarray(xyz)
    forward /= np.linalg.norm(forward)
    _check(
        np.allclose(-np.asarray(obj.matrix_world)[:3, 2], forward, atol=1e-5, rtol=0),
        obj.name,
    )


def _cameras(scene, rooms, spec):
    from aotgen.qa import compare
    from avenue import cameras
    from west import optics as exterior
    from inside import optics
    from inside.walk.route import VIEWS

    for key in compare.IDS:
        compare.verify(scene.objects[key])
    golden = {row["id"]: row for row in spec["golden"]["golden"]}
    _check(set(golden) == {f"G{i}" for i in range(1, 7)}, list(golden))
    for key, record in golden.items():
        obj = scene.objects[key]
        _check(obj.type == "CAMERA" and obj.data.lens == record["lens_mm"], key)
        _check(
            np.allclose(
                obj.matrix_world, record["matrix_world"], atol=POSE_EPS, rtol=0
            ),
            key,
        )
    for key, pose in (cameras.SHOTS | exterior.SHOTS).items():
        _pose(scene.objects[key], pose)
    _check(set(rooms) == set(VIEWS.values()) and len(rooms) == FLOORS, "室内机位")
    for name, key in VIEWS.items():
        _pose(scene.objects[name], optics.compose(rooms[key]))
        _check(
            scene.objects[key]["aot_lod"] == ("LOD1" if scene["walk_only"] else "LOD0"),
            key,
        )
    return dict(
        cameras=sum(obj.type == "CAMERA" for obj in scene.objects),
        reference_cameras=list(compare.IDS),
        golden=sorted(golden),
        rooms=sorted(VIEWS),
    )


def _props(scene, rooms):
    catalog = wares.catalog()
    all_items = Counter()
    for host, room in rooms.items():
        for item in room["items"]:
            key = item["key"]
            row = catalog[key]
            obj = scene.objects[key]
            _check(row["room"] == room["index"] and obj["host"] == host, key)
            _check(obj["aot_item"] == row["type"] and obj.type == "MESH", key)
            _check(np.allclose(obj.location, item["xyz"], atol=POSE_EPS, rtol=0), key)
            _check(abs(obj.rotation_euler.z - item["yaw"]) < POSE_EPS, key)
            _check(obj.visible_get(), key)
            if row["mount"] == "top":
                support = item["support"]
                base = scene.objects[support]
                _check(
                    base["host"] == host and catalog[support]["mount"] == "counter", key
                )
                _check(
                    abs(
                        obj.location.z
                        - base.location.z
                        - catalog[support]["support"][0]
                    )
                    < POSE_EPS,
                    key,
                )
            all_items[key] += 1
    _check(all_items == Counter(catalog.keys()), "器物漏摆或重放")


def _gates(scene, record):
    _check(record["height_m"] == 50 and record["m4_emblems"] == 4, "墙高或徽章错误")
    _check(
        record["duplicate_faces"] == record["unmatched_edges"] == 0,
        "城墙存在开边或重面",
    )
    _check(set(record["joint_pairs"]) == {"KW_Arc_West", "KW_Arc_East"}, "接墙记录")
    for side in ("Inner", "South"):
        _check(record[side + "_clear_width_m"] >= 10, side)
        for part in ("Portal", "Leaves", "Garrison_City", "Garrison_Outer"):
            obj = scene.objects["KW_" + side + "_" + part]
            _check(obj.type == "MESH" and obj.visible_get(), obj.name)
    for name in ("KW_Maria", "KW_Arc_West", "KW_Arc_East"):
        obj = scene.objects[name]
        top = max((obj.matrix_world @ v.co).z for v in obj.data.vertices)
        _check(abs(top - record["height_m"]) < POSE_EPS, (name, top))
    return dict(
        height_m=record["height_m"],
        emblems=record["m4_emblems"],
        inside_m=record["Inner_clear_width_m"],
        outside_m=record["South_clear_width_m"],
    )


def _versions(scene, assets, rooms):
    for obj in scene.objects:
        if obj.type != "MESH":
            continue
        record = assets[obj.data.name]
        if obj.get("fixture_count") or obj.get("aot_kind") == "Backdrop":
            record["version"] = "V14-08"
        elif obj.name in rooms:
            record["version"] = "V14-06"
        elif obj.get("city_ids"):
            record["version"] = "V14-07"
        elif (
            obj.get("building_id")
            or obj.name.startswith(("ST_", "Fair_", "AV_Stabling", "SM_Site"))
            or obj.get("aot_kind") == "Trade"
        ):
            record["version"] = "V14-05"
        elif obj.name.startswith(("SM_", "RH_", "PR_Lighter", "Cargo_")):
            record["version"] = "V14-04"


def _buildings(scene, folder, rooms, grid):
    from avenue.audit import geometry
    from west.audit import layout

    lots = _read(folder / "west_lots.json")
    address, unique = _source(lots, _read(folder / "facades.json")["records"], grid)
    _check(scene["building_count"] == len(address), "工程楼数")
    walk = scene["walk_only"]
    direct = _IndividualHomes(scene, len(rooms)) if walk else scene
    data = geometry(direct)
    data["layout"] = layout(direct, folder)
    _check(len(data["layout"]["joins"]) == 7, "街道接头数")
    data["layout"]["unique"] = unique
    if walk:
        levels = _read(folder / "levels.json")
        mapped = _index(levels, address, rooms)
        _check(any(level == "H" for _, level, _, _ in mapped.values()), "没有高精格")
        data["groups"] = _tags(
            scene, mapped, levels, {lot["building_id"]: lot for lot in lots}
        )
    else:
        for key, cell in address.items():
            obj = scene.objects[key]
            _check(obj["aot_cell"] == cell and obj["building_id"] == key, key)
    visible = _visible(scene.objects, address)
    if walk:
        data["groups"].update(_saved_state(scene, levels, grid, visible))
    data["lod"] = {key: entry["homes"] for key, entry in visible["buildings"].items()}
    data.update(homes=len(address), visible=visible)
    _versions(scene, data["assets"], rooms)
    if scene["stage"] == "V14-08" and scene["walk_only"]:
        fixtures = json.loads(scene["fixture_report"])
        batches = [obj for obj in scene.objects if obj.get("fixture_count")]
        _check(len(batches) == fixtures["objects"], "街饰分格数")
        _check(
            sum(o["fixture_count"] for o in batches) == fixtures["original_objects"],
            "街饰数量",
        )
        _check(
            sum(len(o.data.polygons) for o in batches) == fixtures["polygons"],
            "街饰面数",
        )
        data["fixtures"] = fixtures
    return data


def audit(folder, mode):
    """重读当前 Blender 工程及清单，校验失败抛错，成功时仅写出 audit-<mode>.json。"""
    import bpy
    from avenue.audit import textures, wall_top
    from clay.build import specification
    from inside.audit import inventory
    from quay.audit import joints, retained

    scene = bpy.context.scene
    walk = mode == "walk"
    _check(mode in {"walk", "city"} and scene["walk_only"] == walk, mode)
    _check(scene["stage"] in STAGES and scene["aot_seed"] == 845, scene["stage"])
    _check(
        scene.unit_settings.scale_length == 1 and not bpy.data.libraries,
        "单位或外部依赖",
    )
    rooms = _read(folder / "rooms.json")
    spec = specification()
    data = _buildings(scene, folder, rooms, spec["sample_block"])
    data.update(_cameras(scene, rooms, spec))
    _props(scene, rooms)
    data.update(
        mode=mode,
        stage=scene["stage"],
        external_libraries=0,
        packed=textures(folder, mode),
        artillery=wall_top(scene),
        gates=_gates(scene, _read(folder / f"gates-{mode}.json")),
        inventory=inventory(scene, folder, data["assets"], walk),
        water=joints(scene, _read(folder / f"seams-{mode}.json")),
        retained=retained(scene, mode),
    )
    (folder / f"audit-{mode}.json").write_text(
        json.dumps(data, indent=2, sort_keys=True) + "\n", encoding="utf8"
    )
    print(
        "CITY_AUDIT",
        mode,
        data["geometry_sha256"],
        data["lod"],
        data["visible"]["triangles"],
        flush=True,
    )


if __name__ == "__main__":
    directory, kind = sys.argv[sys.argv.index("--") + 1 :]
    audit(Path(directory), kind)
