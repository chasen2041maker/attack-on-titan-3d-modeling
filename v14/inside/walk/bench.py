"""在西集街十个室内视点和整条行走路线上测量已交付的步行包。"""

from pathlib import Path
from time import perf_counter
import time
import traceback
import sys
import hashlib

import bpy
import gpu

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from walk import controls, route
from west.walk.bench import (
    ANGLES,
    HEIGHT,
    REPORT,
    OPTIONS as OPTIONS,
    RESULT as RESULT,
    ROOT,
    SMOKE,
    START,
    WARMUP,
    WIDTH,
    capture,
    draw,
    dump,
    metrics,
    proj,
    _pass,
    _peak_working_set,
)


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
        result = bpy.ops.view3d.inside_place(name=key)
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
        guide_sha256=hashlib.sha256((ROOT / "walk/guide.py").read_bytes()).hexdigest(),
        controls_sha256=hashlib.sha256(
            (ROOT / "walk/controls.py").read_bytes()
        ).hexdigest(),
        route_sha256=hashlib.sha256((ROOT / "walk/route.py").read_bytes()).hexdigest(),
        model_sha256=hashlib.sha256(Path(bpy.data.filepath).read_bytes()).hexdigest(),
        navigation_sha256=hashlib.sha256(
            (ROOT / "walk/inside.json").read_bytes()
        ).hexdigest(),
        route_m=path,
        stops=data["stops"],
        tour_sha256=hashlib.sha256((ROOT / "walk/tour.py").read_bytes()).hexdigest(),
        cell_offset=data["index_offset"],
    )
    if space.shading.type != "SOLID" or space.shading.color_type != "MATERIAL":
        raise RuntimeError("需要材质色实体视口")
    turns = route.turn_path()
    if SMOKE:
        path = turns[:2]
    yield from _pass(bpy.context, args, path, "outbound")
    yield from _pass(bpy.context, args, path[::-1], "return")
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
