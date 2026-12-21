"""晨光与逆光机位。照片用固定焦距，导航机位复用落点。"""

from math import radians, cos, sin, tan
import bpy
from mathutils import Vector
from avenue import cameras
from city import optics

EXTRAS = {
    "LongRoad": ((24, -462, 64), (0, -191, 22), 35, "远征道"),
    "Bird": ((-405, 942, 430), (0, 139, 22), 42, "北郊与城"),
    "Dawn": ((-467, 215, 176), (-168, 431, 9), 45, "晨雾下的农家"),
    "MillClose": ((-224, 484, 14), (-213, 514, 22), 23, "风磨坊"),
    "Harvest": ((-217, 551, 12.45), (-213, 513, 20), 28, "麦浪"),
    "Crest": ((-62, 350, 30), (-61, 389, 44.7), 35, "丘上树影"),
    "Highland": ((-74, 403, 43), (-47, 350, 32), 30, "老树与城墙"),
}


def setup(scene, shots, height):
    for key, v in shots.items():
        cameras._camera(key, (v["eye_m"], v["target_m"], v["lens"], v["title"]), scene)
    for key, spec in EXTRAS.items():
        if key in ("Crest", "Harvest", "MillClose"):
            (x, y, _), aim_at, lens, title = spec
            spec = (
                (x, y, height.height(x, y) + (1.03 if key == "Crest" else 1.65)),
                aim_at,
                lens,
                title,
            )
        cameras._camera(key, spec, scene)
    for key in (*shots, *EXTRAS):
        cam = scene.objects[key]
        cam.data.clip_end = 7200
        cam.data.dof.use_dof = key not in {"Dawn", "Bird", "LongRoad"}
        cam.data.dof.focus_distance = (
            36 if key in ("Crest", "Tree", "Mill", "Harvest") else 17
        )
        cam.data.dof.aperture_fstop = 7.1
    scene["countryside"] = list(shots) + list(EXTRAS)
    for obj in scene.objects:
        if obj.type == "CAMERA":
            obj.data.clip_end = max(7200, obj.data.clip_end)


def aim(scene, key):
    if key not in scene["countryside"]:
        optics.aim(scene, key)
        return
    scene.camera = scene.objects[key]
    if scene["walk_only"]:
        return
    aerial = key in ("Bird", "Dawn")
    near, far = (310, 2160) if aerial else (61, 1150)
    scene.world.mist_settings.start = near
    scene.world.mist_settings.depth = far - near
    depth = scene.node_tree.nodes["DepthFade"]
    depth.inputs[1].default_value = near
    depth.inputs[2].default_value = far
    a, h = (44, 26) if key not in {"Harvest", "Oaks", "Highland"} else (-137, 21)
    v = Vector((sin(radians(a)), -cos(radians(a)), tan(radians(h))))
    sun = scene.objects["DaySun"]
    sun.location = v
    sun.rotation_euler = (-v).to_track_quat("-Z", "Y").to_euler()
    scene.objects["CloudFlag"].location = v * (125 / v.z)
    scene["sun_altitude_deg"] = h
    scene["sun_azimuth_deg"] = a
    sun.data.color = (1, 0.828, 0.666)
    bpy.context.view_layer.update()
