"""将路线、逐栋检索和实拍帧写入可离线使用的相册。"""

import argparse
import json
from math import dist
from pathlib import Path


STILLS = (
    ("Lane", "织户长街", "沿西集街向西望。上层沿街挑出，路面靠近摊棚处留有车辙。"),
    ("Dye", "染坊晾布", "染缸、织架和原色布匹紧靠巷边，楼上住户向着对街开窗。"),
    ("Wheel", "木轮匠人家", "檐下立起一枚还没套铁箍的车轮，右手边是备料台。"),
    ("Haul", "南门运输街", "沿南门进入城区，马具和篷车排在西侧货场。"),
    ("Yard", "墙根庭院", "穿过弧墙下的支路，井台、菜圃和晾衣绳围住小院。"),
    ("Bow", "南弧转角", "路绕着墙根向北转，墙上的接缝与四层民居并排可见。"),
)
DETAILS = (
    ("Chart", "西部鸟瞰", "西侧朝内门看，运河在右上角。"),
    ("Row", "西侧住宅", "从酿造街北望。"),
    ("Fair", "西集石泉", "水池、车和摊架靠街错开。"),
    ("Stitch", "旧市交界", "扩建路与样板交接处。"),
    ("Carts", "南弧进城", "从运输街的岔口向东看。"),
)
STOPS = (
    ("south", "南门起点"),
    ("haul", "运输街"),
    ("wheel", "木轮作坊"),
    ("dye", "染坊街"),
    ("yard", "墙根后院"),
    ("homes", "西侧住宅"),
    ("inner", "返回内门"),
)


def read(path):
    return json.loads(path.read_bytes())


def atlas(folder):
    shapes = read(folder / "house_colliders.json")
    fronts = read(folder / "facades.json")["records"]
    result = {}
    for lot in read(folder / "west_lots.json"):
        key = lot["building_id"]
        f = fronts[key]["shape"]
        result[key] = [
            points(shapes[key][0]),
            f["floors"],
            f["bays"],
            round(lot["ridge_m"], 1),
            lot["road_id"],
        ]
    if len(result) != 966:
        raise ValueError("建筑轮廓不完整")
    return result


def points(path):
    return " ".join(f"{x:.2f},{192 - y:.2f}" for x, y in path)


def catalog(folder):
    frames = []
    for key, name, caption in STILLS + DETAILS:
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
    for i, (key, name) in enumerate(STOPS, 1):
        data = bench["views"][key]
        if not (folder / f"walk-frames/{key}.png").is_file():
            raise FileNotFoundError(key)
        caption = (
            f"步行时按主键盘数字 {i} 到达这里。鼠标转头，WASD 移动，按住 Shift 快走。"
        )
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
    if path != read(folder / "walk/west.json")["path"]:
        raise ValueError("测量路径与导览路径不同")
    length = sum(dist(a, b) for a, b in zip(path, path[1:]))
    return {
        "frames": frames[: len(STILLS)],
        "details": frames[len(STILLS) :],
        "walk": walking,
        "distance": round(length, 1),
    }


def generate(folder):
    data = catalog(folder)
    data["homes"] = atlas(folder)
    data["edition"] = "05"
    data["title"] = "西街与南弧"
    page = Path(__file__).with_name("page.html").read_text(encoding="utf8")
    payload = json.dumps(data, ensure_ascii=False, allow_nan=False).replace(
        "<", "\\u003c"
    )
    page = page.replace("@CATALOG@", payload)
    page = page.replace("@ROUTE@", points(read(folder / "walk/west.json")["path"]))
    page = page.replace("@LENGTH@", str(data["distance"]))
    (folder / "index.html").write_text(page, encoding="utf8")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--output", required=True, type=Path)
    generate(parser.parse_args().output)
