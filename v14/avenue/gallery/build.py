"""把本批门区实景、平面和步行指南合成为可在 file:// 下直接打开的页面。"""

import argparse
import json
import math
import struct
from pathlib import Path
from urllib.parse import quote


BASE = Path(__file__).resolve().parent
ARTILLERY = (
    "参考读者对漫画第 1 卷和动画第 1 话的解读，内门用纵轨，南门用横轨。"
    "两处各设两门炮，数量和位置为画面推断。可在 WallArtillery 下分别关闭两组炮位。"
)
# 标题按取景方向命名。相机位置和画面参数只读取本次渲染输出。
SHOTS = {
    "Cannon": ("内门纵轨炮", ARTILLERY, "north"),
    "SouthBattery": ("南门横轨炮", ARTILLERY, "south"),
    "Inside": ("主街向北", "从主街南段向内门看，沿街观察两侧的木构立面。", "street"),
    "Rampart": ("墙头望主街", "从内门墙顶俯瞰主街。" + ARTILLERY, "north"),
    "South": ("南门正面", "站在城内向南看，主街在前方穿过弧墙。", "south"),
    "North": ("玛利亚内门", "从城内向北看，穿过这道门即可进入玛利亚墙内。", "north"),
    "Rose": ("南门双玫瑰", "抬高机位，近看南门上方的驻屯兵团纹章。", "south"),
    "Reverse": ("门外回望", "从南门以外向北看，穿过门洞回望城内。", "south"),
    "WestJoint": ("西侧接墙", "从空中看西侧弧墙与玛利亚主墙的接缝。", "city"),
    "EastJoint": ("东侧接墙", "从空中看东侧弧墙与玛利亚主墙的接缝。", "city"),
    "Passage": ("内门南望", "在内门的门洞附近向南望，沿主街走向南门。", "north"),
    "Outside": ("南门外侧", "从墙外的原野向北看南门。", "south"),
    "Roofline": ("主街俯瞰", "由南向北俯瞰屋脊与两门之间的主街。", "street"),
    "Overview": ("全区鸟瞰", "从城市以南俯瞰主墙、弧墙与两门的位置。", "city"),
    "G1": ("主街原机位", "在原样板的 G1 机位朝北看。", "street"),
}
WALK = {
    "inner": "内门出发",
    "avenue": "南向主街",
    "south": "南门",
    "return": "外门回望",
    "rose": "内门双玫瑰",
    "outer": "外门双玫瑰",
    "cannons": "内门炮",
    "south_cannons": "外门炮",
}
RESOURCES = {
    "report.md": "审阅报告",
    "shiganshina-avenue.blend": "精模工程",
    "shiganshina-walk.blend": "步行工程",
    "plan.json": "街区平面",
    "gates-walk.json": "城门实测",
    "walk/avenue.json": "步行路线",
}


def _read(path):
    return json.loads(path.read_text(encoding="utf-8-sig"))


def _measure(image):
    with image.open("rb") as stream:
        chunk = stream.read(24)
        if chunk[:8] != b"\x89PNG\r\n\x1a\n" or chunk[12:16] != b"IHDR":
            raise ValueError(f"无效 PNG 文件 {image}")
        return struct.unpack(">II", chunk[16:])


def _camera(image):
    key = image.stem
    info = image.with_suffix(".json")
    data = _read(info) if info.is_file() else {}
    width, height = _measure(image)
    if data.get("key", key) != key or (
        data.get("width", width),
        data.get("height", height),
    ) != (width, height):
        raise ValueError(f"机位或尺寸与图片不符 {info}")
    title, note, zone = SHOTS.get(key, (key, "", "city"))
    camera = {
        name: data.get(name)
        for name in (
            "position_m",
            "target_m",
            "lens_mm",
            "seconds",
            "samples",
            "threshold",
            "engine",
            "device",
            "sun_altitude_deg",
            "sun_azimuth_deg",
            "preview",
        )
    }
    if not camera["target_m"] and camera["position_m"] and data.get("matrix_world"):
        camera["target_m"] = [
            p - row[2] for p, row in zip(camera["position_m"], data["matrix_world"])
        ]
    return dict(
        **camera,
        key=key,
        title=title,
        note=note,
        zone=zone,
        width=width,
        height=height,
        source="shots/" + quote(image.name),
        meta="shots/" + quote(info.name) if info.is_file() else None,
    )


