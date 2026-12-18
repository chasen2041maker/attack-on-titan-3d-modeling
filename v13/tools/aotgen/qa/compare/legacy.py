"""第十二版只读对照。仅接受 M0 核验过的独立临时副本，渲染后校验摘要。"""

import json
from pathlib import Path
import sys
import time

import bpy


def _package():
    sys.path.insert(0, str(Path(__file__).resolve().parents[3]))
    from aotgen.qa.compare import png, rig

    return rig, png


RIG, PNG = _package()


def _source():
    if (
        bpy.app.version != (4, 5, 17)
        or not bpy.app.background
        or "--disable-autoexec" not in sys.argv
    ):
        raise RuntimeError("仅限禁用自动执行的指定 Blender 后台")
    src = Path(bpy.data.filepath).resolve(strict=True)
    if (
        src.name != "v12_city_copy.blend"
        or "第十二版" in src.parts
        or src.is_relative_to(RIG.SPEC.parents[1])
    ):
        raise ValueError("须提供仓库外的 v12_city_copy.blend 临时副本")
    if (
        src.stat().st_nlink != 1
        or PNG.digest(src) != RIG.GOLDEN["source"]["source_sha256"]
    ):
        raise ValueError("源副本摘要不同或为硬链接")
    return src


def _check_settings(scene):
    sections = {
        "image_settings": scene.render.image_settings,
        "view_settings": scene.view_settings,
        "cycles": scene.cycles,
    }
    for field, expected in RIG.GOLDEN["source"]["render"].items():
        if field in sections:
            for key, value in expected.items():
                if getattr(sections[field], key) != value:
                    raise RuntimeError(f"旧版预设有变 {field}.{key}")
        elif getattr(scene.render, field) != expected:
            raise RuntimeError(f"旧版取景有变 {field}")


def _shoot(scene, row, directory, staging):
    key = row["id"]
    scene.frame_set(next(iter(row["frames"]), RIG.GOLDEN["source"]["frame_current"]))
    reference = scene.objects[row["display_name_zh"]]
    scene.camera = reference
    bpy.context.view_layer.update()
    RIG.verify(scene.camera, key)
    raw = staging / (key + ".png")
    target = directory / raw.name
    scene.render.filepath = str(raw)
    print("M4_OLD_START", key, flush=True)
    start = time.perf_counter()
    # 无绑定的相机也从源场景当前帧渲染，临时改该帧的机位，避免 Blender 在出图时自动切回首镜。
    bookmarks = [
        (m, m.camera)
        for m in scene.timeline_markers
        if m.frame == scene.frame_current and m.camera
    ]
    try:
        for marker, _ in bookmarks:
            marker.camera = reference
        if bpy.ops.render.render(write_still=True) != {"FINISHED"}:
            raise RuntimeError(key)
        if scene.camera != reference:
            raise RuntimeError("渲染时机位被时间线覆盖")
        matrix = RIG.verify(scene.camera, key)
    finally:
        for marker, old_camera in bookmarks:
            marker.camera = old_camera
    seconds = round(time.perf_counter() - start, 3)
    target.write_bytes(
        PNG.sanitized(raw.read_bytes(), resolution=RIG.FRAME, camera=reference.name)
    )
    info = dict(
        id=key,
        camera=key,
        preset="legacy",
        clock="原场景",
        matrix_world=matrix,
        lens_mm=reference.data.lens,
        device=scene.cycles.device,
        seconds=seconds,
        samples=scene.cycles.samples,
        threshold=scene.cycles.adaptive_threshold,
        resolution=RIG.FRAME,
        source_sha256=RIG.GOLDEN["source"]["source_sha256"],
        png_sha256=PNG.digest(target),
        frame=scene.frame_current,
    )
    target.with_suffix(".json").write_text(
        json.dumps(info, ensure_ascii=False, indent=2) + "\n", encoding="utf8"
    )
    print("M4_OLD_OK", key, seconds, flush=True)


def main():
    """在独立目录内输出五组旧版原位图和耗时。仅参数表中的镜头允许单独重跑。"""
    src = _source()
    output, work, *keys = sys.argv[sys.argv.index("--") + 1 :]
    dest, staging = Path(output).resolve(), Path(work).resolve()
    if dest == staging:
        raise ValueError("原始渲染与交付目录必须分开")
    if not set(keys) <= set(RIG.IDS):
        raise ValueError(keys)
    for directory in (dest, staging):
        if (
            "第十二版" in directory.parts
            or directory == src.parent
            or directory.is_relative_to(RIG.SPEC.parents[1])
        ):
            raise ValueError("输出请使用工作区独立目录")
        directory.mkdir(exist_ok=True, parents=True)
    scene = bpy.context.scene
    _check_settings(scene)
    scene.render.resolution_x, scene.render.resolution_y = RIG.FRAME
    for key in keys or RIG.IDS:
        _shoot(scene, RIG.REFS[key], dest, staging)
    _source()


if __name__ == "__main__":
    main()
