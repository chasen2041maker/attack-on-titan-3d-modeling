"""十个室内镜头使用各自的门口和室内落点，保留西街外景。"""

from mathutils import Vector
import bpy
from avenue.cameras import _camera
from west.optics import aim as sunlight
from inside.walk.route import VIEWS

STAGE = "V14-06"
SOLAR = {k: None for k in VIEWS}


def _lamp(scene, key, point, power, color, radius):
    data = bpy.data.lights.new(key, "POINT")
    data.energy = power
    data.color = color
    data.shadow_soft_size = radius
    obj = bpy.data.objects.new(key, data)
    obj.location = point
    scene.collection.objects.link(obj)


def aim(scene, key):
    """按临街方向选择天空光，内外只用一套实体建筑。"""
    camera = scene.objects[key]
    sunlight(scene, "Lane" if camera["target"][1] < camera.location.y else "Haul")
    scene.camera = camera
    bpy.context.view_layer.update()


# 有的看主入口，有的沿反向对角线看工作台。相机保持在人眼可达的净空内。
ANGLES = {
    "H174": ((-58.30, 84.01), (-56.12, 81.19, 1.32), 28),
    "H180": ((-107.52, 89.61), (-109.34, 92.55, 1.53), 27),
    "H198": ((-205.62, 103.79), (-204.20, 101.61, 1.27), 31),
    "H206": ((-245.96, 93.31), (-241.72, 97.25, 1.34), 26),
    "H186": ((-136.90, 116.41), (-137.67, 118.86, 1.32), 31),
    "H172": ((-73.74, 80.04), (-70.07, 83.64, 1.35), 26),
    "H169": ((-62.25, 99.15), (-64.38, 103.11, 1.32), 28),
    "H191": ((-125.55, 96.22), (-122.79, 96.88, 1.30), 29),
    "H220": ((-304.38, 109.56), (-307.42, 105.55, 1.21), 25),
}


def compose(room):
    if room["id"] not in ANGLES:
        return room["camera"], room["target"], 23, room["title"]
    xy, target, lens = ANGLES[room["id"]]
    return (*xy, room["camera"][2]), target, lens, room["title"]


def install(scene, rooms):
    scene["stage"] = STAGE
    scene.name = "InsideWalk" if scene["walk_only"] else "Shiganshina_Inside"
    scene["evidence_zh"] = "行业分配、门窗开启、首层房间和室内陈设为场景推定。"
    for key, house in VIEWS.items():
        room = rooms[house]
        pose = compose(room)
        _camera(key, pose, scene)
        cam = scene.objects[key]
        cam["target"] = pose[1]
        cam["host"] = house
        cam.data.dof.focus_distance = (Vector(pose[0]) - Vector(pose[1])).length
        cam.data.dof.aperture_fstop = 5.6
        if not scene["walk_only"]:
            _lamp(
                scene, house + "_Lantern", room["light"], 166, (1, 0.645, 0.344), 0.16
            )
            _lamp(scene, house + "_Daylight", room["fill"], 200, (0.78, 0.87, 1), 0.87)
    aim(scene, "room01")
    for screen in bpy.data.screens:
        for area in screen.areas:
            if area.type == "VIEW_3D":
                space = area.spaces.active
                space.camera = scene.camera
                view = space.region_3d
                view.view_rotation = scene.camera.matrix_world.to_quaternion()
                view.view_distance = 5
                view.view_location = (
                    scene.camera.location + view.view_rotation @ Vector((0, 0, -5))
                )
                view.view_perspective = "CAMERA"
