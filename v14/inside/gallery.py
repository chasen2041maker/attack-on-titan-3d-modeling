"""生成十间房的位置、器物及可离线点选的实拍图册。"""

import argparse
import json
import csv
from math import dist
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from west.gallery import atlas, points, read
from inside.metrics import HERO, INSPECTION


def exports(folder):
    data = read(folder / "inventory.json")
    with (folder / "props.csv").open("w", newline="", encoding="utf-8-sig") as out:
        writer = csv.writer(out)
        writer.writerow(
            [
                "资产",
                "类别",
                "名称",
                "变体",
                "位置来源",
                "房屋或部位",
                "使用次数",
                "全部位置 XYZ（米）",
            ]
        )
        for key, row in data.items():
            items = row["positions"]
            writer.writerow(
                [
                    key,
                    row["type"],
                    row.get("label", ""),
                    row["variant"],
                    row["source"],
                    " / ".join(sorted({str(x.get("host", "")) for x in items})),
                    len(items),
                    " | ".join(", ".join(f"{c:.3f}" for c in x["xyz"]) for x in items),
                ]
            )


def descriptions(folder):
    rooms = read(folder / "rooms.json")
    inventory = read(folder / "inventory.json")
    indexed = {f"room{1 + r['index']:02d}": r for r in rooms.values()}

    def labels(key):
        row = indexed[key]
        names = list(
            dict.fromkeys(inventory[it["key"]]["label"] for it in row["items"])
        )
        return key, row["title"], row["id"] + "　" + "、".join(names) + "。"

    return (
        tuple(labels(x) for x in HERO),
        tuple(labels(x) for x in INSPECTION),
        [(key, indexed[key]["title"]) for key in sorted(indexed)],
    )


def catalog(folder):
    stills, details, stops = descriptions(folder)
    frames = []
    for key, name, caption in stills + details:
        info = read(folder / f"shots/{key}.json")
        if info["key"] != key or not (folder / f"shots/{key}.png").is_file():
            raise ValueError(key)
        meta = f"{info['lens_mm']:g} mm　/　{info['width']} × {info['height']}　/　{info['seconds']:.1f} s"
        frames.append(
            dict(
                title=name,
                caption=caption,
                src=f"shots/{key}.png",
                meta=meta,
                xy=info["position_m"][:2],
            )
        )
    bench = read(folder / "walk_bench.json")
    walking = []
    for i, (key, name) in enumerate(stops, 1):
        data = bench["views"][key]
        if not (folder / f"walk-frames/{key}.png").is_file():
            raise FileNotFoundError(key)
        caption = f"步行时按主键盘数字 {i % 10} 到达这里。鼠标转头，WASD 移动，按住 Shift 快走。"
        ms = data["p50_ms"]
        walking.append(
            dict(
                title=name,
                caption=caption,
                src=f"walk-frames/{key}.png",
                meta=f"实体预览　/　1280 × 720　/　{ms:.2f} ms",
                xy=data["eye_m"][:2],
            )
        )
    path = bench["route_m"]
    if path != read(folder / "walk/inside.json")["path"]:
        raise ValueError("测量路径与导览路径不同")
    length = sum(dist(a, b) for a, b in zip(path, path[1:]))
    return {
        "frames": frames[: len(stills)],
        "details": frames[len(stills) :],
        "walk": walking,
        "distance": round(length, 1),
    }


def generate(folder):
    data = catalog(folder)
    data["homes"] = atlas(folder)
    data["edition"] = "06"
    data["title"] = "西集街十室"
    data["extra"] = (
        "主键盘 1 至 9 和 0 切换十个室内。导览沿街依次进出各家，排列顺序按街道距离。"
    )
    exports(folder)
    page = (Path(__file__).resolve().parents[1] / "west/page.html").read_text(
        encoding="utf8"
    )
    page = page.replace(
        '<a href="report.md"', '<a href="props.csv">器物清单</a><a href="report.md"'
    )
    payload = json.dumps(data, ensure_ascii=False, allow_nan=False).replace(
        "<", "\\u003c"
    )
    page = page.replace("@CATALOG@", payload)
    page = page.replace("@ROUTE@", points(read(folder / "walk/inside.json")["path"]))
    page = page.replace("@LENGTH@", str(data["distance"]))
    (folder / "index.html").write_text(page, encoding="utf8")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--output", required=True, type=Path)
    generate(parser.parse_args().output)
