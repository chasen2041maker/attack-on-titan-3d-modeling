"""M1 贴图材质。所有图像保持外链，导入本模块不需要 bpy。"""

from pathlib import Path
from .palette import FINISH, MASTER, MASTER_SLOTS, MID
from .groups import Graph
from .prepare import records, BAKES, SOURCES
from .weather_bake import MASK

__all__ = [
    "MASTER",
    "MASTER_SLOTS",
    "create",
    "sources",
    "set_enhancement",
    "bake_wear",
]


def sources(key):
    """按已登记的材质键返回资产来源列表，未知键抛 KeyError。"""
    scan = FINISH[key].scan
    items = [
        dict(
            kind="external",
            reference=r["url"],
            license=r["license"],
            license_url=r["license_url"],
            sha256=r["sha256"],
        )
        for r in records(SOURCES)
        if r["surface"] == scan
    ]
    if len(items) != 3:
        raise ValueError(f"Missing PBR maps: {scan}")
    for r in records(BAKES):
        items.append(
            dict(
                kind="authored",
                reference=r["reference"],
                license=r["license"],
                sha256=r["sha256"],
            )
        )
    return items


def _linear(hexcode):
    def channel(start):
        c = int(hexcode[start : start + 2], 16) / 255
        return c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4

    return tuple(channel(i) for i in (0, 2, 4)) + (1.0,)


def _image(g, folder, name, uv, pos):
    import bpy

    row = next(
        r for r in records(BAKES if name == MASK else SOURCES) if r["id"] == name
    )
    path = folder / row["file"]
    if not path.is_file():
        raise FileNotFoundError(path)
    img = bpy.data.images.load(str(path), check_existing=True)
    if img.colorspace_settings.name != row["space"]:
        img.colorspace_settings.name = row["space"]
    if list(img.size) != row["dimensions_px"]:
        raise ValueError(f"{name}: {list(img.size)} vs {row['dimensions_px']}")
    img.name = name
    node = g.node("TexImage", pos, name)
    node.image = img
    g.feed(node, 0, uv)
    return node.outputs["Color"]


def _sample(g, folder, finish):
    from math import pi

    uv = g.node("UVMap", (-2380, 200))
    uv.uv_map = "UV0"
    mapping = g.node("Mapping", (-2130, 270))
    g.feed(mapping, 0, uv.outputs[0])
    g.feed(mapping, "Scale", (finish.repeat, finish.repeat, 1))
    if finish.master == "M_Timber":
        g.feed(mapping, "Rotation", (0, 0, pi / 2))

    def fetch(channel, y):
        return _image(
            g, folder, f"T_{finish.scan}_{channel}", mapping.outputs[0], (-1850, y)
        )

    return fetch("BaseColor", 710), fetch("ARM", 350), fetch("NormalGL", -20)


def _base(g, f, images):
    # 实拍灰度调制手工色稿，刻意保留色稿本身，不重复给木色表面叠加拍摄时的棕色。
    color, arm, normal = images
    grey = g.node("RGBToBW", (-1530, 700))
    g.feed(grey, 0, color)
    ao, rough, _ = g.split((-1510, 320), arm)
    mid, mid_roughness = MID[f.scan]
    gain = g.math(
        "MULTIPLY_ADD", (-1300, 750), grey.outputs[0], f.contrast / mid, 1 - f.contrast
    )
    grain = g.math("MAXIMUM", (-1090, 750), gain, 0.10)
    tone = g.mix((-860, 690), "MULTIPLY", 1, _linear(f.tone), grain, "中间调")
    wash = g.math("MULTIPLY_ADD", (-1240, 415), ao, 0.22, 0.78)
    base = g.mix((-620, 680), "MULTIPLY", 1, tone, wash, "烘焙表面遮蔽")
    response = 0.10 if f.master == "M_Glass" else 0.81
    roughness = g.math(
        "MULTIPLY_ADD",
        (-1200, 120),
        rough,
        response,
        f.roughness - response * mid_roughness,
        clamp=True,
    )
    if f.master == "M_Timber":
        # 采样点绕 Z 旋转正九十度，法线 XY 分量须旋回原始 UV0 切线空间。
        r, gc, b = g.split((-1500, -230), normal)
        inverted = g.math("SUBTRACT", (-1290, -225), 1, r)
        channels = g.node("CombineXYZ", (-1070, -210))
        for i, v in enumerate((gc, inverted, b)):
            g.feed(channels, i, v)
        normal = channels.outputs[0]
    tangent = g.node("NormalMap", (-820, -190), "OpenGL")
    tangent.uv_map = "UV0"
    g.feed(tangent, "Strength", f.normal)
    g.feed(tangent, "Color", normal)
    return base, roughness, tangent.outputs[0], ao


def _weather_uv(g):
    position = g.node("NewGeometry", (-2280, -660)).outputs["Position"]
    x, y, z = g.split((-2060, -660), position)
    # 雨痕使用米制位置竖投；与每面随机旋转的木纹 UV 分开。
    horizontal = g.math("ADD", (-1840, -690), x, y)
    u = g.math("MULTIPLY", (-1620, -650), horizontal, 0.246)
    v = g.math("MULTIPLY", (-1620, -920), z, 0.236)
    uv = g.node("CombineXYZ", (-1400, -690))
    g.feed(uv, 0, u)
    g.feed(uv, 1, v)
    return uv.outputs[0]


