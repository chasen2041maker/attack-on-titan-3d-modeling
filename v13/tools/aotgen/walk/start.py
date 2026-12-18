"""只在当前 Blender 会话中注册 M2 步行工具。"""

from pathlib import Path
import sys

import bpy


MILESTONE = "M2"


def _check_model(model, root, phase):
    allowed = (
        {None: ""}
        if MILESTONE.lower() == "m2"
        else {"morning": "", "evening": "-evening"}
    )
    if phase not in allowed:
        raise RuntimeError("场景光照与启动脚本不匹配")
    filename = f"shiganshina-{MILESTONE.lower()}{allowed[phase]}.blend"
    if not model.samefile(root / filename):
        raise RuntimeError(f"请启动同一解压目录下的 {filename}")


def main():
    """启动器与模型必须位于同一完整解压目录。"""
    if bpy.app.version != (4, 5, 17) or bpy.app.background:
        raise RuntimeError("步行需要 Blender 4.5.17 LTS 图形界面")
    model = Path(bpy.data.filepath).resolve(strict=True)
    root = Path(__file__).resolve().parents[1]
    _check_model(model, root, bpy.context.scene.get("aot_light"))
    sys.path.insert(0, str(root))
    try:
        from walk.controls import register

        register(model)
    finally:
        sys.path.pop(0)


if __name__ == "__main__":
    main()
