"""在只读工程副本中调用沿河机位。G2 严格比较旧机位和光照方向。"""

import argparse
import json
from pathlib import Path
import sys
import time

import bpy

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "v13/tools"))
from quay.optics import STAGE, aim, SOLAR, SHOTS


def setup(scene, args):
    if scene.get("stage") != STAGE or scene.get("walk_only"):
        raise ValueError("请打开本批精模")
    if not args.cpu:
        prefs = bpy.context.preferences.addons["cycles"].preferences
        prefs.compute_device_type = "CUDA"
        prefs.refresh_devices()
        for device in prefs.devices:
            device.use = device.type == "CUDA"
        if not any(device.use for device in prefs.devices):
            raise RuntimeError("没有可用 CUDA 显卡")
    scene.cycles.device = "CPU" if args.cpu else "GPU"
    scene.render.use_persistent_data = True
    if args.preview:
        scene.render.resolution_percentage = args.percent
        scene.cycles.samples = args.samples
        scene.cycles.adaptive_min_samples = 1
        scene.cycles.max_bounces = 5


def expose(scene, args, key):
    aim(scene, key)
    cam = scene.camera
    matrix = [list(row) for row in cam.matrix_world]
    percent = scene.render.resolution_percentage
    data = dict(
        key=key,
        device="CPU" if args.cpu else "CUDA",
        engine=scene.render.engine,
        matrix_world=matrix,
        position_m=list(cam.location),
        lens_mm=cam.data.lens,
        sun_altitude_deg=scene["sun_altitude_deg"],
        sun_azimuth_deg=scene["sun_azimuth_deg"],
        samples=scene.cycles.samples,
        threshold=scene.cycles.adaptive_threshold,
        width=scene.render.resolution_x * percent // 100,
        height=scene.render.resolution_y * percent // 100,
        preview=args.preview,
        seed=scene.cycles.seed,
    )
    if key == "G2":
        record = json.loads(
            (Path(bpy.data.filepath).parent / "reference/G2.json").read_bytes()
        )
        if (
            data["matrix_world"] != record["matrix_world"]
            or data["lens_mm"] != record["lens_mm"]
        ):
            raise ValueError("石桥机位偏离 M4")
    else:
        data["target_m"] = SHOTS[key][1]
    file = args.output / f"{key}.png"
    scene.render.filepath = str(file)
    start = time.perf_counter()
    if bpy.ops.render.render(write_still=True) != {"FINISHED"}:
        raise RuntimeError(key)
    data["seconds"] = round(time.perf_counter() - start, 3)
    file.with_suffix(".json").write_text(
        json.dumps(data, indent=2) + "\n", encoding="utf8"
    )
    print("FRAME", key, data["seconds"], flush=True)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("output", type=Path)
    parser.add_argument("shots", nargs="+", choices=tuple(SOLAR))
    parser.add_argument("--preview", action="store_true")
    parser.add_argument("--percent", type=int, default=40)
    parser.add_argument("--samples", type=int, default=5)
    parser.add_argument("--cpu", action="store_true")
    args = parser.parse_args(sys.argv[sys.argv.index("--") + 1 :])
    args.output.mkdir(parents=True, exist_ok=True)
    scene = bpy.context.scene
    setup(scene, args)
    for key in args.shots:
        expose(scene, args, key)


if __name__ == "__main__":
    main()
