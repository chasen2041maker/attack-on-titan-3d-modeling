"""确认交付散列、冷热路线、22 个书签和双模型几何报告来自同一批。"""

from pathlib import Path
import argparse
import json
import hashlib
import math
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from city.walk.cases import trials, SECTIONS


def _digest(file):
    return hashlib.sha256(file.read_bytes()).hexdigest()


def _load(path):
    return json.loads(path.read_bytes())


def _require(ok, label):
    if not ok:
        raise ValueError("全城走测校核未通过 " + label)


def _hashes(folder):
    package = folder / "walk"
    files = {
        "tour": "tour.py",
        "controls": "controls.py",
        "route": "route.py",
        "switch": "switch.py",
        "guide": "guide.py",
        "navigation": "city.json",
    }
    result = {name + "_sha256": _digest(package / file) for name, file in files.items()}
    result["model_sha256"] = _digest(folder / "shiganshina-walk.blend")
    return result


def _tier(row, buildings):
    _require(
        row["missing"] == 0 and row["duplicates"] == 0 and row["visible"] == buildings,
        "楼号",
    )
    _require(sum(row["level_counts"].values()) == buildings, "档位总数")


def _pass(data, bench):
    expected = dict(trials(data, bench["smoke"]))
    _require(expected == bench["routes"], "实测路径变动")
    _require(set(expected) == set(bench["walk"]), "走测段缺失")
    limit = bench["interval_m"]
    count = data["input_buildings"]
    for name, path in expected.items():
        stats = bench["walk"][name]
        lengths = [math.dist(a, b) for a, b in zip(path, path[1:])]
        _require(abs(sum(lengths) - stats["distance_m"]) < 0.001, name + " 长度")
        _require(
            len(stats["frames_ms"]) == sum(math.ceil(d / limit) for d in lengths),
            name + " 帧数",
        )
        _require(len(stats["crossings"]) >= 3 and stats["changes"], name + " 缺跨格")
        for row in [*stats["crossings"], *stats["changes"]]:
            _require(sum(row["previous_levels"].values()) == count, name + " 切档前")
            _tier(row["levels"], count)
            _require(
                row["ms"] == stats["frames_ms"][row["frame"]]
                and len(row["sha256"]) == 64,
                name + " 首帧",
            )
    turns = bench["walk"]["turns"]["crossings"]
    _require(
        len(turns) == 6 and len({tuple(r["to_cell"]) for r in turns}) == 4, "四格折返"
    )
    _require(
        sum(all(a != b for a, b in zip(r["from_cell"], r["to_cell"])) for r in turns)
        == 4,
        "四次斜穿",
    )
    _require(len(bench["walk"]["bridge_turns"]["crossings"]) == 6, "桥头快速折返")


def _geometry(folder, review, hashes):
    for kind in ("walk", "city"):
        file = f"walk_probe_{kind}.json"
        report = _load(review / file if (review / file).is_file() else folder / file)
        _require(
            not report["partial"] and set(report["segments"]) == set(SECTIONS),
            kind + " 路段不全",
        )
        _require(
            report["model_sha256"] == _digest(folder / f"shiganshina-{kind}.blend"),
            kind + " 模型",
        )
        for key in ("navigation_sha256", "route_sha256"):
            _require(report[key] == hashes[key], kind + " " + key)
        _require(
            not report["issues"]
            and not report["horizontal"]["issues"]
            and not report["crossings"]["issues"],
            kind + " 障碍",
        )
        for name, row in report["segments"].items():
            _require(
                row["counts"]["center"] > 0 and row["horizontal"]["counts"]["rays"] > 0,
                name + " 采样",
            )
            _require(
                not row["issues"]
                and not row["horizontal"]["issues"]
                and not row["crossings"]["issues"],
                name + " 穿透",
            )
        _require(
            len(report["segments"]["inside"]["crossings"]["doors"]) == 10,
            kind + " 室内",
        )
        _require(
            len(report["segments"]["quay"]["crossings"]["stairs"]) == 24, kind + " 踏步"
        )
        _require(
            len(report["segments"]["west"]["crossings"]["walls"]) == 17,
            kind + " 门洞净距",
        )


def verify(folder, review):
    """第07批可采用压力短测。第08批要求全段实测，两批都需真实按键与双场景报告。"""
    hashes = _hashes(folder)
    data = _load(folder / "walk/city.json")
    bench = _load(review / "walk_bench.json")
    controls = _load(review / "walk_input.json")
    for record in (bench, controls):
        _require(record["status"] == "complete", "结果不完整")
        for name, digest in hashes.items():
            _require(record[name] == digest, name)
    _require(
        bench["stage"] == controls["stage"] and bench["stage"] in ("V14-07", "V14-08"),
        "批次",
    )
    _require(not bench["smoke"] or bench["stage"] == "V14-07", "全城验收缺少完整走测")
    _require(not bench["all_medium"] and not bench["views_only"], "需要混合档走测")
    expected = set(data["shots"]) | {f"room{i:02d}" for i in range(1, 11)}
    _require(len(expected) == 22 and set(bench["views"]) == expected, "22 个视点")
    events = controls["events"]
    _require(
        {"tour", "tour_stop", "tour_override", "tour_jump", "restart"} <= events.keys(),
        "导览与接管",
    )
    for name, view in bench["views"].items():
        _require(
            view["sha256"] == _digest(review / "walk-frames" / f"{name}.png"),
            name + " 截图",
        )
        _require(math.dist(events[name]["eye_m"], view["eye_m"]) < 0.02, name + " 位置")
        _tier(view["levels"], data["input_buildings"])
    _pass(data, bench)
    _geometry(folder, review, hashes)
    return hashes


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("folder", type=Path)
    parser.add_argument("review", nargs="?", type=Path)
    args = parser.parse_args()
    print("CITY_INTEGRITY", verify(args.folder, args.review or args.folder))
