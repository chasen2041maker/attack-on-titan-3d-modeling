"""M3 街区表面。重复利用药剂铺材质基础层，将风化与光线响应分开。"""

import json
from pathlib import Path

from . import street_detail as detail
from .groups import Graph
from .library import _base, _finish_shader, _linear, _window
from .palette import FINISH, Finish
from .paving_mips import MIPS, bake_levels
from .prepare import BAKES, SOURCES, records
from .street_bakes import ROOF, WATER, bake
from .weather_bake import MASK

SCANS = {
    "rose": Finish(
        "M_Metal", "胭脂红烤漆", "Stone", "810e1c", 0.43, 0.34, 0.13, 0.26, 1.15, 0.29
    ),
    "wine": Finish(
        "M_Metal", "绛红花瓣", "Stone", "700c19", 0.40, 0.34, 0.13, 0.26, 1.15, 0.29
    ),
    "edge": Finish(
        "M_Metal", "深色包边", "Stone", "2c1d20", 0.44, 0.48, 0.19, 0.18, 1.15, 0.32
    ),
    "silver": Finish(
        "M_Metal", "银白盾框", "Stone", "ede9da", 0.38, 0.54, 0.36, 0.36, 1.15, 0.36
    ),
    "field": Finish(
        "M_Metal", "灰银盾面", "Stone", "87837c", 0.51, 0.58, 0.28, 0.45, 1.15, 0.22
    ),
    "plaster": FINISH["plaster"],
    "cream": FINISH["ochre"],
    "chalk": FINISH["plaster"]._replace(label="熟石灰", tone="e3dfcf", contrast=0.85),
    "plaster_ochre": FINISH["ochre"]._replace(label="旧赭灰", tone="c99c74"),
    "wall": Finish(
        "M_WallMasonry", "主墙风化石", "Stone", "b2a48f", 0.84, 1.13, 0.89, 0.94, 1.12
    ),
    "stone": FINISH["stone"],
    "quay": FINISH["stone3"]._replace(label="潮岸石", tone="958877"),
    "curb": FINISH["stone2"]._replace(label="路缘石", tone="a19884"),
    "wood": FINISH["wood"]._replace(tone="674632"),
    "dark": FINISH["dark"],
    "trim": FINISH["wood2"],
    "sign": FINISH["oak"]._replace(label="旧木招牌"),
    "shutter_green": FINISH["teal"],
    "shutter_blue": FINISH["teal"]._replace(tone="495d65", label="蓝灰褪漆"),
    "iron": FINISH["iron"],
    "roof": FINISH["roof"]._replace(tone="9a5034"),
    "tile": FINISH["roof2"]._replace(tone="b46642"),
    "slate": FINISH["roof3"]._replace(tone="734843"),
    "shingle": FINISH["roof4"]._replace(tone="965438"),
    "leaf": FINISH["leaf2"]._replace(tone="717d35"),
    "fabric": FINISH["linen"]._replace(label="铁红篷布", tone="a3543f"),
    "linen": FINISH["linen"],
    "curtain": FINISH["linen"]._replace(label="漂白亚麻帘", tone="e8dbba"),
    "glass": FINISH["glass"]._replace(
        tone="e7f1f2", roughness=0.063, normal=0.13, weather=0.37
    ),
    "paving": FINISH["cobble"]._replace(
        label="井市铺石", tone="aa9882", scan="Cobble", contrast=1.14, repeat=1.0
    ),
    "cobble": FINISH["cobble"]._replace(
        tone="978b79", scan="Cobble", contrast=1.19, repeat=1.0
    ),
    "dirt": FINISH["dirt"]._replace(tone="977757"),
    "water": Finish(
        "M_Water", "河心与浅滩", "Plaster", "375c5b", 0.60, 0.49, 0.23, 0.75, 1
    ),
}
SCANS.update(
    {key: SCANS[base]._replace(scan=scan) for key, (base, scan) in MIPS.items()}
)
TILED = {"tile", "roof", "slate"}
MAP_CHANNELS = ("BaseColor", "ARM", "NormalGL")


