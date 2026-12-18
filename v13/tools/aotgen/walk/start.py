"""只在当前 Blender 会话中注册 M2 步行工具。"""

from pathlib import Path
import sys

import bpy


def main():
    """启动器与模型必须位于同一完整解压目录。"""
    if bpy.app.version != (4, 5, 17) or bpy.app.background:
        raise RuntimeError("步行需要 Blender 4.5.17 LTS 图形界面")
    model = Path(bpy.data.filepath).resolve(strict=True)
    root = Path(__file__).resolve().parents[1]
    name = {
        "morning": "shiganshina-m3.blend",
        "evening": "shiganshina-m3-evening.blend",
    }.get(bpy.context.scene.get("aot_light"), "shiganshina-m2.blend")
    if not model.samefile(root / name):
        raise RuntimeError("步行工具仅支持同一包内的 M2 主场景")
    sys.path.insert(0, str(root))
    try:
        from walk.controls import register

        register(model)
    finally:
        sys.path.pop(0)


if __name__ == "__main__":
    main()
