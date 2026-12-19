"""将实拍参数、路线和建筑轮廓嵌入静态图册，文件协议下无需网络。"""

from pathlib import Path
import json
import sys
import struct

HERE = Path(__file__).resolve().parent
PLATES = [
    ("Tree", "丘上老栎", "F1", "野花沿着北坡向上，一棵老栎在山脊上舒展开来。"),
    ("Oaks", "树下望城", "F5", "沿北坡走到老栎树下，转身向南望向玛利亚主墙。"),
    ("Mill", "风过磨坊", "F2", "北门外向西，沿田埂的小路走向风磨坊。"),
    ("Bird", "山野与城", "", "从西北方俯看田地、主墙和向南突出的希干希纳。"),
    ("Highland", "山脊回望", "", "越过山脊，从老栎的另一侧看城墙怎样切开地平线。"),
    ("Crest", "蓝天下的树冠", "", "把视线压到草梢附近，沿坡面仰望枝叶。"),
    ("Harvest", "麦田边缘", "", "从北面看磨坊，近处的麦穗在低角度阳光下发亮。"),
    ("MillClose", "风车翼下", "", "靠近磨坊，观察木构支架和风车翼的连接。"),
    ("Farm", "打谷场", "F4", "通往磨坊的小路到这里结束，院落向田野敞开。"),
    ("Dawn", "晨雾下的农家", "", "从主墙西边俯看北面的田垄和农庄。"),
    ("Vale", "回望南门", "F3", "走出外门再回头，顺着远征道望回城门。"),
    ("LongRoad", "南方远征道", "", "沿着向北的长路，远看外门与两翼弧墙。"),
    ("G1", "主街", "1", "回到城里，在行人的高度沿主街辨认木构立面。"),
    ("G2", "桥上", "2", "主街以东，过桥便能顺着运河寻找码头。"),
    ("Rose", "驻屯兵团", "", "近看城墙上的双玫瑰徽记。"),
    ("Evening", "薄暮", "", "夕照下，沿街立面与屋檐的阴影逐渐连成一片。"),
    ("City", "希干希纳全景", "", "南北门连成一条穿城路线，两侧分布着 966 栋建筑。"),
]


def read(folder, name):
    return json.loads((folder / (name + ".json")).read_bytes())


def plate(folder, spec):
    name, title, key, caption = spec
    meta = read(folder, "frames/" + name)
    with (folder / "frames" / (name + ".png")).open("rb") as file:
        header = file.read(24)
    if header[:8] != b"\x89PNG\r\n\x1a\n" or meta["name"] != name:
        raise ValueError(name)
    width, height = struct.unpack(">II", header[16:])
    if (width, height) != {"final": (1920, 1080), "review": (1440, 810)}[meta["mode"]]:
        raise ValueError(("分辨率异常", name, width, height))
    x, y, z = (round(row[3], 1) for row in meta["camera_matrix"][:3])
    return dict(
        name=name,
        title=title,
        key=key,
        caption=caption,
        x=x,
        y=y,
        z=z,
        lens=round(meta["lens"], 1),
        width=width,
        height=height,
        samples=meta["samples"],
        source=meta["mode"],
    )


def points(coords):
    return " ".join(f"{x:.1f},{-y:.1f}" for x, y in coords)


def routes(folder):
    plan = read(folder, "plan")
    field = read(folder, "walk/exterior")
    city = read(folder, "walk/city")
    bodies = " ".join(
        "M" + points(item["body_m"]) + "Z" for item in plan["outlines"].values()
    )
    roads = " ".join("M" + points(road["points_m"]) for road in plan["roads"])
    paths = "".join(
        f'<polyline id="{k}" points="{points(v)}"/>' for k, v in field["routes"].items()
    )
    return f'<path class="body" d="{bodies}"/><path class="alleys" d="{roads}"/><polyline id="gates" points="{points(city["routes"]["gates"])}"/>{paths}'


def publish(folder, partial=False):
    entries = [
        plate(folder, row)
        for row in PLATES
        if not partial or (folder / "frames" / (row[0] + ".json")).is_file()
    ]
    for item in entries:
        item["walking"] = (folder / "walk-frames" / (item["name"] + ".png")).is_file()
    if not entries:
        raise ValueError("缺少渲染图")
    template = (HERE / "album.html").read_text(encoding="utf8")
    output = template.replace(
        "__PLATES__", json.dumps(entries, ensure_ascii=False).replace("<", r"\u003c")
    ).replace("__ROUTES__", routes(folder))
    (folder / "index.html").write_text(output, encoding="utf8")
    print("ALBUM", len(entries))


if __name__ == "__main__":
    publish(Path(sys.argv[1]), "--partial" in sys.argv[2:])
