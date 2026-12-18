"""第十三版单机步行工具。此入口只负责组装运行时文件。"""

import json
from pathlib import Path
import shutil


REFERENCES = {}
DAY_MODES = ("M3", "M4")
EVENING = "Start-Walk-Evening.cmd"


def _init_file(source, milestone):
    labels = {}
    if milestone == "M4":
        spec = source.parents[2] / "spec/cameras/golden.json"
        rows = json.loads(spec.read_text(encoding="utf8"))["references"]
        for row in rows:
            key = row["id"]
            short = row["display_name_zh"].split(None, 1)[-1]
            labels[key] = key.rsplit("_", 1)[-1] + "  ·  " + " ".join(short.split())
        if not labels or len(rows) != len(labels):
            raise ValueError("旧机位清单为空或编号冲突")
    return '"""街区步行工具。"""\n' + f"REFERENCES = {labels!r}\n"


def _guide(body, milestone):
    intro = (
        "\n## 晨间与傍晚\n\n`Start-Walk.cmd` 打开晨间工程，"
        f"`{EVENING}` 打开傍晚工程。两个预设共用相同资产。"
        "默认实体模式便于行走，两份文件的实体颜色相同。停步后可用 Z 选渲染检查灯光。"
        "F12 渲染当前选定的相机，含雾和调色。步行不会移动相机。"
    )
    if milestone == "M3":
        return (
            body + intro + "直接打开包内 `index.html` 可在同一机位拖动对照晨昏成图。\n"
        )
    return (
        body.replace("六个取景位置", "六个取景位置和双玫瑰特写")
        + intro
        + "\n\n## 五个旧机位\n\n退出步行，点击视口顶栏的“旧机位”，选编号 10、20、14、23 或 33。"
        "这些相机拍摄的是新街区，画幅沿用旧版设定。点击主街等按钮可切回自由视角。"
        "顶栏空间不足时可在 3D 视口按 N，打开“街区”面板。\n\n"
        "[拖动对比同一机位的新旧照片](../../对比/compare.html) · "
        "[浏览测速报告](../bench.md) · [街区地图](../map.html) · [交付与 UE 样品说明](../M4.md)\n"
    )


def export_runtime(out, milestone="M2"):
    """按街区版本复制独立漫游工具，缺导航或使用未知版本时停止。"""
    source = Path(__file__).resolve().parent
    out = Path(out).resolve(strict=True)
    if (
        milestone not in ("M2", *DAY_MODES)
        or "第十二版" in out.parts
        or not (out / "navigation.json").is_file()
    ):
        raise ValueError("需要街区导航和独立的交付目录")
    target = out / "walk"
    target.mkdir(exist_ok=True)
    for name in (
        "__init__.py",
        "navigation.py",
        "route.py",
        "controls.py",
        "start.py",
        "README.md",
    ):
        if name == "__init__.py":
            (target / name).write_text(_init_file(source, milestone), encoding="utf8")
        elif milestone == "M2":
            shutil.copyfile(source / name, target / name)
        else:
            body = (source / name).read_text(encoding="utf8")
            body = body.replace("M2", milestone)
            if name == "README.md":
                body = _guide(
                    body.replace(
                        "shiganshina-m2.blend", f"shiganshina-{milestone.lower()}.blend"
                    ),
                    milestone,
                )
            (target / name).write_text(body, encoding="utf8", newline="\n")
    for name in ("street_height.py", "waterfront_height.py"):
        shutil.copyfile(source.parent / "layout" / name, target / name)
    launch = (
        (source / "Start-Walk.cmd").read_text(encoding="ascii").replace("M2", milestone)
    )
    model = f"shiganshina-{milestone.lower()}.blend"
    (out / "Start-Walk.cmd").write_text(
        launch.replace("shiganshina-m2.blend", model), encoding="ascii", newline="\r\n"
    )
    if milestone in DAY_MODES:
        shutil.copyfile(source / "haze.py", target / "haze.py")
        (out / EVENING).write_text(
            launch.replace(
                "shiganshina-m2.blend", model.replace(".blend", "-evening.blend")
            ),
            encoding="ascii",
            newline="\r\n",
        )
