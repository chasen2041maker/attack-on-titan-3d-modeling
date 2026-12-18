"""M0 一次性读出静态相机和参照范围，禁止对原件执行。

将城区工程复制为临时目录下的 v12_city_copy.blend 后，在临时目录执行
blender -b --factory-startup --disable-autoexec v12_city_copy.blend
    --python-exit-code 2 -P /path/to/extract_v12.py
两份 JSON 只在副本同目录创建，已有结果拒绝覆盖。后续构建只读取规格。
"""

import hashlib
import json
from pathlib import Path
import sys

import bpy
from mathutils import Vector


COPY_NAME = "v12_city_copy.blend"


def _fields(source, keys):
    return {key: getattr(source, key) for key in keys}


def _render(scene):
    render = scene.render
    cycles = scene.cycles
    return {
        **_fields(
            render,
            (
                "engine",
                "resolution_x",
                "resolution_y",
                "resolution_percentage",
                "pixel_aspect_x",
                "pixel_aspect_y",
                "use_border",
                "use_crop_to_border",
                "film_transparent",
                "use_motion_blur",
                "use_persistent_data",
                "use_simplify",
            ),
        ),
        "image_settings": _fields(
            render.image_settings, ("file_format", "color_mode", "color_depth")
        ),
        "view_settings": _fields(
            scene.view_settings, ("view_transform", "look", "exposure", "gamma")
        ),
        "cycles": _fields(
            cycles,
            (
                "device",
                "samples",
                "preview_samples",
                "use_adaptive_sampling",
                "adaptive_threshold",
                "adaptive_min_samples",
                "use_denoising",
                "denoiser",
                "seed",
                "use_animated_seed",
                "max_bounces",
                "diffuse_bounces",
                "glossy_bounces",
                "transmission_bounces",
                "volume_bounces",
                "transparent_max_bounces",
                "caustics_reflective",
                "caustics_refractive",
                "sample_clamp_direct",
                "sample_clamp_indirect",
                "use_camera_cull",
                "use_distance_cull",
            ),
        ),
    }


def _camera(obj, camera_id, markers):
    data = obj.data
    dof = data.dof
    matrix = obj.matrix_world
    return {
        "id": camera_id,
        "display_name_zh": obj.name,
        "frames": [marker.frame for marker in markers if marker.camera == obj],
        "matrix_world": [list(row) for row in matrix],
        "position_m": list(matrix.translation),
        "forward": list((matrix.to_3x3() @ Vector((0, 0, -1))).normalized()),
        "type": data.type,
        "lens_mm": data.lens,
        "sensor_width_mm": data.sensor_width,
        "sensor_height_mm": data.sensor_height,
        "sensor_fit": data.sensor_fit,
        "shift_x": data.shift_x,
        "shift_y": data.shift_y,
        "clip_start_m": data.clip_start,
        "clip_end_m": data.clip_end,
        "ortho_scale_m": data.ortho_scale,
        "dof": {
            "enabled": dof.use_dof,
            "focus_distance_m": dof.focus_distance,
            "focus_object": dof.focus_object.name if dof.focus_object else None,
            "aperture_fstop": dof.aperture_fstop,
            "aperture_blades": dof.aperture_blades,
            "aperture_rotation_rad": dof.aperture_rotation,
            "aperture_ratio": dof.aperture_ratio,
        },
        "animated": bool(obj.animation_data or data.animation_data),
        "has_parent": obj.parent is not None,
        "has_constraints": bool(obj.constraints),
    }


def _survey(scene, source):
    cameras = sorted(
        (obj for obj in bpy.data.objects if obj.type == "CAMERA"),
        key=lambda obj: obj.name,
    )
    markers = sorted(
        scene.timeline_markers, key=lambda marker: (marker.frame, marker.name)
    )
    ids = {}
    for index, obj in enumerate(cameras, 1):
        frame = next((m.frame for m in markers if m.camera == obj), None)
        ids[obj] = (
            f"v12_ref_{frame:02d}"
            if frame is not None
            else f"v12_ref_extra_{index:02d}"
        )
    if len(set(ids.values())) != len(ids):
        raise ValueError("多个机位绑定到同一帧，需要核对原始标记")
    return {
        "source_sha256": hashlib.sha256(source.read_bytes()).hexdigest(),
        "blender_version": bpy.app.version_string,
        "scene_name": scene.name,
        "units": _fields(scene.unit_settings, ("system", "scale_length")),
        "frame_start": scene.frame_start,
        "frame_end": scene.frame_end,
        "frame_current": scene.frame_current,
        "active_camera_id": ids.get(scene.camera),
        "render": _render(scene),
        "markers": [
            {
                "frame": m.frame,
                "display_name_zh": m.name,
                "camera_id": ids.get(m.camera),
            }
            for m in markers
        ],
        "cameras": [_camera(obj, ids[obj], markers) for obj in cameras],
    }


def _bounds(obj):
    # 仅用于人工选址。记录所有源网格包围盒，避免依赖旧对象的名称约定。
    points = [obj.matrix_world @ Vector(corner) for corner in obj.bound_box]
    return {
        "name": obj.name,
        "collections": [collection.name for collection in obj.users_collection],
        "origin_m": list(obj.matrix_world.translation),
        "min_m": [min(axis) for axis in zip(*points)],
        "max_m": [max(axis) for axis in zip(*points)],
        "hide_render": obj.hide_render,
    }


def main():
    """校验当前场景并只写新建的测量文件。副本名称、单位或启动条件不符时退出。"""
    source = Path(bpy.data.filepath).resolve(strict=True)
    scene = bpy.context.scene
    startup_flags = {"--factory-startup", "--disable-autoexec"}
    if (
        source.name != COPY_NAME
        or not bpy.app.background
        or not startup_flags.issubset(sys.argv)
    ):
        raise ValueError("要求禁用自动执行并从临时副本后台启动")
    if len(bpy.data.scenes) != 1 or scene.unit_settings.scale_length != 1:
        raise ValueError("预期单一的米制城区场景")
    camera_file = source.with_name("v12_cameras.json")
    bounds_file = source.with_name("v12_bounds.json")
    if camera_file.exists() or bounds_file.exists():
        raise FileExistsError("已有 M0 结果，拒绝覆盖")
    survey = _survey(scene, source)
    bounds = [_bounds(obj) for obj in scene.objects if obj.type == "MESH"]
    for path, payload in ((camera_file, survey), (bounds_file, bounds)):
        with path.open("x", encoding="utf-8", newline="\n") as stream:
            json.dump(payload, stream, ensure_ascii=False, allow_nan=False, indent=2)
            stream.write("\n")
    print(
        "cameras",
        len(survey["cameras"]),
        "markers",
        len(survey["markers"]),
        "meshes",
        len(bounds),
    )


if __name__ == "__main__":
    main()
