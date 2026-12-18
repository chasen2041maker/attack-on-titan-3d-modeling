"""Blender 前台事件回归，仅在专用测试窗口中模拟按键。"""

from pathlib import Path
import hashlib
import json
import math
import sys


def _trajectory(area):
    from mathutils import Vector

    region = area.spaces.active.region_3d
    aim = region.view_rotation @ Vector((0, 0, -1))
    eye = region.view_location - aim * region.view_distance
    return tuple(eye), tuple(aim)


def _exercise(window, area, report):
    from walk import controls, route

    center = next(r for r in area.regions if r.type == "WINDOW")
    x = center.x + center.width // 2
    y = center.y + center.height // 2

    def event(key, value="PRESS", shift=False):
        window.event_simulate(type=key, value=value, x=x, y=y, shift=shift)

    def record(label):
        eye, aim = _trajectory(area)
        report["events"][label] = dict(eye_m=eye, aim=aim)
        return eye, aim

    def hit(key):
        event(key)
        event(key, "RELEASE")

    def check(condition, label):
        if not condition:
            raise RuntimeError("按键验证未通过 " + label)

    origin, _ = record("origin")
    check(
        math.dist(origin[:2], route.pose(controls.STATE.data, "G1")[0][:2]) < 0.02,
        "street",
    )
    hit("F6")
    yield 0.16
    for key, axis, sign in (("W", 1, 1), ("D", 0, 1), ("S", 1, -1), ("A", 0, -1)):
        before, _ = _trajectory(area)
        event(key)
        yield 0.31
        event(key, "RELEASE")
        yield 0.11
        after, _ = record(key)
        check((after[axis] - before[axis]) * sign > 0.12, key)
    before, _ = _trajectory(area)
    event("LEFT_SHIFT")
    event("W", shift=True)
    yield 0.50
    event("W", "RELEASE", shift=True)
    event("LEFT_SHIFT", "RELEASE")
    yield 0.1
    after, _ = record("shift+W")
    check(after[1] - before[1] > 1.55, "Shift+W")
    _, previous_heading = _trajectory(area)
    for dx in (0, 28, 55, 83):
        window.event_simulate(
            type="MOUSEMOVE", value="NOTHING", x=x + dx, y=y + dx // 2
        )
        yield 0.08
    _, heading = record("mouse")
    check(math.dist(heading, previous_heading) > 0.04, "鼠标转向")
    views = [
        *controls.KEYS.items(),
        *controls.HIGH_KEYS.items(),
        *controls.ROOM_KEYS.items(),
    ]
    for key, view_name in views:
        shifted = view_name in route.ROOMS
        event(key, shift=shifted)
        event(key, "RELEASE", shift=shifted)
        yield 0.14
        eye, aim = record(view_name)
        target, forward = route.pose(controls.STATE.data, view_name)
        check(math.dist(eye, target) < 0.02 and math.dist(aim, forward) < 0.015, key)
    hit("ONE")
    yield 0.18
    hit("P")
    yield 0.44
    guided, _ = record("tour")
    check(
        guided[1] > origin[1] + 0.15 and abs(guided[0] - origin[0]) < 0.15,
        "P 启动",
    )
    hit("P")
    yield 0.18
    stopped, _ = record("tour_stop")
    yield 0.18
    check(math.dist(_trajectory(area)[0], stopped) < 0.02, "P 停止")
    hit("P")
    yield 0.20
    event("D")
    yield 0.25
    event("D", "RELEASE")
    yield 0.17
    manual, _ = record("tour_override")
    check(manual[0] > origin[0] + 0.1, "WASD 接管")
    hit("P")
    yield 0.2
    event("ZERO", shift=True)
    event("ZERO", "RELEASE", shift=True)
    yield 0.24
    jumped, _ = record("tour_jump")
    check(
        math.dist(jumped, route.pose(controls.STATE.data, "room10")[0]) < 0.02, "0 选景"
    )
    hit("ESC")
    yield 0.15
    before, _ = _trajectory(area)
    hit("F6")
    yield 0.14
    hit("ONE")
    yield 0.14
    restored, _ = record("restart")
    check(
        math.dist(restored, route.pose(controls.STATE.data, "G1")[0]) < 0.02
        and math.dist(before, origin) > 5,
        "Esc-F6",
    )
    hit("ESC")
    yield 0.12
    report["status"] = "complete"


def main():
    import bpy
    from walk import controls

    dest = Path(sys.argv[sys.argv.index("--") + 1])
    control = Path(bpy.data.filepath).parent / "walk/controls.py"
    result = dict(
        events={},
        stage=bpy.context.scene.get("stage"),
        switch_sha256=hashlib.sha256(
            (control.parent / "switch.py").read_bytes()
        ).hexdigest(),
        status="running",
        start_utc=float(sys.argv[sys.argv.index("--") + 2]),
        tour_sha256=hashlib.sha256(
            (control.parent / "tour.py").read_bytes()
        ).hexdigest(),
        guide_sha256=hashlib.sha256(
            (control.parent / "guide.py").read_bytes()
        ).hexdigest(),
        controls_sha256=hashlib.sha256(control.read_bytes()).hexdigest(),
        route_sha256=hashlib.sha256(
            (control.parent / "route.py").read_bytes()
        ).hexdigest(),
        navigation_sha256=hashlib.sha256(
            (control.parent / "city.json").read_bytes()
        ).hexdigest(),
        model_sha256=hashlib.sha256(Path(bpy.data.filepath).read_bytes()).hexdigest(),
    )
    tasks = None

    def fire():
        nonlocal tasks
        try:
            if not controls.STATE.ready:
                return 0.10
            window = bpy.context.window
            area = next(a for a in window.screen.areas if a.type == "VIEW_3D")
            if not tasks:
                tasks = _exercise(window, area, result)
            return next(tasks, None)
        except Exception as exc:
            result.update(status="failed", error=str(exc))
            raise
        finally:
            if result["status"] != "running":
                dest.write_text(
                    json.dumps(result, ensure_ascii=False, indent=2) + "\n",
                    encoding="utf8",
                )
                bpy.ops.wm.quit_blender()

    bpy.app.timers.register(fire, first_interval=0.6)


if __name__ == "__main__":
    main()
