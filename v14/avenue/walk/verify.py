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
        "navigation_sha256": _digest(package / "avenue.json"),
        "route_sha256": _digest(package / "route.py"),
        "controls_sha256": _digest(package / "controls.py"),
    }
    for result in (bench, controls):
        _require(result["status"] == "complete", "结果不完整")
        for key, digest in expected.items():
            _require(result[key] == digest, key)
    events = controls["events"]
    _require(not bench["smoke"] and len(bench["views"]) == 8, "缺少视点或完整走测")
    for name, view in bench["views"].items():
        _require(
            view["sha256"] == _digest(review / "walk-frames" / (name + ".png")), name
        )
        _require(math.dist(events[name]["eye_m"], view["eye_m"]) < 0.02, name)
    for kind in ("walk", "avenue"):
        result = _read(review / f"walk_probe_{kind}.json")
        _require(
            result["model_sha256"] == _digest(folder / f"shiganshina-{kind}.blend"),
            kind,
        )
        _require(result["navigation_sha256"] == expected["navigation_sha256"], kind)
        _require(not result["issues"] and not result["horizontal"]["issues"], kind)
        _require(result["counts"]["center"] == 3981, kind)
    for key, times in bench["walk"].items():
        _require(len(times["crossings"]) == (6 if key == "turns" else 8), key)
    return expected


if __name__ == "__main__":
    folder = Path(sys.argv[1])
    review = Path(sys.argv[2]) if len(sys.argv) > 2 else folder
    print("AVENUE_INTEGRITY", verify(folder, review), flush=True)
