"""内门实景晨昏预设。光源位置、天空、滤光片和调色按场景切换。"""

import math
from pathlib import Path

import bpy
from mathutils import Vector

from aotgen.core.library_io import mark
from aotgen.lighting.block import _cameras
from aotgen.lighting.studio import _light
from aotgen.walk.haze import frame


# 方位角从正南起算。阳光顺街道方向斜射，给暗巷留下天空漫射。
PRESETS = {
    "morning": dict(
        clock="08:30",
        altitude=20,
        azimuth=11,
        energy=5.12,
        sunlight=(1.0, 0.805, 0.565),
        sky=(0.95, 1.0, 1.09),
        skylight=2.13,
        haze=(0.395, 0.545, 0.72, 1.0),
        horizon=(0.77, 0.823, 0.96, 1.0),
        rotation=0.16,
        air=0.27,
        shadow=0.62,
    ),
    "evening": dict(
        clock="17:30",
        altitude=12,
        azimuth=-13,
        energy=4.86,
        sunlight=(1.0, 0.545, 0.248),
        sky=(1.16, 0.946, 0.997),
        skylight=1.57,
        haze=(0.51, 0.47, 0.575, 1.0),
        horizon=(1.14, 0.656, 0.407, 1.0),
        rotation=2.56,
        air=0.32,
        shadow=0.69,
    ),
}


def _node(tree, code, name, x, y):
    node = tree.nodes.new(code)
    node.name = name
    node.label = name
    node.location = (x, y)
    return node


def _sky(scene, textures):
    world = bpy.data.worlds.new("Daylight")
    scene.world = world
    world.use_nodes = True
    tree = world.node_tree
    tree.nodes.clear()
    link = tree.links.new

    def node(code, name, x, y):
        return _node(tree, "ShaderNode" + code, name, x, y)

    direction = node("TexCoord", "Direction", -1280, 0).outputs["Generated"]
    rotate = node("Mapping", "Rotation", -1080, 0)
    link(direction, rotate.inputs["Vector"])
    sky = node("TexEnvironment", "Kloofendal", -845, 0)
    sky.image = bpy.data.images.load(str(textures / "T_Sky.hdr"), check_existing=True)
    link(rotate.outputs[0], sky.inputs[0])
    # HDRI 负责天光，避免原片太阳和定向光形成两套硬影。
    clip = node("VectorMath", "Shoulder", -540, 0)
    clip.operation = "MINIMUM"
    link(sky.outputs[0], clip.inputs[0])
    clip.inputs[1].default_value = (2.3, 2.45, 2.68)
    tone = node("VectorMath", "Tint", -330, 0)
    tone.operation = "MULTIPLY"
    link(clip.outputs[0], tone.inputs[0])
    z = node("SeparateXYZ", "Altitude", -840, -380)
    link(direction, z.inputs[0])
    range_node = node("MapRange", "Horizon", -578, -385)
    range_node.interpolation_type = "SMOOTHSTEP"
    range_node.inputs[1].default_value = -0.042
    range_node.inputs[2].default_value = 0.31
    range_node.inputs[3].default_value = 0.035
    range_node.inputs[4].default_value = 1.0
    link(z.outputs["Z"], range_node.inputs[0])
    horizon = node("MixRGB", "HorizonColour", -85, 0)
    link(range_node.outputs[0], horizon.inputs[0])
    link(tone.outputs[0], horizon.inputs[2])
    # 城区止于样板边界。下半球延伸成雾中底色，水面反射上方的云天。
    ground = node("MapRange", "LowerHemisphere", -325, -420)
    ground.interpolation_type = "SMOOTHSTEP"
    ground.inputs[1].default_value = -0.33
    ground.inputs[2].default_value = -0.025
    link(z.outputs["Z"], ground.inputs[0])
    floor = node("MixRGB", "BelowHorizon", 128, 0)
    floor.inputs[1].default_value = (0.134, 0.145, 0.134, 1)
    link(ground.outputs[0], floor.inputs[0])
    link(horizon.outputs[0], floor.inputs[2])
    bg = node("Background", "Light", 350, 0)
    link(floor.outputs[0], bg.inputs[0])
    link(bg.outputs[0], node("OutputWorld", "Output", 560, 0).inputs[0])
    world.mist_settings.falloff = "LINEAR"


