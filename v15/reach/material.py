"""仅本次 Blender 进程使用较小的视口纹理。场景几何和正式 Cycles 采样保持不变。"""

import bpy

LIMIT = "CLAMP_512"
SAMPLES = 1


def limit_viewport():
    prefs = bpy.context.preferences
    prefs.use_preferences_save = False
    prefs.system.gl_texture_limit = LIMIT
    bpy.context.scene.eevee.taa_samples = SAMPLES


def preview():
    limit_viewport()
    for area in bpy.context.screen.areas:
        if area.type == "VIEW_3D":
            space = area.spaces.active
            space.shading.type = "MATERIAL"
            space.shading.use_scene_world = False
            space.shading.use_scene_lights = False
            area.tag_redraw()
