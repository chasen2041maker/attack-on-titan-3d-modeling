"""只复核规格并编写可离线查看的 HTML 和坐标表，无需导入 Blender。"""

import argparse
import hashlib
import json
import math
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
SPEC = Path("v13/spec")
SHI = SPEC / "districts" / "shiganshina"
SOURCES = {
    "world": SPEC / "world.json",
    "district": SHI / "district.json",
    "streets": SHI / "streets.json",
    "sample": SHI / "sample_block.json",
    "extension": Path("v14/spec/extension.json"),
}
WALLS = {"sina": "西纳", "rose": "罗塞", "maria": "玛利亚"}
DIRECTIONS = {"north": (0, 1), "east": (1, 0), "south": (0, -1), "west": (-1, 0)}
DIRECTION_LABEL = {"north": "北", "east": "东", "south": "南", "west": "西"}
AXES = dict(units="m", scale_length=1, up="+Z", north="+Y", origin="mitras")
MAIN_IDS = ("gate_north", "gate_road", "gate_south")
EXTERIOR_REVIEW_M = 1000
WALL_HEIGHT_M = 50


def read_specs(root=ROOT):
    """只读五份既有规格。缺少文件或无效 JSON 时抛出原始异常。"""
    specs = {}
    provenance = {}
    for key, path in SOURCES.items():
        payload = (root / path).read_bytes()
        specs[key] = json.loads(payload)
        provenance[key] = dict(
            file=path.as_posix(), sha256=hashlib.sha256(payload).hexdigest()
        )
    return dict(**specs, sources=provenance)


def _require(flag, msg):
    if not flag:
        raise ValueError(msg)


def _validate_world(world, district):
    _require(all(world.get(k) == v for k, v in AXES.items()), "坐标轴或米制单位不符")
    _require(world["wall_height_m"] == WALL_HEIGHT_M, "主墙高度须为实尺 50 m")
    _require(0 < world["distance_scale"] <= 1, "墙间距离倍率错误")
    radii = world["wall_radius_real_km"]
    _require(
        set(radii) == set(WALLS) and 0 < radii["sina"] < radii["rose"] < radii["maria"],
        "墙半径顺序错误",
    )
    anchors = world["anchors"]
    slots = {(a["wall"], a["direction"]) for a in anchors}
    _require(
        slots == {(w, d) for w in WALLS for d in DIRECTIONS}
        and len(anchors) == len(slots),
        "每墙需各四个方位",
    )
    _require(len({a["id"] for a in anchors}) == len(anchors), "区名标识重复")
    _require(
        any(
            a["id"] == district["id"]
            and (a["wall"], a["direction"]) == ("maria", "south")
            for a in anchors
        ),
        "希干希纳不在外墙南侧",
    )
    shape = district["district_arc"]
    size = shape["span_m"] / 2
    x, y, z = district["inner_gate_m"]
    _require(
        shape["shape"] == "south_semicircle"
        and 0 < district["wall_thickness_parameter_m"] < size,
        "弧墙规格错误",
    )
    _require(
        x == district["main_axis_x_m"]
        and z == 0
        and math.dist([x, y - size, z], district["outer_gate_m"]) < 1e-7,
        "门轴与半圆不相接",
    )
    _require(
        size + district["wall_thickness_parameter_m"]
        < radii["sina"] * 1000 * world["distance_scale"],
        "城门跨度超出主墙半径",
    )


def _check_road(road, center, radius, used):
    name = road["id"]
    path = road["points_m"]
    _require(
        name not in used and 0 < road["width_m"] < radius and len(path) >= 2,
        f"道路规格错误 {name}",
    )
    for p in path:
        _require(
            len(p) == 2 and math.dist(p, center) <= radius + 1e-6 and p[1] <= center[1],
            f"路点超出半圆 {name}",
        )
    _require(
        all(math.dist(p, q) > 0 for p, q in zip(path, path[1:])), f"零长路段 {name}"
    )
    used[name] = road


