"""Blender 4.5 前台入口。只在当前进程中注册快捷键。"""

import sys
from pathlib import Path
import bpy


def main():
    root = Path(__file__).resolve().parent
    model = Path(bpy.data.filepath).resolve(strict=True)
    scene = bpy.context.scene
    if bpy.app.background or scene.get("stage") != "V15" or model.parent != root.parent:
        raise ValueError("请选择当前包的 V15 工程")
    sys.dont_write_bytecode = True
    sys.path.insert(0, str(root.parent))
    try:
        if scene["walk_only"]:
            from walk import controls, route, gate_panel

            controls.HIGH_KEYS.update(route.FIELDS)
            controls.register(model, root)
            gate_panel.register()
        else:
            from walk.detail import open_detail

            open_detail()
    finally:
        sys.path.pop(0)


if __name__ == "__main__":
    main()
