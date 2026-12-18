"""组装使用痕迹和生活场景。库网格只链接一次，视口按单元分组切换。"""

from collections import Counter
from hashlib import sha256
import math

import bpy
import numpy as np

from .library_io import mark
from .assembly import dump
from .district import _read
from .sectors import label, origin
from ..layout.streetside import plan
from ..qa.block import digest
from ..qa.compare import install

CLOSE = {
    "litter",
    "chaff",
    "rubble",
    "seal",
    "smoke",
    "weeds",
    "rope",
    "quilt",
    "broom",
    "brush",
    "lantern",
    "herbs",
    "wheat",
}
DISTANT = {
    "elm",
    "shed",
    "orchard",
    "wagon",
    "stall",
    "counter",
    "sapling",
    "canopy",
    "flag",
    "pennants",
    "clothesline",
    "handcart",
    "board",
    "bench",
    "barrel_stack",
    "crates",
    "wheelbarrow",
    "fence",
    "water_tub",
}


def displayed(r, lod):
    """渲染保留全部高模。中档保留主要陈设与窗口，远档只余大轮廓。"""
    if lod == 0:
        return True
    if lod == 2:
        return r["key"] in DISTANT
    if r["key"] in CLOSE:
        return False
    if r["zone"] == "yard" and r["key"] not in DISTANT:
        return False
    return True


def positions(out, spec, seed):
    """从原地块重新计算占地，不累加前一次的阻挡轮廓。"""
    base = out / "v13/assets"
    lib = _read(base / "street_library.json")
    if lib["seed"] != seed:
        raise ValueError("道具种子不同")
    nav = _read(out / "navigation.json")
    count = nav.get("base_colliders", len(nav["blockers"]))
    nav.update(base_colliders=count, blockers=nav["blockers"][:count])
    rows, nav = plan(spec, nav, _read(out / "lots.json"), lib["assets"], seed)
    dump(out / "navigation.json", nav)
    dump(out / "dressing.json", dict(seed=seed, library=digest(lib), items=rows))
    print("M4_DRESS", len(rows), len(nav["blockers"]), flush=True)


def _bring(base, entries):
    meshes = {}
    for item in entries:
        path = base / item["group"] / (item["asset"] + ".blend")
        with bpy.data.libraries.load(str(path), link=True) as (source, target):
            names = [level["name"] for level in item["levels"]]
            if not set(names) <= set(source.meshes):
                raise ValueError(path)
            target.meshes = names
        meshes[item["asset"]] = list(target.meshes)
    return meshes


def _group(scene, cell, lod):
    level = f"LOD{lod}"
    name = "SM_Life_" + cell
    parts = bpy.data.collections.new(f"{name}_{level}")
    mark(parts, name, "lod_group", "街坊布景", level, cell)
    ref = bpy.data.objects.new(parts.name, None)
    ref.instance_type = "COLLECTION"
    ref.instance_collection = parts
    ref.empty_display_size = 0.035
    ref.hide_render = bool(lod)
    mark(ref, name, "instance", "生活细节", level, cell)
    scene.collection.children[cell].objects.link(ref)
    return ref


def _bounds(spec):
    block = spec["sample_block"]
    return {label((x, y)): origin((x, y), block) for x in range(4) for y in range(4)}


def _place(scene, meshes, rows):
    groups = {}
    for i, r in enumerate(rows):
        cell = r["cell"]
        for lod in range(3):
            if not displayed(r, lod):
                continue
            if (cell, lod) not in groups:
                groups[cell, lod] = _group(scene, cell, lod)
            mesh = meshes[r["asset"]][lod]
            obj = bpy.data.objects.new(f"SM_Life_{i:04}_LOD{lod}", mesh)
            obj.location = r["xyz"]
            obj.rotation_euler.z = r["yaw"]
            mark(
                obj,
                r["asset"],
                "prop_instance",
                mesh["display_name_zh"],
                f"LOD{lod}",
                cell,
            )
            obj["aot_item"] = r["key"]
            obj["zone"] = r["zone"]
            obj["host"] = r["host"]
            if r["key"] == "smoke":
                obj.visible_shadow = False
                obj.visible_diffuse = False
                obj.visible_glossy = False
            groups[cell, lod].instance_collection.objects.link(obj)
    bpy.context.view_layer.update()
    for (_, lod), ref in groups.items():
        ref.hide_set(lod != 1)
    bpy.context.view_layer.update()


def attach(out, spec, seed):
    """装配后返回五个匹配相机。缺少库文件或开关、种子不一致时拒绝组装。"""
    base = out / "v13/assets"
    library = _read(base / "street_library.json")
    decor = _read(out / "dressing.json")
    if decor["library"] != digest(library) or decor["seed"] != seed:
        raise ValueError("布景索引过期")
    scene = bpy.context.scene
    scene.name = "Shiganshina_M4"
    scene["aot_milestone"] = "M4"
    used = {row["asset"] for row in decor["items"]}
    meshes = _bring(base, [item for item in library["assets"] if item["asset"] in used])
    _place(scene, meshes, decor["items"])
    return install(scene)


