"""计时只覆盖步行版，精模离线与实时测试分开执行。"""

import argparse
import hashlib
import json
import sys
import statistics
from pathlib import Path


sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "v14"))
from city.walk import run as city

HERE = Path(__file__).resolve().parent

EXTERIOR = {"Tree", "Mill", "Farm", "Vale", "Oaks"}


def verify(folder):
    data = json.loads((folder / "walk_bench.json").read_bytes())
    shots = json.loads((folder / "walk_input.json").read_bytes())
    hashes = {
        hashlib.sha256((folder / "walk" / p).read_bytes()).hexdigest()
        for p in (
            "guide.py",
            "tour.py",
            "controls.py",
            "route.py",
            "switch.py",
            "city.json",
        )
    }
    if any(d["stage"] != "V15" or d["status"] != "complete" for d in (data, shots)):
        raise ValueError("未完成")
    if data["smoke"] or data["all_medium"] or data["views_only"] or data["segments"]:
        raise ValueError("只完成部分测试")
    if hashes != {
        data[k + "_sha256"]
        for k in ["guide", "tour", "controls", "route", "switch", "navigation"]
    }:
        raise ValueError("脚本已变更")
    if (
        hashlib.sha256((folder / "shiganshina-walk.blend").read_bytes()).hexdigest()
        != data["model_sha256"]
    ):
        raise ValueError("测量工程不相符")
    if not EXTERIOR <= set(shots["events"]) or not EXTERIOR <= set(data["views"]):
        raise ValueError("缺少新视点")
    base = json.loads((folder / "walk/city.json").read_bytes())["routes"]
    base.update(json.loads((folder / "walk/exterior.json").read_bytes())["routes"])
    back = {
        name + "_return": points[::-1]
        for name, points in base.items()
        if not name.endswith("turns")
    }
    if data["routes"] != base | back or set(data["walk"]) != set(data["routes"]):
        raise ValueError("基准丢失路线")
    for key, value in data["views"].items():
        times = value["frames_ms"]
        if len(times) != 13 or value["p50_ms"] != statistics.median(times):
            raise ValueError(("静态数据不符", key))
    for name, info in data["walk"].items():
        frames = info["frames_ms"]
        if abs(info["fps"] - len(frames) * 1000 / sum(frames)) > 0.001:
            raise ValueError(("速度记录有误", name))
        if not info["crossings"] or any(
            row["ms"] != frames[row["frame"]] or row["levels"]["visible"] != 966
            for row in info["crossings"] + info["changes"]
        ):
            raise ValueError(("漏帧或楼号错误", name))
    print(
        "VERIFIED",
        len(data["views"]),
        len(data["walk"]),
        sum(len(m["frames_ms"]) for m in data["walk"].values()),
    )


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("blender", type=Path)
    parser.add_argument("folder", type=Path)
    parser.add_argument("--smoke", action="store_true")
    parser.add_argument("--verify", action="store_true")
    parser.add_argument("--input", action="store_true")
    args = parser.parse_args()
    if args.verify:
        verify(args.folder)
        return
    dest = args.folder / "sample" if args.smoke or args.input else args.folder
    city.run_input(args.blender, args.folder, dest)
    if not args.input:
        city.HERE = HERE
        city.run(args.blender, args.folder, dest, ["--smoke"] if args.smoke else [])
    if not args.input and not args.smoke:
        verify(dest)


if __name__ == "__main__":
    main()