def _streets(data):
    d = data["district"]
    base = data["streets"]
    sample = data["sample"]
    ext = data["extension"]
    inside = d["inner_gate_m"][:2]
    outside = d["outer_gate_m"][:2]
    radius = d["district_arc"]["span_m"] / 2
    _require(
        base["district"] == d["id"] == sample["district"]
        and ext["id"] == d["id"] + "_extension",
        "街道归属错误",
    )
    used = {}
    for r in base["roads"]:
        _check_road(r, inside, radius, used)
    for name, width, points in (*ext["vertical"], *ext["cross"]):
        _check_road(dict(id=name, width_m=width, points_m=points), inside, radius, used)
    _require(set(MAIN_IDS) <= used.keys(), "未找到门前主街")
    widths = {used[key]["width_m"] for key in MAIN_IDS}
    _require(len(widths) == 1, "门前主街宽度不连续")
    chain = [inside]
    for key in MAIN_IDS:
        points = used[key]["points_m"]
        if points[-1] == chain[-1]:
            points = points[::-1]
        _require(chain[-1] == points[0], f"主街接头断开 {key}")
        chain.extend(points[1:])
    _require(chain[-1] == outside, "主街未接至南侧外门")
    br = sample["bridge"]
    _require(
        br["road_id"] in used and br["center_m"] in used[br["road_id"]]["points_m"],
        "石桥中心与道路不相接",
    )
    _require(br["center_m"][0] == d["canal"]["center_x_m"], "桥心与运河未对齐")
    return dict(
        district=d["id"],
        basis="V13 与 V14 推断线位，限希干希纳",
        checked_road_count=len(used),
        roads=list(used.values()),
        bridge=br,
        canal=d["canal"],
        width_m=widths.pop(),
        gate_path_local_m=chain,
        length_m=sum(math.dist(p, q) for p, q in zip(chain, chain[1:])),
    )


def _sag(radius, reach):
    # 有理化避免大半径场景两个相近值相减。
    return reach**2 / (radius + math.sqrt(radius**2 - reach**2))


def _xyz(frame, x, y, z=0):
    cx, cy, cz = frame["center_local_m"]
    dx, dy = frame["outward_xy"]
    r = frame["radius_m"] - (y - cy)
    return [dx * r - dy * (x - cx), dy * r + dx * (x - cx), z - cz]


def _joint(frame, sign):
    # 墙中线按项目圆弧，主墙南表面按 V14 原断面在局部 Y 方向平移半墙厚。
    radius = frame["radius_m"]
    half = frame["thickness_m"] / 2
    reach = frame["span_m"] / 2
    cx, cy, _ = frame["center_local_m"]
    rise = _sag(radius, reach)
    ix = sign * reach
    center = _xyz(frame, cx + ix, cy + rise)
    # 两侧各给出与原墙芯共用的实际断面弦段。中点会稍微偏离解析圆弧。
    points = []
    for distance in (reach - half, reach + half):
        x = cx + sign * distance
        y = cy + _sag(radius, distance) - half
        points.append(
            dict(
                local_m=[x, y, 0],
                world_m=_xyz(frame, x, y),
                top_world_m=_xyz(frame, x, y, frame["height_m"]),
            )
        )
    delta = sum(p["local_m"][1] for p in points) / 2 - (cy + rise - half)
    return dict(
        side="local_-X" if sign < 0 else "local_+X",
        local_centerline_m=[cx + ix, cy + rise, 0],
        world_centerline_m=center,
        sagitta_m=rise,
        chord_points=points,
        chord_midpoint_offset_m=delta,
    )


