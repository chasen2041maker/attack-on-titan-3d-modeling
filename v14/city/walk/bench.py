"""全城视口实绘。每帧先求移动、碰撞和分档，再绘制并同步读回显卡。"""

from pathlib import Path
from time import perf_counter
import time
import traceback
import hashlib
import sys

import bpy
import gpu

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from walk import controls, route
from city.walk import cases
from west.walk.bench import (
    ANGLES,
    HEIGHT,
    REPORT,
    ROOT,
    OPTIONS,
    RESULT as RESULT,
    SMOKE,
    START,
    WARMUP,
    WIDTH,
    capture,
    draw,
    dump,
    metrics,
    proj,
    _peak_working_set,
)
from aotgen.walk.route import steps

BATCH = 64
MEDIUM = "--all-medium" in OPTIONS
SEGMENTS = (
    OPTIONS[OPTIONS.index("--segments") + 1 :] if "--segments" in OPTIONS else None
)
STATIC_ONLY = "--views-only" in OPTIONS


def _digest(file):
    return hashlib.sha256(file.read_bytes()).hexdigest()


def _tier(eye, aim, moving):
    state = controls.STATE
    row = state.levels.update(eye, aim, moving=moving, all_medium=MEDIUM)
    if row["swaps"]:
        bpy.context.view_layer.update()
    if (
        row["visible"] != state.data["input_buildings"]
        or row["missing"]
        or row["duplicates"]
    ):
        raise ValueError("楼号核对失败")
    return row


def _check_frame(buf, nav, before, eye, tier):
    """切换首帧完成后另做散列和实际楼号检查。诊断耗时独立于该帧测量。"""
    image = capture(buf)
    state = controls.STATE
    if state.levels.audit()["level_counts"] != tier["level_counts"]:
        raise ValueError("绘制后楼号状态漂移")
    if tier["swaps"]:
        visible = [
            house
            for obj in bpy.context.visible_objects
            if obj.get("city_key")
            for house in obj["city_ids"].split()
        ]
        if len(visible) != tier["visible"] or len(set(visible)) != len(visible):
            raise ValueError("切换首帧缺楼或重复")
    for expected in (before, eye):
        floor = nav.floor(*expected[:2])
        if (
            not nav.cells.clear(*expected[:2])
            or floor is None
            or abs(expected[2] - route.EYE_M - floor) > 0.001
        ):
            raise ValueError("切换后失去落脚点 " + str(expected))
    return image


def _pass(args, path, key):
    data = controls.STATE.data
    nav = route.viewer(data)
    eye = nav.place(*path[0])
    if not eye:
        raise ValueError("无法落地 " + key)
    times, contacts, switches, crossings, events = [], [], [], [], []
    distance = max_step = 0.0
    loads, evictions = nav.cells.loads, nav.cells.evictions
    buf, space, region, projection = args

    def cell():
        return tuple(a + b for a, b in zip(nav.cells.center, data["index_offset"]))

    previous_tier = controls.STATE.levels.audit()
    for i, (target, heading, length) in enumerate(steps(path)):
        old = eye
        before = cell()
        start = perf_counter()
        eye = nav.advance(old, target[0] - old[0], target[1] - old[1])
        moved = perf_counter()
        if abs(eye[0] - target[0]) > 0.00001 or abs(eye[1] - target[1]) > 0.00001:
            raise ValueError(f"{key} 第 {i} 帧行走受阻 {target} {eye}")
        tier = _tier(eye, heading, True)
        updated = perf_counter()
        draw(buf, space, region, eye, (*heading[:2], 0.072), projection)
        elapsed = round((perf_counter() - start) * 1000, 4)
        times.append(elapsed)
        contacts.append(round((moved - start) * 1000, 5))
        switches.append(round((updated - moved) * 1000, 5))
        max_step = max(max_step, abs(old[2] - eye[2]))
        distance += length
        if tier["swaps"] or before != cell() or i == 0:
            sha = _check_frame(buf, nav, old, eye, tier)
            sample = dict(
                frame=i,
                from_cell=before,
                to_cell=cell(),
                eye_m=eye,
                ms=elapsed,
                collision_ms=contacts[-1],
                transition_ms=switches[-1],
                sha256=sha,
                previous_levels=previous_tier["level_counts"],
                levels=tier,
            )
            if before != cell():
                crossings.append(sample)
            if tier["swaps"] or not i:
                events.append(sample)
        previous_tier = tier
        if i % BATCH == BATCH - 1:
            yield
    if not crossings:
        raise ValueError("没有跨越街区 " + key)
    REPORT["walk"][key] = dict(
        **metrics(times),
        distance_m=round(distance, 4),
        fps=round(len(times) * 1000 / sum(times), 3),
        max_height_delta_m=round(max_step, 6),
        frames_ms=times,
        collision=metrics(contacts),
        transition=metrics(switches),
        crossings=crossings,
        crossing_stats=metrics([r["ms"] for r in crossings]),
        max_crossing_ms=max(item["ms"] for item in crossings),
        changes=events,
        index_loads=nav.cells.loads - loads,
        index_evictions=nav.cells.evictions - evictions,
    )
    print("CITY_PASS", key, REPORT["walk"][key]["fps"], len(crossings), flush=True)
    dump()


