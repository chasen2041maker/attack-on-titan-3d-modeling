"""单页浏览三种实拍与七段路线，兼容第七批的纯步行对照。"""

from math import dist
import sys
from pathlib import Path
import json
import argparse

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from city.views import FORMAL, REVIEW
from city.walk import route
from inside.gallery import exports
from west.gallery import read, atlas, points

CUES = [
    "G1 主街",
    "G2 石桥",
    "G3 侧巷",
    "G4 集市",
    "内门",
    "南门",
    "木轮作坊",
    "弧墙后院",
    "码头",
    "水闸",
]
TRIPS = ("m4", "gates", "quay", "west", "inside")


def stills(folder, items):
    result = []
    for key, name in items.items():
        data = read(folder / f"shots/{key}.json")
        tag = (
            "原位对照"
            if key.startswith("v12")
            else "实拍巡查"
            if data["preview"]
            else "正式渲染"
        )
        meta = f"{data['lens_mm']:g} mm　/　{data['width']} × {data['height']}　/　{data['seconds']:.1f} s"
        result.append(
            dict(
                title=name,
                caption=f"{tag}　·　{key}　·　太阳高度 {data['sun_altitude_deg']:.0f}°",
                src=f"shots/{key}.png",
                meta=meta,
                xy=data["position_m"][:2],
            )
        )
    return result


def walk(folder, medium=False):
    prefix = "medium/" if medium else ""
    data = read(folder / (prefix + "walk_bench.json"))
    rooms = sorted(read(folder / "rooms.json").values(), key=lambda r: r["index"])
    labels = CUES + [r["id"] + " " + r["title"] for r in rooms] + ["G5 高位", "G6 高位"]
    names = ["1", "2", "3", "4", "5", "6", "7", "8", "9", "0"]
    keys = names + ["Shift + " + n for n in names] + ["F7", "F8"]
    result = []
    for key, label, k in zip(route.VIEWS, labels, keys, strict=True):
        row = data["views"][key]
        path = prefix + "walk-frames/" + key + ".png"
        if not (folder / path).is_file():
            raise FileNotFoundError(path)
        mode = "全中档" if medium else "按格切换"
        tiers = row["levels"]["level_counts"]
        info = "、".join(f"{level} 档 {n} 栋" for level, n in tiers.items())
        result.append(
            dict(
                title=label,
                caption=f"按 {k} 到达。{info}。H 精、M 中、L 远。",
                src=path,
                meta=f"{mode}　/　{row['p50_ms']:.2f} ms",
                xy=row["eye_m"][:2],
            )
        )
    return result


def generate(folder):
    exports(folder)
    final = read(folder / "build_manifest.json")["stage"] == "V14-08"
    data = read(folder / "walk/city.json")
    reading = walk(folder)
    images = dict(
        homes=atlas(folder),
        edition="08" if final else "07",
        title="希干希纳全城" if final else "全城分区实测",
        frames=stills(folder, FORMAL) if final else reading,
        details=stills(folder, REVIEW) if final else walk(folder, True),
        walk=reading if final else reading[10:20],
        extra="键盘 1–9 和 0 切换户外视点，按住 Shift 加数字进入十间室内，F7 和 F8 查看高处。在目标机位按 P 跟随该区路线。",
    )
    page = (Path(__file__).resolve().parents[1] / "west/page.html").read_text(
        encoding="utf8"
    )
    if not final:
        page = (
            page.replace("正式渲染", "混合档")
            .replace("巡查图", "全中档")
            .replace("步行实测", "十间室内")
            .replace("全中档用于检查构图与衔接。", "对照画面为同机位实测。")
        )
    page = page.replace(
        '<a href="report.md"', '<a href="props.csv">器物清单</a><a href="report.md"'
    )
    lines = [data["routes"][k] for k in TRIPS]
    length = sum(dist(a, b) for line in lines for a, b in zip(line, line[1:]))
    page = page.replace("@LENGTH@", f"{length:.1f}").replace(
        "步行 " + f"{length:.1f}", "五段合计 " + f"{length:.1f}"
    )
    page = page.replace(
        '<polyline id="route" points="@ROUTE@"/>',
        '<g id="route">'
        + "".join('<polyline points="' + points(line) + '"/>' for line in lines)
        + "</g>",
    )
    page = page.replace(
        "@CATALOG@",
        json.dumps(images, ensure_ascii=False, allow_nan=False).replace("<", "\\u003c"),
    )
    (folder / "index.html").write_text(page, encoding="utf8")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--output", type=Path, required=True)
    generate(parser.parse_args().output)
