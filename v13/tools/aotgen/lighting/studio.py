"""晨间样板灯光。太阳高度和手动曝光在一组镜头间保持不变。"""

import math
import json
import time
from pathlib import Path

import bpy
from mathutils import Vector
from aotgen.core.assembly import dump
from aotgen.core.library_io import mark

SPEC = Path(__file__).resolve().parents[3] / "spec"
STUDIO = json.loads((SPEC / "prototypes/apothecary.json").read_text(encoding="utf8"))
SHOTS = STUDIO["shots"]
SUN_ELEVATION = STUDIO["sun_elevation_deg"]
EXPOSURE = STUDIO["exposure"]


def _sky(scene, folder):
    world = bpy.data.worlds.new("MorningSky")
    scene.world = world
    world.use_nodes = True
    tree = world.node_tree
    tree.nodes.clear()

    def node(kind, x, y):
        ob = tree.nodes.new("ShaderNode" + kind)
        ob.location = (x, y)
        return ob

    connect = tree.links.new
    uv = node("TexCoord", -970, 0)
    mapping = node("Mapping", -750, 0)
    mapping.inputs["Rotation"].default_value = (0, 0, 1.72)
    connect(uv.outputs["Generated"], mapping.inputs["Vector"])
    tex = node("TexEnvironment", -495, 0)
    tex.image = bpy.data.images.load(str(folder / "T_Sky.hdr"), check_existing=True)
    connect(mapping.outputs["Vector"], tex.inputs["Vector"])
    clip = node("VectorMath", -180, 0)
    clip.operation = "MINIMUM"
    clip.inputs[1].default_value = (2.8, 3, 3.3)
    connect(tex.outputs[0], clip.inputs[0])
    backdrop = node("TexEnvironment", -460, -360)
    backdrop.image = bpy.data.images.load(
        str(folder / "T_Meadow.hdr"), check_existing=True
    )
    rotate = node("Mapping", -735, -360)
    rotate.inputs["Rotation"].default_value = (0, 0, 2.89)
    connect(uv.outputs["Generated"], rotate.inputs["Vector"])
    connect(rotate.outputs["Vector"], backdrop.inputs["Vector"])
    # 低亮度树线混入云天，免除第二个太阳的投影。布景不进入城区模型。
    fade = node("MapRange", -195, -490)
    fade.inputs[1].default_value = 0.12
    fade.inputs[2].default_value = 0.36
    connect(backdrop.outputs[0], fade.inputs[0])
    haze = node("MixRGB", -182, -265)
    haze.inputs[0].default_value = 0.135
    haze.inputs[2].default_value = (0.44, 0.56, 0.64, 1)
    connect(backdrop.outputs[0], haze.inputs[1])
    layers = node("MixRGB", 72, 0)
    direction = node("SeparateXYZ", -502, -740)
    connect(uv.outputs["Generated"], direction.inputs[0])
    horizon = node("MapRange", -245, -795)
    horizon.inputs[1].default_value = 0.015
    horizon.inputs[2].default_value = 0.084
    connect(direction.outputs[2], horizon.inputs[0])
    blend = node("Math", 90, -558)
    blend.operation = "MULTIPLY"
    connect(horizon.outputs[0], blend.inputs[0])
    connect(fade.outputs[0], blend.inputs[1])
    connect(blend.outputs[0], layers.inputs[0])
    connect(haze.outputs[0], layers.inputs[1])
    connect(clip.outputs[0], layers.inputs[2])
    bg = node("Background", 300, 0)
    connect(layers.outputs[0], bg.inputs[0])
    bg.inputs[1].default_value = 0.83
    connect(bg.outputs[0], node("OutputWorld", 400, 0).inputs[0])


def _light(name, kind, xyz, color, energy, size):
    data = bpy.data.lights.new(name, kind)
    obj = bpy.data.objects.new(name, data)
    mark(obj, name, "light", "晨间灯光", cell="GLOBAL")
    bpy.context.scene.collection.objects.link(obj)
    obj.location = xyz
    data.color = color
    data.energy = energy
    if kind == "SUN":
        obj.rotation_euler = (-Vector(xyz)).to_track_quat("-Z", "Y").to_euler()
        data.angle = math.radians(size)
    else:
        data.shadow_soft_size = size
        obj.visible_glossy = False
        obj.visible_transmission = False
    return obj


def _lighting():
    elev = math.radians(SUN_ELEVATION)
    az = math.radians(39)
    _light(
        "Dawn",
        "SUN",
        (math.sin(az), math.cos(az), math.tan(elev)),
        (1, 0.856, 0.687),
        4.19,
        1.16,
    )
    for i, point in enumerate(
        ((-1.2, 4.96, 2.30), (-2.10, 3.94, 1.40), (2.72, 3.82, 1.35))
    ):
        _light("Wick_%02d" % i, "POINT", point, (1, 0.36, 0.094), 7, 0.077)
    for j, x in enumerate((-2.3, 2.3)):
        _light("Shop_%02d" % j, "POINT", (x, 3.10, 2.43), (1, 0.55, 0.281), 48, 0.38)


