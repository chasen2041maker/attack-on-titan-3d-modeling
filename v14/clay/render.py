"""从可交付工程直接渲染密度对照图和近景，不保存任何相机更改。"""

import argparse
import json
from pathlib import Path
import sys
from time import perf_counter
import bpy


def render(args):
    scene = bpy.context.scene
    prefs = bpy.context.preferences.addons["cycles"].preferences
    if not args.cpu:
        prefs.compute_device_type = "CUDA"
        prefs.refresh_devices()
        for dev in prefs.devices:
            dev.use = dev.type == "CUDA"
        if not any(dev.use for dev in prefs.devices):
            raise ValueError("未找到 CUDA 设备，请显式使用 --cpu")
    scene.cycles.device = "CPU" if args.cpu else "GPU"
    scene.render.use_persistent_data = True
    scene.render.resolution_percentage = args.percent
    if args.preview:
        scene.cycles.samples = 4
        scene.cycles.adaptive_min_samples = 1
        scene.cycles.max_bounces = 3
    args.output.mkdir(parents=True, exist_ok=True)
    for key in args.shots:
        scene.camera = bpy.data.objects[key]
        mist = scene.world.mist_settings
        mist.start, mist.depth = {
            "overview": (755, 1200),
            "G6": (355, 525),
            "quay": (74, 395),
            "west": (74, 410),
            "approach": (42, 373),
        }.get(key, (22, 320))
        scene.render.filepath = str(args.output / (key + ".png"))
        start = perf_counter()
        if bpy.ops.render.render(write_still=True) != {"FINISHED"}:
            raise RuntimeError(key)
        metadata = dict(
            camera=key,
            lens_mm=scene.camera.data.lens,
            matrix=[list(r) for r in scene.camera.matrix_world],
            seconds=round(perf_counter() - start, 3),
            engine=scene.render.engine,
            device="CPU" if args.cpu else "CUDA",
            percent=args.percent,
            adaptive_limit=scene.cycles.samples,
            threshold=scene.cycles.adaptive_threshold,
            draft=args.preview,
            source=Path(bpy.data.filepath).name,
        )
        (args.output / (key + ".json")).write_text(
            json.dumps(metadata, indent=2) + "\n", encoding="utf8"
        )
        print("RENDER", key, metadata["seconds"], flush=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("output", type=Path)
    parser.add_argument("shots", nargs="+")
    parser.add_argument("--percent", type=int, default=100)
    parser.add_argument("--preview", action="store_true")
    parser.add_argument("--cpu", action="store_true")
    render(parser.parse_args(sys.argv[sys.argv.index("--") + 1 :]))
