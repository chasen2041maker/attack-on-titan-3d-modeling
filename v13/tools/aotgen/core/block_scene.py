"""引用白模库。主文件仅装配集合，不复制网格。"""

import bpy

from aotgen.core.library_io import mark
from aotgen.lighting import block as studio

NAME = "shiganshina-m2.blend"


def link(out, assets, spec, seed):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    scene = bpy.context.scene
    folder = out / "v13/assets/kits/building"
    for item in assets:
        cell = item["cell"]
        group = bpy.data.collections.new(cell)
        mark(group, cell, "sector", "分区", cell=cell)
        scene.collection.children.link(group)
        asset = item["asset"]
        names = [f"{asset}_LOD{i}" for i in range(3)] + ["COL_" + cell]
        with bpy.data.libraries.load(str(folder / (asset + ".blend")), link=True) as (
            source,
            target,
        ):
            if not set(names) <= set(source.collections):
                raise ValueError(cell)
            target.collections = names
        for coll in target.collections:
            lod = coll["aot_lod"]
            obj = bpy.data.objects.new(coll.name, None)
            obj.instance_type = "COLLECTION"
            obj.instance_collection = coll
            obj.location = item["origin"]
            obj.empty_display_size = 0.07
            obj.hide_render = lod != "LOD0"
            kind = "collider" if lod == "COLLISION" else "cell"
            mark(obj, asset, kind, "单元实例", lod, cell)
            group.objects.link(obj)
    studio.setup(spec, seed)
    for obj in scene.objects:
        if obj.get("aot_kind") in ("cell", "collider"):
            obj.hide_set(obj["aot_lod"] != "LOD1")
    bpy.context.view_layer.update()


def save(out):
    bpy.context.preferences.filepaths.save_version = 0
    for lib in bpy.data.libraries:
        if not lib.parent:
            lib.filepath = bpy.path.relpath(lib.filepath, start=str(out))
    if bpy.ops.wm.save_as_mainfile(
        filepath=str(out / NAME), compress=True, relative_remap=False
    ) != {"FINISHED"}:
        raise RuntimeError("街区主场景保存失败")
