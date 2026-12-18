"""从冻结记录严校旧机位。不读取任何旧版工程。"""

from pathlib import Path
import json
from aotgen.qa.cameras import validate_cameras


SPEC = Path(__file__).resolve().parents[4] / "spec"
GOLDEN = json.loads((SPEC / "cameras/golden.json").read_text(encoding="utf8"))
DISTRICT = SPEC / "districts/shiganshina/sample_block.json"
validate_cameras(GOLDEN, json.loads(DISTRICT.read_text(encoding="utf8"))["bounds_m"])
REFS = {r["id"]: r for r in GOLDEN["references"]}
IDS = tuple(REFS)
FRAME = GOLDEN["comparison"]["resolution_px"]
FIELDS = {
    "type": "type",
    "lens": "lens_mm",
    "sensor_width": "sensor_width_mm",
    "sensor_height": "sensor_height_mm",
    "sensor_fit": "sensor_fit",
    "shift_x": "shift_x",
    "shift_y": "shift_y",
    "clip_start": "clip_start_m",
    "clip_end": "clip_end_m",
    "ortho_scale": "ortho_scale_m",
}
DEPTH = {
    "use_dof": "enabled",
    "focus_distance": "focus_distance_m",
    "aperture_fstop": "aperture_fstop",
    "aperture_blades": "aperture_blades",
    "aperture_rotation": "aperture_rotation_rad",
    "aperture_ratio": "aperture_ratio",
}


def _equal(label, actual, expected):
    if actual != expected:
        raise ValueError(f"{label} 与原始记录不一致 {actual} != {expected}")


def verify(camera, key=None):
    """逐浮点核对传入的 Blender 相机和冻结机位。旧版请传原记录 ID，新版以对象名为准。"""
    record = REFS[camera.name if key is None else key]
    matrix = [list(row) for row in camera.matrix_world]
    _equal("matrix_world", matrix, record["matrix_world"])
    for attr, field in FIELDS.items():
        _equal(attr, getattr(camera.data, attr), record[field])
    for attr, field in DEPTH.items():
        _equal(attr, getattr(camera.data.dof, attr), record["dof"][field])
    _equal("focus_object", camera.data.dof.focus_object, record["dof"]["focus_object"])
    return matrix


def _tag(obj, label):
    obj["aot_kind"] = "camera"
    obj["aot_lod"] = "ROOT"
    obj["aot_cell"] = "GLOBAL"
    obj["aot_asset_id"] = obj.name
    obj["display_name_zh"] = label


def install(scene):
    """只在当前新版场景装配全部旧机位并校验。若对象重名或精度不符则报错。"""
    import bpy
    from mathutils import Matrix

    root = "ReferenceBasis"
    if scene != bpy.context.scene or any(bpy.data.objects.get(k) for k in (*IDS, root)):
        raise ValueError("需要尚未安装对照机位的当前场景")
    basis = bpy.data.objects.new(root, None)
    _tag(basis, "原位相机基准")
    scene.collection.objects.link(basis)
    basis.empty_display_size = 0.05
    basis.hide_select = True
    for key, row in REFS.items():
        data = bpy.data.cameras.new(key)
        for attr, field in FIELDS.items():
            setattr(data, attr, row[field])
        for attr, field in DEPTH.items():
            setattr(data.dof, attr, row["dof"][field])
        obj = bpy.data.objects.new(key, data)
        _tag(obj, row["display_name_zh"])
        scene.collection.objects.link(obj)
        # 直接赋值世界矩阵会经欧拉角分解再合成，丢失低位。用恒等父级保留全部原始浮点。
        obj.parent = basis
        obj.matrix_parent_inverse = Matrix(row["matrix_world"])
    bpy.context.view_layer.update()
    graph = bpy.context.evaluated_depsgraph_get()
    for key in IDS:
        verify(scene.objects[key])
        verify(scene.objects[key].evaluated_get(graph))
    return IDS
