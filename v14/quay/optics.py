"""保留样板 G2 原位与朝向，另设从原桥走向东岸的行人机位。"""

from math import sin, cos, radians, tan
from mathutils import Vector
import bpy

from avenue.cameras import _camera
from aotgen.walk.haze import frame

STAGE = "V14-04"
SHOTS = {
    "Across": ((112.40, 27.25, 3.46), (176, 28, 5.74), 34, "从石桥向东"),
    "East": ((160.9, 27.88, 1.65), (192.6, 29.55, 4.64), 35, "跨过样板边界"),
    "Return": ((146.35, 47.9, 1.62), (112.6, 65, 3.07), 34, "东岸回望原码头"),
    "Ferry": ((117.92, 56.4, 0.69), (141.28, 79.65, 2.94), 38, "西岸船埠望吊臂"),
    "Cargo": ((141.91, 70.66, 0.69), (139.47, 82, 2.70), 26, "货栈木吊臂"),
    "Sluice": ((145.93, 145.7, 1.59), (130, 175.4, 5.72), 32, "沿东岸看水闸"),
    "Basin": ((130.48, 137, 0.44), (130, 175.8, 5.85), 36, "航道水闸正面"),
    "Landing": ((150.53, 65, 1.63), (141.9, 75.92, 1.82), 31, "从岸上走向货台"),
    "Chart": ((222.5, -62, 111), (128, 83, 1), 34, "两岸与河道"),
}
SOLAR = {
    "G2": (11, 20),
    "Across": (-42, 25),
    "East": (-55, 27),
    "Return": (38, 22),
    "Ferry": (-39, 22),
    "Cargo": (-41, 20),
    "Sluice": (32, 26),
    "Basin": (43, 23),
    "Landing": (47, 24),
    "Chart": (-36, 25),
}


def aim(scene, key):
    """设定活动相机、朝雾和太阳方向，保留所有门区机位。"""
    scene.camera = scene.objects[key]
    if not scene.get("walk_only"):
        frame(scene, key)
        if key == "Chart":
            mist = scene.world.mist_settings
            mist.start, mist.depth = 112, 395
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
        "内门附近乘船撤离有情节依据。桥位、码头、木吊臂和通航水闸按画面推定。"
    )
    scene.name = "CanalWalk" if scene["walk_only"] else "Shiganshina_Quays"
    for name, desc in SHOTS.items():
        _camera(name, desc, scene)
        data = scene.objects[name].data
        data.dof.use_dof = name != "Chart"
        data.dof.aperture_fstop = 8.0
        data.dof.focus_distance = min(34, (Vector(desc[1]) - Vector(desc[0])).length)
    aim(scene, "Across" if scene["walk_only"] else "G2")
    for screen in bpy.data.screens:
        for area in screen.areas:
            if area.type != "VIEW_3D":
                continue
            space = area.spaces.active
            space.camera = scene.camera
            view = space.region_3d
            view.view_rotation = scene.camera.matrix_world.to_quaternion()
            view.view_distance = 34.0
            view.view_location = scene.camera.location + view.view_rotation @ Vector(
                (0, 0, -34)
            )
            view.view_perspective = "CAMERA"
