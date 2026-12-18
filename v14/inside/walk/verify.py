"""校核已交付的两个场景、输入事件、步行帧时和截图是否对应同一组文件。"""

import hashlib
import json
import math
from pathlib import Path
import sys


def _digest(file):
    return hashlib.sha256(file.read_bytes()).hexdigest()


def _read(file):
    return json.loads(file.read_text(encoding="utf8"))


def _require(condition, label):
    if not condition:
        raise ValueError(f"走测校核未通过 {label}")


def verify(folder, review):
    """给定步行包和复测目录，发现文件变化、流程缺失、视角漂移或实际阻隔时中断。"""
    package = folder / "walk"
    bench = _read(review / "walk_bench.json")
    controls = _read(review / "walk_input.json")
    expected = {
        "model_sha256": _digest(folder / "shiganshina-walk.blend"),
        "navigation_sha256": _digest(package / "inside.json"),
        "tour_sha256": _digest(package / "tour.py"),
        "guide_sha256": _digest(package / "guide.py"),
        "route_sha256": _digest(package / "route.py"),
        "controls_sha256": _digest(package / "controls.py"),
    }
    for result in (bench, controls):
        _require(result["status"] == "complete", "结果不完整")
        for key, digest in expected.items():
            _require(result[key] == digest, key)
    events = controls["events"]
    _require(
        not bench["smoke"]
        and set(bench["views"]) == {f"room{i:02d}" for i in range(1, 11)},
        "缺少视点或完整走测",
    )
    _require(set(bench["walk"]) == {"outbound", "return", "turns"}, "环线与折返")
    _require(
        {"tour", "tour_stop", "tour_override", "tour_jump"} <= events.keys(),
        "导览与接管",
    )
    for name, view in bench["views"].items():
        _require(
            view["sha256"] == _digest(review / "walk-frames" / (name + ".png")), name
        )
        _require(math.dist(events[name]["eye_m"], view["eye_m"]) < 0.02, name)
    for kind in ("walk", "inside"):
        result = _read(review / f"walk_probe_{kind}.json")
        _require(
            result["model_sha256"] == _digest(folder / f"shiganshina-{kind}.blend"),
            kind,
        )
        _require(result["navigation_sha256"] == expected["navigation_sha256"], kind)
        _require(result["route_sha256"] == expected["route_sha256"], kind)
        tests = result["crossings"]
        _require(
            len(tests["walls"]) == 20
            and tests["doors"].keys() == bench["views"].keys()
            and len(tests["corner"]) >= 40
            and tests["views"].keys() == bench["views"].keys()
            and not tests["issues"],
            kind,
        )
        for name, view in tests["views"].items():
            _require(
                math.dist(view["eye_m"], bench["views"][name]["eye_m"]) < 0.02, name
            )
        _require(not result["issues"] and not result["horizontal"]["issues"], kind)
        _require(result["counts"]["center"] >= 8200, kind)
    for key, times in bench["walk"].items():
        _require(len(times["crossings"]) == (6 if key == "turns" else 22), key)
    turns = bench["walk"]["turns"]["crossings"]
    cells = {tuple(entry["to_cell"]) for entry in turns}
    _require(
        cells == {(-3, 2), (-2, 2), (-3, 3), (-2, 3)}, "未经过完整的四个市场街单元"
    )
    _require(
        sum(
            all(a != b for a, b in zip(row["from_cell"], row["to_cell"]))
            for row in turns
        )
        == 4,
        "斜穿次数",
    )
    _require(bench["route_m"] == _read(package / "inside.json")["path"], "导览路线不符")
    stops = _read(package / "inside.json")["stops"]
    _require(
        bench["stops"] == stops and set(stops.values()) == set(bench["views"]),
        "十处停靠",
    )
    return expected


if __name__ == "__main__":
    folder = Path(sys.argv[1])
    review = Path(sys.argv[2]) if len(sys.argv) > 2 else folder
    print("INSIDE_INTEGRITY", verify(folder, review), flush=True)
