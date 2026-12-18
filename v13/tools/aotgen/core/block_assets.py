"""白模阶段将单元作为静态资产。每栋楼和市政构件有独立部件与跨格标识。"""

from collections import defaultdict
import re

import bpy
import numpy as np

from aotgen.core.assembly import metadata, catalog_id
from aotgen.core.library_io import mark, uv_layers, _write
from aotgen.core.geometry import Mesh
from aotgen.core.sectors import split, split_collision, label, origin
from aotgen.layout import block, waterfront
from aotgen.layout.waterfront_height import wharf, WHARF_WIDTH, WHARF_Z
from aotgen.building.terrace import house, profile, signature


# 白模配色用线性反射率。不同材质族在单色灯下仍能辨识。
CLAY = {
    "plaster": ("M_Plaster", (0.764, 0.740, 0.677)),
    "chalk": ("M_Plaster", (0.825, 0.814, 0.776)),
    "cream": ("M_Plaster", (0.694, 0.660, 0.586)),
    "wall": ("M_WallMasonry", (0.55, 0.542, 0.508)),
    "stone": ("M_Stone", (0.551, 0.532, 0.486)),
    "wood": ("M_Timber", (0.349, 0.312, 0.261)),
    "dark": ("M_Timber", (0.177, 0.158, 0.134)),
    "trim": ("M_Timber", (0.495, 0.444, 0.377)),
    "iron": ("M_Metal", (0.178, 0.177, 0.165)),
    "roof": ("M_RoofTile", (0.394, 0.356, 0.312)),
    "tile": ("M_RoofTile", (0.498, 0.447, 0.382)),
    "slate": ("M_RoofTile", (0.29, 0.298, 0.291)),
    "leaf": ("M_Leaf", (0.375, 0.394, 0.324)),
    "fabric": ("M_Fabric", (0.712, 0.677, 0.595)),
    "linen": ("M_Fabric", (0.437, 0.400, 0.337)),
    "glass": ("M_Glass", (0.098, 0.117, 0.121)),
    "paving": ("M_Cobble", (0.564, 0.542, 0.496)),
    "water": ("M_Water", (0.205, 0.322, 0.342)),
}
SOURCE = [
    dict(kind="authored", license="Project original", reference="v13/tools/aotgen")
]


def record(name, zh, kind, catalog, slots, extra=None):
    data = metadata(name, zh, kind, catalog, slots, SOURCE, extra)
    data["blender_enhancement"] = False
    data["evidence"] = [
        dict(
            level="推断",
            claim="街区布局、建筑及布景按样板规格推定。",
            reference="v13/docs/reports/M2.md",
        )
    ]
    return data


def finishes(base):
    names = {}
    for key, (slot, rgb) in CLAY.items():
        name = "MI_Study_" + key
        names[key] = name
        material = bpy.data.materials.new(name)
        material.diffuse_color = (*rgb, 1)
        material.roughness = {"glass": 0.32, "water": 0.21, "iron": 0.49}.get(
            key, 0.838
        )
        material.use_nodes = True
        bsdf = material.node_tree.nodes.get("Principled BSDF")
        bsdf.inputs["Base Color"].default_value = (*rgb, 1)
        bsdf.inputs["Roughness"].default_value = material.roughness
        material["master_slot"] = slot
        _write(
            base / "materials",
            material,
            record(name, "白模表面", "material", "materials", {slot: name}),
        )
    bpy.ops.wm.read_factory_settings(use_empty=True)
    materials = {}
    for key, name in names.items():
        with bpy.data.libraries.load(
            str(base / "materials" / (name + ".blend")), link=True
        ) as (_, loaded):
            loaded.materials = [name]
        materials[key] = loaded.materials[0]
    return materials


def _geo(name, model, offset, materials, size):
    xyz = (np.array(model.verts) - offset).astype("f")
    if size is not None and (
        np.max(xyz[:, :2]) > size + 0.0001 or np.min(xyz[:, :2]) < -0.0001
    ):
        raise ValueError("分区外顶点 " + name)
    if not np.isfinite(xyz).all():
        raise ValueError(name)
    mesh = bpy.data.meshes.new(name)
    mesh.from_pydata(xyz.tolist(), [], model.faces)
    if mesh.validate(verbose=False):
        raise ValueError("拓扑无效 " + name)
    mesh.update()
    area = np.empty(len(mesh.polygons), dtype="f")
    mesh.polygons.foreach_get("area", area)
    if np.any(area <= 0):
        bad = np.where(area <= 0)[0][0]
        raise ValueError(f"零面积面 {name} {xyz[list(model.faces[bad])]}")
    if materials:
        keys = sorted(set(model.keys))
        for k in keys:
            mesh.materials.append(materials[k])
        ids = {k: i for i, k in enumerate(keys)}
        values = np.array([ids[k] for k in model.keys], np.int32)
        mesh.polygons.foreach_set("material_index", values)
        uv_layers(mesh, model)
        if getattr(model, "roof_uv", None):
            layer = mesh.uv_layers.new(name="UV_Tile", do_init=False)
            layer.data.foreach_set("uv", np.asarray(model.roof_uv, dtype="f").ravel())
            mesh.uv_layers.active_index = 0
            mesh.uv_layers[0].active_render = True
    return mesh


