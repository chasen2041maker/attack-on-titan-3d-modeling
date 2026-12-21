"""离线出图。预览和正式拍摄分开写入。"""

import sys
import json
import time
from pathlib import Path
import bpy

sys.path.insert(0, str(Path(__file__).resolve().parent))
sys.path.insert(1, str(Path(__file__).resolve().parents[1] / "v14"))
sys.path.insert(2, str(Path(__file__).resolve().parents[1] / "v13/tools"))
from shots import aim


def select_camera(scene, key):
    from avenue.cameras import _camera

    ref = key.removesuffix("Open")
    aim(scene, "G1" if ref == "Sign" else ref)
    if ref == "Sign":
        spec = ((4.906, -0.663, 1.871), (6.053, 2.118, 2.321), 58, "主街店招")
        if "Sign" not in scene.objects:
            _camera("Sign", spec, scene)
        scene.camera = scene.objects["Sign"]
        scene.camera.data.dof.use_dof = False
    blade = scene.objects.get("SM_Sluice_Blade")
    if blade is not None:
        blade.location.z = blade["lift_m"] if ref != key else 0.0
    elif ref != key:
        raise ValueError("当前版本没有升降水闸")
    bpy.context.view_layer.update()


def run(folder, mode, keys):
    scene = bpy.context.scene
    if scene.get("stage") != "V15" or scene.get("walk_only"):
        raise ValueError("请使用本次生成的 V15 摄影工程")
    for lib in bpy.data.libraries:
        if lib.is_missing:
            raise IOError(lib.filepath)
    preview = mode != "final"
    if mode != "cpu":
        gpu = bpy.context.preferences.addons["cycles"].preferences
        gpu.compute_device_type = "CUDA"
        gpu.refresh_devices()
        for d in gpu.devices:
            d.use = d.type == "CUDA"
        if not any(d.use for d in gpu.devices):
            raise RuntimeError("CUDA 不可用")
    scene.cycles.device = "CPU" if mode == "cpu" else "GPU"
    scene.render.use_persistent_data = True
    scene.render.resolution_percentage = {
        "cpu": 40,
        "preview": 44,
        "review": 75,
        "final": 100,
    }[mode]
    scene.cycles.samples = 512 if not preview else 16 if mode == "review" else 5
    if preview:
        scene.cycles.adaptive_min_samples = 1
        scene.cycles.max_bounces = 5
    dest = folder / ("frames" if mode in {"review", "final"} else "proofs")
    dest.mkdir(exist_ok=True)
    for key in keys:
        select_camera(scene, key)
        cam = scene.camera
        bpy.context.view_layer.update()
        file = dest / f"{key}.png"
        scene.render.filepath = str(file)
        started = time.perf_counter()
        if bpy.ops.render.render(write_still=True) != {"FINISHED"}:
            raise IOError(file)
        report = dict(
            name=key,
            camera_matrix=[list(v) for v in cam.matrix_world],
            lens=cam.data.lens,
            solar_vector=list(scene.objects["DaySun"].location),
            camera_name=cam.name,
            resolution_px=[
                scene.render.resolution_x * scene.render.resolution_percentage // 100,
                scene.render.resolution_y * scene.render.resolution_percentage // 100,
            ],
            device=scene.cycles.device,
            mode=mode,
            samples=scene.cycles.samples,
            percent=scene.render.resolution_percentage,
            seconds=round(time.perf_counter() - started, 3),
        )
        file.with_suffix(".json").write_text(
            json.dumps(report, indent=2), encoding="utf8"
        )
        print("FRAME", key, report["seconds"], flush=True)


if __name__ == "__main__":
    _, folder, mode, *keys = sys.argv[sys.argv.index("--") + 1 :]
    run(Path(folder), mode, keys)
