"""复用 M4 的木、石、瓦、灰泥和纹章。主路独立的磨损遮罩按米制对齐。"""

import hashlib
from pathlib import Path
import bpy
from aotgen.layout.finish import balance
from aotgen.materials.street import TILED
from aotgen.materials.paving_mips import PERIOD_M
from . import tracks

PREFIX = "MI_Street_"
TINTS = {
    "cast": ("iron", (0.50, 0.573, 0.62)),
    "band": ("iron", (1.4, 1.37, 1.32)),
    "soot": ("iron", (0.054, 0.057, 0.063)),
    "crimson": ("linen", (0.54, 0.093, 0.078)),
    "ochre": ("linen", (0.91, 0.55, 0.123)),
    "teal": ("linen", (0.075, 0.344, 0.35)),
    "pot": ("ceramic", (0.83, 0.405, 0.178)),
    "petal": ("flower", (1.18, 0.78, 0.65)),
    "rut": ("dirt", (0.62, 0.52, 0.41)),
    "damp": ("stone", (0.42, 0.44, 0.45)),
}


def _color(key, base, factor):
    mat = base.copy()
    mat.name = "Avenue_" + key
    mat.diffuse_color = (*(a * b for a, b in zip(base.diffuse_color, factor)), 1)
    if not mat.use_nodes:
        return mat
    tree = mat.node_tree
    surface = next(n for n in tree.nodes if n.type == "BSDF_PRINCIPLED")
    socket = surface.inputs["Base Color"]
    tint = tree.nodes.new("ShaderNodeMixRGB")
    tint.blend_type = "MULTIPLY"
    tint.location = (surface.location.x - 230, surface.location.y + 310)
    tint.inputs[0].default_value = 1
    tint.inputs[2].default_value = (*factor, 1)
    tree.links.new(socket.links[0].from_socket, tint.inputs[1])
    tree.links.new(tint.outputs[0], socket)
    return mat


def _street_layer(mat, image):
    clone = mat.copy()
    clone.name = "Avenue_" + mat.name.removeprefix(PREFIX)
    if not clone.use_nodes:
        return clone
    masks = [
        n
        for n in clone.node_tree.nodes
        if n.type == "TEX_IMAGE" and n.image.name.startswith("T_LaneTracks")
    ]
    if len(masks) != 1:
        raise ValueError(f"缺道路痕迹输入 {clone.name}")
    path = masks[0]
    mapping = path.inputs[0].links[0].from_node
    height = tracks.CELL * tracks.COUNT
    mapping.inputs["Scale"].default_value = (1 / tracks.WIDTH, 1 / height, 1)
    mapping.inputs["Location"].default_value = (
        -tracks.LEFT / tracks.WIDTH,
        -tracks.BOTTOM / height,
        0,
    )
    path.image = image
    path.extension = "CLIP"
    return clone


def load(source, folder, walk):
    """导入只读库的共享资源。步行版仅保留每种材料的实体色。"""
    materials = {}
    for file in sorted((source / "v13/assets/materials").glob(PREFIX + "*.blend")):
        key = file.stem.removeprefix(PREFIX)
        with bpy.data.libraries.load(str(file), link=True) as (_, target):
            target.materials = [file.stem]
        base = target.materials[0]
        if walk:
            mat = bpy.data.materials.new("Solid_" + key)
            mat.diffuse_color = base.diffuse_color
            mat["uv_repeat"] = float(base["uv_repeat"])
        else:
            mat = base
        materials[key] = mat
    for key, (orig, factor) in TINTS.items():
        materials[key] = _color(key, materials[orig], factor)
    image = None
    if not walk:
        image = bpy.data.images.load(str(folder / (tracks.NAME + ".png")))
        image.colorspace_settings.name = "Non-Color"
    for key in ("cobble", "paving", "dirt"):
        materials["av_" + key] = _street_layer(materials[key], image)
    return materials


def mapping(model, name, palette, quality):
    """瓦片独立坐标保持瓦距。低档仅减少底图密度。路面大图沿全街连续。"""
    if name.startswith("AV_"):
        for i, (key, face) in enumerate(zip(model.keys, model.faces, strict=True)):
            if key not in ("paving", "cobble", "dirt"):
                continue
            pts = [model.verts[j] for j in face]
            if max(p[2] for p in pts) - min(p[2] for p in pts) > 0.21:
                continue
            uv = [(x / PERIOD_M, y / PERIOD_M) for x, y, _ in pts]
            if (
                abs(sum(a * d - c * b for (a, b), (c, d) in zip(uv, uv[1:] + uv[:1])))
                > 1e-9
            ):
                model.uv[i] = uv
                model.keys[i] = "av_" + key
    if not TILED.isdisjoint(model.keys):
        model.roof_uv = [point for ring in model.uv for point in ring]
    if model.lod and not name.startswith("AV_"):
        balance(model, palette, quality)


def embed(walk):
    """清理库引用并将渲染所需图像写入文件。返回所用图像与来源校验值。"""
    if bpy.ops.object.make_local(type="ALL") != {"FINISHED"}:
        raise ValueError("图像本地化失败")
    for group in (
        bpy.data.meshes,
        bpy.data.materials,
        bpy.data.images,
        bpy.data.node_groups,
    ):
        for item in group:
            if not item.library:
                item.use_fake_user = False
    bpy.data.orphans_purge(do_local_ids=True, do_linked_ids=True, do_recursive=True)
    files = {}
    unique = {}
    for image in list(bpy.data.images):
        if image.source != "FILE" or not image.users:
            continue
        if walk:
            raise ValueError("步行版残留贴图 " + image.name)
        path = Path(bpy.path.abspath(image.filepath, library=image.library)).resolve(
            strict=True
        )
        ident = (path.name, image.colorspace_settings.name)
        if ident in unique:
            image.user_remap(unique[ident])
            continue
        unique[ident] = image
        data = path.read_bytes()
        files[image.name] = dict(
            file=path.name,
            sha256=hashlib.sha256(data).hexdigest(),
            bytes=len(data),
            colorspace=ident[1],
            source="V14" if path.stem == tracks.NAME else "M4",
        )
        image.pack(data=data, data_len=len(data))
        image.filepath_raw = "//textures/" + path.name
    bpy.data.orphans_purge(do_local_ids=True, do_linked_ids=True, do_recursive=True)
    return files