def _clouds(scene, textures):
    # 滤光片只沿投影光路起效，遮罩取自已烘焙的低频云量通道。
    mesh = bpy.data.meshes.new("CloudFlag")
    mesh.from_pydata(
        [(-600, -600, 0), (600, -600, 0), (600, 600, 0), (-600, 600, 0)],
        [],
        [(0, 1, 2, 3)],
    )
    flag = bpy.data.objects.new("CloudFlag", mesh)
    mark(flag, "CloudFlag", "light", "云影滤光片", cell="GLOBAL")
    scene.collection.objects.link(flag)
    for prop in ("camera", "diffuse", "glossy", "transmission", "volume_scatter"):
        setattr(flag, "visible_" + prop, False)
    flag.display_type = "WIRE"
    flag.hide_set(True)
    flag.cycles.use_camera_cull = False
    uv = mesh.uv_layers.new(name="UV0")
    for k, pt in enumerate(mesh.vertices):
        uv.data[k].uv = (pt.co.x / 178 + 0.18, pt.co.y / 194 + 0.38)
    mat = bpy.data.materials.new("M_CloudFlag")
    mat.use_nodes = True
    mesh.materials.append(mat)
    tree = mat.node_tree
    tree.nodes.clear()
    link = tree.links.new
    tex = _node(tree, "ShaderNodeTexImage", "CloudField", -790, 0)
    tex.image = bpy.data.images.load(
        str(textures / "T_WeatherMask.png"), check_existing=True
    )
    tex.image.colorspace_settings.name = "Non-Color"
    channel = _node(tree, "ShaderNodeSeparateColor", "BakedCloud", -484, 0)
    link(tex.outputs[0], channel.inputs[0])
    remap = _node(tree, "ShaderNodeMapRange", "Transmittance", -240, 0)
    remap.interpolation_type = "SMOOTHSTEP"
    remap.inputs[1].default_value = 0.20
    remap.inputs[2].default_value = 0.70
    link(channel.outputs[1], remap.inputs[0])
    shader = _node(tree, "ShaderNodeBsdfTransparent", "Shadow", 0, 0)
    link(remap.outputs[0], shader.inputs["Color"])
    link(
        shader.outputs[0],
        _node(tree, "ShaderNodeOutputMaterial", "Output", 230, 0).inputs[0],
    )


