"""重新导入刚写出的 FBX，验证几何、碰撞与纹理坐标。"""

import bmesh
import bpy
import numpy as np

from .atlas import BASE_SIDE
from .binary import DISTANCE_TOLERANCE_M, check_file
from .packing import area, verify_lightmap


def _world(obj):
    return np.asarray([tuple(obj.matrix_world @ v.co) for v in obj.data.vertices])


def _bounds(obj, expected):
    points = _world(obj)
    bounds = np.stack((points.min(axis=0), points.max(axis=0)))
    distance = float(np.max(np.abs(np.array(expected) - bounds)))
    if not np.isfinite(distance) or distance > DISTANCE_TOLERANCE_M:
        raise ValueError(f"回读包围盒变化 {obj.name} {distance} m")
    return distance


def _convex(obj):
    data = bmesh.new()
    try:
        data.from_mesh(obj.data)
        data.normal_update()
        if not all(e.is_manifold and e.is_contiguous for e in data.edges):
            raise ValueError("碰撞体开放或绕序错误 " + obj.name)
        if data.calc_volume(signed=True) <= 0:
            raise ValueError("碰撞体体积异常 " + obj.name)
        for face in data.faces:
            origin = face.verts[0].co
            if any(
                (v.co - origin).dot(face.normal) > DISTANCE_TOLERANCE_M
                for v in data.verts
            ):
                raise ValueError("非凸碰撞体 " + obj.name)
    finally:
        data.free()


def _uv(mesh, key, loops):
    values = np.empty(len(mesh.loops) * 2, dtype="f")
    mesh.uv_layers[key].data.foreach_get("uv", values)
    return values.reshape(-1, 2)[loops].astype("d")


def _masks(data):
    if "Wear" not in data.color_attributes:
        raise ValueError("缺少烘焙风化")
    layer = data.color_attributes["Wear"].data
    color = np.empty(len(layer) * 4, dtype="f")
    layer.foreach_get("color", color)
    rgb = color.reshape(-1, 4)[:, :3]
    if (
        not np.isfinite(rgb).all()
        or rgb.min() < 0
        or rgb.max() > 1.00001
        or not np.any(rgb)
    ):
        raise ValueError("无效风化通道 " + data.name)


def _lod(obj, group, info, budget):
    data = obj.data
    if obj.parent != group or obj.get("aot_lod") != info["level"]:
        raise ValueError("LOD 从属错误 " + obj.name)
    if [m.name for m in data.materials] != info["materials"]:
        raise ValueError("FBX 材质槽顺序变化 " + obj.name)
    _masks(data)
    data.calc_loop_triangles()
    if len(data.loop_triangles) != info["triangles"] or list(data.uv_layers.keys()) != [
        "UV0",
        "UV1",
    ]:
        raise ValueError("拓扑或 UV 图层错误 " + obj.name)
    loops = np.array([tuple(face.loops) for face in data.loop_triangles])
    points = _world(obj)[[tuple(face.vertices) for face in data.loop_triangles]]
    u, v = points[:, 1] - points[:, 0], points[:, 2] - points[:, 0]
    surface = np.linalg.norm(np.cross(u, v), axis=1) * 0.5
    if not np.isfinite(surface).all() or surface.min() <= 0:
        raise ValueError("退化三角形 " + obj.name)
    density = BASE_SIDE * np.sqrt(area(_uv(data, "UV0", loops)) / surface)
    minimum = dict(
        LOD0=budget["door_window_sign_min"], LOD1=budget["mid"], LOD2=budget["far"][0]
    )
    if density.min() < minimum[info["level"]] or (
        info["level"] == "LOD2" and density.max() > budget["far"][1]
    ):
        raise ValueError(f"回读密度超限 {obj.name} {density.min()}–{density.max()}")
    info["texel_px_m"] = [round(float(x), 3) for x in (density.min(), density.max())]
    info["lightmap_fill"] = verify_lightmap(_uv(data, "UV1", loops))


def check_roundtrip(path, sample, record, budget):
    """只读重开 FBX，校验之前记录的所有配对、尺寸、单位、纹理和碰撞。"""
    cm_error = check_file(path, sample, record)
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.context.scene.unit_settings.system = "METRIC"
    bpy.context.scene.unit_settings.scale_length = 1
    status = bpy.ops.import_scene.fbx(
        filepath=str(path),
        use_image_search=False,
        use_anim=False,
        colors_type="LINEAR",
        use_custom_props=True,
    )
    if status != {"FINISHED"}:
        raise RuntimeError(f"回读失败 {path.name}")
    bpy.context.view_layer.update()
    items = bpy.data.objects
    root = items[sample.asset]
    if root.type != "EMPTY" or len(items) != 1 + len(record["lods"]) + len(
        record["collisions"]
    ):
        raise ValueError("FBX 层级或数量错误 " + sample.asset)
    for obj in items:
        if obj.get("aot_asset_id") != sample.asset or obj.get("aot_cell") != "LIBRARY":
            raise ValueError("自定义属性缺失 " + obj.name)
    for item in record["lods"]:
        _lod(items[item["name"]], root, item, budget["texel_px_per_m"])
    error = _bounds(items[record["lods"][0]["name"]], record["bounds_m"])
    for collider in record["collisions"]:
        obj = items[collider["name"]]
        if obj.parent or obj.get("aot_kind") != "collider":
            raise ValueError("碰撞体须与 LOD 组同级 " + obj.name)
        error = max(error, _bounds(obj, collider["bounds_m"]))
        _convex(obj)
    return dict(
        max_fbx_vertex_error_cm=round(cm_error, 8),
        max_import_bounds_error_m=round(error, 9),
        status="pass",
    )
