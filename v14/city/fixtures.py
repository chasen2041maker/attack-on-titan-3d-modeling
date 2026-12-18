"""仅为 08 步行工程按原集合和门面格合并静态街饰。保留每件的原点、姿态及顶点和面范围。"""

from collections import Counter, defaultdict
from hashlib import sha256
from math import floor
import json

import numpy as np
from aotgen.core.sectors import label, origin

COLLECTIONS = ("OriginalMarket", "WestMarket", "BridgeMarket")
UV_NAMES = ("UV0", "UV1")
MAX_ERROR_M = 0.000005
STAGE = "V14-08"
# 域、属性、分量、存储格式。每一件的边和面环仍独立，避免焊点改变 UV 和硬边。
FIELDS = {
    "points": ("vertices", "co", 3, "f"),
    "edges": ("edges", "vertices", 2, "i"),
    "corners": ("loops", "vertex_index", 1, "i"),
    "border": ("loops", "edge_index", 1, "i"),
    "faces": ("polygons", "loop_start", 1, "i"),
    "materials": ("polygons", "material_index", 1, "i"),
    "smooth": ("polygons", "use_smooth", 1, "?"),
}


def _read(domain, key, size, dtype):
    values = np.empty(len(domain) * size, dtype)
    domain.foreach_get(key, values)
    return values if size == 1 else values.reshape(-1, size)


def _capture(mesh):
    if tuple(mesh.uv_layers.keys()) != UV_NAMES or mesh.uv_layers.active_index != 0:
        raise ValueError("街饰 UV 层不兼容 " + mesh.name)
    if (
        not mesh.uv_layers[0].active_render
        or mesh.has_custom_normals
        or mesh.color_attributes
    ):
        raise ValueError("街饰附加属性不兼容 " + mesh.name)
    data = {
        key: _read(getattr(mesh, domain), field, width, fmt)
        for key, (domain, field, width, fmt) in FIELDS.items()
    }
    for name in UV_NAMES:
        data[name] = _read(mesh.uv_layers[name].data, "uv", 2, "f")
    return data


def _cell(point, grid):
    return tuple(
        floor((p - a) / grid["cell_size_m"])
        for p, a in zip(point[:2], grid["bounds_m"][0], strict=True)
    )


def _source(obj, grid):
    if (
        obj.type != "MESH"
        or not obj.get("aot_item")
        or obj.get("aot_lod") != "LOD1"
        or obj.parent
        or obj.modifiers
        or obj.constraints
        or obj.data.shape_keys
        or obj.vertex_groups
        or len(obj.users_collection) != 1
        or obj.hide_render
        or obj.hide_get()
        or obj.hide_viewport
    ):
        raise ValueError("必须是独立可见的步行静物 " + obj.name)
    if not all((obj.visible_shadow, obj.visible_diffuse, obj.visible_glossy)):
        raise ValueError("不支持独立光线开关 " + obj.name)
    if any(slot.link != "DATA" for slot in obj.material_slots):
        raise ValueError("不支持对象级材质替代 " + obj.name)
    if tuple(obj.scale) != (1, 1, 1) or any(obj.rotation_euler[:2]):
        raise ValueError("街饰不是水平刚体 " + obj.name)
    pair = _cell(obj.location, grid)
    if label(pair) != obj["aot_cell"]:
        raise ValueError("街饰分格失配 " + obj.name)
    return pair


def _collect(district):
    grid = district.spec["sample_block"]
    groups = defaultdict(list)
    for group in COLLECTIONS:
        for obj in district.groups[group].objects:
            pair = _source(obj, grid)
            groups[group, pair].append(obj)
    if sum(len(rows) for rows in groups.values()) != district.scene["props"]:
        raise ValueError("街饰数量与步行清单失配")
    return {k: sorted(v, key=lambda o: o.name) for k, v in sorted(groups.items())}


def _part(data, matrix, anchor, offsets, lookup):
    # 先用双精度变换原始坐标，再写入相对格中心的单精度坐标。
    transformed = data["points"] @ matrix[:3, :3].T + matrix[:3, 3] - anchor
    values = dict(data)
    values["points"] = transformed.astype("f")
    values["edges"] = data["edges"] + offsets["points"]
    values["corners"] = data["corners"] + offsets["points"]
    values["border"] = data["border"] + offsets["edges"]
    values["faces"] = data["faces"] + offsets["corners"]
    values["materials"] = lookup[data["materials"]]
    error = float(np.max(np.linalg.norm(transformed - values["points"], axis=1)))
    if not np.isfinite(error) or error > MAX_ERROR_M:
        raise ValueError("分格顶点精度不足 " + str(error))
    return values, error


