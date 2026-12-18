"""在精模实际视口上测量实体色与 EEVEE 材质预览，不改写工程。"""

from hashlib import sha256
import json
from pathlib import Path
import sys
from time import perf_counter
import traceback

import bpy
import gpu

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
sys.path.insert(0, str(Path(bpy.data.filepath).parent))
from city.walk import bench

COMPILE_S = 8
MODEL = Path(bpy.data.filepath)
TARGET = bench.RESULT
FAST = "--fast" in bench.OPTIONS
FAST_ONLY = "--fast-only" in bench.OPTIONS


def view_samples(buf, space, region, points, warmup, navigation):
    result = {}
    for name, (eye, heading) in points.items():
        projection = bench.camera_for(space, navigation, name)
        for _ in range(bench.WARMUP):
            bench.draw(buf, space, region, eye, heading, projection)
        if warmup:
            continue
        sha = bench.capture(buf)
        times = []
        for angle in bench.ANGLES:
            start = perf_counter()
            bench.draw(buf, space, region, eye, heading, projection, angle)
            times.append(round((perf_counter() - start) * 1000, 4))
        result[name] = dict(
            bench.metrics(times),
            frames_ms=times,
            sha256=sha,
            eye_m=eye,
            lens_mm=bench.route.lens(navigation, name),
        )
    if not warmup and len(set(v["sha256"] for v in result.values())) != len(points):
        raise RuntimeError("精模机位返回了重复画面")
    return result


class Review:
    """在各次材质编译后等待，绘制前后均核对当前着色方式。"""

    def __init__(self):
        self.data = dict(
            status="running",
            stage=bpy.context.scene.get("stage"),
            model_sha256=sha256(MODEL.read_bytes()).hexdigest(),
            resolution_px=[bench.WIDTH, bench.HEIGHT],
            yaw_deg=bench.ANGLES,
            blender=bpy.app.version_string,
            start_utc=bench.START,
        )
        self.navigation = json.loads((MODEL.parent / "walk/city.json").read_bytes())
        self.points = {
            key: bench.route.pose(self.navigation, key) for key in bench.route.VIEWS
        }
        self.stage = "setup"

    def save(self):
        TARGET.write_text(
            json.dumps(self.data, allow_nan=False, indent=2) + "\n", encoding="utf8"
        )

    def advance(self, space, region):
        if self.stage == "setup":
            space.region_3d.view_perspective = "PERSP"
            space.overlay.show_overlays = False
            space.show_gizmo = False
            space.clip_start, space.clip_end = 0.04, 2000
            space.shading.type = "SOLID"
            space.shading.color_type = "MATERIAL"
            space.shading.light = "STUDIO"
            if FAST or FAST_ONLY:
                from walk import detail

                detail.open_detail()
                detail.configure(space)
            self.data.update(
                shadows=space.shading.show_shadows,
                aa=bpy.context.preferences.system.viewport_aa,
                gpu=gpu.platform.renderer_get(),
                samples=bpy.context.scene.eevee.taa_samples,
            )
            self.stage = "solid"
            return 0.4
        expected = "SOLID" if self.stage == "solid" else "MATERIAL"
        if space.shading.type != expected:
            raise ValueError("视口材质设置异常")
        buf = gpu.types.GPUOffScreen(bench.WIDTH, bench.HEIGHT)
        try:
            views = view_samples(
                buf, space, region, self.points, self.stage == "warm", self.navigation
            )
        finally:
            buf.free()
        if views:
            self.data[self.stage] = dict(
                views=views, max_static_ms=max(x["p50_ms"] for x in views.values())
            )
        if self.stage == "solid":
            if FAST_ONLY:
                self.data.update(
                    status="complete", peak_working_set_bytes=bench._peak_working_set()
                )
                return None
            space.shading.type = "MATERIAL"
            space.shading.use_scene_lights = False
            space.shading.use_scene_world = False
            bpy.context.area.tag_redraw()
            self.stage = "warm"
            return COMPILE_S
        if self.stage == "warm":
            self.stage = "material"
            return COMPILE_S
        if self.stage == "material":
            self.stage = "repeat"
            return 0.3
        if any(
            self.data["solid"]["views"][name]["sha256"] == row["sha256"]
            for name, row in views.items()
        ):
            raise ValueError("材质与实体帧相同")
        self.data.update(
            status="complete",
            studio_light=space.shading.studio_light,
            peak_working_set_bytes=bench._peak_working_set(),
        )
        return None

    def run(self):
        ctx = bpy.context
        try:
            area = next(a for a in ctx.window.screen.areas if a.type == "VIEW_3D")
            region = next(r for r in area.regions if r.type == "WINDOW")
            with ctx.temp_override(window=ctx.window, area=area, region=region):
                delay = self.advance(area.spaces.active, region)
        except Exception as exc:
            traceback.print_exc()
            self.data.update(status="failed", error=type(exc).__name__)
            delay = None
        self.save()
        if delay is None:
            bpy.ops.wm.quit_blender()
        return delay


if __name__ == "__main__":
    if bpy.app.background or MODEL.name != "shiganshina-city.blend":
        raise ValueError("需在独立窗口打开精模")
    bpy.app.timers.register(Review().run, first_interval=0.6)
