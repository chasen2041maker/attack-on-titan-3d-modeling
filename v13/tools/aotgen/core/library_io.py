"""独立写入材质和套件库，组装时只链接所需集合。"""

import math

import bpy
import numpy as np
from mathutils import Vector

from aotgen.core.assembly import PARTS, catalog_id, dump, metadata, hulls, mounts
from aotgen.core.geometry import Mesh, ZERO
from aotgen.materials.palette import FINISH, MASTER
from aotgen.materials import library


def mark(obj, key, kind, label, lod="ROOT", cell="LIBRARY"):
    obj["aot_kind"] = kind
    obj["aot_lod"] = lod
    obj["aot_cell"] = cell
    obj["aot_asset_id"] = key
    obj["display_name_zh"] = label


def _write(directory, root, record):
    root.asset_mark()
    root.asset_data.catalog_id = catalog_id(record["catalog"])
    root.asset_data.description = record["display_name_zh"]
    root["version"] = 1
    mark(root, root.name, record["aot_kind"], record["display_name_zh"])
    directory.mkdir(parents=True, exist_ok=True)
    dump(directory / (root.name + ".json"), record)
    bpy.data.libraries.write(
        str(directory / (root.name + ".blend")),
        {root},
        path_remap="RELATIVE_ALL",
        fake_user=True,
        compress=True,
    )


def build_finishes(base, folder):
    directory = base / "materials"
    directory.mkdir(parents=True, exist_ok=True)
    made = {}
    for key, info in FINISH.items():
        mat = library.create(key, folder)
        if mat.name != "MI_" + key:
            raise ValueError(f"材质标识不符 {mat.name}")
        made[key] = mat
    # 链接同一图像索引，避免每个材质库驻留一整套贴图。
    original = {
        image.name: image for image in bpy.data.images if image.source == "FILE"
    }
    image_index = directory / "T_SurfaceIndex.blend"
    bpy.data.libraries.write(
        str(image_index),
        set(original.values()),
        path_remap="RELATIVE_ALL",
        fake_user=True,
        compress=True,
    )
    with bpy.data.libraries.load(str(image_index), link=True) as (_, target):
        target.images = sorted(original)
    for image in target.images:
        original[image.name].user_remap(image)
    for key, info in FINISH.items():
        mat = made[key]
        data = metadata(
            mat.name,
            info.label,
            "material",
            "materials",
            {info.master: mat.name},
            library.sources(key),
        )
        _write(directory, mat, data)
    bpy.ops.wm.read_factory_settings(use_empty=True)
    materials = {}
    for key in FINISH:
        name = "MI_" + key
        with bpy.data.libraries.load(str(directory / f"{name}.blend"), link=True) as (
            _,
            target,
        ):
            target.materials = [name]
        materials[key] = target.materials[0]
    return materials


