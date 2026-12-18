"""从晨、昏两组黄金镜头制作同机位图集和原尺寸材质观察板。"""

import json
from math import isfinite
from pathlib import Path
import sys

HERE = Path(__file__).resolve().parent
SHOT_SIZE = [1920, 1080]
BOARD_SIZE = [2560, 1620]
PATCH_SIZE = [392, 374]
PRESETS = ("morning", "evening")
CAMERA_EPSILON = 1e-5
# 每组裁剪均取自原图左上角开始计量的同一矩形，晨昏不移动取样框。
SHOTS = (
    (
        "G1",
        "主街望内门",
        "看店铺外挑的木梁、窗扇投影和街尽头的城门。",
        "灰泥与木梁",
        256,
        84,
    ),
    (
        "G2",
        "石桥望码头",
        "沿码头边缘看水位线、船舷倒影与河面的碎光。",
        "船板与水面",
        910,
        412,
    ),
    ("G3", "小巷与后院", "对照窗框、玻璃和檐下的暗部细节。", "木窗与玻璃", 46, 492),
    (
        "G4",
        "广场与集市",
        "从井沿往下看石材接缝、井台和广场铺地。",
        "井石与铺地",
        712,
        698,
    ),
    (
        "G5",
        "屋顶望主墙",
        "检查陶瓦的明暗变化、烟囱和远处墙面的雨痕。",
        "陶瓦与屋脊",
        1528,
        706,
    ),
    (
        "G6",
        "街区斜俯视",
        "沿屋脊向北看内门，比较街屋、墙体与远景的层次。",
        "城墙与街屋",
        490,
        128,
    ),
)
SWATCHES = (
    ("Plaster", "灰泥"),
    ("RoughWood", "粗木"),
    ("FineWood", "细木"),
    ("Stone", "岩石"),
    ("Cobble", "铺路石"),
    ("Linen", "亚麻"),
)
SUPPLEMENT = (
    "Garrison",
    "双玫瑰",
    "内门上方的驻屯兵团徽章。切换晨昏，观察浮雕花瓣和盾牌边缘的明暗变化。",
)


def _record(folder, preset, key):
    stem = f"{preset}_{key}"
    image = folder / (stem + ".png")
    if not image.is_file() or not image.stat().st_size:
        raise FileNotFoundError(image)
    record = json.loads((folder / (stem + ".json")).read_text(encoding="utf8"))
    if record.get("preset", preset) != preset or record.get("camera", key) != key:
        raise ValueError(f"{stem} 光照或机位标记不符")
    if record.get("resolution", SHOT_SIZE) != SHOT_SIZE:
        raise ValueError(f"{stem} 分辨率应为 1920 × 1080")
    data = {"file": image.name}
    for name in ("lens_mm", "seconds", "samples", "threshold"):
        number = record[name]
        if type(number) not in (int, float) or not isfinite(number) or number <= 0:
            raise ValueError(f"{stem} {name} 缺失或无效")
        data[name] = number
    matrix = record.get("matrix_world")
    if matrix is None:
        return data, ()
    if len(matrix) != 4 or any(len(row) != 4 for row in matrix):
        raise ValueError(f"{stem} 相机矩阵无效")
    return data, tuple(value for row in matrix for value in row)


def _pair(folder, key, title, note, **details):
    row = dict(key=key, title=title, note=note, **details)
    views = []
    for preset in PRESETS:
        row[preset], matrix = _record(folder, preset, key)
        views.append((row[preset]["lens_mm"], *matrix))
    if len(views[0]) != len(views[1]) or not all(
        abs(a - b) <= CAMERA_EPSILON for a, b in zip(*views)
    ):
        raise ValueError(f"{key} 晨昏两张图的机位或焦距有变化")
    return row


def _shots(folder):
    items = []
    width, height = PATCH_SIZE
    for key, title, note, material, x, y in SHOTS:
        if min(x, y) < 0 or x + width > SHOT_SIZE[0] or y + height > SHOT_SIZE[1]:
            raise ValueError(f"{key} 材质观察框超出图像")
        items.append(_pair(folder, key, title, note, material=material, x=x, y=y))
    return items


def _write(folder, template, name, data):
    body = (HERE / template).read_text(encoding="utf8")
    encoded = json.dumps(data, ensure_ascii=False, allow_nan=False).replace(
        "<", r"\u003c"
    )
    html = body.replace("@@DATA@@", encoded)
    (folder / name).write_text(html, encoding="utf8", newline="\n")


def _board(folder, data):
    from playwright.sync_api import sync_playwright

    _write(folder, "day_materials.html", "materials.html", data)
    width, height = BOARD_SIZE
    with sync_playwright() as pw:
        browser = pw.chromium.launch(headless=True)
        try:
            page = browser.new_page(
                viewport=dict(width=width, height=height),
                offline=True,
                device_scale_factor=1,
            )
            errors = []
            page.on("pageerror", lambda exc: errors.append(str(exc)))
            page.goto((folder / "materials.html").as_uri(), wait_until="load")
            page.evaluate("document.fonts.ready")
            images = page.evaluate(
                """async () => Promise.all(Array.from(document.images, async img => {
                    await img.decode()
                    return [img.naturalWidth, img.naturalHeight]
                }))"""
            )
            n = len(PRESETS) * len(SHOTS)
            if (
                errors
                or len(images) != n + len(SWATCHES)
                or images[:n] != [SHOT_SIZE] * n
            ):
                raise ValueError(f"材质板图像数量、尺寸或脚本异常 {images} {errors}")
            extent = page.evaluate(
                "[document.documentElement.scrollWidth,document.documentElement.scrollHeight]"
            )
            if extent != BOARD_SIZE:
                raise ValueError(f"材质板排版超出边界 {extent}")
            page.screenshot(path=str(folder / "materials.png"))
        finally:
            browser.close()


def make(folder):
    """材质板保留六组黄金镜头，图集另收录门徽特写。机位或资源不符时中止。"""
    folder = Path(folder).resolve(strict=True)
    if "第十二版" in folder.parts or folder.is_relative_to(HERE.parents[3]):
        raise ValueError("请在独立的 M3 输出目录生成审阅页")
    shots = _shots(folder)
    extra = _pair(folder, *SUPPLEMENT, label="特写")
    _board(folder, dict(shots=shots, patches=PATCH_SIZE, swatches=SWATCHES))
    _write(folder, "day_gallery.html", "index.html", dict(shots=[*shots, extra]))


if __name__ == "__main__":
    make(sys.argv[1])
