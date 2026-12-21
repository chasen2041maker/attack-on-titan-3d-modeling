"""核对新旧机位、渲染参数与原图，生成不依赖网页服务器的对照册。"""

from html import escape
from pathlib import Path
from hashlib import sha256
import json
import shutil
import sys
import numpy as np
from PIL import Image


HERE = Path(__file__).resolve().parent
LIMIT = 0.00001


def read(path):
    return json.loads(path.read_bytes())


def pixels(path):
    with Image.open(path) as picture:
        picture.load()
        content = np.asarray(picture.convert("RGB"))
        if np.std(content) < 4 or not 4 < np.mean(content) < 249:
            raise ValueError(("图像异常", path.name))
        return content


def proof(a, b, tag):
    ma = read(a.with_suffix(".json"))
    mb = read(b.with_suffix(".json"))
    delta = float(np.max(np.abs(np.subtract(ma["camera_matrix"], mb["camera_matrix"]))))
    if delta > LIMIT or not all(
        ma[k] == mb[k] for k in ("lens", "percent", "samples", "mode", "device")
    ):
        raise ValueError(("机位或渲染参数发生变化", tag, delta))
    if (
        "solar_vector" in ma
        and np.max(np.abs(np.subtract(ma["solar_vector"], mb["solar_vector"]))) > LIMIT
    ):
        raise ValueError(("太阳位置不同", tag))
    x, y = pixels(a), pixels(b)
    if x.shape != y.shape or np.array_equal(x, y):
        raise ValueError(("画幅不同或图像完全一致", tag))
    return dict(
        key=tag,
        max_abs_matrix_delta=delta,
        lens=ma["lens"],
        width=x.shape[1],
        height=x.shape[0],
        samples=ma["samples"],
        mode=ma["mode"],
        sun_vector_compared="solar_vector" in ma,
        before_sha256=sha256(a.read_bytes()).hexdigest(),
        after_sha256=sha256(b.read_bytes()).hexdigest(),
        different_pixels=int(np.any(x != y, axis=2).sum()),
    )


def collect(base, extra, folder):
    (folder / "before").mkdir(exist_ok=True)
    rows = []
    details = []
    for key, group, title, caption in read(HERE / "captions.json"):
        source = extra if (extra / "frames" / (key + ".png")).exists() else base
        new = "frames/" + key + ".png"
        old = "before/" + key + ".png"
        for suffix in (".json", ".png"):
            shutil.copyfile(
                (source / new).with_suffix(suffix), (folder / old).with_suffix(suffix)
            )
        meta = proof(folder / old, folder / new, key)
        details.append(
            dict(**meta, source="v15_reshoot" if source == extra else "v15_original")
        )
        row = dict(
            group=group, title=title, caption=caption, before=old, after=new, **meta
        )
        if key in ("Basin", "Sluice"):
            row["open"] = "frames/" + key + "Open.png"
            details.append(proof(folder / new, folder / row["open"], key + "Open"))
        rows.append(row)
    return rows, details


def facts(output):
    trees = read(output / "biomes/counts.json")
    facades = read(output / "facades.json")["street_review"]
    water = read(output / "water-city.json")
    total = sum(d["samples"] for d in water["closed_rays"])
    assert (
        total == sum(d["hits"] for d in water["closed_rays"])
        and not water["open_passage"]["hits"]
    )
    for mode in ("city", "walk"):
        check = read(output / f"check-{mode}.json")
        assert (
            check["buildings"] == 966
            and check["landscape"]["land_use"]["outside_forbidden_count"] == 0
        )
        assert trees["measured"][mode]["near_l3"] == 0

    def change(record, key):
        return f"{record['before'][key]} → {record['after'][key]}"

    records = [
        (
            "墙外农用物件",
            change(trees, "outside_count"),
            "按实际实例坐标复核，含农舍、作物和篱笆",
        ),
        (
            "主街正面装饰斜撑",
            change(facades, "avenue_face_braces"),
            "统计 62 栋正立面，不含山墙与侧墙",
        ),
        ("展示型店面", change(facades, "display"), "现占全城 966 栋的 25.1%"),
        (
            "闭闸射线命中率",
            "100%",
            "北侧五个方向，共 " + format(total, ",") + " 条射线",
        ),
    ]
    return "".join(
        f"<div>{name}<span>{s}</span><small>{note}</small></div>"
        for name, s, note in records
    )


def pairs(folder, rows):
    template = (HERE / "pairs.html").read_text(encoding="utf8")
    content = []
    for row in rows:
        header = (
            f"<h2>{escape(row['title'])}<i>{row['key']}　·　{row['lens']:g} mm</i></h2>"
        )
        a, b = row["before"], row["after"]
        body = f'<div><a href="{a}"><img loading="lazy" src="{a}" alt="改前">改前 · V15</a><a href="{b}"><img loading="lazy" src="{b}" alt="改后">改后 · V15.1</a></div>'
        content.append(
            f'<section id="{row["key"]}">{header}{body}<p>{escape(row["caption"])}</p></section>'
        )
    (folder / "pairs.html").write_text(
        template.replace("@@PAIRS@@", "".join(content)), encoding="utf8"
    )


def publish(base, extra, folder):
    rows, details = collect(base, extra, folder)
    data = dict(group_count=len(rows), checks=details, matched=True)
    (folder / "comparison.json").write_text(
        json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf8"
    )
    content = json.dumps(rows, ensure_ascii=False).replace("<", r"\u003c")
    html = (HERE / "page.html").read_text(encoding="utf8")
    for tag, text in (
        ("CSS", (HERE / "page.css").read_text(encoding="utf8")),
        ("JS", (HERE / "page.js").read_text(encoding="utf8")),
        ("ROWS", content),
        ("DATA", facts(folder)),
    ):
        if html.count("@@" + tag + "@@") != 1:
            raise ValueError(tag)
        html = html.replace("@@" + tag + "@@", text)
    pairs(folder, rows)
    (folder / "index.html").write_text(html, encoding="utf8")
    print(
        "PAIRED",
        len(rows),
        len(details),
        max(x["max_abs_matrix_delta"] for x in details),
    )


if __name__ == "__main__":
    publish(*map(Path, sys.argv[1:]))
