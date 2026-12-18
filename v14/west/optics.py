"""从运输街、工场、墙根、集市到内门的街景镜头。"""

from math import sin, cos, radians, tan
from mathutils import Vector
import bpy

from avenue.cameras import _camera
from aotgen.walk.haze import frame

STAGE = "V14-05"
SHOTS = {
    "Haul": ((-6, -136.86, 1.65), (-16, -147, 2.25), 26, "南门运输街"),
    "Wheel": ((-101.33, -106, 1.65), (-94, -99, 2.08), 28, "木轮匠人家"),
    "Dye": ((-158.3, -56.64, 1.64), (-153.4, -50.7, 2.12), 25, "染坊晾布"),
    "Yard": ((-286.8, -39.1, 1.61), (-279.6, -27.6, 2.6), 29, "墙根庭院"),
    "Wall": ((-279.7, -29.5, 1.59), (-286.8, -39.1, 5.2), 26, "庭院望南弧"),
    "Row": ((-292.13, 53, 1.65), (-290, 80, 5.35), 32, "西侧住宅"),
    "Fair": ((-174.8, 111.9, 1.65), (-176.25, 122, 2.65), 26, "西集石泉"),
    "Stitch": ((-56.4, 91.42, 1.65), (-26, 89, 4.9), 33, "西街接入旧市"),
    "Lane": ((-117.82, 103.39, 1.65), (-144, 111.43, 4.96), 34, "织户长街"),
    "Carts": ((-84.1, -129.6, 1.63), (-30, -136.5, 5.5), 37, "从南弧进城"),
    "Bow": ((-274.7, -52.99, 1.61), (-297, -26.6, 7.64), 31, "弧墙回转"),
    "Chart": ((-355, -240, 238), (-156, 4, 0), 32, "西部鸟瞰"),
}
SOLAR = {
    "Haul": (148, 39),
    "Wheel": (-64, 25),
    "Dye": (-17, 40),
    "Yard": (42, 37),
    "Wall": (-12, 29),
    "Row": (69, 31),
    "Fair": (37, 25),
    "Stitch": (-52, 27),
    "Lane": (63, 32),
    "Carts": (24, 30),
    "Bow": (61, 33),
    "Chart": (46, 28),
}


def aim(scene, key):
    """设定活动相机、朝雾和太阳方向，保留所有门区机位。"""
    scene.camera = scene.objects[key]
    if not scene.get("walk_only"):
        frame(scene, key)
        if key == "Chart":
            mist = scene.world.mist_settings
            mist.start, mist.depth = 225, 680
            node = scene.node_tree.nodes["DepthFade"]
            node.inputs[1].default_value = mist.start
            node.inputs[2].default_value = mist.start + mist.depth
        azimuth, altitude = SOLAR[key]
        vector = Vector(
            (sin(radians(azimuth)), -cos(radians(azimuth)), tan(radians(altitude)))
        )
        lamp = scene.objects["DaySun"]
        lamp.location = vector
        lamp.rotation_euler = (-vector).to_track_quat("-Z", "Y").to_euler()
        scene.objects["CloudFlag"].location = vector * (125 / vector.z)
        scene["sun_altitude_deg"] = altitude
        scene["sun_azimuth_deg"] = azimuth
    bpy.context.view_layer.update()


def install(scene):
    scene["stage"] = STAGE
    scene["evidence_zh"] = (
        "城区街坊、行业与西墙根支路均为场景推定，沿用已确认的米制地块。"
    )
    scene.name = "WestWalk" if scene["walk_only"] else "Shiganshina_West"
    for name, desc in SHOTS.items():
        _camera(name, desc, scene)
        data = scene.objects[name].data
        data.dof.use_dof = name != "Chart"
        data.dof.aperture_fstop = 8.0
        data.dof.focus_distance = min(34, (Vector(desc[1]) - Vector(desc[0])).length)
    aim(scene, "Haul" if scene["walk_only"] else "Wheel")
    for screen in bpy.data.screens:
        for area in screen.areas:
            if area.type != "VIEW_3D":
                continue
            space = area.spaces.active
            space.shading.show_shadows = False
            space.shading.show_object_outline = False
            space.camera = scene.camera
            view = space.region_3d
            view.view_rotation = scene.camera.matrix_world.to_quaternion()
            view.view_distance = 34.0
            view.view_location = scene.camera.location + view.view_rotation @ Vector(
                (0, 0, -34)
            )
            view.view_perspective = "CAMERA"
