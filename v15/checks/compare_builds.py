"""核对两份 V15 干净构建中的只读检查结果与运行数据。只写第一个目录的 comparison.json。"""

import argparse
import hashlib
import json
import re
from collections import Counter
from pathlib import Path

MODES = {"city": "AS_ancient_0_L0", "walk": "AS_ancient_0_L1"}
BUILDINGS = 966
SEED = 845
HEIGHT_M = 50
ROUTES = set(
    "m4 gates quay west inside turns bridge_turns hill mill north_fields south_fields traverse".split()
)
SHOTS = {"Tree", "Mill", "Farm", "Oaks", "Vale"}
METRICS = ("steps", "distance_m", "crossings", "max_dz_m")
SCENE_FIELDS = "mode stage seed meters_per_unit libraries images buildings gates cameras geometry landscape materials_sha256 transforms_sha256".split()
VOLATILE = {
    "absolute_path",
    "build_dir",
    "output_dir",
    "timestamp",
    "generated_at",
    "elapsed_s",
    "duration_s",
    "created_at",
}


def require(ok, message):
    if not ok:
        raise ValueError(message)


def load(root, name):
    return json.loads((root / (name + ".json")).read_bytes())


def digest(data):
    raw = json.dumps(
        data, sort_keys=True, ensure_ascii=False, allow_nan=False, separators=(",", ":")
    )
    return hashlib.sha256(raw.encode()).hexdigest()


def stable(data):
    """只删除运行时记录，保留相对资源名和路线坐标。"""
    if isinstance(data, dict):
        return {k: stable(v) for k, v in data.items() if k not in VOLATILE}
    if isinstance(data, list):
        return [stable(v) for v in data]
    return data


def routes(root):
    data = load(root, "probe")
    relief = hashlib.sha256((root / "walk/relief.bin").read_bytes()).hexdigest()
    require(relief == data["relief"], "probe relief")
    tests = data["routes"]
    require(ROUTES <= tests.keys(), "probe missing routes")
    summary = {}
    for key, directions in sorted(tests.items()):
        require(len(directions) == 2, f"{key} round trip")
        summary[key] = []
        for row in directions:
            numbers = {k: row[k] for k in METRICS}
            require(
                all(type(n) in (int, float) and n >= 0 for n in numbers.values()),
                f"{key} metrics",
            )
            require(row["steps"] > 0 and row["distance_m"] > 0, f"{key} length")
            summary[key].append(numbers)
    return {
        "relief": relief,
        "routes": len(summary),
        "directions": 2 * len(summary),
        "sha256": digest(summary),
    }


def checked_scene(root, mode):
    record = load(root, "check-" + mode)
    scene = {k: record[k] for k in SCENE_FIELDS}
    require(digest(scene) == record["scene_sha256"], f"{mode} scene_sha256")
    require(
        scene["mode"] == mode and scene["stage"] == "V15" and scene["seed"] == SEED,
        f"{mode} identity",
    )
    require(
        scene["meters_per_unit"] == 1 and scene["buildings"] == BUILDINGS,
        f"{mode} units/buildings",
    )
    libraries = {f"fields-{mode}.blend": None}
    if mode == "city":
        libraries["scenery.blend"] = "fields-city.blend"
    require(scene["libraries"] == libraries, f"{mode} libraries")
    for file in [f"shiganshina-{mode}.blend", *libraries]:
        path = root / file
        require(path.is_file() and path.stat().st_size > 0, f"missing {file}")
    require(scene["images"]["packed"] is True, f"{mode} unpacked")
    require(SHOTS <= set(scene["cameras"]["names"]), f"{mode} cameras")
    require(
        all(
            scene["gates"][g] == HEIGHT_M
            for g in ("KW_InnerGate", "KW_SouthGate", "KW_Maria", "KW_Watergate")
        ),
        f"{mode} gates",
    )
    geometry = scene["geometry"]
    require(
        geometry["degenerate"] == 0
        and geometry["dual_uv_meshes"] >= geometry["countryside_meshes"] > 0,
        f"{mode} geometry",
    )
    for sha in (
        geometry["sha256"],
        scene["materials_sha256"],
        scene["transforms_sha256"],
        scene["landscape"]["sites_sha256"],
    ):
        require(re.fullmatch("[0-9a-f]{64}", sha), f"{mode} digest")
    return record


