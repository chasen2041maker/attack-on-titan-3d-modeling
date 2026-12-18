"""在不依赖服务器或 CDN 的情况下打包希干希纳白模比较页。"""

import argparse
from collections import Counter
import json
import math
import re
from pathlib import Path

if __package__:
    from .cartography import CORE_END, LABELS, draw
else:
    from cartography import CORE_END, LABELS, draw

SOURCE = Path(__file__).resolve().parent
SPEC = SOURCE.parents[1] / "v13" / "spec"
LOT_KEYS = (
    "archetype",
    "lot_id",
    "road_id",
    "floors",
    "ridge_m",
    "frontage_m",
    "depth_m",
    "body_depth_m",
)


def read_json(path):
    """加载指定项目文件，文件缺失或格式错误时保留错误路径。"""
    raw = path.read_text(encoding="utf-8-sig")
    try:
        return json.loads(raw)
    except json.JSONDecodeError as error:
        raise ValueError(f"无法读取 {path} 的 JSON") from error


def _view_data(plan):
    lots = plan["lots"]
    new = [lot for lot in lots if int(lot["building_id"][1:]) > CORE_END]
    cards = {}
    for lot in lots:
        key = lot["building_id"]
        if not re.fullmatch(r"H[0-9]{3,4}", key) or key in cards:
            raise ValueError(f"楼号重复或格式错误 {key}")
        cards[key] = {name: lot[name] for name in LOT_KEYS}
        cards[key]["core"] = int(key[1:]) <= CORE_END
    segments = []
    road_points = {road["id"]: road["points_m"] for road in plan["roads"]}
    for segment in plan["segments"]:
        summary = {key: value for key, value in segment.items() if key != "sides"}
        i = segment["segment_index"]
        summary["ends"] = road_points[segment["road_id"]][i : i + 2]
        segments.append(summary)
    total = sum(lot["frontage_m"] for lot in lots)
    if not math.isclose(
        total, sum(segment["built_m"] for segment in segments), abs_tol=0.01
    ):
        raise ValueError("分段统计与地块临街面之和不一致")
    return {
        "lots": cards,
        "count": len(lots),
        "core": len(lots) - len(new),
        "width": sum(lot["frontage_m"] for lot in new) / len(new),
        "depth": sum(lot["depth_m"] for lot in new) / len(new),
        "area": sum(lot["frontage_m"] * lot["depth_m"] for lot in lots),
        "frontage": total,
        "segments": segments,
    }


def _bridge_data(output):
    results = read_json(output / "bridge" / "results.json")
    if len(results["baseline"]) != 3 or len(results["optimized"]) != 3:
        raise ValueError("石桥对照需要两组各三次独立启动")
    if not results["walk"]["frames"]:
        raise ValueError("桥头往返帧缺失")
    for item in results["walk"]["frames"]:
        frame = Path(item["file"])
        if (
            frame.is_absolute()
            or ".." in frame.parts
            or frame.suffix.lower() not in (".png", ".jpg", ".webp")
        ):
            raise ValueError(f"帧文件名不合法 {frame}")
        if not (output / "bridge" / frame).is_file():
            raise FileNotFoundError(frame)
    launches = []
    for name in ("original", "optimized"):
        run = read_json(output / "bridge" / f"launch_{name}.json")
        if (
            run["camera"] != "G2"
            or run["status"] != "complete"
            or run["source"] != results["hashes"]["shiganshina-m4.blend"]
        ):
            raise ValueError("直达石桥测试机位、状态或源文件不符")
        launches.append(
            {
                "samples": run["samples"],
                "initial_ms": run["direct_ms"],
                "first_ms": run["first"]["median_ms"],
                "warm_ms": run["G2"]["median_ms"],
            }
        )
        if name == "original":
            order = run["order"]
            if (
                order["missing_groups"]
                or order["control"]["sha256"] != order["restored"]["sha256"]
            ):
                raise ValueError("陈设恢复原顺序后的画面仍有差异")
            results["restored_groups"] = order["changed_groups"]
    results["direct_runs"] = launches
    return results


def _index_cells(record, grid):
    lots = record["lots"]
    footprint = Counter()
    for cell in grid["cells"]:
        footprint.update(set(cell["houses"]))
        for house in cell["owners"]:
            lot = lots[house]
            if "owner" in lot:
                raise ValueError(f"楼号归入多个主格 {house}")
            lot["owner"] = cell["id"]
    if any("owner" not in lot for lot in lots.values()):
        raise ValueError("存在缺少主格的楼号")
    if (
        set(footprint) != set(lots)
        or sum(n > 1 for n in footprint.values()) != grid["summary"]["multi_cell"]
    ):
        raise ValueError("跨格建筑数与各格引用的楼号不符")
    record["grid"] = grid["summary"]


def build(output, maps_only=False):
    """从实测结果生成 SVG 和交互页。仅出矢量图时无需图像和路测结果。"""
    area = SPEC / "districts" / "shiganshina"
    district = read_json(area / "district.json")
    sample = read_json(area / "sample_block.json")
    world = read_json(SPEC / "world.json")
    out = output / "review"
    out.mkdir(parents=True, exist_ok=True)
    markup = (SOURCE / "page.html").read_text(encoding="utf-8")
    data = {}
    for mode in LABELS:
        plan = read_json(output / mode / "plan.json")
        if plan["mode"] != mode:
            raise ValueError(f"密度方案与所在目录不符 {mode}")
        data[mode] = _view_data(plan)
        svg = draw(plan, district, sample, world)
        (out / f"{mode}.svg").write_text(svg, encoding="utf-8")
        markup = markup.replace(f"__{mode.upper()}_SVG__", svg)
        markup = markup.replace(f"__{mode.upper()}_COUNT__", str(data[mode]["count"]))
    if maps_only:
        return
    data["bridge"] = _bridge_data(output)
    for mode in LABELS:
        _index_cells(data[mode], read_json(output / mode / "cells.json"))
        for path in (
            "overview.png",
            "west.png",
            "street.png",
            f"shiganshina-{mode}.blend",
        ):
            if not (output / mode / path).is_file():
                raise FileNotFoundError(output / mode / path)
    for ext in ("css", "js"):
        markup = markup.replace(
            f"__{ext.upper()}__", (SOURCE / f"page.{ext}").read_text(encoding="utf-8")
        )
    payload = json.dumps(
        data, ensure_ascii=False, allow_nan=False, separators=(",", ":")
    )
    markup = markup.replace("__DATA__", payload.replace("<", r"\u003c"))
    (output / "index.html").write_text(markup, encoding="utf-8")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--maps-only", action="store_true")
    args = parser.parse_args()
    build(args.output, args.maps_only)
