"""在出厂场景与重新打开后的副本中复核资产接口、实例、几何和贴图。"""

import hashlib
import json
import math
from pathlib import Path

import bpy
import numpy as np

from aotgen.core.assembly import PARTS, dump
from aotgen.materials.palette import FINISH


def _hash(obj):
    return hashlib.sha256(
        json.dumps(
            obj,
            ensure_ascii=False,
            sort_keys=True,
            allow_nan=False,
            separators=(",", ":"),
        ).encode()
    ).hexdigest()


def _buffer(data, name, columns, dtype=np.float32):
    values = np.empty(len(data) * columns, dtype=dtype)
    data.foreach_get(name, values)
    return values.reshape(-1, columns)


def mesh_checks(mesh):
    if (
        not all(key in mesh.uv_layers for key in ("UV0", "UV1"))
        or "aot_wear" not in mesh.attributes
    ):
        raise ValueError(f"缺少 UV 或磨损遮罩 {mesh.name}")
    mesh.calc_loop_triangles()
    tri = mesh.loop_triangles
    if not len(tri):
        raise ValueError(mesh.name)
    ids = _buffer(tri, "loops", 3, np.int32)
    xyz = _buffer(mesh.vertices, "co", 3)
    area = _buffer(tri, "area", 1).ravel()
    if not np.isfinite(area).all() or np.min(area) <= 0:
        raise ValueError(f"零面积 {mesh.name}")
    areas = []
    signature = hashlib.sha256(xyz.tobytes())
    signature.update(ids.tobytes())
    signature.update(_buffer(mesh.loops, "vertex_index", 1, np.int32).tobytes())
    signature.update(_buffer(mesh.polygons, "material_index", 1, np.int32).tobytes())
    for layer in ("UV0", "UV1"):
        uv = _buffer(mesh.uv_layers[layer].data, "uv", 2)
        signature.update(uv.tobytes())
        a, b, c = (uv[ids[:, j]].astype(np.float64) for j in range(3))
        e, f = b - a, c - a
        uv_area = np.abs(e[:, 0] * f[:, 1] - e[:, 1] * f[:, 0]) * 0.5
        if not np.isfinite(uv_area).all() or np.min(uv_area) <= 0:
            raise ValueError(f"UV 面积 {mesh.name} {layer}")
        if layer == "UV1":
            # 每个面的整套 UV1 坐标必须落在自己独占的格位内。
            side = math.ceil(math.sqrt(len(mesh.polygons)))
            index = _buffer(tri, "polygon_index", 1, np.int32).ravel()
            if any(
                np.any(
                    np.floor(x * side)
                    != np.stack((index % side, index // side), axis=1)
                )
                for x in (a, b, c)
            ):
                raise ValueError(f"UV1 越出独立格 {mesh.name}")
        areas.append(uv_area)
    density = 2048 * np.sqrt(areas[0] / area)
    return dict(
        mesh=mesh.name,
        faces=len(mesh.polygons),
        triangles=len(tri),
        min_base_px_m=round(float(density.min()), 3),
        max_base_px_m=round(float(density.max()), 3),
        below_512=int(np.count_nonzero(density < 512)),
        below_1024=int(np.count_nonzero(density < 1024)),
        mesh_sha256=signature.hexdigest(),
    )


def _identity(obj):
    return [obj.name, tuple(obj.location), tuple(obj.rotation_euler), tuple(obj.scale)]


def _group(instance):
    part = instance.instance_collection
    if not part.library or instance.instance_type != "COLLECTION":
        raise ValueError(f"非链接资产 {instance.name}")
    meshes = {}
    transforms = []
    polygons = triangles = 0
    for obj in sorted(part.objects, key=lambda o: o.name):
        if obj.get("aot_kind") != "mesh" or tuple(obj.scale) != (1, 1, 1):
            raise ValueError(f"实例类型或缩放 {obj.name}")
        if obj.data not in meshes:
            meshes[obj.data] = mesh_checks(obj.data)
        check = meshes[obj.data]
        polygons += check["faces"]
        triangles += check["triangles"]
        transforms.append([obj.data.name, _identity(obj)])
    return dict(
        name=instance.name,
        faces=polygons,
        triangles=triangles,
        count=len(transforms),
        meshes=sorted(meshes.values(), key=lambda r: r["mesh"]),
        placement=_identity(instance),
        transforms_sha256=_hash(transforms),
    )


def _materials():
    result = []
    for m in bpy.data.materials:
        if m.users == 0:
            continue
        nodes = m.node_tree.nodes if m.use_nodes else []
        refs = sorted(
            [
                node.image.name
                for node in nodes
                if node.type == "TEX_IMAGE" and node.image
            ]
        )
        masters = {"MI_" + key: info.master for key, info in FINISH.items()}
        if (
            not m.library
            or len(refs) < 4
            or m.get("aot_kind") != "material"
            or m.get("master_slot") != masters[m.name]
        ):
            raise ValueError(f"材质结构 {m.name}")
        result.append([m.name, m["master_slot"], refs])
    return sorted(result)


def check_images():
    paths = set()
    for image in bpy.data.images:
        if image.source != "FILE":
            continue
        path = Path(bpy.path.abspath(image.filepath, library=image.library)).resolve()
        if not path.is_file() or image.packed_file or path in paths:
            raise ValueError(f"贴图丢失、内嵌或重复 {image.name}")
        paths.add(path)
    return sorted(p.name for p in paths)


def inspect_scene(out, seed, budgets):
    """复核当前 LOD0 和仪器，输出独立面、展开面与项目可复验的清单。"""
    scene = bpy.context.scene
    if scene.unit_settings.scale_length != 1 or scene.unit_settings.system != "METRIC":
        raise ValueError("场景非米制")
    if any(tuple(o.scale) != (1, 1, 1) for o in scene.objects):
        raise ValueError("组装包含缩放")
    groups = [_group(scene.objects[p.key]) for p in PARTS]
    placement = [_identity(obj) for obj in sorted(scene.objects, key=lambda o: o.name)]
    building = [g for g in groups if g["name"] != "SM_Forecourt"]
    faces = sum(g["faces"] for g in building)
    for group in groups:
        for mesh in group["meshes"]:
            if mesh["below_512"] or (
                group["name"] != "KB_TiledGable" and mesh["below_1024"]
            ):
                raise ValueError(f"贴图密度不符 {mesh['mesh']}")
    if faces > budgets["quality"]["lod0_faces_max"]["hero_building"]:
        raise ValueError(f"建筑多边形超标 {faces}")
    data = dict(
        milestone="M1",
        stage="assemble",
        seed=seed,
        object_count=len(scene.objects),
        linked_mesh_placements=sum(g["count"] for g in groups),
        unique_faces=sum(m["faces"] for g in groups for m in g["meshes"]),
        instanced_faces=sum(g["faces"] for g in groups),
        building_faces=faces,
        building_triangles=sum(g["triangles"] for g in building),
        materials=_materials(),
        images=check_images(),
        groups=groups,
        assets=sorted(
            [[p.key, 1] for p in PARTS]
            + [[m.name, int(m["version"])] for m in bpy.data.materials if m.users]
        ),
        transforms_sha256=_hash([placement, [g["transforms_sha256"] for g in groups]]),
    )
    dump(out / "build_manifest.json", data)
    print(
        "M1_MANIFEST",
        _hash(data),
        "FACES",
        faces,
        "TRIS",
        data["building_triangles"],
        flush=True,
    )
    return data