def _collisions(cell, offset, polys, step, ground):
    group = bpy.data.collections.new("COL_" + cell)
    mark(group, cell, "collision", "步行碰撞", "COLLISION", cell)
    roles = []
    for i, poly in enumerate(polys):
        m = Mesh(i)
        pts = [(*p, z) for z in (-0.16, 2.5) for p in poly]
        m._prism("", pts, len(poly))
        _collider(group, cell, m, offset, step, i, "blocker")
        roles.append("blocker")
    for i, m in enumerate(ground, len(polys)):
        _collider(group, cell, m, offset, step, i, "walkable")
        roles.append("walkable")
    return group, roles


def _collider(group, cell, m, offset, step, i, role):
    name = f"COL_{cell}_{i:03}"
    obj = bpy.data.objects.new(name, _geo(name, m, offset, {}, step))
    mark(obj, cell, "collider", "步行边界", "COLLISION", cell)
    obj["aot_collision"] = role
    obj.hide_render = True
    obj.display_type = "WIRE"
    group.objects.link(obj)


def _ground(block, pair, spec):
    # 坡道、码头和台阶的精确高度由同一组落脚函数提供。粗面只记录可达地面。
    if not all(0 <= i < 4 for i in pair):
        return []
    canal = spec["district"]["canal"]
    u = canal["center_x_m"]
    r = canal["width_m"] * 0.5
    x, y, _ = origin(pair, block)
    size = block["cell_size_m"]
    items = []
    for a, b in [(x, min(x + size, u - r)), (max(u + r, x), x + size)]:
        if b > a:
            m = Mesh(0, 1)
            m.box("", ((a + b) * 0.5, y + size * 0.5, -0.12), (b - a, size, 0.24), 0)
            items.append(m)
    sx, sy, ey, _ = wharf(spec)
    lo, hi = max(y, sy), min(y + size, ey)
    if lo < hi and x <= sx < x + size:
        m = Mesh(0, 1)
        m.box(
            "",
            (sx + WHARF_WIDTH / 2, (lo + hi) / 2, WHARF_Z - 0.10),
            (WHARF_WIDTH, hi - lo, 0.20),
            0,
        )
        items.append(m)
    bridge = spec["sample_block"]["bridge"]
    h = bridge["deck_z_m"]
    cy = bridge["center_m"][1]
    a, b = max(x, u - r), min(x + size, u + r)
    if a < b and y <= cy < y + size:
        m = Mesh(0, 1)
        m.box("", ((a + b) * 0.5, cy, h - 0.1), (b - a, 5.5, 0.2), 0)
        items.append(m)
    return items


def _sources(spec, seed, lots, lod, textured=False):
    make_house = house
    choose = profile
    if textured:
        from aotgen.building.finished import house as make_house
        from aotgen.building.finished import profile as choose
    for lot, neighbor in zip(lots, lots[1:] + [None]):
        model, polys, top = make_house(lot, lod, neighbor)
        if not lod:
            lot.update(
                ridge_m=round(top, 4),
                height_m=round(max(p[2] for p in model.verts), 4),
                facade_signature=signature(choose(lot)),
                design=choose(lot),
                faces=len(model.faces),
            )
        yield lot["building_id"], model, polys
    for features in (
        block.features(spec, seed, lod),
        waterfront.features(spec, seed, lod, relief=textured),
    ):
        for name, model, polys in features:
            if textured:
                from aotgen.layout.finish import assign

                assign(name, model)
            yield name, model, polys


