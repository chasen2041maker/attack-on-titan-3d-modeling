"""第十三版单机步行工具。此入口只负责组装运行时文件。"""

from pathlib import Path
import shutil


def export_runtime(out, milestone="M2"):
    """按街区版本复制独立漫游工具，缺导航或使用未知版本时停止。"""
    source = Path(__file__).resolve().parent
    out = Path(out).resolve(strict=True)
    if (
        milestone not in ("M2", "M3")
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
            (target / name).write_text('"""街区步行工具。"""\n', encoding="utf8")
        elif milestone == "M2":
            shutil.copyfile(source / name, target / name)
        else:
            body = (source / name).read_text(encoding="utf8")
            body = body.replace("M2", "M3")
            if name == "README.md":
                body = body.replace("shiganshina-m2.blend", "shiganshina-m3.blend")
                body += "\n## 晨间与傍晚\n\n`Start-Walk.cmd` 打开晨间工程，`Start-Walk-Evening.cmd` 打开傍晚工程。两个预设共用相同资产。默认实体模式便于行走，两份文件的实体颜色相同。停步后可用 Z 选渲染检查灯光。F12 渲染当前选定的相机，含雾和调色。步行不会移动相机。直接打开包内 `index.html` 可在同一机位拖动对照晨昏成图。\n"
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
    if milestone == "M3":
        shutil.copyfile(source / "haze.py", target / "haze.py")
        (out / "Start-Walk-Evening.cmd").write_text(
            launch.replace("shiganshina-m2.blend", "shiganshina-m3-evening.blend"),
            encoding="ascii",
            newline="\r\n",
        )
