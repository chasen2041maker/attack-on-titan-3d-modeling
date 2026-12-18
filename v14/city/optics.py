"""两门、河岸、西街和十室共用摄影机与太阳。"""

from mathutils import Vector
import bpy
from avenue import cameras
from inside import optics as inside
from west import optics as west
from quay import optics as quay

EXTRA = {
    "City": ((30, -635, 601), (0, 9, 12), 35, "全城南望北"),
    "Evening": ((-117.82, 103.39, 1.65), (-144, 111.43, 4.96), 34, "织户长街 · 暮色"),
    "Gateway": ((0, 118.5, 1.66), (0, 180, 19.42), 74, "玛利亚内门近景"),
}


def install(scene, edition):
    scene["stage"] = f"V14-0{edition}"
    scene.name = "Shiganshina_CityWalk" if scene["walk_only"] else "Shiganshina_City"
    scene["evidence_zh"] = (
        "845 年城内生活场景，街道、店铺、屋内摆放、房屋数量、炮位等为场景推定。"
    )
    for key, settings in (quay.SHOTS | EXTRA).items():
        if key not in scene.objects:
            cameras._camera(key, settings, scene)
    scene.objects["City"].data.dof.use_dof = False
    aim(scene, "Inside" if scene["walk_only"] else "City")
    for screen in bpy.data.screens:
        for area in screen.areas:
            if area.type == "VIEW_3D":
                space = area.spaces.active
                space.camera = scene.camera
                space.clip_end = 2500
                view = space.region_3d
                view.view_rotation = scene.camera.matrix_world.to_quaternion()
                view.view_distance = 36 if scene["walk_only"] else 870
                view.view_location = (
                    scene.camera.location
                    + view.view_rotation @ Vector((0, 0, -view.view_distance))
                )
                view.view_perspective = "CAMERA"


def aim(scene, key):
    if key in inside.VIEWS:
        inside.aim(scene, key)
    elif key in west.SHOTS:
        west.aim(scene, key)
    elif key in quay.SOLAR:
        quay.aim(scene, key)
    else:
        cameras.aim(
            scene,
            {"City": "Overview", "Gateway": "North", "Evening": "South"}.get(key, key),
        )
        scene.camera = scene.objects[key]
    if not scene["walk_only"]:
        if key == "Evening":
            sun = scene.objects["DaySun"]
            from math import radians, sin, cos, tan

            az, alt = 68, 23
            v = Vector((sin(radians(az)), -cos(radians(az)), tan(radians(alt))))
            sun.rotation_euler = (-v).to_track_quat("-Z", "Y").to_euler()
            sun.location = v
            scene.objects["CloudFlag"].location = v * (125 / v.z)
            scene["sun_altitude_deg"] = alt
            scene["sun_azimuth_deg"] = az
        scene.objects["DaySun"].data.color = (
            (1, 0.586, 0.303)
            if key == "Evening"
            else tuple(scene["sun_color"])
            if "sun_color" in scene
            else scene.objects["DaySun"].data.color
        )
        if "sun_color" not in scene:
            scene["sun_color"] = list(scene.objects["DaySun"].data.color)
    bpy.context.view_layer.update()