def _points(points):
    return " ".join(f"{x:.2f},{-y:.2f}" for x, y in points)


def _district(plan, gates):
    """采用上北下南的米制投影，主墙用沿内门的切线简示。"""
    roads = plan["roads"]
    spine = [r for r in roads if r["id"] in ("gate_north", "gate_road", "gate_south")]
    north = max(y for r in spine for _, y in r["points_m"])
    south = min(y for r in spine for _, y in r["points_m"])
    radius = north - south
    section = [x for x, _, _ in gates["joints"][0]["section_m"]]
    thickness = max(section) - min(section)
    parts = [
        f'<path class="district" stroke-width="{thickness:.2f}" d="M{-radius} {-north}H{radius}A{radius} {radius} 0 0 1 {-radius} {-north}Z"/>'
    ]
    for road in roads:
        points = _points(road["points_m"])
        parts.append(
            f'<polyline class="road" stroke-width="{float(road["width_m"])}" points="{points}"/>'
        )
    for outline in plan["outlines"].values():
        parts.append(f'<polygon class="house" points="{_points(outline["body_m"])}"/>')
    for y, name in ((north, "Inner"), (south, "South")):
        half = gates[name + "_clear_width_m"] / 2
        parts.append(
            f'<path class="opening" stroke-width="{thickness + 2:.2f}" d="M{-half} {-y}h{half * 2}"/>'
        )
    for road in spine:
        parts.append(
            f'<polyline class="spine" stroke-width="{float(road["width_m"])}" points="{_points(road["points_m"])}"/>'
        )
    return "".join(parts)


def _data(output, plan, gates):
    photos = sorted((output / "shots").glob("*.png"), key=lambda p: p.name)
    images = {photo.stem: _camera(photo) for photo in photos}
    names = [key for key in SHOTS if key in images] + [
        key for key in images if key not in SHOTS
    ]
    files = [
        {"path": path, "name": title}
        for path, title in RESOURCES.items()
        if (output / path).is_file()
    ]
    walk = []
    for i, (name, label) in enumerate(WALK.items(), 1):
        frame = f"walk-frames/{name}.png"
        walk.append(
            {
                "number": i,
                "name": label,
                "frame": frame if (output / frame).is_file() else None,
            }
        )
    while len(walk) > 6 and not walk[-1]["frame"]:
        walk.pop()
    width = next(r["width_m"] for r in plan["roads"] if r["id"] == "gate_road")
    route = output / "walk/avenue.json"
    length = None
    if route.is_file():
        points = _read(route)["path"]
        length = round(sum(math.dist(a, b) for a, b in zip(points, points[1:])), 1)
    return dict(
        shots=[images[name] for name in names],
        files=files,
        walk=walk,
        width=width,
        length=length,
        height=gates["height_m"],
    )


def build(output):
    """使用成品目录下的本地文件生成 index.html。缺失平面、门数据或损坏的机位会报错。"""
    plan, gates = _read(output / "plan.json"), _read(output / "gates-walk.json")
    data = _data(output, plan, gates)
    html = (BASE / "page.html").read_text(encoding="utf8")
    for key, value in {
        "STYLE": (BASE / "page.css").read_text(encoding="utf8"),
        "MAP": _district(plan, gates),
        "CODE": (BASE / "page.js").read_text(encoding="utf8"),
        "DATA": json.dumps(data, ensure_ascii=False, allow_nan=False).replace(
            "<", r"\u003c"
        ),
    }.items():
        html = html.replace("__" + key + "__", value)
    path = output / "index.html"
    path.write_text(html, encoding="utf8")
    print(
        path,
        len(data["shots"]),
        "shots",
        sum(bool(row["frame"]) for row in data["walk"]),
        "walk frames",
    )


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--output", type=Path, required=True)
    build(cli.parse_args().output.resolve())
