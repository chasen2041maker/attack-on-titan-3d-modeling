"""M2 六个指定透视机位与独立量测机位。使用单色试样观察体量与投影。"""

import math
import time
import bpy
from mathutils import Matrix, Vector
from aotgen.core.assembly import dump
from aotgen.core.library_io import mark
from aotgen.lighting.studio import _light

ALTITUDE = 23
SCALE_POSITION = (-100, 80, 24.9)
SCALE_TARGET = (-100, 176, 24.9)
SCALE_LENS = 31.5


def _cameras(spec):
    for entry in spec["golden"]["golden"]:
        key = entry["id"]
        cam = bpy.data.cameras.new(key)
        obj = bpy.data.objects.new(key, cam)
        bpy.context.scene.collection.objects.link(obj)
        mark(obj, key, "camera", entry["display_name_zh"], cell="GLOBAL")
        obj.matrix_world = Matrix(entry["matrix_world"])
        obj.scale = (1, 1, 1)
        cam.lens = entry["lens_mm"]
        cam.sensor_width = entry["sensor_width_mm"]
        cam.sensor_height = entry["sensor_height_mm"]
        cam.sensor_fit = entry["sensor_fit"]
        cam.clip_start = entry["clip_start_m"]
        cam.clip_end = entry["clip_end_m"]
        cam.dof.use_dof = entry["dof"]["enabled"]
        for attr, value in entry["dof"].items():
            if attr not in ("enabled", "focus_object"):
                setattr(cam.dof, attr.removesuffix("_rad").removesuffix("_m"), value)
    cam = bpy.data.cameras.new("Measure")
    obj = bpy.data.objects.new("Measure", cam)
    bpy.context.scene.collection.objects.link(obj)
    mark(obj, "Measure", "camera", "墙脚量测", cell="GLOBAL")
    obj.location = SCALE_POSITION
    obj.rotation_euler = (
        (Vector(SCALE_TARGET) - Vector(SCALE_POSITION))
        .to_track_quat("-Z", "Y")
        .to_euler()
    )
    cam.lens = SCALE_LENS
    cam.sensor_width = 36
    cam.sensor_fit = "HORIZONTAL"


def _atmosphere(scene):
    world = bpy.data.worlds.new("Porcelain")
    scene.world = world
    world.use_nodes = True
    nodes = world.node_tree.nodes
    link = world.node_tree.links.new
    coord = nodes.new("ShaderNodeTexCoord")
    sep = nodes.new("ShaderNodeSeparateXYZ")
    ramp = nodes.new("ShaderNodeValToRGB")
    coord.location = (-900, 0)
    sep.location = (-710, 0)
    ramp.location = (-480, 0)
    ramp.color_ramp.elements[0].color = (0.97, 1.04, 1.18, 1)
    ramp.color_ramp.elements[1].color = (0.33, 0.58, 0.92, 1)
    ramp.color_ramp.elements[1].position = 0.44
    link(coord.outputs["Generated"], sep.inputs[0])
    link(sep.outputs[2], ramp.inputs[0])
    bg = nodes.get("Background")
    link(ramp.outputs[0], bg.inputs[0])
    bg.inputs["Strength"].default_value = 0.98
    az = math.radians(27)
    _light(
        "Morning",
        "SUN",
        (math.sin(az), -math.cos(az), math.tan(math.radians(ALTITUDE))),
        (1, 0.867, 0.71),
        4.8,
        2.5,
    )
    # 仅加轻薄的距离雾。G6 退到街区外，雾起点跟随拍摄距离。
    scene.view_layers[0].use_pass_mist = True
    world.mist_settings.falloff = "LINEAR"
    world.mist_settings.start = 22
    world.mist_settings.depth = 308
    scene.use_nodes = True
    tree = scene.node_tree
    tree.nodes.clear()
    view = tree.nodes.new("CompositorNodeRLayers")
    fac = tree.nodes.new("CompositorNodeMath")
    fac.operation = "MULTIPLY"
    fac.inputs[1].default_value = 0.205
    mix = tree.nodes.new("CompositorNodeMixRGB")
    mix.inputs[2].default_value = (0.677, 0.806, 0.98, 1)
    final = tree.nodes.new("CompositorNodeComposite")
    for i, node in enumerate((view, fac, mix, final)):
        node.location = (i * 250, 0)
    tree.links.new(view.outputs["Mist"], fac.inputs[0])
    tree.links.new(fac.outputs[0], mix.inputs[0])
    tree.links.new(view.outputs["Image"], mix.inputs[1])
    tree.links.new(mix.outputs[0], final.inputs[0])