def _level(assets, spec, lots, materials, seed, index, blockers, textured=False):
    bounds = spec["sample_block"]
    lot_ids = {lot["building_id"]: lot for lot in lots}
    groups = {}
    lod = f"LOD{index}"
    for key, m, colliders in _sources(spec, seed, lots, index, textured):
        if not re.fullmatch("[a-zA-Z0-9_]+", key):
            raise ValueError(key)
        if not index:
            blockers.extend(colliders)
        for pair, part in split(m, bounds).items():
            cell = label(pair)
            asset = "SM_" + cell
            if pair not in groups:
                group = bpy.data.collections.new(asset + "_" + lod)
                mark(
                    group,
                    asset,
                    "lod_group",
                    "街区分区" if textured else "白模分区",
                    lod,
                    cell,
                )
                groups[pair] = group
                assets[pair][index] = group
            name = f"SM_{cell}_{key}_{lod}"
            if textured:
                from aotgen.layout.finish import balance
                from aotgen.materials.street import TILED

                if not TILED.isdisjoint(part.keys):
                    part.roof_uv = [point for ring in part.uv for point in ring]
                balance(part, materials, spec["budgets"]["quality"]["texel_px_per_m"])
            obj = bpy.data.objects.new(
                name,
                _geo(
                    name, part, origin(pair, bounds), materials, bounds["cell_size_m"]
                ),
            )
            mark(obj, asset, "mesh", "街区构件", lod, cell)
            if key == "KW_Garrison":
                from aotgen.layout.garrison import smooth_relief, unfold

                unfold(obj.data, index, spec["budgets"]["quality"]["texel_px_per_m"])
                smooth_relief(obj.data)
                obj["display_name_zh"] = "驻屯兵团双玫瑰浮雕"
            if textured and not index:
                from aotgen.core.shelter import bake

                bake(obj.data)
            obj["aot_part"] = key
            if key in lot_ids:
                obj["building_id"] = key
                obj["facade_signature"] = lot_ids[key]["facade_signature"]
            groups[pair].objects.link(obj)
    print("CELL_LOD", lod, len(groups), flush=True)


def _store(folder, pair, groups, spec, polys, textured=False, enhanced=True):
    block = spec["sample_block"]
    cell = label(pair)
    asset = "SM_" + cell
    root = bpy.data.collections.new(asset)
    if set(groups) != {0, 1, 2}:
        raise ValueError(f"{cell} 缺少层级 {list(groups)}")
    for i in range(3):
        root.children.link(groups[i])
    cols, roles = _collisions(
        cell,
        origin(pair, block),
        polys,
        block["cell_size_m"],
        _ground(block, pair, spec),
    )
    root.children.link(cols)
    slots = {
        mat["master_slot"]
        for group in groups.values()
        for o in group.objects
        for mat in o.data.materials
    }
    boxes = []
    for obj in groups[0].objects:
        coords = np.empty(len(obj.data.vertices) * 3, "f")
        obj.data.vertices.foreach_get("co", coords)
        xyz = coords.reshape(-1, 3)
        boxes.extend([xyz.min(axis=0), xyz.max(axis=0)])
    dims = (np.max(boxes, axis=0) - np.min(boxes, axis=0)).tolist()
    extra = dict(
        size_m=dims,
        collision=roles,
        uv_sets=["UV0", "UV1"],
        lods={
            f"LOD{i}": {"texel_px_per_m": tex} for i, tex in enumerate((1024, 256, 128))
        },
    )
    desc = record(
        asset,
        "内门街区单元" if textured else "白模街区单元",
        "static_mesh",
        "kits/building",
        {s: s for s in sorted(slots)},
        extra,
    )
    if textured:
        desc["blender_enhancement"] = enhanced
        desc["evidence"][0]["reference"] = "v13/docs/reports/M3.md"
    _write(folder, root, desc)
    return dict(
        asset=asset, cell=cell, origin=origin(pair, block), collisions=len(roles)
    )


def build_assets(base, spec, lots, seed, textured=False, enhanced=True):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    folder = base / "kits/building"
    folder.mkdir(parents=True, exist_ok=True)
    catalogs = ["kits/building", "materials"]
    (base / "blender_assets.cats.txt").write_text(
        "VERSION 1\n"
        + "".join(f"{catalog_id(c)}:{c}:{c.split('/')[-1]}\n" for c in catalogs),
        encoding="utf8",
    )
    if textured:
        from aotgen.materials.street import finishes as paint

        materials = paint(base, enhanced=enhanced, spec=spec)
    else:
        materials = finishes(base)
    assets = defaultdict(dict)
    blockers = []
    for lod in range(3):
        _level(assets, spec, lots, materials, seed, lod, blockers, textured)
    collisions = split_collision(blockers, spec["sample_block"])
    output = [
        _store(folder, pair, assets[pair], spec, collisions[pair], textured, enhanced)
        for pair in sorted(assets)
    ]
    bpy.ops.wm.read_factory_settings(use_empty=True)
    return output, blockers
