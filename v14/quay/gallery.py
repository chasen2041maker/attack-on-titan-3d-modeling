"""从渲染清单和真实视口记录生成可离线打开的河岸图册。"""

import argparse
import json
from math import dist
from pathlib import Path

STILLS = (
    (
        "Cargo",
        "东岸吊机",
        "沿木栈道走近吊臂。右侧的帆布棚和转运廊给卸货的人留了遮蔽，向北望能看见水闸。",
    ),
    (
        "G2",
        "桥上望北",
        "站在原石桥桥心，对比同一机位下的两岸和闸口。切到「原位对照」后拖动分界线。",
    ),
    (
        "Across",
        "过石桥",
        "沿桥脊向东。前方大榆树和小摊之间，是走出原样板、进入东街的路口。",
    ),
    (
        "East",
        "桥东新街",
        "跨出原样板后，左边是鱼摊，右边是马车和树荫。导览会在街里折返，再沿东岸北行。",
    ),
    (
        "Return",
        "回望西码头",
        "从东岸回看，两条木船和西岸栈桥仍在原处。左侧石阶连接临河街巷。",
    ),
    (
        "Sluice",
        "墙下水闸",
        "透过抬起的闸门可以看见墙后的河湾。高处横廊供检修使用，水边的刻度标记水位。",
    ),
)
DETAILS = (
    ("Chart", "两岸鸟瞰", "上游水闸、两岸货台与原石桥的位置。图中街巷保留紧凑版地块。"),
    ("Ferry", "隔船看货栈", "从西岸船舷上方望向对岸。绿色条纹棚后方是木构转运廊。"),
    (
        "Landing",
        "台阶入口",
        "东岸两处台阶连接街道与货台。扶手之间可步行上下，吊机和货物避开了通道。",
    ),
    (
        "Basin",
        "闸下航道",
        "从河心看木闸和两端的卷扬轮。这个检查机位在水上，步行时无法抵达。",
    ),
)
STOPS = (
    ("bridge", "过石桥"),
    ("east", "东岸街口"),
    ("return", "回望西岸"),
    ("wharf", "西岸石阶"),
    ("ferry", "西码头"),
    ("cargo", "东岸货台"),
    ("sluice", "北水闸"),
)


def read(file):
    return json.loads(file.read_bytes())


def buildings(folder):
    bodies = read(folder / "house_colliders.json")
    pieces = []
    for shapes in bodies.values():
        poly = shapes[0]
        if any(46 < x < 217 and -8 < y < 196 for x, y in poly):
            pieces.append('<polygon points="' + points(poly) + '"/>')
    return "".join(pieces)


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
    if path != read(folder / "walk/quay.json")["path"]:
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
    if not (folder / "reference/G2.png").is_file():
        raise FileNotFoundError("M4")
    page = Path(__file__).with_name("page.html").read_text(encoding="utf8")
    payload = json.dumps(data, ensure_ascii=False, allow_nan=False).replace(
        "<", "\\u003c"
    )
    page = page.replace("@CATALOG@", payload).replace("@BUILDINGS@", buildings(folder))
    page = page.replace("@ROUTE@", points(read(folder / "walk/quay.json")["path"]))
    page = page.replace("@LENGTH@", str(data["distance"]))
    (folder / "index.html").write_text(page, encoding="utf8")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--output", required=True, type=Path)
    generate(parser.parse_args().output)