def _textures(folder):
    street = json.loads((folder / "street_manifest.json").read_text(encoding="utf8"))
    if street["schema_version"] != 1:
        raise ValueError("铺石贴图版本异常")
    sources = (
        *records(SOURCES),
        *records(BAKES),
        *street["textures"],
        *bake(folder),
        *bake_levels(folder),
    )
    index = {row["id"]: row for row in sources}
    if len(index) != len(sources):
        raise ValueError("贴图名称重复")
    return index


def _read(g, folder, index):
    import bpy

    def load(name):
        row = index[name]
        path = folder / row["file"]
        if path.parent != folder or path.stem != name:
            raise ValueError("贴图引用越界")

        def image(uv, loc):
            img = bpy.data.images.load(str(path), check_existing=True)
            if img.colorspace_settings.name != row["space"]:
                img.colorspace_settings.name = row["space"]
            if list(img.size) != row["dimensions_px"]:
                raise ValueError("贴图分辨率不匹配 " + name)
            img.name = name
            n = g.node("TexImage", loc, name)
            n.image = img
            g.feed(n, 0, uv)
            return n.outputs[0]

        return image

    return load


def _base_maps(g, load, f):
    import math

    uv = g.node("UVMap", (-2390, 280))
    uv.uv_map = "UV0"
    coord = uv.outputs[0]
    project = g.node("Mapping", (-2140, 350))
    g.feed(project, 0, coord)
    g.feed(project, "Scale", (f.repeat, f.repeat, 1))
    if f.master == "M_Timber":
        g.feed(project, "Rotation", (0, 0, math.pi / 2))
    uv0 = project.outputs[0]
    maps = [
        load(f"T_{f.scan}_{kind}")(uv0, (-1850, 760 - i * 397))
        for i, kind in enumerate(MAP_CHANNELS)
    ]
    # 原图线性亮度约 0.24，粗糙度均值 0.73。换算为共用的暖灰石材基准。
    adjusted = f
    if f.master == "M_Cobble":
        adjusted = f._replace(scan="Stone", roughness=f.roughness + 0.097)
        maps[0] = g.mix(
            (-1700, 1040), "MULTIPLY", 1, maps[0], (1.23, 1.23, 1.23, 1), "铺石曝光基准"
        )
    channels = _base(g, adjusted, maps)
    if f.master == "M_Cobble":
        # 铺石 UV0 在分区前按世界 XY 连续生成，法线也沿这些轴还原。
        channels[2].node.space = "WORLD"
    return coord, channels


def _mask(g, load, key, p):
    x, y, z = p
    if key in ("dirt", "cobble", "paving", "water"):
        uv = detail.map_xy(g, x, y, (-1670, -687), 0.109, 0.109)
    else:
        h = g.math("ADD", (-2110, -721), x, y)
        uv = detail.map_xy(g, h, z, (-1660, -670), 0.141, 0.142)
    return g.split((-1000, -710), load(MASK)(uv, (-1380, -680)))


