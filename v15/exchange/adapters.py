"""只在 Blender 后台运行。先从素材库取一件不含布局平移的三角化副本，再读回两个文件。"""

import bpy
import numpy as np
from io_scene_fbx import parse_fbx

from aotgen.export.binary import normalize, FBX_VERSION
from .checks import (
    CM_PER_M,
    POINT_LIMIT_M,
    Sample,
    bounds,
    compare,
    distance,
    glb_header,
)


def _clear():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    unit = bpy.context.scene.unit_settings
    unit.system = "METRIC"
    unit.scale_length = 1


def _load(library, name):
    _clear()
    with bpy.data.libraries.load(str(library), link=False) as (available, chosen):
        if name not in available.objects:
            raise ValueError(f"库中缺少 {name}")
        chosen.objects = [name]
    obj = chosen.objects[0]
    if obj.type != "MESH" or obj.modifiers or obj.parent or obj.constraints:
        raise ValueError("仅接收不带父级、修改器和约束的网格")
    if tuple(obj.scale) != (1.0, 1.0, 1.0) or tuple(obj.rotation_euler) != (
        0.0,
        0.0,
        0.0,
    ):
        raise ValueError(f"{name} 不是单位旋转和缩放")
    return obj


def _array(elements, field, w, dtype):
    data = np.empty(len(elements) * w, dtype=dtype)
    elements.foreach_get(field, data)
    return data.reshape(-1, w)


def _mesh(data, matrix):
    data.calc_loop_triangles()
    tris = data.loop_triangles
    indices = _array(tris, "vertices", 3, np.int32).ravel()
    loops = _array(tris, "loops", 3, np.int32).ravel()
    corners = _array(data.vertices, "co", 3, np.float32).astype(np.float64)[indices]
    corners = corners @ matrix[:3, :3].T + matrix[:3, 3]
    layers = tuple(
        _array(layer.data, "uv", 2, np.float32)[loops].astype(np.float64)
        for layer in data.uv_layers
    )
    return Sample(
        corners,
        layers,
        tuple(layer.name for layer in data.uv_layers),
        tuple(data.materials[t.material_index].name for t in tris),
    )


def _triangulate(obj):
    # 显式沿 Blender 原始三角剖分复制，保持非平面四边形的对角线及其逐角 UV。
    src = obj.data
    src.calc_loop_triangles()
    data = bpy.data.meshes.new("Ship_" + obj.name)
    xyz = _array(src.vertices, "co", 3, np.float32)
    ids = _array(src.loop_triangles, "vertices", 3, np.int32)
    loops = _array(src.loop_triangles, "loops", 3, np.int32).ravel()
    data.from_pydata(xyz.tolist(), [], ids.tolist())
    if data.validate(verbose=False):
        raise ValueError("样品需要拓扑修复 " + obj.name)
    colors = {}
    for mat in src.materials:
        colors[mat.name] = list(mat.diffuse_color)
        mat.use_nodes = False
        data.materials.append(mat)
    materials = np.array([t.material_index for t in src.loop_triangles], dtype=np.int32)
    data.polygons.foreach_set("material_index", materials)
    for layer in src.uv_layers:
        dest = data.uv_layers.new(name=layer.name, do_init=False)
        dest.data.foreach_set(
            "uv", _array(layer.data, "uv", 2, np.float32)[loops].ravel()
        )
    data.uv_layers.active_index = 0
    data.uv_layers[0].active_render = True
    data.update()
    return data, colors


def prepare(library, name):
    """读取指定对象，创建局部原点的导出网格，并返回可独立验证的逐角记录。"""
    obj = _load(library, name)
    original = _mesh(obj.data, np.eye(4))
    data, colors = _triangulate(obj)
    compare(original, _mesh(data, np.eye(4)))
    obj.data = data
    obj.location = (0, 0, 0)
    bpy.context.scene.collection.objects.link(obj)
    bpy.context.view_layer.objects.active = obj
    obj.select_set(True)
    bpy.context.view_layer.update()
    if not np.array_equal(np.asarray(obj.matrix_world), np.eye(4)):
        raise ValueError(f"{name} 导出前局部原点错误")
    return original, colors


