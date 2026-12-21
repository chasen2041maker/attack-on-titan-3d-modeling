"""在当前 Blender 场景中切换整块水闸，不需逐个隐藏零件。"""

import bpy

BLADE = "SM_Sluice_Blade"


def set_open(scene, opened):
    """传入活动场景及布尔值。返回闸板位移，缺闸板或升程时中止。"""
    if not isinstance(opened, bool):
        raise TypeError("需要布尔值")
    blade = scene.objects[BLADE]
    blade.location.z = float(blade["lift_m"]) if opened else 0.0
    bpy.context.view_layer.update()
    return blade.location.z
