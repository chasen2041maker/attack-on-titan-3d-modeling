"""M2 前台独立测速。使用 GPU 离屏绘制、同步读回，包含实际分区碰撞查询。"""

from collections import Counter
import hashlib
import json
import math
from pathlib import Path
from statistics import median
import sys
import time
import traceback

import bpy
import gpu
from mathutils import Matrix, Quaternion, Vector


BASE = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(BASE / "tools"))


def _imports():
    from aotgen.walk import route
    from aotgen.walk.controls import VIEW_LENS_MM

    return route, VIEW_LENS_MM


ROUTE, LENS_MM = _imports()
BUDGET = json.loads((BASE / "spec/budgets.json").read_text(encoding="utf8"))["realtime"]
WIDTH, HEIGHT = BUDGET["resolution_px"]
SWEEP = 6
COUNT = BUDGET["angles"]
ANGLES = [SWEEP * (2 * n / (COUNT - 1) - 1) for n in range(COUNT)]
WARMUP_ROUNDS = 3
COMPILE_WAIT_S = 4
STEPS_PER_BATCH = 128
TARGET = Path(sys.argv[sys.argv.index("--") + 1])
DATA = ROUTE.load_data(Path(bpy.data.filepath).parent)
RESULT = {}


def _save():
    TARGET.write_text(
        json.dumps(RESULT, indent=2, ensure_ascii=False, allow_nan=False) + "\n",
        encoding="utf8",
        newline="\n",
    )


def _draw(buf, space, region, view, proj):
    ctx = bpy.context
    buf.draw_view3d(
        ctx.scene,
        ctx.view_layer,
        space,
        region,
        view,
        proj,
        do_color_management=True,
        draw_background=True,
    )
    with buf.bind():
        gpu.state.active_framebuffer_get().read_color(0, 0, 1, 1, 4, 0, "UBYTE")


def _hash(buf):
    with buf.bind():
        image = gpu.state.active_framebuffer_get().read_color(
            0, 0, WIDTH, HEIGHT, 4, 0, "UBYTE"
        )
        pixels = bytes(image)
    if pixels.count(pixels[:4]) == WIDTH * HEIGHT:
        raise RuntimeError("离屏绘制返回纯色帧，无法计入测量")
    return hashlib.sha256(pixels).hexdigest()


def _camera(name):
    ctx = bpy.context
    cam = ctx.scene.objects[name]
    proj = cam.calc_matrix_camera(ctx.evaluated_depsgraph_get(), x=WIDTH, y=HEIGHT)
    rotation = cam.matrix_world.to_quaternion()
    offset = Matrix.Translation(-cam.matrix_world.translation)
    for angle in ANGLES:
        q = Quaternion((0, 0, 1), math.radians(angle)) @ rotation
        yield q.to_matrix().transposed().to_4x4() @ offset, proj


