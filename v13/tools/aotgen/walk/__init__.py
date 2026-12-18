"""第十三版单机步行工具。此入口只负责组装运行时文件。"""

from pathlib import Path
import shutil


def export_runtime(out):
    """把漫游脚本和启动器放入已生成 M2 的目录。缺输入或尝试写回源目录时失败。"""
    source = Path(__file__).resolve().parent
    out = Path(out).resolve(strict=True)
    if "第十二版" in out.parts or not (out / "navigation.json").is_file():
        raise ValueError("需要 M2 导航和独立的交付目录")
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
        shutil.copyfile(source / name, target / name)
    for name in ("street_height.py", "waterfront_height.py"):
        shutil.copyfile(source.parent / "layout" / name, target / name)
    (out / "Start-Walk.cmd").write_text(
        (source / "Start-Walk.cmd").read_text(encoding="ascii"),
        encoding="ascii",
        newline="\r\n",
    )
