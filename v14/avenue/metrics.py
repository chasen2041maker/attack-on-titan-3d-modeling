"""在最终步行、输入检测和出图后，按项目预算汇总实测值。"""

import argparse
import json
from pathlib import Path
from operator import ge, le
from struct import unpack
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from avenue.walk.verify import verify


SPEC = Path(__file__).resolve().parents[2] / "v13/spec/budgets.json"
HERO = (
    "Cannon",
    "SouthBattery",
    "Rampart",
    "North",
    "South",
    "Rose",
    "Inside",
    "Reverse",
)
INSPECTION = ("WestJoint", "EastJoint")


def read(path):
    return json.loads(path.read_text(encoding="utf8"))


def profile(value, bound, compare=le):
    return dict(
        actual=value,
        limit=bound,
        condition="min" if compare is ge else "max",
        passed=compare(value, bound),
    )


def shots(folder, spec):
    result = {}
    for key in HERO + INSPECTION:
        base = folder / "shots" / key
        meta = read(base.with_suffix(".json"))
        with base.with_suffix(".png").open("rb") as f:
            header = f.read(24)
        size = unpack(">II", header[16:])
        if (
            header[:8] != b"\x89PNG\r\n\x1a\n"
            or (meta["width"], meta["height"]) != size
        ):
            raise ValueError(key + " 图像与记录不合")
        if (
            meta["key"] != key
            or meta["engine"] != spec["engine"]
            or meta["preview"] != (key in INSPECTION)
        ):
            raise ValueError(key + " 帧名、引擎或用途不合")
        if key in HERO and (
            list(size) != spec["resolution_px"]
            or meta["samples"] != spec["samples_max"]
        ):
            raise ValueError(key + " 成片未按预算渲染")
        timing = (
            profile(meta["seconds"], spec["reference_seconds_max"])
            if key in HERO
            else None
        )
        result[key] = dict(meta=meta, time_s=timing)
    return result


def quality(density, limits):
    groups = density["groups"]
    geom = density["geometry"]
    faces = limits["lod0_faces_max"]
    houses = max(
        row["max_faces"]
        for row in geom
        if row["kind"] == "building" and row["lod"] == "LOD0"
    )
    pair = max(row["max_faces"] for row in geom if row["kind"] == "Inner_Longitudinal")
    return {
        "no_collapsed_uv": all(x["actual"]["collapsed"] == 0 for x in groups.values()),
        "zero_area": profile(
            sum(x["zero_area"] for x in groups.values()),
            limits["geometry"]["zero_area_faces_max"],
        ),
        "building_faces": profile(houses, faces["standard_building"]),
        "combined_cannon_and_crates_faces": profile(pair, faces["prop"]),
        "minimum_px_m": {
            k: profile(x["actual"]["min"], x["limits"][0], ge)
            for k, x in groups.items()
        },
        "mid_exact_target_surface_pct": groups["LOD1"]["actual"]["in_range_pct"],
        "far_within_target_surface_pct": groups["LOD2"]["actual"]["in_range_pct"],
    }


def runtime(folder, bench, limits):
    moves = bench["walk"]
    return dict(
        walk_min_fps=profile(
            min(m["fps"] for m in moves.values()), limits["solid_walk_fps_min"], ge
        ),
        crossing_ms=profile(
            max(m["max_crossing_ms"] for m in moves.values()),
            limits["cell_pause_ms_max"],
        ),
        static_median_ms=profile(
            bench["max_static_ms"], limits["solid_material_color_ms_max"]
        ),
        open_s=profile(bench["open_s"], limits["open_s_max"]),
        working_set_gb=profile(
            bench["peak_working_set_bytes"] / 1e9, limits["peak_memory_gb_max"]
        ),
        file_mb={
            k: profile(
                (folder / f"shiganshina-{k}.blend").stat().st_size / 1e6,
                limits["blend_mb_max"],
            )
            for k in ("walk", "avenue")
        },
        eevee_preview_ms=None,
        note="步行版 1280 × 720 实体材质色。常驻几何，跨格更新碰撞。未测试完整精模的材质预览帧率。",
    )


def collect(folder):
    budgets = read(SPEC)
    signatures = verify(folder, folder)
    measures = read(folder / "walk_bench.json")
    if measures["resolution_px"] != budgets["realtime"]["resolution_px"]:
        raise ValueError("步行测量分辨率不匹配")
    return dict(
        signatures=signatures,
        walk=runtime(folder, measures, budgets["realtime"]),
        detail=quality(read(folder / "density.json"), budgets["quality"]),
        frames=shots(folder, budgets["offline"]),
    )


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--output", type=Path, required=True)
    output = parser.parse_args().output
    summary = collect(output)
    (output / "bench.json").write_text(
        json.dumps(summary, indent=2, ensure_ascii=False) + "\n", encoding="utf8"
    )
    print(json.dumps(summary["walk"], ensure_ascii=False))