def _static(buf, space, region):
    results = {}
    for name in ROUTE.VIEWS:
        poses = list(_camera(name))
        for _ in range(WARMUP_ROUNDS):
            _draw(buf, space, region, *poses[COUNT // 2])
        times = []
        for view, proj in poses:
            start = time.perf_counter()
            _draw(buf, space, region, view, proj)
            times.append(round(1000 * (time.perf_counter() - start), 3))
        results[name] = dict(
            angles_ms=times, median_ms=median(times), last_frame_sha256=_hash(buf)
        )
        print("M2_SHADING", space.shading.type, name, median(times), flush=True)
    worst = max(results, key=lambda k: results[k]["median_ms"])
    return dict(views=results, slowest_view=worst, **results[worst])


def _walk_projection(space):
    n, f = space.clip_start, space.clip_end
    k = LENS_MM / 36
    return Matrix(
        (
            (k, 0, 0, 0),
            (0, k * WIDTH / HEIGHT, 0, 0),
            (0, 0, -(f + n) / (f - n), -2 * f * n / (f - n)),
            (0, 0, -1, 0),
        )
    )


def _percentile95(values):
    return sorted(values)[max(0, math.ceil(len(values) * 0.95) - 1)]


class WalkingTest:
    """用相同的步行控制器依次经过主街、桥路和回程。每个采样点都绘制一帧。"""

    def __init__(self):
        self.nodes = ROUTE.route(DATA)
        self.walk = ROUTE.viewer(DATA)
        self.eyes = self.walk.place(*self.nodes[0])
        self.samples = ROUTE.steps(self.nodes)
        self.times = []
        self.crossings = []
        self.distance = 0.0
        self.max_step = 0.0

    def render_step(self, buf, space, region, proj, step):
        target, heading, length = step
        old = self.eyes
        cell = self.walk.cells.center
        start = time.perf_counter()
        eyes = self.walk.advance(old, target[0] - old[0], target[1] - old[1])
        direction = Vector(heading).to_track_quat("-Z", "Y")
        view = direction.to_matrix().transposed().to_4x4() @ Matrix.Translation(
            -Vector(eyes)
        )
        _draw(buf, space, region, view, proj)
        elapsed = round(1000 * (time.perf_counter() - start), 3)
        if math.dist(eyes[:2], target) > 1e-6:
            raise RuntimeError(f"路测受阻 {old} -> {target}，实际 {eyes}")
        self.max_step = max(self.max_step, abs(eyes[2] - old[2]))
        self.distance += length
        self.eyes = eyes
        self.times.append(elapsed)
        if self.walk.cells.center != cell:
            self.crossings.append(
                dict(
                    index=len(self.times) - 1,
                    from_cell=cell,
                    to_cell=self.walk.cells.center,
                    position_m=eyes,
                    ms=elapsed,
                )
            )

    def batch(self, buf, space, region):
        proj = _walk_projection(space)
        for _ in range(STEPS_PER_BATCH):
            step = next(self.samples, None)
            if step is None:
                return True
            self.render_step(buf, space, region, proj, step)
        return False

    def summary(self):
        times = self.times
        crossings = self.crossings
        transitions = Counter(
            (item["from_cell"], item["to_cell"]) for item in crossings
        )
        if not transitions or any(
            transitions[b, a] != count for (a, b), count in transitions.items()
        ):
            raise RuntimeError("未能双向穿越单元边界")
        return dict(
            distance_m=round(self.distance, 3),
            route_m=self.nodes,
            max_interval_m=ROUTE.MAX_INTERVAL_M,
            frames_ms=times,
            frame_count=len(times),
            fps=round(len(times) * 1000 / sum(times), 3),
            median_ms=median(times),
            p95_ms=_percentile95(times),
            max_ms=max(times),
            crossings=crossings,
            max_crossing_ms=max(p["ms"] for p in crossings),
            max_height_delta_m=round(self.max_step, 6),
            cell_index_loads=self.walk.cells.loads,
            cell_index_evictions=self.walk.cells.evictions,
        )


def _details():
    return dict(
        Counter(
            obj["aot_lod"]
            for obj in bpy.context.visible_objects
            if obj.get("aot_kind") in {"instance", "cell"} and obj.get("aot_lod")
        )
    )


def _setup(space):
    space.region_3d.view_perspective = "PERSP"
    space.clip_start = 0.04
    space.clip_end = 2000
    space.overlay.show_overlays = False
    space.show_gizmo = False
    space.shading.type = "SOLID"
    space.shading.color_type = "MATERIAL"
    space.shading.light = "STUDIO"
    bpy.context.view_layer.update()
    RESULT.update(
        blender=bpy.app.version_string,
        gpu=gpu.platform.renderer_get(),
        resolution_px=[WIDTH, HEIGHT],
        yaw_deg=ANGLES,
        warmups_per_view=WARMUP_ROUNDS,
        starts=ROUTE.check_starts(DATA),
        visible_lods=_details(),
        eevee_view_samples=getattr(bpy.context.scene.eevee, "taa_samples", None),
        status="running",
        method="offscreen_readback",
        cavity=space.shading.show_cavity,
        solid_shadows=space.shading.show_shadows,
    )
    _save()


class Trial:
    """分阶段执行离屏基准，留出材质编译和桌面事件处理时间。"""

    def __init__(self):
        self.stage = "setup"
        self.buf = None

    def _next(self, space, region):
        if self.stage == "setup":
            _setup(space)
            self.buf = gpu.types.GPUOffScreen(WIDTH, HEIGHT)
            self.stage = "solid"
            return 0.4
        if self.stage == "solid":
            RESULT["solid"] = _static(self.buf, space, region)
            _save()
            self.walk = WalkingTest()
            self.stage = "walk"
            return 0.01
        if self.stage == "walk":
            if not self.walk.batch(self.buf, space, region):
                return 0.01
            RESULT["walk"] = self.walk.summary()
            _save()
            print(
                "M2_WALK",
                RESULT["walk"]["fps"],
                RESULT["walk"]["max_crossing_ms"],
                flush=True,
            )
            self.buf.free()
            self.buf = None
            space.shading.type = "MATERIAL"
            space.shading.use_scene_lights = False
            space.shading.use_scene_world = False
            bpy.context.area.tag_redraw()
            self.stage = "warm"
            return COMPILE_WAIT_S
        if self.stage == "warm":
            if space.shading.type != "MATERIAL":
                raise RuntimeError("材质预览未启用")
            self.buf = gpu.types.GPUOffScreen(WIDTH, HEIGHT)
            for name in ROUTE.VIEWS:
                _draw(self.buf, space, region, *next(_camera(name)))
            self.stage = "material"
            return COMPILE_WAIT_S
        RESULT["material"] = _static(self.buf, space, region)
        # 连续重复同一组角度，区分首次切入和已浏览一轮后的表现。预算仍取首轮。
        RESULT["material_repeat"] = _static(self.buf, space, region)
        RESULT["studio_light"] = space.shading.studio_light
        if all(
            RESULT["material"]["views"][name]["last_frame_sha256"]
            == RESULT["solid"]["views"][name]["last_frame_sha256"]
            for name in ROUTE.VIEWS
        ):
            raise RuntimeError("材质视图与实体绘制结果相同")
        RESULT["status"] = "complete"
        return None

    def run(self):
        ctx = bpy.context
        try:
            area = next(a for a in ctx.window.screen.areas if a.type == "VIEW_3D")
            region = next(r for r in area.regions if r.type == "WINDOW")
            with ctx.temp_override(area=area, region=region):
                delay = self._next(area.spaces.active, region)
            if delay is not None:
                return delay
        finally:
            if (error := sys.exc_info()[1]) is not None:
                traceback.print_exc()
                RESULT.update(status="failed", phase=self.stage, error=str(error))
            if RESULT.get("status") in {"complete", "failed"}:
                try:
                    if self.buf is not None:
                        self.buf.free()
                    _save()
                finally:
                    bpy.ops.wm.quit_blender()
        return None


if __name__ == "__main__":
    if bpy.app.version != (4, 5, 17) or bpy.app.background:
        raise RuntimeError("M2 绘制测速必须使用 Blender 4.5.17 前台窗口")
    bpy.app.timers.register(Trial().run, first_interval=1)