def _atmosphere(sc):
    layer = sc.view_layers[0]
    layer.pass_alpha_threshold = 0
    layer.use_pass_z = True
    layer.use_pass_position = True
    sc.use_nodes = True
    tree = sc.node_tree
    tree.nodes.clear()
    link = tree.links.new

    def node(code, name, x, y):
        return _node(tree, "CompositorNode" + code, name, x, y)

    source = node("RLayers", "Scene", -1125, 0)
    height = node("SeparateXYZ", "WorldHeight", -830, -345)
    link(source.outputs["Position"], height.inputs[0])
    density = node("MapRange", "HeightFog", -610, -345)
    link(height.outputs["Z"], density.inputs[0])
    density.use_clamp = True
    for i, val in enumerate((0, 58, 1.0, 0.56), 1):
        density.inputs[i].default_value = val
    path = node("Math", "OpticalPath", -395, -338)
    path.operation = "MULTIPLY"
    link(density.outputs[0], path.inputs[0])
    # 深度取玻璃首个交点，防止透明光路把远雾的亮点混进前景窗格。
    fog = node("MapRange", "DepthFade", -620, -630)
    fog.use_clamp = True
    link(source.outputs["Depth"], fog.inputs[0])
    visible = node("Math", "Finite", -581, -830)
    visible.operation = "LESS_THAN"
    link(source.outputs["Depth"], visible.inputs[0])
    visible.inputs[1].default_value = 1950
    amount = node("Math", "Fade", -373, -568)
    amount.operation = "MULTIPLY"
    link(visible.outputs[0], amount.inputs[0])
    link(fog.outputs[0], amount.inputs[1])
    link(amount.outputs[0], path.inputs[1])
    depth = node("Math", "Air", -185, -319)
    depth.operation = "MULTIPLY"
    link(path.outputs[0], depth.inputs[0])
    mist = node("MixRGB", "Atmosphere", 50, 0)
    link(depth.outputs[0], mist.inputs[0])
    link(source.outputs["Image"], mist.inputs[1])
    bloom = node("Glare", "SoftLight", 282, 0)
    bloom.glare_type = "FOG_GLOW"
    bloom.quality = "HIGH"
    bloom.inputs["Threshold"].default_value = 1.37
    bloom.inputs["Strength"].default_value = 0.078
    bloom.inputs["Size"].default_value = 0.36
    fill = node("Gamma", "Courtyard", 131, 190)
    fill.inputs[1].default_value = 0.855
    link(mist.outputs[0], fill.inputs[0])
    link(fill.outputs[0], bloom.inputs[0])
    ellipse = node("EllipseMask", "Lens", 80, -625)
    ellipse.inputs["Size"].default_value = (1.04, 0.63)
    blur = node("Blur", "Feather", 310, -625)
    blur.filter_type = "GAUSS"
    blur.inputs["Size"].default_value = (292.0, 242.0)
    link(ellipse.outputs[0], blur.inputs[0])
    lens = node("MixRGB", "Falloff", 551, 0)
    lens.blend_type = "MULTIPLY"
    lens.inputs[0].default_value = 0.109
    link(bloom.outputs[0], lens.inputs[1])
    link(blur.outputs[0], lens.inputs[2])
    # 合成阶段使用细颗粒，保持画面中灰亮度。
    flecks = node("Texture", "Silver", 570, -365)
    flecks.texture = bpy.data.textures.new("SilverHalide", type="CLOUDS")
    flecks.texture.noise_scale = 0.00125
    flecks.texture.noise_depth = 0
    flecks.texture.noise_basis = "IMPROVED_PERLIN"
    grain = node("MixRGB", "Grain", 791, 0)
    grain.blend_type = "OVERLAY"
    grain.inputs[0].default_value = 0.034
    link(lens.outputs[0], grain.inputs[1])
    link(flecks.outputs[0], grain.inputs[2])
    link(grain.outputs[0], node("Composite", "Image", 1030, 0).inputs[0])


def change(out: Path, preset: str):
    """修改已装配场景的晨昏参数，不更换纹理或镜头。未知预设引发 KeyError。"""
    sc = bpy.context.scene
    params = PRESETS[preset]
    sc["aot_light"] = preset
    sc["sun_altitude_deg"] = params["altitude"]
    sc["sun_azimuth_deg"] = params["azimuth"]
    sc["local_time"] = params["clock"]
    sun = sc.objects["DaySun"]
    az = math.radians(params["azimuth"])
    toward = Vector(
        (math.sin(az), -math.cos(az), math.tan(math.radians(params["altitude"])))
    )
    sun.location = toward
    sun.rotation_euler = (-toward).to_track_quat("-Z", "Y").to_euler()
    sun.data.color = params["sunlight"]
    sun.data.energy = params["energy"]
    sun["display_name_zh"] = "街区太阳 " + params["clock"]
    flag = sc.objects["CloudFlag"]
    flag.location = Vector((60, 60, 0)) + toward * (125 / toward.z)
    flag.data.materials[0].node_tree.nodes["Transmittance"].inputs[
        3
    ].default_value = params["shadow"]
    nodes = sc.world.node_tree.nodes
    nodes["Rotation"].inputs["Rotation"].default_value = (0, 0, params["rotation"])
    nodes["Light"].inputs["Strength"].default_value = params["skylight"]
    nodes["Tint"].inputs[1].default_value = params["sky"]
    nodes["HorizonColour"].inputs[1].default_value = params["horizon"]
    sc.node_tree.nodes["Air"].inputs[1].default_value = params["air"]
    sc.node_tree.nodes["Atmosphere"].inputs[2].default_value = params["haze"]
    frame(sc, sc.camera.name)
    bpy.context.view_layer.update()


