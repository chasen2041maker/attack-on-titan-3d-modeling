"""M2 离线审阅。只读取本次构建数据，保留原片，另外生成标注页。"""

from collections import Counter
import csv
from html import escape
import json
from pathlib import Path
import sys


HERE = Path(__file__).resolve().parent
NOTES = {
    "G1": "从 1.65 米眼高往北看，近处是沿街木构和拱门，远处是 50 米主墙与内门。",
    "G2": "桥心向北。西岸的两组阶梯接到低处的栈道，三艘货船停在河道两侧。",
    "G3": "两排窗台和托木向巷口延伸。沿街沟槽留出排水位置。",
    "G4": "石井两侧留出通行空间，北侧带拱窗的行会会馆为布局推断。",
    "G5": "15 米高的机位越过坡屋顶。用屋脊与烟囱对照远处主墙的体量。",
    "G6": "从样板南侧约 120 米高处透视取景。东岸地块进深不足，保留临河牵道。",
    "Measure": "同框观察 1.70 米成人、15 米巨人比例尺和 50 米主墙。人台仅在量测图里显示。",
}


def _read(folder, name):
    return json.loads((folder / (name + ".json")).read_text(encoding="utf8"))


def _template(name):
    return (HERE / (name + ".html")).read_text(encoding="utf8")


def _write(out, name, text):
    if "@@" in text:
        raise ValueError(f"{name} 仍有待填数据")
    (out / (name + ".html")).write_text(text, encoding="utf8", newline="\n")


def make_scale(folder):
    from playwright.sync_api import sync_playwright

    _write(folder, "scale", _template("block_scale"))
    with sync_playwright() as pw:
        browser = pw.chromium.launch(headless=True)
        try:
            page = browser.new_page(
                viewport=dict(width=1920, height=1080), offline=True
            )
            page.goto((folder / "scale.html").as_uri(), wait_until="load")
            size = page.locator("img").evaluate(
                "async img=>{await img.decode();return [img.naturalWidth,img.naturalHeight]}"
            )
            if size != [1920, 1080]:
                raise ValueError("量测原片分辨率不符")
            page.evaluate("document.fonts.ready")
            page.screenshot(path=str(folder / "scale.png"))
        finally:
            browser.close()


def make_map(out, milestone="M2"):
    lots = _read(out, "lots")
    spec = _read(out, "spec")
    view = {key: spec[key] for key in ("streets", "district", "sample_block")}
    view["golden"] = {"golden": spec["golden"]["golden"]}
    data = json.dumps(
        dict(lots=lots, spec=view), ensure_ascii=False, allow_nan=False
    ).replace("<", r"\u003c")
    template = _template("parcel_map")
    if milestone in {"M3", "M4"}:
        template = template.replace("第十三版 M2", f"第十三版 {milestone}").replace(
            "·　M2", f"·　{milestone}"
        )
        template = template.replace("白模面数", "精模面数").replace(
            "白模布局与尺度", "材质与光照" if milestone == "M3" else "街区生活与布景"
        )
    if milestone == "M4":
        template = template.replace('href="index.html"', 'href="../对比/compare.html"')
    _write(out, "map", template.replace("@@DATA@@", data))
    with (out / "lots.csv").open("w", encoding="utf-8-sig", newline="") as f:
        writer = csv.writer(f)
        writer.writerow(
            [
                "地块",
                "建筑",
                "排号",
                "道路",
                "类型",
                "面宽 m",
                "进深 m",
                "层数",
                "屋脊 m",
                "最高点 m",
                "门前 X",
                "门前 Y",
                "立面签名",
            ]
        )
        for lot in lots:
            writer.writerow(
                [
                    lot[k]
                    for k in (
                        "lot_id",
                        "building_id",
                        "row_id",
                        "road_id",
                        "archetype",
                        "frontage_m",
                        "depth_m",
                        "floors",
                        "ridge_m",
                        "height_m",
                    )
                ]
                + [round(x, 4) for x in lot["front_center_m"][:2]]
                + [lot["facade_signature"]]
            )


def _buttons(out, bench):
    rows = []
    cameras = {c["id"]: c for c in _read(out, "spec")["golden"]["golden"]}
    for key, note in NOTES.items():
        info = bench["renders"][key]
        if info["status"] == "not_measured":
            raise ValueError("缺少 " + key)
        if key in cameras:
            spec = cameras[key]
            diff = max(
                abs(v - w)
                for a, b in zip(info["matrix_world"], spec["matrix_world"])
                for v, w in zip(a, b)
            )
            if diff > 0.0001 or info["lens_mm"] != spec["lens_mm"]:
                raise ValueError("出图机位不符 " + key)
            title = escape(key + "　" + spec["display_name_zh"])
            png = key + ".png"
        else:
            title = "07　墙高量测"
            png = "scale.png"
        subtitle = f"{info['lens_mm']:g} mm　{info['seconds']:.1f} 秒"
        rows.append(
            f'<button class="shot" data-note="{escape(note)}"><img src="{png}" alt="{title}"><span><strong>{title}</strong><small>{subtitle}</small></span></button>'
        )
    return "\n".join(rows)


def gallery(out):
    # 复用 M1 的离线缩放组件和快捷键，主内容独立渲染。
    frame = _template("facade_review")
    head, rest = frame.split("<main>", 1)
    tail = rest.split("</main>", 1)[1]
    head = head.replace("药剂铺　|　第十三版 M1", "内门街区　|　第十三版 M2")
    bench = _read(out, "bench")
    stats = _read(out, "build_manifest")["statistics"]
    content = _template("block_gallery")
    for key, value in {
        "N": stats["buildings"],
        "ROWS": stats["rows"],
        "FPS": round(bench["walk"]["fps"], 2),
        "MS": round(bench["walk"]["max_crossing_ms"], 2),
        "SHOTS": _buttons(out, bench),
    }.items():
        content = content.replace("@@" + key + "@@", str(value))
    _write(out, "index", head + content + tail)


def survey(lots):
    """按白模开间重新取数，统计临街门扇、矩形窗芯和各层净模数。"""
    from aotgen.building.fronts import StudyMesh, ground, upper

    counts = Counter()
    for lot in lots:
        design = lot["design"]
        mesh = StudyMesh(lot["seed"])
        z = 0
        for level, height in enumerate(design["levels"]):
            counts[("floor", "", height)] += 1
            if level:
                upper(mesh, lot, design, level, z, height, level * design["extension"])
            else:
                ground(mesh, lot, design)
            z += height
        for kind, width, height in mesh.openings:
            counts[(kind, round(width, 4), height)] += 1
    return counts


def dimensions(out):
    counts = survey(_read(out, "lots"))
    with (out / "dimensions.csv").open("w", encoding="utf-8-sig", newline="") as f:
        writer = csv.writer(f)
        writer.writerow(["临街构件", "宽 m", "高 m", "数量"])
        labels = dict(floor="层高", door="入口", window="窗芯", display="橱窗")
        for (kind, width, height), n in sorted(counts.items()):
            writer.writerow([labels[kind], width, height, n])


def make(out):
    make_scale(out)
    make_map(out)
    dimensions(out)
    gallery(out)


if __name__ == "__main__":
    make(Path(sys.argv[1]).resolve(strict=True))
