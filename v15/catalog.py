"""把所有尺度版本分别存入同一素材文件，漫游工程只引用需要的网格。"""

from pathlib import Path
import sys
import json
import gc
import bpy

sys.path.insert(0, str(Path(__file__).resolve().parent))
sys.path.insert(1, str(Path(__file__).resolve().parents[1] / "v14"))
sys.path.insert(2, str(Path(__file__).resolve().parents[1] / "v13/tools"))

import pasture
import woodland
from reach.scrub import shrub
import farmstead
from aotgen.core.block_assets import _geo
from avenue import surfaces
from clay.build import specification


def leaves(palette):
    for key, color in pasture.COLORS.items():
        m = bpy.data.materials.new("M_" + key)
        palette[key] = m
        m["uv_repeat"] = 1.0
        m.diffuse_color = (*color, 1)
        m.use_nodes = True
        n = m.node_tree.nodes
        n.clear()

        def node(kind, x, y):
            item = n.new("ShaderNode" + kind)
            item.location = x, y
            return item

        mix = node("MixShader", 20, 0)
        mix.inputs[0].default_value = 0.26
        for j, name in enumerate(("BsdfDiffuse", "BsdfTranslucent")):
            shader = node(name, -255, 112 - j * 246)
            shader.inputs[0].default_value = (*color, 1)
            m.node_tree.links.new(shader.outputs[0], mix.inputs[j + 1])
        out = node("OutputMaterial", 241, 0)
        m.node_tree.links.new(mix.outputs[0], out.inputs[0])


def models():
    for lod in range(4):
        if lod == 0:
            yield "ancient", 0, lod, woodland.ancient(lod)
        for kind in woodland.SPECIES:
            for i in range(3):
                yield kind, i, lod, woodland.tree(kind, i, lod)
        if lod > 0:
            yield "ancient", 0, lod, woodland.ancient(lod)
        if lod > 2:
            continue
        for kind in (*pasture.KINDS, "hedge"):
            for i in range(3):
                yield (
                    kind,
                    i,
                    lod,
                    pasture.hedge(i, lod)
                    if kind == "hedge"
                    else pasture.patch(kind, i, lod),
                )
        for i in range(3):
            yield "scrub", i, lod, shrub(i, lod)
        for kind in farmstead.KINDS:
            for i in range(3):
                yield kind, i, lod, farmstead.build(kind, i, lod)


def store(group, palette, budget, key, model):
    surfaces.mapping(model, key, palette, budget)
    data = _geo(key, model, (0, 0, 0), palette, None)
    obj = bpy.data.objects.new(key, data)
    group.objects.link(obj)
    return obj


def create(m4, folder):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    palette = surfaces.load(m4, folder, False)
    leaves(palette)
    budget = specification()["budgets"]["quality"]["texel_px_per_m"]
    scene = bpy.context.scene
    scene.unit_settings.system = "METRIC"
    scene["stage"] = "V15"
    inventory = {}
    groups = []
    for lod in range(4):
        g = bpy.data.collections.new("LOD_" + str(lod))
        groups.append(g)
        scene.collection.children.link(g)
    for k, (kind, variant, lod, model) in enumerate(models()):
        key = f"AS_{kind}_{variant}_L{lod}"
        obj = store(groups[lod], palette, budget, key, model)
        obj["species_or_type"] = kind
        obj["variant"] = variant
        obj["level"] = lod
        obj["basis"] = "场景推定"
        obj.asset_mark()
        obj.asset_data.description = f"V15 · {kind} · 原点在地面 · {variant + 1} 号形态"
        obj.asset_data.tags.new("LOD" + str(lod))
        idx = len(groups[lod].objects) - 1
        obj.location = ((idx % 9) * 30, (idx // 9) * 32, 0)
        inventory[key] = dict(
            vertices=len(model.verts),
            triangles=sum(len(f) - 2 for f in model.faces),
            uv=len(obj.data.uv_layers),
            height=max(v[2] for v in model.verts),
            materials=sorted(set(model.keys)),
        )
        if k % 15 == 0:
            print("ASSET", k, key, flush=True)
            gc.collect()
    images = surfaces.embed(False)
    bpy.context.view_layer.update()
    for g in groups[1:]:
        bpy.context.view_layer.layer_collection.children[g.name].exclude = True
    for screen in bpy.data.screens:
        for a in screen.areas:
            if a.type == "VIEW_3D":
                space = a.spaces.active
                space.shading.color_type = "MATERIAL"
                space.overlay.show_overlays = False
                space.region_3d.view_distance = 43
                space.region_3d.view_location = (0, 0, 8)
                space.clip_end = 1000
    (folder / "assets.json").write_text(
        json.dumps(
            {"items": inventory, "images": images}, ensure_ascii=False, indent=2
        ),
        encoding="utf8",
    )
    bpy.context.preferences.filepaths.save_version = 0
    if bpy.ops.wm.save_as_mainfile(
        filepath=str(folder / "scenery.blend"), compress=True
    ) != {"FINISHED"}:
        raise IOError("素材库未写入")
    print("LIBRARY", len(inventory), len(images))


if __name__ == "__main__":
    create(*map(Path, sys.argv[sys.argv.index("--") + 1 :]))
