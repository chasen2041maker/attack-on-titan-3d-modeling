"""固定全城原位、门洞、主街逆向与城墙拼接检查镜头。"""

import math
from mathutils import Vector
import bpy

from aotgen.lighting import daylight, block
from aotgen.qa import compare
from aotgen.walk.haze import frame
from clay.geometry import SEED
from . import skyline

SHOTS = {
    "Cannon": (
        (-10.60, 174.45, 53.12),
        (-5.28, 178.32, 51.05),
        34,
        "玛利亚内门 · 纵轨固定炮",
    ),
    "SouthBattery": (
        (11.90, -200.38, 52.55),
        (4.42, -196.66, 51.04),
        37,
        "南门弧墙 · 横轨固定炮",
    ),
    "Rampart": ((-8.12, 181.53, 53.92), (-3.64, 166, 47.30), 23, "内门墙顶 · 俯望主街"),
    "North": ((2.9, 118.0, 1.66), (-0.5, 178, 14.9), 33, "内门与木构街面"),
    "South": ((-2.2, -127, 1.65), (1, -187, 13.6), 30, "由城内望南门"),
    "Outside": ((-7, -242, 1.67), (0.2, -193, 13.9), 29, "南门外望城内"),
    "Inside": ((1.11, -143, 1.66), (-0.35, -47, 10.9), 35, "新主街望内门"),
    "Reverse": ((0.70, -199.5, 1.65), (0.35, -137, 12.18), 27, "穿过南门回望城市"),
    "Rose": ((0.3, -163.0, 18), (0, -181.1, 20.15), 56, "南门驻屯兵团纹章"),
    "Passage": ((-1.2, 191.2, 1.65), (0, 115, 11.4), 26, "由北向南穿过内门"),
    "Roofline": ((-63, -256, 122), (7, -7, 11), 40, "主街与两门"),
    "Overview": ((0, -645, 737), (0, 1, 8), 43, "全区定位"),
    "WestJoint": ((-342, 142, 81), (-374, 179, 28), 43, "西侧接墙"),
    "EastJoint": ((342, 142, 81), (374, 179, 28), 43, "东侧接墙"),
}
BACKLIGHT = {"South", "Passage", "Rose"}
AERIAL = {"WestJoint", "EastJoint", "Roofline", "Overview"}


def _camera(name, description, scene):
    xyz, target, lens, title = description
    data = bpy.data.cameras.new(name)
    obj = bpy.data.objects.new(name, data)
    scene.collection.objects.link(obj)
    obj.location = xyz
    direction = Vector(target) - obj.location
    obj.rotation_euler = direction.to_track_quat("-Z", "Y").to_euler()
    data.lens = lens
    data.clip_start = 0.065
    data.clip_end = 2300
    data.dof.use_dof = name not in AERIAL
    data.dof.aperture_fstop = 7.1 if name != "Rose" else 5.6
    data.dof.aperture_blades = 7
    data.dof.focus_distance = (
        direction.length
        if name in ("Rose", "South", "North", "Outside", "Cannon", "SouthBattery")
        else 16.0
    )
    obj["display_name_zh"] = title


def aim(scene, key):
    """按机位设置镜头。在背向南门的镜头采用反向斜阳补足阴影。"""
    scene.camera = scene.objects[key]
    if not scene.get("walk_only", False):
        frame(scene, key)
        if key in AERIAL:
            near, far = {"Roofline": (105, 545), "Overview": (710, 1480)}.get(
                key, (36, 350)
            )
            scene.world.mist_settings.start = near
            scene.world.mist_settings.depth = far - near
            node = scene.node_tree.nodes["DepthFade"]
            node.inputs[1].default_value = near
            node.inputs[2].default_value = far
        angle, altitude = (163, 26) if key in BACKLIGHT else (11, 24)
        if key in ("Cannon", "Rampart", "SouthBattery"):
            angle, altitude = (-46 if key != "SouthBattery" else 43), 23
        if key == "Inside":
            angle, altitude = -9, 29
        direction = Vector(
            (
                math.sin(math.radians(angle)),
                -math.cos(math.radians(angle)),
                math.tan(math.radians(altitude)),
            )
        )
        sun = scene.objects["DaySun"]
        sun.location = direction
        sun.rotation_euler = (-direction).to_track_quat("-Z", "Y").to_euler()
        scene.objects["CloudFlag"].location = direction * (125 / direction.z)
        scene["sun_altitude_deg"] = altitude
        scene["sun_azimuth_deg"] = angle
    bpy.context.view_layer.update()


def setup(spec, source, walk):
    scene = bpy.context.scene
    if walk:
        block.setup(spec, SEED)
        scene.eevee.taa_samples = 2
    else:
        daylight.setup(spec, SEED, source, "morning")
        skyline.install(scene.world)
    compare.install(scene)
    scene.name = "GateWalk" if walk else "Maria_Avenue"
    scene["walk_only"] = walk
    scene["aot_seed"] = SEED
    scene["stage"] = "V14-03"
    scene["evidence_zh"] = (
        "推断：通行时刻、纹章位置、街巷、双门与路面构造。城墙 50 米。"
    )
    for key, description in SHOTS.items():
        _camera(key, description, scene)
    aim(scene, "Passage" if walk else "Inside")
    for screen in bpy.data.screens:
        for area in screen.areas:
            if area.type != "VIEW_3D":
                continue
            space = area.spaces.active
            space.camera = scene.camera
            space.overlay.show_overlays = False
            space.shading.show_cavity = False
            space.shading.show_shadows = not walk
            space.shading.color_type = "MATERIAL"
            space.shading.light = "STUDIO"
            view = space.region_3d
            view.view_perspective = "CAMERA"
            view.view_rotation = scene.camera.matrix_world.to_quaternion()
            view.view_distance = 42
            view.view_location = scene.camera.location + view.view_rotation @ Vector(
                (0, 0, -42)
            )
            view.view_camera_zoom = 4
    return scene
