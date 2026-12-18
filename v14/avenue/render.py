"""在独立 Blender 进程渲染固定机位，不改写交付场景。"""

import argparse
import json
from pathlib import Path
import sys
import time
import bpy

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "v13/tools"))
from avenue.cameras import aim, SHOTS


def configure(scene, args):
    if scene.get("walk_only") or scene.get("stage") != "V14-03":
        raise ValueError("请选择本批次的精模工程")
    if not args.cpu:
        prefs = bpy.context.preferences.addons["cycles"].preferences
        prefs.compute_device_type = "CUDA"
        prefs.refresh_devices()
        for d in prefs.devices:
            d.use = d.type == "CUDA"
        if not any(d.use for d in prefs.devices):
            raise ValueError("没有可用的 CUDA 设备")
    scene.cycles.device = "CPU" if args.cpu else "GPU"
    scene.render.use_persistent_data = True
    if args.preview:
        scene.render.resolution_percentage = args.percent
        scene.cycles.samples = args.samples
        scene.cycles.adaptive_min_samples = 1
        scene.cycles.max_bounces = 5


def take(scene, args, key):
    aim(scene, key)
    camera = scene.camera
    scene.render.filepath = str(args.output / (key + ".png"))
    start = time.perf_counter()
    result = bpy.ops.render.render(write_still=True)
    elapsed = round(time.perf_counter() - start, 3)
    if result != {"FINISHED"}:
        raise RuntimeError(key)
    scale = scene.render.resolution_percentage / 100
    meta = dict(
        key=key,
        seconds=elapsed,
        engine=scene.render.engine,
        position_m=list(camera.location),
        lens_mm=camera.data.lens,
        width=int(scene.render.resolution_x * scale),
        height=int(scene.render.resolution_y * scale),
        matrix_world=[list(row) for row in camera.matrix_world],
        device="CPU" if args.cpu else "CUDA",
        sun_altitude_deg=scene["sun_altitude_deg"],
        sun_azimuth_deg=scene["sun_azimuth_deg"],
        preview=args.preview,
        samples=scene.cycles.samples,
        threshold=scene.cycles.adaptive_threshold,
    )
    if key in SHOTS:
        meta["target_m"] = SHOTS[key][1]
    (args.output / (key + ".json")).write_text(
        json.dumps(meta, ensure_ascii=False, indent=2) + "\n", encoding="utf8"
    )
    print("SHOT", key, elapsed, flush=True)


def main():
    cli = argparse.ArgumentParser()
    cli.add_argument("output", type=Path)
    cli.add_argument("shots", nargs="+")
    cli.add_argument("--cpu", action="store_true")
    cli.add_argument("--preview", action="store_true")
    cli.add_argument("--percent", type=int, default=40)
    cli.add_argument("--samples", type=int, default=5)
    args = cli.parse_args(sys.argv[sys.argv.index("--") + 1 :])
    args.output.mkdir(exist_ok=True, parents=True)
    scene = bpy.context.scene
    configure(scene, args)
    for key in args.shots:
        take(scene, args, key)


if __name__ == "__main__":
    main()