def _effects(g, load, key, uv, p, channels, channel, finish):
    base, rough, normal, ao = channels
    rain, cloud, moss = _mask(g, load, key, p)
    color = g.visit("NG_MacroVariation", (-310, 420), base, cloud)
    if key not in {"water", "glass"}:
        color = g.visit("NG_Weathering", (-82, 402), color, ao, cloud)
    if finish.master in {
        "M_WallMasonry",
        "M_Plaster",
        "M_Timber",
        "M_Stone",
        "M_Metal",
        "M_RoofTile",
    }:
        color = g.visit("NG_RainStreaks", (146, 371), color, rain, cloud)
    if finish.master in {
        "M_WallMasonry",
        "M_Plaster",
        "M_Timber",
        "M_Stone",
        "M_Cobble",
    }:
        color = g.visit("NG_Moss", (389, 322), color, moss)
    if key == "wall":
        color = detail.tone_wall(g, p, color, load(MASK), load("T_Plaster_BaseColor"))
    if key == "quay":
        color, rough = detail.tide(g, p, color, rough, load(MASK))
    if key in ("cobble", "paving"):
        # 同一街道的干湿色差跨越铺石重复周期，灰尘降低干燥处的反射。
        wet = g.math("MULTIPLY_ADD", (-65, -1130), cloud, 2.25, -0.86, clamp=True)
        stain = g.math("MULTIPLY", (157, -1020), wet, moss)
        color = g.mix(
            (608, -1120), "MULTIPLY", stain, color, (0.38, 0.33, 0.28, 1), "潮湿铺石"
        )
        rough = g.math("MULTIPLY_ADD", (887, -1140), stain, -0.42, rough, clamp=True)
    if key in TILED:
        tile = g.node("UVMap", (-1790, -1400))
        tile.uv_map = "UV_Tile"
        color, normal = detail.pantiles(
            g, load(ROOF)(tile.outputs[0], (-1530, -1410)), color, normal
        )
    if key == "water":
        color, rough, normal = detail.ripples(
            g, p, color, rough, normal, load(WATER), channel
        )
    if key == "glass":
        color = detail.window(g, uv, color, load("T_Linen_BaseColor"))
    effect = g.mix((1310, 610), "MIX", finish.weather, base, color, "表面风化")
    effect.node.name = "blender_enhancement"
    return effect, rough, normal


def _surface(g, f, color, roughness, normal):
    if f.master == "M_Glass":
        return _window(g, color, roughness, normal)
    if f.master != "M_Water":
        return _finish_shader(g, f, color, roughness, normal)
    node = g.node("BsdfPrincipled", (985, 707), "浑水漫反射与表层菲涅耳")
    g.feed(node, "Base Color", color)
    g.feed(node, "Normal", normal)
    g.feed(node, "Roughness", roughness)
    g.feed(node, "IOR", 1.333)
    g.feed(node, "Specular IOR Level", 0.88)
    g.feed(node, "Coat Weight", 0.25)
    g.feed(node, "Coat Roughness", 0.11)
    g.feed(node, "Coat Normal", normal)
    return node.outputs[0]


def _window_preview(g, color, roughness, normal):
    """预览只算最前面的一层。保留亚麻视差、法线和粗糙度，避免沿街逐窗透明叠绘。"""
    tint = g.mix((1630, -970), "MULTIPLY", 1, color, _linear("40515c"), "窗内暗部")
    gloss = g.math("ADD", (1630, -1220), roughness, 0.12, clamp=True)
    pane = g.node("BsdfPrincipled", (2180, -930), "预览窗面")
    g.feed(pane, "Base Color", tint)
    g.feed(pane, "Roughness", gloss)
    g.feed(pane, "Normal", normal)
    g.feed(pane, "IOR", 1.46)
    preview = g.node("OutputMaterial", (2830, -930), "EEVEE 预览")
    preview.target = "EEVEE"
    g.feed(preview, 0, pane.outputs[0])


def _create(folder, index, key, f, enhanced, channel):
    import bpy

    mat = bpy.data.materials.new("MI_Street_" + key)
    mat.use_nodes = True
    mat.diffuse_color = _linear("40515c" if key == "glass" else f.tone)
    mat.roughness = 0.085 if key == "water" else f.roughness
    mat.metallic = f.metal
    mat["master_slot"] = f.master
    mat["blender_enhancement"] = enhanced
    mat["texture_set"] = f.scan
    mat["weather_strength"] = f.weather if enhanced else 0.0
    mat["uv_repeat"] = f.repeat
    g = Graph(mat.node_tree)
    g.tree.nodes.clear()
    load = _read(g, folder, index)
    pos = g.node("NewGeometry", (-2640, -830)).outputs["Position"]
    p = g.split((-2400, -780), pos)
    uv, channels = _base_maps(g, load, f)
    effect_key = MIPS[key][0] if key in MIPS else key
    material = (
        _effects(g, load, effect_key, uv, p, channels, channel, f)
        if enhanced
        else channels[:3]
    )
    before = set(g.tree.nodes)
    shader = _surface(g, f, *material)
    for n in g.tree.nodes:
        if n not in before:
            n.location.x += 1210
    output = g.node("OutputMaterial", (2830, 690))
    g.feed(output, 0, shader)
    if f.master == "M_Glass":
        output.target = "CYCLES"
        _window_preview(g, *material)
    return mat