def _crest_camera(sc, district):
    from aotgen.layout.garrison import CENTER_Z

    key = "Garrison"
    camera = bpy.data.cameras.new(key)
    obj = bpy.data.objects.new(key, camera)
    sc.collection.objects.link(obj)
    mark(obj, key, "camera", "驻屯兵团双玫瑰近景", cell="GLOBAL")
    gx, gy, _ = district["inner_gate_m"]
    y = gy - district["wall_thickness_parameter_m"] / 2 - 1.60
    obj.location = (gx, y - 14.25, CENTER_Z - 0.50)
    obj.rotation_euler = Vector((0, 14.25, 0.50)).to_track_quat("-Z", "Y").to_euler()
    camera.lens = 50
    camera.sensor_width = 36
    camera.clip_end = 2000


def setup(spec, seed, out: Path, preset: str):
    """为空场景装配固定机位与晨昏预设，纹理来自输出目录。缺资源立即报错。"""
    sc = bpy.context.scene
    sc.name = "Shiganshina_M3"
    sc.unit_settings.system = "METRIC"
    sc.unit_settings.scale_length = 1
    sc.eevee.taa_samples = 4
    sc.render.engine = "CYCLES"
    budget = spec["budgets"]["offline"]
    sc.render.resolution_x, sc.render.resolution_y = budget["resolution_px"]
    sc.render.resolution_percentage = 100
    sc.render.image_settings.file_format = "PNG"
    sc.render.image_settings.color_mode = "RGB"
    sc.render.use_persistent_data = True
    sc.render.use_simplify = True
    sc.cycles.use_camera_cull = True
    sc.cycles.camera_cull_margin = 0.32
    sc.cycles.samples = budget["samples_max"]
    sc.cycles.use_adaptive_sampling = True
    sc.cycles.adaptive_min_samples = 16
    sc.cycles.adaptive_threshold = 0.018
    sc.cycles.use_denoising = True
    sc.cycles.denoiser = "OPENIMAGEDENOISE"
    sc.cycles.max_bounces = 10
    sc.cycles.diffuse_bounces = 4
    sc.cycles.glossy_bounces = 3
    sc.cycles.transmission_bounces = 10
    sc.cycles.transparent_max_bounces = 12
    sc.cycles.sample_clamp_indirect = 4.0
    sc.cycles.caustics_reflective = False
    sc.cycles.caustics_refractive = False
    sc.cycles.seed = seed
    sc.cycles.device = "GPU"
    sc.view_settings.view_transform = "AgX"
    sc.view_settings.look = "AgX - Medium High Contrast"
    sc.view_settings.exposure = 0.13
    _cameras(spec)
    _crest_camera(sc, spec["district"])
    sc.camera = sc.objects["G1"]
    _sky(sc, out / "textures")
    _clouds(sc, out / "textures")
    _light("DaySun", "SUN", (1, 0, 1), (1, 0.8, 0.6), 5.0, 1.52)
    _atmosphere(sc)
    change(out, preset)
    for screen in bpy.data.screens:
        for area in screen.areas:
            if area.type != "VIEW_3D":
                continue
            space = area.spaces.active
            space.clip_end = 2000
            space.overlay.show_overlays = False
            space.shading.type = "SOLID"
            space.shading.color_type = "MATERIAL"
            space.shading.show_cavity = True
            space.shading.cavity_type = "SCREEN"
            space.region_3d.view_perspective = "CAMERA"
            space.region_3d.view_camera_zoom = 6
    bpy.context.view_layer.update()