def camera_for(space, data, key):
    """用路测书签自己的焦距生成投影矩阵，精模和步行档由同一处计算。"""
    lens = route.lens(data, key)
    camera = proj(space)
    camera[0][0] *= lens / route.LENS
    camera[1][1] *= lens / route.LENS
    return camera


def _sweep(args):
    buf, space, region, _ = args
    data = controls.STATE.data
    for key in route.VIEWS:
        eye, heading = route.pose(data, key)
        lens = route.lens(data, key)
        camera = camera_for(space, data, key)
        start = perf_counter()
        tier = _tier(eye, heading, False)
        draw(buf, space, region, eye, heading, camera)
        first = (perf_counter() - start) * 1000
        for _ in range(WARMUP):
            draw(buf, space, region, eye, heading, camera)
        sha = capture(buf, key)
        times = []
        for angle in ANGLES:
            start = perf_counter()
            draw(buf, space, region, eye, heading, camera, angle)
            times.append(round((perf_counter() - start) * 1000, 4))
        REPORT["views"][key] = dict(
            **metrics(times),
            sha256=sha,
            frames_ms=times,
            eye_m=eye,
            lens_mm=lens,
            levels=tier,
            arrival_ms=first,
        )
        yield


def _execute(buf, space, region):
    data = controls.STATE.data
    files = {
        "guide": "guide.py",
        "tour": "tour.py",
        "controls": "controls.py",
        "route": "route.py",
        "switch": "switch.py",
        "navigation": "city.json",
    }
    hashes = {
        name + "_sha256": _digest(ROOT / "walk" / file) for name, file in files.items()
    }
    REPORT.update(
        stage=bpy.context.scene.get("stage"),
        all_medium=MEDIUM,
        segments=SEGMENTS,
        views_only=STATIC_ONLY,
        open_s=round(time.time() - START, 4),
        gpu=gpu.platform.renderer_get(),
        mesh_objects=sum(o.type == "MESH" for o in bpy.context.visible_objects),
        shading=space.shading.type,
        color_type=space.shading.color_type,
        aa=bpy.context.preferences.system.viewport_aa,
        shadows=space.shading.show_shadows,
        cavity=space.shading.show_cavity,
        outline=space.shading.show_object_outline,
        libraries=len(bpy.data.libraries),
        texture_images=sum(
            i.source == "FILE" and i.type == "IMAGE" for i in bpy.data.images
        ),
        model_sha256=_digest(Path(bpy.data.filepath)),
        **hashes,
        cell_offset=data["index_offset"],
        route_m=data["routes"]["m4"],
        routes={},
        building_count=data["input_buildings"],
    )
    if space.shading.type != "SOLID" or space.shading.color_type != "MATERIAL":
        raise ValueError("需要材质色实体预览")
    args = buf, space, region, proj(space)
    if not STATIC_ONLY:
        for name, path in cases.trials(data, SMOKE, SEGMENTS):
            REPORT["routes"][name] = path
            yield from _pass(args, path, name)
    yield from _sweep(args)
    if len({v["sha256"] for v in REPORT["views"].values()}) != len(route.VIEWS):
        raise RuntimeError("发现重复画面")
    REPORT["max_static_ms"] = max(v["p50_ms"] for v in REPORT["views"].values())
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