def _sources(mat, index):
    names = {n.image.name for n in mat.node_tree.nodes if n.type == "TEX_IMAGE"}
    items = []
    for name in sorted(names):
        row = index[name]
        info = dict(license=row["license"], sha256=row["sha256"])
        if "url" in row:
            info.update(
                kind="external", reference=row["url"], license_url=row["license_url"]
            )
        else:
            info.update(kind="authored", reference=row["reference"])
        items.append(info)
    return items


def _share(directory):
    import bpy

    images = {
        i.name: i
        for i in bpy.data.images
        if i.source == "FILE" and i.users and not i.library
    }
    groups = {n.name: n for n in bpy.data.node_groups if n.users and not n.library}
    db = directory / "T_SurfaceIndex.blend"
    bpy.data.libraries.write(
        str(db),
        set(images.values()) | set(groups.values()),
        path_remap="RELATIVE_ALL",
        fake_user=True,
        compress=True,
    )
    with bpy.data.libraries.load(str(db), link=True) as (_, items):
        items.images = sorted(images)
        items.node_groups = sorted(groups)
    for img in items.images:
        images[img.name].user_remap(img)
    for group in items.node_groups:
        groups[group.name].user_remap(group)


def finishes(base, enhanced=True, spec=None, life_seed=None):
    """根据工程资产根目录输出独立材质库。关闭增强时只连基础贴图。返回外链材质字典，缺少数据时抛错。"""
    import bpy
    from ..core.assembly import metadata
    from ..core.library_io import _write

    if not isinstance(enhanced, bool):
        raise TypeError("增强层必须为布尔值")
    if spec is None:
        src = (
            Path(__file__).resolve().parents[3]
            / "spec/districts/shiganshina/district.json"
        )
        channel = json.loads(src.read_text(encoding="utf8"))["canal"]
    else:
        channel = spec["district"]["canal"]
    base = Path(base).resolve()
    folder = base.parents[1] / "textures"
    directory = base / "materials"
    directory.mkdir(parents=True, exist_ok=True)
    index = _textures(folder)
    palette = dict(SCANS)
    if life_seed is not None:
        from . import life

        palette.update(life.PALETTE)
        index.update(life.maps(folder, spec, life_seed))
    made = {
        key: _create(folder, index, key, f, enhanced, channel)
        for key, f in palette.items()
    }
    if life_seed is not None:
        for key, mat in made.items():
            life.decorate(mat, key, folder, index, spec, enhanced)
    _share(directory)
    for key, mat in made.items():
        f = palette[key]
        data = metadata(
            mat.name,
            f.label,
            "material",
            "materials",
            {f.master: mat.name},
            _sources(mat, index),
        )
        data["blender_enhancement"] = enhanced
        data["evidence"] = [
            dict(
                level="推断",
                claim="街区表面色调和老化程度按图像资料及美术方案推定。",
                reference="v13/docs/materials_m3.md",
            )
        ]
        if life_seed is not None:
            data["evidence"][0]["reference"] = "v13/docs/reports/M4.md"
        _write(directory, mat, data)
    bpy.ops.wm.read_factory_settings(use_empty=True)
    result = {}
    for key in palette:
        name = "MI_Street_" + key
        with bpy.data.libraries.load(str(directory / (name + ".blend")), link=True) as (
            _,
            target,
        ):
            target.materials = [name]
        result[key] = target.materials[0]
    return result
