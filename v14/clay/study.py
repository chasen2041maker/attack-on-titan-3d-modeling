"""纯白模的相机、胶片与造型用材质。"""

from math import radians
import bpy
from mathutils import Vector
from aotgen.lighting import block
from aotgen.qa import compare
from .geometry import SEED

# 低饱和的石膏与深浅灰卡，水面单独用青色标明。
TONES = {
    "plaster": (0.79, 0.766, 0.70),
    "chalk": (0.83, 0.82, 0.78),
    "cream": (0.73, 0.696, 0.625),
    "soil": (0.243, 0.264, 0.255),
    "paving": (0.51, 0.48, 0.44),
    "stone": (0.525, 0.50, 0.447),
    "trim": (0.62, 0.585, 0.515),
    "wall": (0.675, 0.675, 0.638),
    "wood": (0.355, 0.323, 0.283),
    "glass": (0.143, 0.176, 0.19),
    "fabric": (0.855, 0.812, 0.713),
    "dark": (0.195, 0.19, 0.177),
    "iron": (0.28, 0.265, 0.24),
    "slate": (0.403, 0.42, 0.421),
    "tile": (0.555, 0.511, 0.459),
    "roof": (0.479, 0.455, 0.425),
    "water": (0.09, 0.30, 0.35),
    "leaf": (0.29, 0.338, 0.264),
    "oakshade": (0.167, 0.218, 0.178),
    "oakleaf": (0.247, 0.304, 0.212),
    "oaklight": (0.382, 0.427, 0.313),
    "leaf2": (0.334, 0.398, 0.271),
    "field": (0.152, 0.175, 0.195),
    "silver": (0.76, 0.745, 0.69),
    "wine": (0.245, 0.16, 0.14),
    "rose": (0.48, 0.275, 0.247),
    "edge": (0.12, 0.12, 0.12),
}


class Clay(dict):
    """一套按键共享的粗糙材质。"""

    def __missing__(self, key):
        mat = bpy.data.materials.new("Clay_" + key)
        col = (*TONES.get(key, (0.57, 0.548, 0.52)), 1)
        mat.diffuse_color = col
        mat.use_nodes = True
        shader = mat.node_tree.nodes.get("Principled BSDF")
        shader.inputs["Base Color"].default_value = col
        shader.inputs["Roughness"].default_value = {"water": 0.21, "glass": 0.29}.get(
            key, 0.86
        )
        self[key] = mat
        return mat


def _camera(scene, name, position, target, lens):
    data = bpy.data.cameras.new(name)
    obj = bpy.data.objects.new(name, data)
    scene.collection.objects.link(obj)
    obj.location = position
    obj.rotation_euler = (
        (Vector(target) - Vector(position)).to_track_quat("-Z", "Y").to_euler()
    )
    data.lens = lens
    data.clip_start = 0.08
    data.clip_end = 2400
    return obj


def studio(spec, mode):
    """先安装旧版相机，再添加全程可比较的透视镜头。"""
    block.setup(spec, SEED)
    scene = bpy.context.scene
    scene.name = "Shiganshina_" + mode
    compare.install(scene)
    # 相机朝北，避开南墙遮挡。南端街上视线向城内开，旧 G1 保持原位。
    scene.camera = _camera(scene, "overview", (0, -645, 737), (0, 1, 8), 43)
    _camera(scene, "street", (1.28, -112, 1.66), (-1.2, -44, 10.0), 29)
    _camera(scene, "quay", (189, -64, 74), (85, 46, 8), 39)
    _camera(scene, "east", (193, 29.2, 1.68), (110, 26.35, 6.3), 32)
    _camera(scene, "west", (-160, -31, 107), (-150, 80, 4), 44)
    _camera(scene, "approach", (-34, -142, 60), (8, -42, 6), 40)
    scene.world.node_tree.nodes.get("Background").inputs[
        "Strength"
    ].default_value = 0.74
    scene.world.mist_settings.start = 755
    scene.world.mist_settings.depth = 1200
    scene.cycles.adaptive_threshold = 0.023
    scene.render.use_persistent_data = False
    for light in bpy.data.objects:
        if light.type == "LIGHT" and light.data.type == "SUN":
            light.rotation_euler = (
                Vector((0.79, 0.53, -0.89)).to_track_quat("-Z", "Y").to_euler()
            )
            light.data.angle = radians(3.2)
            light.data.energy = 4.6
    bpy.context.view_layer.update()
    for screen in bpy.data.screens:
        for area in screen.areas:
            if area.type != "VIEW_3D":
                continue
            space = area.spaces.active
            space.camera = scene.camera
            region = space.region_3d
            region.view_rotation = scene.camera.matrix_world.to_quaternion()
            region.view_location = (0, 20, 4)
            region.view_distance = 828
            region.view_camera_zoom = 3.5
            region.view_perspective = "CAMERA"
            space.shading.type = "SOLID"
            space.shading.show_cavity = False
            space.shading.show_shadows = True
            space.shading.shadow_intensity = 0.51
    return scene