def check_population(mode, scene, land, layout, assets):
    population = land["population"]
    info = scene["landscape"]
    prototypes = population["instances"]
    require(SHOTS <= land["shots"].keys() and land["geometry"], f"{mode} shots/terrain")
    require(
        info["gn_evaluated"] is True and 0 < info["gn_points"] <= len(layout),
        f"{mode} GN",
    )
    require(
        len(layout) == info["instances"] == sum(prototypes.values()),
        f"{mode} instances",
    )
    require(
        Counter(row[0] for row in layout) == population["types"] == info["types"],
        f"{mode} species",
    )
    hero = MODES[mode]
    require(
        info["types"]["ancient"] == prototypes[hero] == 1
        and info["hero"]["prototype"] == hero,
        f"{mode} hero",
    )
    require(
        info["hero"]["triangles"] == assets[hero]["triangles"], f"{mode} hero triangles"
    )
    triangles = 0
    for name, count in prototypes.items():
        mesh = assets[name]
        require(
            count > 0
            and mesh["uv"] >= 2
            and mesh["vertices"] > 0
            and mesh["triangles"] > 0,
            f"{mode} asset {name}",
        )
        triangles += mesh["triangles"] * count
    require(triangles == info["expanded_asset_triangles"], f"{mode} expanded triangles")


def snapshot(root):
    assets = stable(load(root, "assets")["items"])
    plan = load(root, "plan")
    require(plan["seed"] == SEED and len(plan["lots"]) == BUILDINGS, "plan lots/seed")
    require(
        load(root, "levels")["count"]
        == load(root, "walk/city")["input_buildings"]
        == BUILDINGS,
        "walk buildings",
    )
    metadata = {
        name: digest(stable(load(root, name)))
        for name in ("levels", "walk/city", "walk/exterior", "plan")
    }
    metadata["assets"] = digest(assets)
    result = {
        "seed": SEED,
        "buildings": BUILDINGS,
        "probe": routes(root),
        "metadata_sha256": metadata,
        "modes": {},
    }
    for mode in MODES:
        scene = checked_scene(root, mode)
        land = stable(load(root, "land-" + mode))
        layout = load(root, "layout-" + mode)
        check_population(mode, scene, land, layout, assets)
        result["modes"][mode] = {
            "scene_sha256": scene["scene_sha256"],
            "geometry_sha256": scene["geometry"]["sha256"],
            "materials_sha256": scene["materials_sha256"],
            "transforms_sha256": scene["transforms_sha256"],
            "instances": scene["landscape"]["instances"],
            "land_sha256": digest(land),
            "layout_sha256": digest(sorted(layout)),
        }
    return result


def compare(first, second):
    """传入两个已有构建目录，返回对比报告。缺件、数据损坏或结果不一致时抛错。"""
    require(
        first.is_dir() and second.is_dir() and not first.samefile(second),
        "two independent directories required",
    )
    output = first / "comparison.json"
    require(not output.is_symlink(), "invalid comparison target")
    report = {"match": False, "status": "INVALID"}
    try:
        a = snapshot(first)
        b = snapshot(second)
        report["first"] = a
        report["second"] = b
        report["status"] = "MISMATCH"
        differences = [k for k in a if a[k] != b[k]]
        report["differences"] = differences
        require(not differences, "different values: " + ", ".join(differences))
        report.update(match=True, status="MATCH")
        return report
    finally:
        output.write_text(
            json.dumps(report, indent=2, sort_keys=True, allow_nan=False) + "\n",
            encoding="utf-8",
        )


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("first", type=Path)
    parser.add_argument("second", type=Path)
    args = parser.parse_args()
    print(compare(args.first, args.second)["status"])