def setup(spec, seed):
    sc = bpy.context.scene
    sc.name = "Shiganshina_M2"
    sc.unit_settings.system = "METRIC"
    sc.unit_settings.scale_length = 1
    # 仅作用于 EEVEE 交互视图。正式图完全使用独立的 Cycles 采样。
    sc.eevee.taa_samples = 4
    sc.render.engine = "CYCLES"
    sc.render.resolution_x, sc.render.resolution_y = spec["budgets"]["offline"][
        "resolution_px"
    ]
    sc.render.resolution_percentage = 100
    sc.render.image_settings.file_format = "PNG"
    sc.render.image_settings.color_mode = "RGB"
    sc.render.use_persistent_data = True
    sc.render.use_simplify = True
    sc.cycles.use_camera_cull = True
    sc.cycles.camera_cull_margin = 0.3
    sc.cycles.samples = spec["budgets"]["offline"]["samples_max"]
    sc.cycles.use_adaptive_sampling = True
    sc.cycles.adaptive_min_samples = 12
    sc.cycles.adaptive_threshold = 0.023
    sc.cycles.use_denoising = True
    sc.cycles.denoiser = "OPENIMAGEDENOISE"
    sc.cycles.max_bounces = 8
    sc.cycles.diffuse_bounces = 4
    sc.cycles.glossy_bounces = 3
    sc.cycles.caustics_reflective = False
    sc.cycles.caustics_refractive = False
    sc.cycles.seed = seed
    sc.cycles.device = "GPU"
    sc.view_settings.view_transform = "AgX"
    sc.view_settings.look = "AgX - Medium High Contrast"
    sc.view_settings.exposure = -0.21
    _atmosphere(sc)
    _cameras(spec)
    sc.camera = bpy.data.objects["G1"]
    for screen in bpy.data.screens:
        for area in screen.areas:
            if area.type != "VIEW_3D":
                continue
            space = area.spaces.active
            space.clip_end = 2000
            space.overlay.show_overlays = False
            space.shading.color_type = "MATERIAL"
            space.shading.show_cavity = True
            space.shading.cavity_type = "SCREEN"
            space.region_3d.view_perspective = "CAMERA"
            space.region_3d.view_camera_zoom = 6
    bpy.context.view_layer.update()


def render(out, shots, cpu=False, preview=False):
    sc = bpy.context.scene
    if not cpu:
        prefs = bpy.context.preferences.addons["cycles"].preferences
        prefs.compute_device_type = "CUDA"
        prefs.refresh_devices()
        for dev in prefs.devices:
            dev.use = dev.type == "CUDA"
        if not any(dev.use for dev in prefs.devices):
            raise RuntimeError("CUDA 不可用，请明确选择 CPU")
    sc.cycles.device = "CPU" if cpu else "GPU"
    if preview:
        sc.render.resolution_percentage = 40
        sc.cycles.samples = 4
        sc.cycles.adaptive_min_samples = 1
    for key in shots:
        sc.camera = bpy.data.objects[key]
        sc.world.mist_settings.start = {"G6": 353, "Measure": 94}.get(key, 22)
        for obj in sc.objects:
            if obj.get("aot_kind") == "gauge":
                obj.hide_render = key != "Measure"
        sc.render.filepath = str(out / (key + ".png"))
        start = time.perf_counter()
        result = bpy.ops.render.render(write_still=True)
        elapsed = round(time.perf_counter() - start, 3)
        if result != {"FINISHED"}:
            raise RuntimeError(key)
        data = dict(
            id=key,
            seconds=elapsed,
            device="CPU" if cpu else "CUDA",
            lens_mm=sc.camera.data.lens,
            samples=sc.cycles.samples,
            threshold=sc.cycles.adaptive_threshold,
            sun_deg=ALTITUDE,
            resolution=[
                sc.render.resolution_x * sc.render.resolution_percentage // 100,
                sc.render.resolution_y * sc.render.resolution_percentage // 100,
            ],
            matrix_world=[list(r) for r in sc.camera.matrix_world],
        )
        dump(out / (key + ".json"), data)
        print("M2_RENDER", key, elapsed, flush=True)