def _enhance(g, folder, f, base, ao):
    mask = _image(g, folder, MASK, _weather_uv(g), (-1150, -710))
    rain, cloud, moss = g.split((-855, -680), mask)
    current = g.visit("NG_MacroVariation", (-370, 390), base, cloud)
    current = g.visit("NG_Weathering", (-120, 380), current, ao, cloud)
    if f.master in {"M_Stone", "M_Timber", "M_Plaster", "M_RoofTile", "M_Metal"}:
        current = g.visit("NG_RainStreaks", (125, 360), current, rain, cloud)
    if f.master in {"M_Stone", "M_Timber", "M_Plaster", "M_Cobble"}:
        current = g.visit("NG_Moss", (370, 330), current, moss)
    final = g.mix((635, 620), "MIX", f.weather, base, current, "增强层开关")
    final.node.name = "blender_enhancement"
    return final


def _window(g, color, roughness, normal):
    # 近似薄窗片，菲涅耳只在正面反射一次。照明与相机透射不改变方向。
    reflection = g.node("BsdfAnisotropic", (950, 650), "窗面光泽")
    g.feed(reflection, "Color", color)
    g.feed(reflection, "Roughness", roughness)
    g.feed(reflection, "Normal", normal)
    clear = g.node("BsdfTransparent", (940, 260))
    g.feed(clear, "Color", color)
    fresnel = g.node("Fresnel", (710, -110))
    g.feed(fresnel, "Normal", normal)
    g.feed(fresnel, "IOR", 1.46)
    shadow = g.node("LightPath", (390, -480)).outputs["Is Shadow Ray"]
    back = g.node("NewGeometry", (405, -80)).outputs["Backfacing"]
    skip = g.math("MAXIMUM", (700, -370), shadow, back)
    front = g.math("SUBTRACT", (920, -355), 1, skip)
    # 手工窗片的正面亮带略宽，掠射角保持菲涅耳过渡。
    coated = g.math("MULTIPLY", (930, -100), 1.65, fresnel.outputs[0], clamp=True)
    weight = g.math("MULTIPLY", (1140, -95), front, coated)
    out = g.node("MixShader", (1360, 530))
    g.feed(out, 0, weight)
    g.feed(out, 1, clear.outputs[0])
    g.feed(out, 2, reflection.outputs[0])
    return out.outputs[0]


def _finish_shader(g, f, color, roughness, normal):
    bsdf = g.node("BsdfPrincipled", (920, 670), f.label)
    for k, value in (
        ("Base Color", color),
        ("Roughness", roughness),
        ("Normal", normal),
        ("Metallic", f.metal),
    ):
        g.feed(bsdf, k, value)
    if f.master == "M_Emission":
        g.feed(bsdf, "Emission Color", color)
        g.feed(bsdf, "Emission Strength", 3.4)
    if f.master == "M_Fabric":
        g.feed(bsdf, "Sheen Weight", 0.27)
    if f.master == "M_Ceramic":
        g.feed(bsdf, "Coat Weight", 0.27)
    if f.master == "M_Glass":
        g.feed(bsdf, "IOR", 1.46)
        g.feed(bsdf, "Transmission Weight", 1)
    if f.master not in {"M_Glass", "M_Leaf"}:
        return bsdf.outputs[0]
    secondary = g.node(
        "BsdfTransparent" if f.master == "M_Glass" else "BsdfTranslucent", (950, -205)
    )
    g.feed(secondary, "Color", color)
    mix = g.node("MixShader", (1310, 570))
    g.feed(mix, 1, bsdf.outputs[0])
    g.feed(mix, 2, secondary.outputs[0])
    amount = 0.21
    if f.master == "M_Glass":
        # 只有阴影光线直通。相机射线须在入射面与出射面成对折射，避免室内重影。
        amount = g.node("LightPath", (940, -450)).outputs["Is Shadow Ray"]
    g.feed(mix, 0, amount)
    return mix.outputs[0]


def create(key, folder):
    """从绝对目录加载已校验贴图并创建材质。未知键、图片缺失及错误尺寸均抛错。"""
    import bpy

    folder = Path(folder)
    if not folder.is_absolute():
        raise ValueError("贴图目录必须为绝对路径")
    f = FINISH[key]
    mat = bpy.data.materials.new("MI_" + key)
    mat.use_nodes = True
    mat.diffuse_color = _linear(f.tone)
    mat.roughness = f.roughness
    mat.metallic = f.metal
    mat["aot_kind"] = "material"
    mat["aot_lod"] = "ROOT"
    mat["aot_cell"] = "LIBRARY"
    mat["aot_asset_id"] = "MI_" + key
    mat["display_name_zh"] = f.label
    mat["master_slot"] = MASTER[key]
    mat["blender_enhancement"] = True
    mat["weather_strength"] = f.weather
    g = Graph(mat.node_tree)
    g.tree.nodes.clear()
    base, rough, normal, ao = _base(g, f, _sample(g, folder, f))
    final = _enhance(g, folder, f, base, ao)
    if key == "glass":
        shader = _window(g, final, rough, normal)
    else:
        shader = _finish_shader(g, f, final, rough, normal)
    g.feed(g.node("OutputMaterial", (1590, 600)), 0, shader)
    return mat


def set_enhancement(enabled):
    """统一开关当前工程中可写的 M1 材质增强组，返回更改数量。链接库应在源文件处理。"""
    import bpy

    if not isinstance(enabled, bool):
        raise TypeError("blender_enhancement 必须为布尔值")
    count = 0
    for material in bpy.data.materials:
        if material.library or "weather_strength" not in material:
            continue
        material["blender_enhancement"] = enabled
        node = material.node_tree.nodes["blender_enhancement"]
        node.inputs[0].default_value = material["weather_strength"] if enabled else 0.0
        count += 1
    return count


def bake_wear(mesh):
    """按模块烘焙局部遮蔽与曲率。传入已构造的 bpy.types.Mesh，返回生成的属性。"""
    from .wear import bake

    return bake(mesh)
