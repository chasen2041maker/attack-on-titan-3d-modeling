"""用 Blender 前台启动全城独立包。"""

from pathlib import Path
import sys
import bpy


def main():
    if bpy.app.background or bpy.app.version != (4, 5, 17):
        raise RuntimeError("需 Blender 4.5.17 LTS 图形界面")
    root = Path(__file__).resolve().parent
    model = Path(bpy.data.filepath).resolve(strict=True)
    if model != root.parent / "shiganshina-walk.blend":
        raise ValueError("请选择本包的 shiganshina-walk.blend")
    sys.dont_write_bytecode = True
    sys.path.insert(0, str(root.parent))
    try:
        from walk.controls import register

        register(model, root)
    finally:
        sys.path.pop(0)


if __name__ == "__main__":
    main()