def _combine(rows, anchor, cache):
    offsets = Counter()
    slots = {}
    sources = []
    arrays = defaultdict(list)
    peak = 0.0
    for obj in rows:
        mesh = obj.data
        if mesh not in cache:
            cache[mesh] = _capture(mesh)
        lookup = np.array(
            [slots.setdefault(mat, len(slots)) for mat in mesh.materials], dtype="i"
        )
        values, error = _part(
            cache[mesh], np.array(obj.matrix_world, dtype="d"), anchor, offsets, lookup
        )
        peak = max(peak, error)
        sources.append(
            dict(
                name=obj.name,
                kind=obj["aot_item"],
                host=obj["host"],
                xyz=list(obj.location),
                yaw=obj.rotation_euler.z,
                points=[offsets["points"], offsets["points"] + len(values["points"])],
                faces=[offsets["faces"], offsets["faces"] + len(values["faces"])],
            )
        )
        for key, array in values.items():
            arrays[key].append(array)
            offsets[key] += len(array)
    return (
        {key: np.concatenate(parts) for key, parts in arrays.items()},
        list(slots),
        sources,
        peak,
    )


def _write(mesh, values, slots):
    for mat in slots:
        mesh.materials.append(mat)
    for name, (domain, key, *_) in FIELDS.items():
        target = getattr(mesh, domain)
        if not len(target):
            target.add(len(values[name]))
        target.foreach_set(key, values[name].ravel())
    for name in UV_NAMES:
        layer = mesh.uv_layers.new(name=name, do_init=False)
        layer.data.foreach_set("uv", values[name].ravel())
    mesh.update()
    if mesh.validate(verbose=False):
        raise ValueError("街饰网格需要修复 " + mesh.name)
    readback = _capture(mesh)
    if list(mesh.materials) != slots:
        raise ValueError("材质槽写入失配 " + mesh.name)
    for key, buffer in values.items():
        if not np.array_equal(buffer, readback[key]):
            raise ValueError("网格写入失配 " + mesh.name + " " + key)


def _batch(bpy, district, group, pair, rows, cache, digest):
    name = "Fixtures_" + group + "_" + label(pair)
    grid = district.spec["sample_block"]
    x, y, _ = origin(pair, grid)
    half = grid["cell_size_m"] * 0.5
    center = (x + half, y + half, 0)
    values, slots, sources, peak = _combine(rows, center, cache)
    mesh = bpy.data.meshes.new(name)
    _write(mesh, values, slots)
    obj = bpy.data.objects.new(name, mesh)
    obj.location = center
    obj["fixture_index"] = json.dumps(
        sources, sort_keys=True, ensure_ascii=False, separators=(",", ":")
    )
    obj["fixture_count"] = len(sources)
    obj["aot_cell"] = label(pair)
    obj["aot_kind"] = group
    obj["aot_lod"] = "LOD1"
    obj["evidence"] = "推断"
    digest.update(name.encode("ascii"))
    digest.update(obj["fixture_index"].encode("utf8"))
    digest.update(json.dumps([m.name for m in slots]).encode("utf8"))
    for buf in values.values():
        digest.update(buf.tobytes())
    return obj, peak


def _rebuild(district):
    import bpy

    bpy.context.view_layer.update()
    groups = _collect(district)
    digest = sha256()
    sources = []
    staged = []
    cache = {}
    peak = 0.0
    for (group, pair), rows in groups.items():
        obj, error = _batch(bpy, district, group, pair, rows, cache, digest)
        staged.append((group, obj))
        sources.extend(rows)
        peak = max(peak, error)
    triangles = sum(len(obj.data.loops) - 2 * len(obj.data.polygons) for obj in sources)
    summary = dict(
        original_objects=len(sources),
        objects=len(staged),
        original_meshes=len(cache),
        original_unique_vertices=sum(len(m.vertices) for m in cache),
        vertices=sum(len(o.data.vertices) for _, o in staged),
        polygons=sum(len(o.data.polygons) for _, o in staged),
        triangles=triangles,
        uv_layers=list(UV_NAMES),
        max_error_m=peak,
        groups=dict(Counter(group for group, _ in staged)),
        sha256=digest.hexdigest(),
    )
    if triangles != sum(len(o.data.loop_triangles) for _, o in staged):
        raise ValueError("街饰三角面合计失配")
    # 全部新网格核对完毕再替换。保留未被引用的旧网格，交由原保存流程统一清理。
    for group, obj in staged:
        district.groups[group].objects.link(obj)
    bpy.data.batch_remove(ids=sources)
    district.scene["fixture_report"] = json.dumps(summary, sort_keys=True)
    bpy.context.view_layer.update()
    return summary


def merge(district):
    """只接受 08 步行工程，按集合和单元合并已装配的街饰。重复调用或属性不兼容时中止。"""
    if (
        not district.walk
        or district.scene["stage"] != STAGE
        or not district.scene["walk_only"]
    ):
        raise ValueError("仅供第八批步行档合批")
    if "fixture_report" in district.scene:
        raise ValueError("街饰重复合批")
    return _rebuild(district)