def _child(node, key):
    matches = [c for c in node.elems if c.id == key]
    if len(matches) != 1:
        raise ValueError(f"FBX 缺少唯一 {key} 节点")
    return matches[0]


def _fbx_header(path, source):
    root, version = parse_fbx.parse(str(path))
    if version != FBX_VERSION:
        raise ValueError("不支持的 FBX 版本")
    entries = _child(_child(root, b"GlobalSettings"), b"Properties70")
    props = {n.props[0]: n.props[-1] for n in entries.elems}
    if (props[b"UnitScaleFactor"], props[b"UpAxis"], props[b"UpAxisSign"]) != (1, 2, 1):
        raise ValueError("FBX 需要厘米制、+Z 向上")
    geom = _child(_child(root, b"Objects"), b"Geometry")
    pos = np.asarray(_child(geom, b"Vertices").props[0], dtype=np.float64).reshape(
        -1, 3
    )
    if sum(n.id == b"LayerElementUV" for n in geom.elems) != len(source.uv):
        raise ValueError("FBX 纹理坐标数量不符")
    error = distance(
        bounds(pos / CM_PER_M), bounds(source.xyz), POINT_LIMIT_M, "FBX 文件坐标"
    )
    return dict(unit="cm", up="+Z", version=version, file_bounds_error_m=error)


def save_pair(folder, name):
    """写出以米计的 GLB 和以厘米计的 FBX。只包含所选网格的几何和基础色。"""
    fbx = folder / (name + ".fbx")
    glb = folder / (name + ".glb")
    state = bpy.ops.export_scene.fbx(
        filepath=str(fbx),
        check_existing=False,
        use_selection=True,
        object_types={"MESH"},
        global_scale=1.0,
        apply_unit_scale=True,
        apply_scale_options="FBX_SCALE_NONE",
        bake_space_transform=True,
        axis_forward="Y",
        axis_up="Z",
        bake_anim=False,
        use_custom_props=False,
        mesh_smooth_type="FACE",
        use_triangles=True,
        use_mesh_modifiers=False,
        path_mode="STRIP",
        embed_textures=False,
    )
    if state != {"FINISHED"}:
        raise RuntimeError(f"无法写入 {fbx.name}")
    normalize(fbx)
    state = bpy.ops.export_scene.gltf(
        filepath=str(glb),
        check_existing=False,
        use_selection=True,
        export_format="GLB",
        export_yup=True,
        export_texcoords=True,
        export_normals=True,
        export_materials="EXPORT",
        export_animations=False,
        export_extras=False,
        export_skins=False,
        export_morph=False,
    )
    if state != {"FINISHED"}:
        raise RuntimeError(f"无法写入 {glb.name}")


def readback(path, source):
    """在空白文件回读选定格式，按实际矩阵验证物体及各层 UV。"""
    _clear()
    if path.suffix == ".fbx":
        record = _fbx_header(path, source)
        status = bpy.ops.import_scene.fbx(
            filepath=str(path),
            use_image_search=False,
            use_anim=False,
            use_custom_props=False,
        )
    elif path.suffix == ".glb":
        record = glb_header(path, source)
        status = bpy.ops.import_scene.gltf(filepath=str(path), merge_vertices=False)
    else:
        raise ValueError("未登记的导入格式")
    if status != {"FINISHED"}:
        raise RuntimeError(f"无法回读 {path.name}")
    bpy.context.view_layer.update()
    objects = [obj for obj in bpy.context.scene.objects if obj.type == "MESH"]
    if len(objects) != 1:
        raise ValueError(f"{path.name} 回读后网格个数错误")
    obj = objects[0]
    result = _mesh(obj.data, np.asarray(obj.matrix_world))
    return {**record, **compare(source, result)}