def _check_mesh(mesh, archive):
    if (
        not mesh.library
        or mesh.is_missing
        or not {"UV0", "UV1"} <= set(mesh.uv_layers.keys())
    ):
        raise ValueError(mesh.name)
    if not all(mat.library and mat.get("master_slot") for mat in mesh.materials):
        raise ValueError("非库材质 " + mesh.name)
    areas = np.empty(len(mesh.polygons), dtype="f")
    mesh.polygons.foreach_get("area", areas)
    if not np.all(np.isfinite(areas)) or not areas.min() > 0:
        raise ValueError(mesh.name)
    for layer, field, count, dtype in [
        (mesh.vertices, "co", 3, "f"),
        (mesh.loops, "vertex_index", 1, "i"),
        (mesh.polygons, "material_index", 1, "i"),
        (mesh.polygons, "loop_total", 1, "i"),
        (mesh.uv_layers["UV0"].data, "uv", 2, "f"),
        (mesh.uv_layers["UV1"].data, "uv", 2, "f"),
    ]:
        buf = np.empty(len(layer) * count, dtype=dtype)
        layer.foreach_get(field, buf)
        if not np.isfinite(buf).all():
            raise ValueError(mesh.name)
        archive.update(buf.tobytes())
    archive.update(digest([m.name for m in mesh.materials]).encode())


def _check_obj(ob, low, size):
    if tuple(ob.scale) != (1, 1, 1):
        raise ValueError(ob.name)
    # 集合中的未实例化对象不一定有求值后的世界矩阵，显式使用刚体变换。
    c, s = math.cos(ob.rotation_euler.z), math.sin(ob.rotation_euler.z)
    dx, dy, _ = ob.location
    for x, y, _ in ob.bound_box:
        u, v = dx + c * x - s * y - low[0], dy + s * x + c * y - low[1]
        if not (-0.001 <= u <= size + 0.001 and -0.001 <= v <= size + 0.001):
            raise ValueError("超出布景单元 " + ob.name)


def review(out, spec, manifest):
    """在已审计的建筑清单上累计实物和实例展开数据，分别记录复用前后开销。"""
    scene = bpy.context.scene
    lib = _read(out / "v13/assets/street_library.json")
    rows = _read(out / "dressing.json")["items"]
    by_id = {e["asset"]: e for e in lib["assets"]}
    quality = spec["budgets"]["quality"]
    keys = Counter(e["key"] for e in by_id.values() if e["kind"] == "prop")
    types = {
        k
        for k, n in keys.items()
        if quality["variants_per_prop"][0] <= n <= quality["variants_per_prop"][1]
    }
    placed = types & {row["key"] for row in rows}
    if len(placed) < quality["prop_types_min"]:
        raise ValueError("道具种类不足")
    archive = sha256(manifest["geometry_sha256"].encode())
    transforms = []
    seen = set()
    cells = _bounds(spec)
    for level in manifest["levels"].values():
        level.update(
            unique_faces=level["faces"],
            unique_meshes=level["meshes"],
            unique_triangles=level["triangles"],
        )
    for ref in sorted(scene.objects, key=lambda o: o.name):
        if ref.get("aot_kind") != "instance":
            continue
        lod = ref["aot_lod"]
        if ref.hide_get() != (lod != "LOD1") or ref.hide_render != (lod != "LOD0"):
            raise ValueError(ref.name)
        level = manifest["levels"][lod]
        for ob in sorted(ref.instance_collection.objects, key=lambda o: o.name):
            mesh = ob.data
            _check_obj(ob, cells[ref["aot_cell"]], spec["sample_block"]["cell_size_m"])
            transforms.append(
                (ob.name, tuple(ob.location), tuple(ob.rotation_euler), mesh.name)
            )
            faces = len(mesh.polygons)
            tris = len(mesh.loops) - 2 * faces
            level["meshes"] += 1
            level["faces"] += faces
            level["triangles"] += tris
            if mesh not in seen:
                _check_mesh(mesh, archive)
                level["unique_meshes"] += 1
                level["unique_faces"] += faces
                level["unique_triangles"] += tris
                seen.add(mesh)
    base = manifest["levels"]["LOD0"]
    manifest["assets"].extend([[key, 1] for key in sorted(by_id)])
    manifest.update(
        milestone="M4",
        geometry_sha256=archive.hexdigest(),
        unique_faces=base["unique_faces"],
        instanced_faces=base["faces"],
        transforms_sha256=digest([manifest["transforms_sha256"], transforms]),
        dressing=dict(
            catalog=len(lib["assets"]),
            types=len(types),
            placed_types=len(placed),
            placements=len(rows),
            variants=len({p["asset"] for p in rows}),
            hosts=len({p["host"] for p in rows if p["zone"] == "sill"}),
            by_key=dict(Counter(p["key"] for p in rows)),
            zones=dict(Counter(p["zone"] for p in rows)),
            max_prop=max(
                e["levels"][0]["faces"] for e in lib["assets"] if e["kind"] == "prop"
            ),
            hash=digest(rows),
        ),
    )
    return manifest
