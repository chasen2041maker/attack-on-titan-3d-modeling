"""石桥单独诊断，复用 M4 的视口、机位、测时、同步和校验代码。"""

import hashlib
import os
from pathlib import Path
import sys
from time import perf_counter

import bpy
import gpu

HERE = Path(__file__).resolve().parent


def _runtime():
    sys.path[:0] = [str(HERE), str(HERE.parents[1] / "v13/tools")]
    from aotgen.qa import walk_bench

    return walk_bench


base = _runtime()
MODE = sys.argv[sys.argv.index("--") + 2]
ROOT = Path(bpy.data.filepath).parent
RESULT = base.RESULT


def _static(buf, space, region, preview):
    if preview is None:
        return base._static(buf, space, region)
    from diagnostics import _view

    views = {}
    for name in base.ROUTE.VIEWS:
        eye = base.ROUTE.pose(base.DATA, name)[0]
        changed = preview.move(*eye[:2])
        row = _view(buf, space, region, name)
        views[name] = dict(
            angles_ms=row["angles_ms"],
            median_ms=row["median_ms"],
            last_frame_sha256=row["sha256"],
            visible=preview.check(),
            changed=changed,
        )
        print("V14", space.shading.type, name, row["median_ms"], flush=True)
    worst = max(views, key=lambda key: views[key]["median_ms"])
    return dict(views=views, slowest_view=worst, **views[worst])


def _first_draw(buffer, space, region):
    times = {}
    for name in base.ROUTE.VIEWS:
        start = perf_counter()
        base._draw(buffer, space, region, *next(base._camera(name)))
        times[name] = round((perf_counter() - start) * 1000, 3)
    return times


class Trial(base.Trial):
    """同一台机器、同一版只读源，每组从独立进程开始。"""

    def _next(self, space, region):
        if self.stage == "setup":
            if MODE == "one":
                bpy.context.scene.eevee.taa_samples = 1
            if MODE in {"optimized", "cross", "capture"}:
                bpy.context.scene.eevee.taa_samples = 2
            base._setup(space)
            RESULT.update(
                mode=MODE,
                pid=os.getpid(),
                hashes={
                    name: hashlib.sha256((ROOT / name).read_bytes()).hexdigest()
                    for name in (
                        "shiganshina-m4.blend",
                        "navigation.json",
                        "build_manifest.json",
                    )
                },
            )
            if RESULT["visible_lods"] != {"LOD1": 46}:
                raise ValueError("测速要求 M4 原始 46 组中档")
            self.preview = None
            if MODE in {"mixed", "one"}:
                from preview import Preview

                self.preview = Preview(base.DATA)
            self.buf = gpu.types.GPUOffScreen(base.WIDTH, base.HEIGHT)
            self.stage = "solid"
            return 0.4
        if self.stage == "solid":
            if MODE == "cross":
                from crossings import Traverse

                RESULT["walk"] = Traverse(False).run(self.buf, space, region)
                base._save()
            elif MODE not in {"isolate", "capture"}:
                RESULT["solid"] = _static(self.buf, space, region, self.preview)
            self.buf.free()
            self.buf = None
            space.shading.type = "MATERIAL"
            space.shading.use_scene_lights = False
            space.shading.use_scene_world = False
            bpy.context.area.tag_redraw()
            self.stage = "warm"
            return base.COMPILE_WAIT_S
        if self.stage == "warm":
            if space.shading.type != "MATERIAL":
                raise RuntimeError("材质预览未启用")
            self.buf = gpu.types.GPUOffScreen(base.WIDTH, base.HEIGHT)
            RESULT["first_draw_ms"] = _first_draw(self.buf, space, region)
            self.stage = "material"
            if MODE == "isolate":
                from diagnostics import isolate

                self.trials = isolate(
                    self.buf, space, region, ["water", "glass", "props"]
                )
            return base.COMPILE_WAIT_S
        if MODE == "capture":
            from crossings import capture

            RESULT["frames"] = capture(self.buf, space, region)
            RESULT["status"] = "complete"
            return None
        if MODE == "cross":
            from crossings import Traverse

            if self.stage == "material":
                # 单独调用 capture 写出便携包的实帧。路测过程中保留取帧时序，以便复核。
                from crossings import capture

                RESULT["capture_sha256"] = [
                    f["sha256"] for f in capture(self.buf, space, region)
                ]
                base._save()
                self.buf.free()
                space.shading.type = "SOLID"
                self.buf = gpu.types.GPUOffScreen(base.WIDTH, base.HEIGHT)
                self.stage = "mixed_walk"
                return 0.8
            RESULT["mixed_walk"] = Traverse(True).run(self.buf, space, region)
            RESULT["status"] = "complete"
            return None
        if MODE == "isolate":
            delay = next(self.trials, None)
            if delay is None:
                RESULT["status"] = "complete"
            return delay
        if self.preview is None:
            return super()._next(space, region)
        for key in ("material", "material_repeat"):
            RESULT[key] = _static(self.buf, space, region, self.preview)
        if (
            RESULT["material"]["views"]["G2"]["last_frame_sha256"]
            == RESULT["solid"]["views"]["G2"]["last_frame_sha256"]
        ):
            raise RuntimeError("材质模式与实体帧相同")
        RESULT["studio_light"] = space.shading.studio_light
        RESULT["status"] = "complete"
        return None


if __name__ == "__main__":
    if bpy.app.version != (4, 5, 17) or bpy.app.background:
        raise RuntimeError("绘制测速必须使用 Blender 4.5.17 前台窗口")
    bpy.app.timers.register(Trial().run, first_interval=1)