def _camera(name, params):
    pos, target, lens, fstop = params
    data = bpy.data.cameras.new(name)
    obj = bpy.data.objects.new(name, data)
    bpy.context.scene.collection.objects.link(obj)
    mark(obj, name, "camera", "药剂铺试拍", cell="GLOBAL")
    obj.location = pos
    obj.rotation_euler = (
        (Vector(target) - Vector(pos)).to_track_quat("-Z", "Y").to_euler()
    )
    data.lens = lens
    data.sensor_fit = "HORIZONTAL"
    data.sensor_width = 36
    data.sensor_height = 24
    data.clip_start = 0.045
    data.clip_end = 750
    if name == "scale":
        data.type = "ORTHO"
        data.ortho_scale = 32
    if fstop:
        data.dof.use_dof = True
        data.dof.focus_distance = math.dist(pos, target)
        data.dof.aperture_fstop = fstop
        data.dof.aperture_blades = 9
    return obj


def setup(out):
    sc = bpy.context.scene
    sc.unit_settings.system = "METRIC"
    sc.unit_settings.scale_length = 1
    sc.render.engine = "CYCLES"
    sc.render.image_settings.file_format = "PNG"
    sc.render.image_settings.color_mode = "RGB"
    sc.render.resolution_percentage = 100
    sc.render.resolution_x = 1920
    sc.render.resolution_y = 1080
    sc.render.use_persistent_data = True
    sc.render.use_simplify = True
    sc.render.simplify_subdivision_render = 6
    sc.cycles.use_camera_cull = True
    sc.cycles.camera_cull_margin = 0.25
    sc.cycles.samples = 512
    sc.cycles.use_adaptive_sampling = True
    sc.cycles.adaptive_threshold = 0.017
    sc.cycles.adaptive_min_samples = 16
    sc.cycles.use_denoising = True
    sc.cycles.denoiser = "OPENIMAGEDENOISE"
    sc.cycles.max_bounces = 10
    sc.cycles.diffuse_bounces = 4
    sc.cycles.glossy_bounces = 3
    sc.cycles.transmission_bounces = 10
    sc.cycles.transparent_max_bounces = 12
    sc.cycles.caustics_reflective = False
    sc.cycles.caustics_refractive = False
    sc.cycles.seed = 845
    sc.cycles.sample_clamp_indirect = 4
    sc.view_settings.view_transform = "AgX"
    sc.view_settings.look = "AgX - Medium High Contrast"
    sc.view_settings.exposure = EXPOSURE
    _sky(sc, out / "textures")
    _lighting()
    cams = {k: _camera(k, v) for k, v in SHOTS.items()}
    sc.camera = cams["facade"]
    sc.cycles.device = "GPU"
    for screen in bpy.data.screens:
        for area in screen.areas:
            if area.type == "VIEW_3D":
                space = area.spaces.active
                space.overlay.show_overlays = False
                space.shading.color_type = "MATERIAL"
                space.shading.show_cavity = True
                space.region_3d.view_perspective = "CAMERA"
    bpy.context.view_layer.update()


def render(folder, name, preview=False, cpu=False):
    scene = bpy.context.scene
    prefs = bpy.context.preferences.addons["cycles"].preferences
    if not cpu:
        prefs.compute_device_type = "CUDA"
        prefs.refresh_devices()
        if not any(d.type == "CUDA" for d in prefs.devices):
            raise RuntimeError("CUDA device unavailable")
        for d in prefs.devices:
            d.use = d.type == "CUDA"
    scene.cycles.device = "CPU" if cpu else "GPU"
    scene.camera = bpy.data.objects[name]
    scene.render.film_transparent = name == "scale"
    scene.render.image_settings.color_mode = "RGBA" if name == "scale" else "RGB"
    bpy.data.objects["SM_Forecourt"].hide_render = name == "scale"
    if preview:
        scene.cycles.samples = 8
        scene.cycles.adaptive_min_samples = 1
        scene.render.resolution_percentage = 50
        if name == "scale":
            scene.render.resolution_percentage = 100
    scene.render.filepath = str(folder / f"{name}.png")
    t = time.monotonic()
    bpy.ops.render.render(write_still=True)
    used = time.monotonic() - t
    shot = dict(
        shot=name,
        params=SHOTS[name],
        samples_max=scene.cycles.samples,
        threshold=scene.cycles.adaptive_threshold,
        seconds=round(used, 3),
        device="CPU" if cpu else "CUDA",
        sun_altitude_deg=SUN_ELEVATION,
        exposure=EXPOSURE,
        blender=bpy.app.version_string,
    )
    dump(folder / (name + ".json"), shot)
    print("SHOT_DONE", shot, flush=True)
