"""用指定 Blender 在后台重开已迁移的 M1 工程，并与两次构建清单逐字节对照。"""

import hashlib
import json
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
import time

import bpy

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / "tools"))


def _verify_links(folder):
    for lib in bpy.data.libraries:
        # 打开主场景后，间接库的路径也已相对主文件重定位。
        path = Path(bpy.path.abspath(lib.filepath)).resolve()
        if lib.is_missing or not path.is_relative_to(folder) or not path.is_file():
            raise ValueError(f"资产链接无效或越界 {lib.name} {path}")
    files = [image for image in bpy.data.images if image.source == "FILE"]
    for image in files:
        path = Path(bpy.path.abspath(image.filepath, library=image.library)).resolve()
        if not path.is_relative_to(folder) or min(image.size) <= 0:
            raise ValueError(f"图像越界或无法解码 {image.name}")
    print("M1_LINKS", len(bpy.data.libraries), "IMAGES", len(files), flush=True)


def verify(folder, second):
    """输入两个独立构建的输出目录。以只读方式重开第一份，不一致即报错。"""
    from aotgen.qa.facade import inspect_scene

    if not bpy.app.background or bpy.data.filepath or bpy.app.version != (4, 5, 17):
        raise RuntimeError("需要 Blender 4.5.17 空白后台进程")
    path = folder / "apothecary.blend"
    if folder.samefile(second) or "第十二版" in path.resolve().parts:
        raise ValueError("需要两个独立的 M1 目录")
    filename = "build_manifest.json"
    reference = (second / filename).read_bytes()
    if reference != (folder / filename).read_bytes():
        raise ValueError("两次构建清单不一致")
    start = time.perf_counter()
    bpy.ops.wm.open_mainfile(filepath=str(path), load_ui=False, use_scripts=False)
    bpy.context.view_layer.update()
    print("M1_LOAD_SECONDS", round(time.perf_counter() - start, 3), flush=True)
    _verify_links(folder)
    budgets = json.loads((ROOT / "spec/budgets.json").read_text(encoding="utf8"))
    with TemporaryDirectory() as scratch:
        inspect_scene(Path(scratch), bpy.context.scene.cycles.seed, budgets)
        if (Path(scratch) / filename).read_bytes() != reference:
            raise ValueError("重开后场景与源清单不一致")
    print("M1_MATCH", hashlib.sha256(reference).hexdigest(), flush=True)


if __name__ == "__main__":
    verify(
        *(Path(p).resolve(strict=True) for p in sys.argv[sys.argv.index("--") + 1 :])
    )