def _station(row, world, d):
    direction = row["direction"]
    dx, dy = DIRECTIONS[direction]
    real = world["wall_radius_real_km"][row["wall"]]
    radius = real * 1000 * world["distance_scale"]
    span = d["district_arc"]["span_m"]
    height = world["wall_height_m"]
    frame = dict(
        radius_m=radius,
        center_local_m=d["inner_gate_m"],
        outward_xy=[dx, dy],
        local_x_xy=[-dy, dx],
        local_y_xy=[-dx, -dy],
        span_m=span,
        height_m=height,
        thickness_m=d["wall_thickness_parameter_m"],
    )
    reference = row["id"] == d["id"]

    def gate(local, offset):
        x, y, z = local
        return dict(
            local_m=local,
            world_m=_xyz(frame, x, y, z),
            top_world_m=_xyz(frame, x, y, z + height),
            radius_real_km=real + offset / 1000,
            radius_m=radius + offset,
        )

    result = dict(
        **row,
        wall_label=WALLS[row["wall"]],
        direction_label=DIRECTION_LABEL[direction],
        site_basis="推断",
        shape_basis="希干希纳项目规格"
        if reference
        else "借用希干希纳尺寸推演，不能直接放样",
        template_only=not reference,
        frame=frame,
        inner=gate(d["inner_gate_m"], 0),
        outer=gate(d["outer_gate_m"], span / 2),
        joints=[_joint(frame, side) for side in (-1, 1)],
    )
    if reference:
        x, y, _ = d["inner_gate_m"]
        oy = d["outer_gate_m"][1]
        result["review_span_world_m"] = [
            _xyz(frame, x, y + EXTERIOR_REVIEW_M),
            _xyz(frame, x, oy - EXTERIOR_REVIEW_M),
        ]
    return result


def review(inputs):
    """从有效米制规格推导墙线和门址。单位错误、路网断开或缺项会抛出异常。"""
    world = inputs["world"]
    district = inputs["district"]
    _validate_world(world, district)
    route = _streets(inputs)
    anchors = [_station(row, world, district) for row in world["anchors"]]
    frame = next(a["frame"] for a in anchors if not a["template_only"])
    route["gate_path_world_m"] = [_xyz(frame, *p) for p in route["gate_path_local_m"]]
    walls = []
    for name, label in WALLS.items():
        real = world["wall_radius_real_km"][name]
        radius = real * 1000 * world["distance_scale"]
        gap = radius - walls[-1]["radius_m"] if walls else None
        walls.append(
            dict(
                wall=name,
                label=label,
                radius_real_km=real,
                radius_m=radius,
                gap_to_inner_m=gap,
                base_m=0,
                top_m=world["wall_height_m"],
            )
        )
    return dict(
        schema_version=1,
        **AXES,
        distance_scale=world["distance_scale"],
        wall_height_m=world["wall_height_m"],
        walls=walls,
        anchors=anchors,
        shiganshina_streets=route,
        note=world["note"],
        purpose="地理规格复核。没有生成全境网格。其余十一区的外门、接头仅为同宽投影。",
        sources=inputs["sources"],
    )


def write(folder):
    """只在指定目录生成复核图和坐标表。输入错误或磁盘故障时终止并报告。"""
    report = review(read_specs())
    folder = Path(folder)
    folder.mkdir(parents=True, exist_ok=True)
    for key in ("anchors.json", "atlas.html"):
        if (folder / key).is_symlink():
            raise ValueError("输出不能是符号链接")
    data = json.dumps(report, ensure_ascii=False, indent=2, allow_nan=False)
    html = (HERE / "atlas.html").read_text(encoding="utf-8")
    if html.count("__ATLAS_DATA__") != 1 or folder.resolve() == HERE:
        raise ValueError("复核图模板或输出位置不正确")
    html = html.replace("__ATLAS_DATA__", data.replace("<", "\\u003c"))
    (folder / "anchors.json").write_text(data + "\n", encoding="utf-8")
    (folder / "atlas.html").write_text(html, encoding="utf-8")
    return report


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path)
    report = write(parser.parse_args().output)
    print(
        "ATLAS",
        len(report["anchors"]),
        report["shiganshina_streets"]["checked_road_count"],
    )
