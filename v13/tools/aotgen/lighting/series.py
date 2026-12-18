"""锁定镜头，逐帧保存两套光照的实测记录。"""

import time
from hashlib import sha256

import bpy

from . import daylight
from aotgen.core.assembly import dump
from aotgen.walk.route import VIEWS


def device(scene, cpu):
    if cpu:
        scene.cycles.device = "CPU"
        return
    prefs = bpy.context.preferences.addons["cycles"].preferences
    prefs.compute_device_type = "CUDA"
    prefs.refresh_devices()
    for dev in prefs.devices:
        dev.use = dev.type == "CUDA"
    if not any(dev.use for dev in prefs.devices):
        raise RuntimeError("CUDA 不可用，请明确切换 CPU 并记录原因")
    scene.cycles.device = "GPU"


def render(out, preset, shots=None, cpu=False, comparison=False):
    scene = bpy.context.scene
    refs = ()
    if comparison:
        from aotgen.qa.compare import IDS, verify

        refs = IDS
        scene.render.use_stamp_filename = False
    device(scene, cpu)
    for light in ("morning", "evening") if preset == "both" else (preset,):
        daylight.change(out, light)
        cameras = (*VIEWS, *refs) if comparison else (*VIEWS, "Garrison")
        for key in shots or cameras:
            if key not in cameras:
                raise ValueError(key)
            camera = scene.objects[key]
            scene.camera = camera
            if key in refs:
                verify(camera)
                verify(camera.evaluated_get(bpy.context.evaluated_depsgraph_get()))
            daylight.frame(scene, key)
            name = light + "_" + key
            scene.render.filepath = str(out / (name + ".png"))
            print("M4_START" if comparison else "M3_START", name, flush=True)
            start = time.perf_counter()
            if bpy.ops.render.render(write_still=True) != {"FINISHED"}:
                raise RuntimeError(name)
            elapsed = round(time.perf_counter() - start, 3)
            dump(
                out / (name + ".json"),
                dict(
                    png_sha256=sha256((out / (name + ".png")).read_bytes()).hexdigest(),
                    manifest_sha256=sha256(
                        (out / "build_manifest.json").read_bytes()
                    ).hexdigest(),
                    id=name,
                    camera=key,
                    preset=light,
                    clock=scene["local_time"],
                    matrix_world=[list(row) for row in camera.matrix_world],
                    lens_mm=camera.data.lens,
                    sun_deg=scene["sun_altitude_deg"],
                    device="CPU" if cpu else "CUDA",
                    seconds=elapsed,
                    samples=scene.cycles.samples,
                    threshold=scene.cycles.adaptive_threshold,
                    resolution=[
                        n * scene.render.resolution_percentage // 100
                        for n in (scene.render.resolution_x, scene.render.resolution_y)
                    ],
                ),
            )
            print("M4_RENDER" if comparison else "M3_RENDER", name, elapsed, flush=True)
