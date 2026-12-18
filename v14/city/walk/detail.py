"""完整精模的快速查看入口。只调当前会话的视图，保留所有场景原件和渲染设置。"""

from pathlib import Path
import bpy


def configure(space):
    """关闭实体视图阴影、轮廓及凹凸增强，保留材质色和当前机位。"""
    shading = space.shading
    shading.type = "SOLID"
    shading.light = "STUDIO"
    shading.color_type = "MATERIAL"
    shading.show_shadows = False
    shading.show_cavity = False
    shading.show_object_outline = False
    space.clip_start = 0.04
    space.clip_end = 2000
    space.overlay.show_overlays = False
    space.show_gizmo = False


def open_detail():
    """仅在本批精模中运行。加载失败时显示错误并保留原文件。"""
    if bpy.app.background or bpy.app.version != (4, 5, 17):
        raise RuntimeError("需 Blender 4.5.17 LTS 图形界面")
    scene = bpy.context.scene
    if (
        scene.get("stage") not in ("V14-07", "V14-08")
        or scene.get("walk_only")
        or Path(bpy.data.filepath).name != "shiganshina-city.blend"
    ):
        raise ValueError("请选择本批全城精模")
    bpy.context.preferences.system.viewport_aa = "FXAA"
    for area in bpy.context.window.screen.areas:
        if area.type == "VIEW_3D":
            configure(area.spaces.active)
            area.tag_redraw()


if __name__ == "__main__":
    open_detail()
