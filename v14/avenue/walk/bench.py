"""Blender 4.5.17 前台实绘。沿交付脚本的原始轨迹同步读取每帧。"""

from pathlib import Path
import sys
import hashlib
from statistics import median
import math
import json
from time import perf_counter
import time
import traceback

import ctypes
import bpy
from mathutils import Matrix, Quaternion, Vector
import gpu
import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[3] / "v13/tools"))
from walk import controls, route
from aotgen.materials.life import _save as save_rgb
from aotgen.walk.route import steps, MAX_INTERVAL_M

ROOT = Path(bpy.data.filepath).parent
BUDGET = json.loads(
    (Path(__file__).resolve().parents[3] / "v13/spec/budgets.json").read_text(
        encoding="utf8"
    )
)["realtime"]
WIDTH, HEIGHT = BUDGET["resolution_px"]
COUNT = BUDGET["angles"]
ANGLES = [6 * (i * 2 / (COUNT - 1) - 1) for i in range(COUNT)]
WARMUP = 3
BATCH = 96
OPTIONS = sys.argv[sys.argv.index("--") + 1 :]
RESULT = Path(OPTIONS[0])
START = float(OPTIONS[1])
SMOKE = "--smoke" in OPTIONS
REPORT = dict(
    status="running",
    smoke=SMOKE,
    resolution_px=[WIDTH, HEIGHT],
    yaw_deg=ANGLES,
    blender=bpy.app.version_string,
    interval_m=MAX_INTERVAL_M,
    start_utc=START,
    script="walk/controls.py",
    walk={},
    views={},
)


def _peak_working_set():
    """读取本次 Blender 进程峰值驻留内存，其他平台不报告该指标。"""
    if sys.platform != "win32":
        return None

    class ProcessMemoryCounters(ctypes.Structure):
        _fields_ = [
            ("size", ctypes.c_uint32),
            ("faults", ctypes.c_uint32),
            ("peak_bytes", ctypes.c_size_t),
            ("rest", ctypes.c_size_t * 7),
        ]

    data = ProcessMemoryCounters()
    data.size = ctypes.sizeof(data)
    current = ctypes.windll.kernel32.GetCurrentProcess
    current.restype = ctypes.c_void_p
    query = ctypes.windll.psapi.GetProcessMemoryInfo
    query.argtypes = (
        ctypes.c_void_p,
        ctypes.POINTER(ProcessMemoryCounters),
        ctypes.c_uint32,
    )
    if not query(current(), ctypes.byref(data), data.size):
        raise ctypes.WinError()
    return data.peak_bytes


def dump():
    RESULT.write_text(
        json.dumps(REPORT, ensure_ascii=False, indent=2, allow_nan=False) + "\n",
        encoding="utf8",
    )


def proj(space):
    n, f = space.clip_start, space.clip_end
    k = route.LENS / 36
    return Matrix(
        (
            (k, 0, 0, 0),
            (0, k * WIDTH / HEIGHT, 0, 0),
            (0, 0, -(f + n) / (f - n), -2 * f * n / (f - n)),
            (0, 0, -1, 0),
        )
    )


def draw(buf, space, region, eye, direction, projection, angle=0):
    quat = Vector(direction).to_track_quat("-Z", "Y")
    if angle:
        quat = Quaternion((0, 0, 1), math.radians(angle)) @ quat
    view = quat.to_matrix().transposed().to_4x4() @ Matrix.Translation(-Vector(eye))
    ctx = bpy.context
    buf.draw_view3d(
        ctx.scene,
        ctx.view_layer,
        space,
        region,
        view,
        projection,
        do_color_management=True,
        draw_background=True,
    )
    with buf.bind():
        gpu.state.active_framebuffer_get().read_color(0, 0, 1, 1, 4, 0, "UBYTE")


def capture(buf, name=None):
    with buf.bind():
        image = gpu.state.active_framebuffer_get().read_color(
            0, 0, WIDTH, HEIGHT, 4, 0, "UBYTE"
        )
        image.dimensions = WIDTH * HEIGHT * 4
        pixels = bytes(image)
    rgb = np.frombuffer(pixels, dtype=np.uint8).reshape(HEIGHT, WIDTH, 4)[:, :, :3]
    if not rgb.std() > 1:
        raise ValueError("离屏帧缺失")
    if name:
        frame_dir = RESULT.parent / "walk-frames"
        frame_dir.mkdir(exist_ok=True)
        return save_rgb(frame_dir, name, rgb)["sha256"]
    return hashlib.sha256(pixels).hexdigest()


def metrics(times):
    return dict(
        first_ms=times[0],
        p50_ms=median(times),
        p95_ms=sorted(times)[math.ceil(len(times) * 0.95) - 1],
        max_ms=max(times),
    )


def _placement(nav, xy):
    eye = nav.place(*xy)
    if not eye:
        raise ValueError(f"导航起点不可通行 {xy}")
    return eye


