"""在空白 Blender 里布置米制样品，FBX 层一次性转换为厘米。"""

import bpy
import numpy as np

from aotgen.core.library_io import mark
from aotgen.materials.library import _linear
from aotgen.materials.street import SCANS
from aotgen.materials.wear import bake
from .atlas import write_layers
from .samples import SOURCE_VERSION


def _empty_scene():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    scene = bpy.context.scene
    scene.unit_settings.system = "METRIC"
    scene.unit_settings.scale_length = 1.0
    return scene


def _attach(name, sample, data, kind, lod):
    obj = bpy.data.objects.new(name, data)
    mark(obj, sample.asset, kind, sample.label, lod)
    bpy.context.scene.collection.objects.link(obj)
    return obj


def _mesh(model, name):
    data = bpy.data.meshes.new(name)
    data.from_pydata(model.verts, [], model.faces)
    if data.validate(verbose=False) or any(face.area <= 0 for face in data.polygons):
        raise ValueError(f"无效网格 {name}")
    data.update()
    return data


def _bind(data, keys):
    materials = sorted(set(keys))
    for key in materials:
        f = SCANS[key]
        name = "MI_Street_" + key
        mat = bpy.data.materials.get(name)
        if mat is None:
            mat = bpy.data.materials.new(name)
            mark(mat, name, "material", f.label, "ROOT")
            mat.diffuse_color = _linear(f.tone)
            mat.roughness = f.roughness
            mat.metallic = f.metal
            mat["master_slot"] = f.master
        if mat["master_slot"] != f.master:
            raise ValueError("材质与登记槽不符 " + name)
        data.materials.append(mat)
    ids = {k: i for i, k in enumerate(materials)}
    data.polygons.foreach_set(
        "material_index", np.asarray([ids[k] for k in keys], dtype="i")
    )


def _vertex_masks(data):
    # FBX 顶点色承载建模阶段的烘焙遮罩，不依赖 Blender 着色节点。
    attr = bake(data)
    values = np.ones((len(data.vertices), 4), dtype="f")
    raw = np.empty(len(data.vertices) * 3, dtype="f")
    attr.data.foreach_get("vector", raw)
    values[:, :3] = raw.reshape(-1, 3)
    if not np.isfinite(values).all() or values.min() < 0 or values.max() > 1.00001:
        raise ValueError("局部风化遮罩超出范围")
    data.color_attributes.new(name="Wear", type="FLOAT_COLOR", domain="POINT")
    data.color_attributes["Wear"].data.foreach_set("color", values.ravel())
    data.color_attributes.active_color_index = 0


def _lod(group, sample, model, budget):
    index = "LOD" + str(model.lod)
    name = sample.asset + "_" + index
    data = _mesh(model, name)
    _bind(data, model.keys)
    uv = write_layers(data, model, budget, sample.lightmap)
    _vertex_masks(data)
    obj = _attach(name, sample, data, "mesh", index)
    obj.parent = group
    return dict(
        name=name,
        level=index,
        triangles=len(data.loop_triangles),
        materials=[m.name for m in data.materials],
        **uv,
    )


def _bounds(data):
    pts = np.asarray([tuple(v.co) for v in data.vertices])
    return np.stack((pts.min(axis=0), pts.max(axis=0))).tolist()


def export_sample(folder, sample, budget):
    """每件写一个 FBX，返回实际装配信息及碰撞配对。无效几何或缺失 LOD 时拒绝交付。"""
    _empty_scene()
    group = _attach(sample.asset, sample, None, "lod_group", "ROOT")
    group["fbx_type"] = "LodGroup"
    lods = [
        _lod(group, sample, model, budget["texel_px_per_m"]) for model in sample.models
    ]
    if not lods[0]["triangles"] > lods[1]["triangles"] > lods[2]["triangles"] > 0:
        raise ValueError(f"{sample.asset} 三档面数不递减")
    base = bpy.data.objects[lods[0]["name"]]
    limit = "prop" if sample.kind == "prop" else "standard_building"
    if len(base.data.polygons) > budget["lod0_faces_max"][limit]:
        raise ValueError("样品超过面数预算 " + sample.asset)
    collisions = []
    for i, hull in enumerate(sample.hulls):
        name = f"UCX_{base.name}_{i:02}"
        obj = _attach(name, sample, _mesh(hull, name), "collider", "COLLISION")
        collisions.append(
            dict(name=obj.name, render_mesh=base.name, bounds_m=_bounds(obj.data))
        )
    bpy.context.view_layer.update()
    path = folder / "fbx" / (sample.asset + ".fbx")
    result = bpy.ops.export_scene.fbx(
        filepath=str(path),
        check_existing=False,
        use_selection=False,
        object_types={"MESH", "EMPTY"},
        global_scale=1.0,
        apply_unit_scale=True,
        apply_scale_options="FBX_SCALE_NONE",
        bake_space_transform=True,
        axis_forward="Y",
        axis_up="Z",
        bake_anim=False,
        use_custom_props=True,
        mesh_smooth_type="FACE",
        colors_type="LINEAR",
        use_triangles=True,
        use_mesh_modifiers=False,
        path_mode="STRIP",
        embed_textures=False,
    )
    if result != {"FINISHED"} or not path.is_file():
        raise RuntimeError("FBX 导出失败 " + sample.asset)
    return dict(
        aot_asset_id=sample.asset,
        aot_kind=sample.kind,
        version=SOURCE_VERSION,
        display_name_zh=sample.label,
        source=sample.source,
        lods=lods,
        bounds_m=_bounds(base.data),
        collisions=collisions,
        fbx=path.relative_to(folder).as_posix(),
    )
