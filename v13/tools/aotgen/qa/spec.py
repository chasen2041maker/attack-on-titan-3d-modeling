"""M0 六份规划文件、一个资产示例的结构校验及跨文件核对。"""

import json
import math

from jsonschema import Draft202012Validator

from aotgen.qa.cameras import validate_cameras

DISTRICT = "districts/shiganshina"
FILES = {
    "world": "world.json",
    "district": f"{DISTRICT}/district.json",
    "streets": f"{DISTRICT}/streets.json",
    "sample_block": f"{DISTRICT}/sample_block.json",
    "golden": "cameras/golden.json",
    "budgets": "budgets.json",
}


def unique_keys(items):
    """拒绝会导致静默覆盖的重复键。"""
    data = {}
    for key, val in items:
        if key in data:
            raise ValueError(f"JSON 字段重复 {key}")
        data[key] = val
    return data


def read(path):
    """读取 UTF-8 规格，保留文件名和 JSON 报错位置。"""
    try:
        return json.loads(
            path.read_text(encoding="utf8"), object_pairs_hook=unique_keys
        )
    except ValueError as error:
        raise ValueError(f"{path} {error}") from error


def validate_schema(source, name, value):
    """离线检查契约自身和单项数据。结构不符时给出字段路径。"""
    schema = read(source / "schemas" / f"{name}.schema.json")
    Draft202012Validator.check_schema(schema)
    failure = next(Draft202012Validator(schema).iter_errors(value), None)
    if failure:
        raise ValueError(f"{name}.json {failure.json_path} {failure.message}")


def validate_mount(asset):
    """核算模块安装盒与插槽。输入须先通过资产结构校验。"""
    if "mount" not in asset:
        return
    mount = asset["mount"]
    w, d, h = [mount[key] for key in ("width_m", "depth_m", "height_m")]
    bays, trim = mount["bay_widths_m"], mount["trim_m"]
    if bays and not math.isclose(sum(bays) + sum(trim), w, abs_tol=1e-9):
        raise ValueError("mount.width_m 与开间、收边之和冲突")
    if not bays and any(trim):
        raise ValueError("无开间的模块收边必须为零")
    sockets = {
        "base": ([0, 0, 0], "-Z"),
        "top": ([0, 0, h], "+Z"),
        "left": ([-w / 2, 0, 0], "-X"),
        "right": ([w / 2, 0, 0], "+X"),
        "front": ([0, d / 2, 0], "+Y"),
        "rear": ([0, -d / 2, 0], "-Y"),
    }
    for key, (pos, normal) in sockets.items():
        if asset["sockets"][key] != {"position_m": pos, "normal": normal}:
            raise ValueError(f"sockets.{key} 要求位置 {pos} 和法线 {normal}")


def validate_district(world, district):
    """核对锚点唯一性、主轴与南北门、河宽和主墙间距。"""
    anchors = world["anchors"]
    by_slot = {(a["wall"], a["direction"]): a["id"] for a in anchors}
    if (
        len(set(by_slot.values())) != len(anchors)
        or by_slot.get(("maria", "south")) != district["id"]
    ):
        raise ValueError(
            "world.anchors 需十二个不同方位和标识，玛利亚南锚点须为希干希纳"
        )
    xi, yi, zi = district["inner_gate_m"]
    xo, yo, zo = district["outer_gate_m"]
    radius = district["district_arc"]["span_m"] / 2
    if not (
        xi == xo == district["main_axis_x_m"] and yi - yo == radius and zi == zo == 0
    ):
        raise ValueError("district 门位、主轴或半圆半径冲突")


def validate_roads(roads, district, block):
    """核对桥位、河岸、支路和街道边界的一致性。"""
    indexed = {r["id"]: r for r in roads}
    if len(indexed) != len(roads) or {r["grade"] for r in roads} != {
        "main",
        "branch",
        "alley",
    }:
        raise ValueError("streets.roads 需要唯一的路段 ID 和三级街道")
    (west, south), (east, north) = block["bounds_m"]
    for road in roads:
        pts = road["points_m"]
        if any(not (west <= x <= east and south <= y <= north) for x, y in pts):
            raise ValueError(f"路段超出范围 {road['id']}")
        if any(a == b for a, b in zip(pts, pts[1:])):
            raise ValueError(f"路段长度为零 {road['id']}")
    water = district["canal"]
    x, half = water["center_x_m"], water["width_m"] / 2
    start, end = water["quay_y_m"]
    if not (west < x - half < x + half < east and south <= start < end <= north):
        raise ValueError("district.canal 岸线或码头超出样板")
    bridge = block["bridge"]
    road = indexed.get(bridge["road_id"])
    if (
        not road
        or road["grade"] != "branch"
        or bridge["center_m"] not in road["points_m"]
        or bridge["center_m"][0] != x
    ):
        raise ValueError("sample_block.bridge 桥心需与过河支路和运河中线相交")
    mx, my = block["market"]["center_m"]
    w, h = block["market"]["size_m"]
    if not (
        west <= mx - w / 2
        and mx + w / 2 < x - half
        and south <= my - h / 2
        and my + h / 2 <= north
    ):
        raise ValueError("sample_block.market 须在样板河西岸")
    if (
        north
        >= district["inner_gate_m"][1] - district["wall_thickness_parameter_m"] / 2
    ):
        raise ValueError("样板北缘与主墙重叠")


def validate_sightlines(cameras, district, block, roads):
    """对照局部地标，不允许相机与桥面、主墙和码头各自漂移。"""
    shots = {c["id"]: c for c in cameras["golden"]}
    refs = {c["id"]: c for c in cameras["references"]}
    bridge = block["bridge"]
    center = bridge["center_m"]
    eye = shots["G2"]["position_m"]
    eye_height = shots["G1"]["position_m"][2]
    if eye[:2] != center or not math.isclose(eye[2] - bridge["deck_z_m"], eye_height):
        raise ValueError("G2 必须位于桥心，桥面以上保持人眼高度")
    road = next(r for r in roads if r["id"] == bridge["road_id"])
    if abs(refs["v12_ref_20"]["position_m"][1] - center[1]) >= road["width_m"] / 2:
        raise ValueError("原位 20 必须位于桥面通行范围内")
    start, end = district["canal"]["quay_y_m"]
    if not start <= shots["G2"]["target_m"][1] <= end:
        raise ValueError("G2 应朝向码头段")
    if any(
        shots[k]["target_m"][1] != district["inner_gate_m"][1] for k in ("G1", "G5")
    ):
        raise ValueError("G1、G5 的目标须与内门中线的北向坐标一致")


def check_specs(source, root):
    """按版本内的固定协议检查所有数据。读取错误及校验错误向上抛出。"""
    schemas = root / "spec"
    result = {name: read(source / path) for name, path in FILES.items()}
    for name, value in result.items():
        validate_schema(schemas, name, value)
    sample = read(root / "docs/examples/asset.example.json")
    validate_schema(schemas, "asset", sample)
    validate_mount(sample)
    district, block = result["district"], result["sample_block"]
    validate_district(result["world"], district)
    validate_roads(result["streets"]["roads"], district, block)
    validate_cameras(result["golden"], block["bounds_m"])
    validate_sightlines(result["golden"], district, block, result["streets"]["roads"])
    return result