def uv_layers(mesh, model):
    # UV0 为逐面米制投影。UV1 给每个面独立格位并留缝，导出前另做效率优化。
    tex = mesh.uv_layers.new(name="UV0")
    uv = np.asarray([p for face in model.uv for p in face], dtype=np.float64)
    tex.data.foreach_set("uv", uv.astype("f").ravel())
    atlas = mesh.uv_layers.new(name="UV1", do_init=False)
    size = math.ceil(math.sqrt(len(model.faces)))
    starts = np.empty(len(model.faces), dtype=np.int32)
    mesh.polygons.foreach_get("loop_start", starts)
    indices = np.repeat(np.arange(len(starts)), np.diff(np.append(starts, len(uv))))
    lower = np.minimum.reduceat(uv, starts, axis=0)
    scale = (np.maximum.reduceat(uv, starts, axis=0) - lower).max(axis=1)
    if np.any(scale <= 0):
        raise ValueError("退化 UV")
    origin = np.stack((indices % size, indices // size), axis=-1)
    atlas_uv = (
        (uv - lower[indices]) * 0.88 / scale[indices, None] + origin + 0.06
    ) / size
    atlas.data.foreach_set("uv", atlas_uv.astype("f").ravel())
    mesh.uv_layers.active_index = 0
    mesh.uv_layers[0].active_render = True


def geometry(model, name, materials, offset=ZERO):
    mesh = bpy.data.meshes.new(name)
    verts = np.asarray(model.verts) - np.array(offset)
    mesh.from_pydata(verts.tolist(), [], model.faces)
    if mesh.validate(verbose=False) or any(p.area <= 0 for p in mesh.polygons):
        raise ValueError(f"{name} 网格无效或出现零面积面")
    if materials:
        keys = sorted(set(model.keys))
        for key in keys:
            mesh.materials.append(materials[key])
        by_key = {k: i for i, k in enumerate(keys)}
        indices = np.array([by_key[k] for k in model.keys], dtype=np.int32)
        mesh.polygons.foreach_set("material_index", indices)
        for polygon in mesh.polygons:
            if (
                model.keys[polygon.index] in ("bottle", "tonic", "ceramic", "amber")
                and len(polygon.vertices) == 4
            ):
                polygon.use_smooth = True
        uv_layers(mesh, model)
        library.bake_wear(mesh)
    mesh.update()
    return mesh


def _object(group, part, name, mesh, lod, xyz=ZERO, rot=ZERO):
    obj = bpy.data.objects.new(name, mesh)
    obj.location = xyz
    obj.rotation_euler = rot
    mark(obj, part.key, "mesh", part.label, lod)
    group.objects.link(obj)
    return obj


def _lod(part, lod, model, materials):
    group = bpy.data.collections.new(part.key + "_" + lod)
    mark(group, part.key, "lod_group", part.label, lod)
    title = f"SM_{part.key}"
    main = geometry(model, title + "_" + lod, materials, part.translate)
    _object(group, part, main.name, main, lod)
    shared = {
        key: geometry(child, title + "_" + key + "_" + lod, materials)
        for key, child in model.prototypes.items()
    }
    for i, (key, pos, rot) in enumerate(model.placements):
        coord = Vector(pos) - Vector(part.translate)
        _object(group, part, f"{title}_{i:04}_{lod}", shared[key], lod, coord, rot)
    return group


def _collision(part, root):
    for i, (center, size, role) in enumerate(hulls(part)):
        model = Mesh(0)
        model.box("", center, size, 0)
        name = f"COL_{part.key}_{i:02}"
        obj = _object(root, part, name, geometry(model, name, {}), "COLLISION")
        obj["aot_kind"] = "collider"
        obj["aot_collision"] = role
        obj.hide_render = True
        obj.display_type = "WIRE"


def _dimensions(group):
    # 未挂接到场景的原件不能依赖依赖图更新，手动复核实例的刚体变换。
    lower, upper = np.full(3, np.inf), np.full(3, -np.inf)
    cache = {}
    for obj in group.objects:
        if obj.data not in cache:
            vertices = obj.data.vertices
            pts = np.empty(3 * len(vertices), dtype="f")
            vertices.foreach_get("co", pts)
            cache[obj.data] = pts.reshape(-1, 3)
        coords = cache[obj.data] @ np.array(
            obj.rotation_euler.to_matrix()
        ).T + np.asarray(obj.location)
        lower = np.minimum(lower, coords.min(axis=0))
        upper = np.maximum(upper, coords.max(axis=0))
    return (upper - lower).round(6).tolist()


def build_part(part, materials, base, seed):
    root = bpy.data.collections.new(part.key)
    keys = set()
    counts = {}
    for i in range(3):
        level = f"LOD{i}"
        model = part.model(seed, i)
        group = _lod(part, level, model, materials)
        root.children.link(group)
        for data in [model, *model.prototypes.values()]:
            keys.update(data.keys)
        if i == 0:
            dims = _dimensions(group)
        counts[level] = sum(len(o.data.polygons) for o in group.objects)
    _collision(part, root)
    for name, socket in mounts(part).get("sockets", {}).items():
        pin = bpy.data.objects.new(f"{part.key}_{name}", None)
        pin.location = socket["position_m"]
        pin["normal"] = socket["normal"]
        pin.empty_display_size = 0.05
        mark(pin, part.key, "socket", part.label)
        root.objects.link(pin)
    extra = dict(
        size_m=dims,
        collision=[r for x, s, r in hulls(part)],
        lods={f"LOD{i}": {"texel_px_per_m": d} for i, d in enumerate((1024, 256, 128))},
        uv_sets=["UV0", "UV1"],
        **mounts(part),
    )
    desc = metadata(
        part.key,
        part.label,
        part.kind,
        part.catalog,
        {MASTER[k]: MASTER[k] for k in sorted(keys)},
        [
            dict(
                kind="authored",
                reference="v13/tools/aotgen/building",
                license="Project original",
            )
        ],
        extra,
    )
    _write(base / part.catalog, root, desc)
    print(part.key, counts, dims, flush=True)


def create_assets(base, folder, seed):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    base.mkdir(parents=True, exist_ok=True)
    paths = sorted({p.catalog for p in PARTS} | {"materials"})
    (base / "blender_assets.cats.txt").write_text(
        "VERSION 1\n"
        + "\n".join(f"{catalog_id(c)}:{c}:{c.split('/')[-1]}" for c in paths)
        + "\n",
        encoding="utf8",
    )
    materials = build_finishes(base, folder)
    for part in PARTS:
        build_part(part, materials, base, seed)
    bpy.ops.wm.read_factory_settings(use_empty=True)


def link_house(base, level="LOD0"):
    scene = bpy.context.scene
    cell = bpy.data.collections.new("CELL_0_0")
    scene.collection.children.link(cell)
    mark(cell, cell.name, "cell", "单栋试拍单元", cell=cell.name)
    for part in PARTS:
        path = base / part.catalog / (part.key + ".blend")
        with bpy.data.libraries.load(str(path), link=True) as (_, target):
            target.collections = [part.key + "_" + level]
        loaded = target.collections[0]
        if not loaded:
            raise ValueError(f"未能链接 {part.key}")
        instance = bpy.data.objects.new(part.key, None)
        instance.instance_type = "COLLECTION"
        instance.instance_collection = loaded
        instance.location = part.xyz
        instance.empty_display_size = 0.07
        mark(instance, part.key, "instance", part.label, level, cell.name)
        cell.objects.link(instance)
    bpy.context.view_layer.update()