def _pass(ctx, drawargs, path, key):
    data = controls.STATE.data
    nav = route.viewer(data)
    eye = _placement(nav, path[0])
    times, contacts, crossings = [], [], []
    distance, max_step = 0, 0
    loads, evictions = nav.cells.loads, nav.cells.evictions
    buf, space, region, projection = drawargs

    def index():
        return tuple(a + b for a, b in zip(nav.cells.center, data["index_offset"]))

    for i, (target, heading, length) in enumerate(steps(path)):
        before = index()
        old = eye
        start = perf_counter()
        eye = nav.advance(eye, target[0] - old[0], target[1] - old[1])
        moved = perf_counter()
        draw(buf, space, region, eye, (*heading[:2], 0.072), projection)
        elapsed = round((perf_counter() - start) * 1000, 4)
        if math.dist(target, eye[:2]) > 1e-5:
            raise ValueError(f"无法到达 {target}，实际 {eye}")
        times.append(elapsed)
        contacts.append(round(1000 * (moved - start), 5))
        distance += length
        max_step = max(max_step, abs(old[2] - eye[2]))
        if index() != before:
            crossings.append(
                dict(
                    frame=i,
                    from_cell=before,
                    to_cell=index(),
                    eye_m=eye,
                    ms=elapsed,
                    collision_ms=contacts[-1],
                    sha256=capture(buf),
                )
            )
        if i % BATCH == BATCH - 1:
            yield
    if not crossings and not SMOKE:
        raise ValueError("未实际跨越单元")
    REPORT["walk"][key] = dict(
        **metrics(times),
        distance_m=round(distance, 4),
        fps=round(len(times) * 1000 / sum(times), 3),
        max_height_delta_m=round(max_step, 6),
        frames_ms=times,
        collision=metrics(contacts),
        crossings=crossings,
        max_crossing_ms=max((item["ms"] for item in crossings), default=None),
        index_loads=nav.cells.loads - loads,
        index_evictions=nav.cells.evictions - evictions,
    )
    print("AVENUE_WALK", key, REPORT["walk"][key]["fps"], len(times), flush=True)
    dump()


def sweep(buf, space, region, projection):
    data = controls.STATE.data
    for key in route.VIEWS:
        eye, heading = route.pose(data, key)
        for _ in range(WARMUP):
            draw(buf, space, region, eye, heading, projection)
        sha = capture(buf, key)
        timings = []
        for angle in ANGLES:
            start = perf_counter()
            draw(buf, space, region, eye, heading, projection, angle)
            timings.append(round((perf_counter() - start) * 1000, 4))
        REPORT["views"][key] = dict(
            **metrics(timings), sha256=sha, frames_ms=timings, eye_m=eye
        )
        result = bpy.ops.view3d.avenue_place(name=key)
        if result != {"FINISHED"}:
            raise ValueError(f"入口跳转失败 {key}")
        yield


def _execute(buf, space, region):
    data = controls.STATE.data
    path = data["path"]
    args = buf, space, region, proj(space)
    REPORT.update(
        open_s=round(time.time() - START, 4),
        gpu=gpu.platform.renderer_get(),
        mesh_objects=sum(o.type == "MESH" for o in bpy.context.visible_objects),
        shading=space.shading.type,
        color_type=space.shading.color_type,
        aa=bpy.context.preferences.system.viewport_aa,
        shadows=space.shading.show_shadows,
        cavity=space.shading.show_cavity,
        background_type=space.shading.background_type,
        background_color=list(space.shading.background_color),
        outline=space.shading.show_object_outline,
        libraries=len(bpy.data.libraries),
        texture_images=sum(
            i.source == "FILE" and i.type == "IMAGE" for i in bpy.data.images
        ),
        controls_sha256=hashlib.sha256(
            (ROOT / "walk/controls.py").read_bytes()
        ).hexdigest(),
        route_sha256=hashlib.sha256((ROOT / "walk/route.py").read_bytes()).hexdigest(),
        model_sha256=hashlib.sha256(Path(bpy.data.filepath).read_bytes()).hexdigest(),
        navigation_sha256=hashlib.sha256(
            (ROOT / "walk/avenue.json").read_bytes()
        ).hexdigest(),
        route_m=path,
        cell_offset=data["index_offset"],
    )
    if space.shading.type != "SOLID" or space.shading.color_type != "MATERIAL":
        raise RuntimeError("需要材质色实体视口")
    if SMOKE:
        path = [[0, -39], [0, -41]]
    yield from _pass(bpy.context, args, path, "outbound")
    yield from _pass(bpy.context, args, path[::-1], "return")
    seam = data["bounds_m"][0][1] - data["index_offset"][1] * data["cell_size_m"]
    turns = [[0, seam + 0.80]] + [[0, seam - 0.80], [0, seam + 0.80]] * 3
    yield from _pass(bpy.context, args, turns, "turns")
    yield from sweep(*args)
    hashes = {r["sha256"] for r in REPORT["views"].values()}
    if len(hashes) != len(route.VIEWS):
        raise RuntimeError("不同视点导出的画面重复")
    REPORT["max_static_ms"] = max(r["p50_ms"] for r in REPORT["views"].values())
    REPORT["peak_working_set_bytes"] = _peak_working_set()
    REPORT["status"] = "complete"


class Trial:
    def __init__(self):
        self.buf = None
        self.work = None

    def run(self):
        try:
            if not controls.STATE.ready:
                if time.time() - START > 60:
                    raise RuntimeError("步行启动未完成")
                return 0.2
            ctx = bpy.context
            area = next(a for a in ctx.window.screen.areas if a.type == "VIEW_3D")
            region = next(r for r in area.regions if r.type == "WINDOW")
            with ctx.temp_override(area=area, region=region):
                if not self.buf:
                    self.buf = gpu.types.GPUOffScreen(WIDTH, HEIGHT)
                    self.work = _execute(self.buf, area.spaces.active, region)
                next(self.work, None)
            return 0.01 if REPORT["status"] == "running" else None
        finally:
            if (error := sys.exc_info()[1]) is not None:
                traceback.print_exc()
                REPORT.update(status="failed", error=str(error))
            if REPORT["status"] != "running":
                try:
                    if self.buf is not None:
                        self.buf.free()
                    dump()
                finally:
                    bpy.ops.wm.quit_blender()


if __name__ == "__main__":
    bpy.app.timers.register(Trial().run, first_interval=0.42)
