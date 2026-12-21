"""从完整解压目录启动 V15 精模，不把视口偏好写回本机。"""

from pathlib import Path
import sys
import os
import bpy


def configure(space):
    """为当前三维视口配置实体预览，供计时器和手工启动共用。"""
    from walk import display

    display.configure(space)


def open_detail():
    folder = Path(__file__).resolve().parents[1]
    model = Path(bpy.data.filepath).resolve(strict=True)
    scene = bpy.context.scene
    if bpy.app.background or bpy.app.version != (4, 5, 17):
        raise RuntimeError("请使用 Blender 4.5.17 LTS 桌面版")
    if (
        scene.get("stage") != "V15"
        or scene.get("walk_only")
        or model != folder / "shiganshina-city.blend"
    ):
        raise ValueError("打开的文件与本目录的 V15 精模不一致")
    if any(lib.is_missing for lib in bpy.data.libraries):
        raise FileNotFoundError("缺少景观外链，请将整个压缩包解压到同一目录")
    sys.dont_write_bytecode = True
    sys.path.insert(0, str(folder))
    try:
        from walk import gate_panel

        gate_panel.register()
        bpy.context.preferences.use_preferences_save = False
        bpy.context.preferences.system.viewport_aa = "FXAA"
        for area in bpy.context.screen.areas:
            if area.type == "VIEW_3D":
                configure(area.spaces.active)
                area.tag_redraw()
        if os.environ.get("AOT_V15_MATERIAL_PREVIEW") == "1":
            from walk.material import preview

            preview()
    finally:
        sys.path.pop(0)


if __name__ == "__main__":
    open_detail()
