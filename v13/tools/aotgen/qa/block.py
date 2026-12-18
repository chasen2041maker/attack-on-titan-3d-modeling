"""M2 街区数据复核。清单只收录确定性内容，测速另外保存。"""

from collections import Counter
from hashlib import sha256
import json
import re

import bpy
import numpy as np
from mathutils import Matrix


def digest(value):
    data = json.dumps(value, allow_nan=False, sort_keys=True, separators=(",", ":"))
    return sha256(data.encode("utf8")).hexdigest()


def _quantity(items, key):
    return dict(sorted(Counter(str(d[key]) for d in items).items()))


def plots(lots, budget):
    rows = {}
    for lot in lots:
        if lot["faces"] > budget["lod0_faces_max"]["standard_building"]:
            raise ValueError("普通建筑超出预算 " + lot["building_id"])
        rows.setdefault(lot["row_id"], []).append(lot)
    shared = 0
    for row in rows.values():
        for a, b in zip(row, row[1:]):
            p, q = map(np.asarray, (a["front_center_m"], b["front_center_m"]))
            span = (a["frontage_m"] + b["frontage_m"]) / 2
            if (
                abs(np.linalg.norm(p - q) - span) > 0.0001
                or a["facade_signature"] == b["facade_signature"]
            ):
                raise ValueError("临街接缝异常 " + a["lot_id"])
            shared += 1
    unique = len({lot["facade_signature"] for lot in lots})
    if unique / len(lots) < budget["unique_facade_ratio_min"]:
        raise ValueError("立面不同组合不足")
    return dict(
        buildings=len(lots),
        rows=len(rows),
        shared_edges=shared,
        unique=unique,
        types=_quantity(lots, "archetype"),
        floors=_quantity(lots, "floors"),
        heights_m=_quantity(
            [dict(z=h) for lot in lots for h in lot["design"]["levels"]], "z"
        ),
        max_faces=max(lot["faces"] for lot in lots),
        width_range_m=[fn(lot["frontage_m"] for lot in lots) for fn in (min, max)],
        depth_range_m=[fn(lot["depth_m"] for lot in lots) for fn in (min, max)],
    )


def _buffer(data, attr, cols, dtype="f"):
    buffer = np.empty(len(data) * cols, dtype=dtype)
    data.foreach_get(attr, buffer)
    return buffer.reshape(-1, cols)


def _identity(ob):
    if tuple(ob.scale) != (1, 1, 1) or not re.fullmatch(r"[a-zA-Z0-9_]+", ob.name):
        raise ValueError(ob.name)
    return [ob.name, tuple(ob.location), tuple(ob.rotation_euler), tuple(ob.scale)]


def _mesh(ob, step, archive):
    data = ob.data
    if (
        not data.library
        or not data.uv_layers.get("UV0")
        or not data.uv_layers.get("UV1")
    ):
        raise ValueError("缺少外链或 UV " + ob.name)
    xyz = _buffer(data.vertices, "co", 3)
    if xyz[:, :2].max() > step + 0.0001 or xyz[:, :2].min() < -0.0001:
        raise ValueError(ob.name)
    if _buffer(data.polygons, "area", 1).min() <= 0:
        raise ValueError("零面积 " + ob.name)
    for field in [
        xyz,
        _buffer(data.loops, "vertex_index", 1, "i"),
        _buffer(data.polygons, "loop_total", 1, "i"),
        _buffer(data.polygons, "material_index", 1, "i"),
        _buffer(data.uv_layers["UV0"].data, "uv", 2),
        _buffer(data.uv_layers["UV1"].data, "uv", 2),
    ]:
        if not np.isfinite(field).all():
            raise ValueError(ob.name)
        archive.update(field.tobytes())
    archive.update(digest([mat.name for mat in data.materials]).encode())
    return len(data.polygons), len(data.loops) - 2 * len(data.polygons)


def inspect(spec, index, nav, lots, seed):
    scene = bpy.context.scene
    if scene.unit_settings.scale_length != 1 or scene.unit_settings.system != "METRIC":
        raise ValueError("单位错误")
    transforms = []
    data = sha256()
    counts = {f"LOD{i}": dict(meshes=0, faces=0, triangles=0) for i in range(3)}
    assets = []
    keys = set()
    coverage = Counter()
    for ref in sorted(scene.objects, key=lambda o: o.name):
        transforms.append(_identity(ref))
        if ref.get("aot_kind") != "cell":
            continue
        level = ref["aot_lod"]
        if ref.hide_render != (level != "LOD0") or ref.hide_get() != (level != "LOD1"):
            raise ValueError(f"错误的分层 {ref.name}")
        cell = ref["aot_cell"]
        coverage[(cell, level)] += 1
        if level == "LOD0":
            assets.append([ref["aot_asset_id"], 1])
        if not ref.instance_collection.library or ref.location.length > 1950:
            raise ValueError(cell)
        for ob in sorted(ref.instance_collection.objects, key=lambda o: o.name):
            if ob["aot_cell"] != cell or ob["aot_lod"] != level or ob.data in keys:
                raise ValueError(ob.name)
            keys.add(ob.data)
            transforms.append(_identity(ob))
            faces, tris = _mesh(ob, nav["cell_size_m"], data)
            counts[level]["meshes"] += 1
            counts[level]["faces"] += faces
            counts[level]["triangles"] += tris
    if not all(coverage[(a["cell"], level)] == 1 for a in index for level in counts):
        raise ValueError("分层缺失")
    for entry in spec["golden"]["golden"]:
        matrix = scene.objects[entry["id"]].matrix_world
        if not np.allclose(matrix, Matrix(entry["matrix_world"]), atol=0.00002):
            raise ValueError(entry["id"])
    materials = sorted(
        [m.name, m["master_slot"]] for m in bpy.data.materials if m.users and m.library
    )
    return dict(
        milestone="M2",
        seed=seed,
        object_count=len(scene.objects),
        levels=counts,
        materials=materials,
        assets=sorted(assets) + [[m[0], 1] for m in materials],
        geometry_sha256=data.hexdigest(),
        unique_faces=counts["LOD0"]["faces"],
        instanced_faces=counts["LOD0"]["faces"],
        transforms_sha256=digest(transforms),
        layout_sha256=digest(lots),
        navigation_sha256=digest(nav),
        spec_sha256=digest(spec),
        cell_count=len(index),
        blockers=len(nav["blockers"]),
        statistics=plots(lots, spec["budgets"]["quality"]),
    )
