"""当前工程的临时漫游控制。相机和用户偏好均不写盘。"""

import math
import time
from pathlib import Path

import bpy
from mathutils import Vector

from . import guide, route
from .navigation import WALK_MPS, RUN_MPS

TICK_HZ = 60
MAX_FRAME = 0.09
MAX_PITCH = math.radians(85)
SENSITIVITY = 0.0022
KEYS = dict(
    zip(
        ("ONE", "TWO", "THREE", "FOUR", "FIVE", "SIX", "SEVEN"),
        route.VIEWS,
        strict=True,
    )
)
STATE = None
SIGHTS = (
    *(route.VIEWS[key][1:] for key in ("haul", "wheel", "dye", "yard")),
    ((-179.25, 113.18), (-174.9, 121.85, 1.92)),
)


class Session:
    """持有本次文件的预设与碰撞数据，切换文件后关闭自定义入口。"""

    def __init__(self, model, folder):
        self.path = model
        self.data = route.load(folder)
        self.ready = False

    def valid(self, context):
        return (
            context.area
            and context.area.type == "VIEW_3D"
            and context.mode == "OBJECT"
            and bpy.data.filepath
            and Path(bpy.data.filepath) == self.path
        )


def view(space, eye, forward, lens=route.LENS):
    """切换三维区域的人眼取景，保持原有电影机不动。"""
    region = space.region_3d
    space.lens = lens
    space.clip_start = 0.04
    space.clip_end = 2000
    space.lock_camera = False
    region.view_perspective = "PERSP"
    region.view_rotation = Vector(forward).to_track_quat("-Z", "Y")
    region.view_distance = route.FOCUS_M
    region.view_location = Vector(eye) + Vector(forward) * route.FOCUS_M


def _choose(ctx, name):
    eye, forward = route.pose(STATE.data, name)
    view(ctx.space_data, eye, forward)
    ctx.area.tag_redraw()


class Place(bpy.types.Operator):
    """从当前地点切换到选中的街道位置"""

    bl_idname = "view3d.west_place"
    bl_label = "西城视点"
    name: bpy.props.StringProperty()

    @classmethod
    def poll(cls, context):
        return bool(STATE and STATE.valid(context))

    def execute(self, context):
        _choose(context, self.name)
        return {"FINISHED"}


class Walk(bpy.types.Operator):
    """F6 步行，鼠标转头，WASD 移动，Shift 快走，1 至 7 选景，P 西城导览，Esc 停下"""

    bl_idname = "view3d.west_walk"
    bl_label = "西城步行"
    bl_options = {"BLOCKING", "GRAB_CURSOR"}

    @classmethod
    def poll(cls, context):
        return bool(STATE and STATE.valid(context))

    def _place(self, eye, direction):
        eyes = self.nav.place(*eye[:2])
        if not eyes or abs(eyes[2] - eye[2]) > 1:
            return False
        self.eyes = eyes
        self.yaw = math.atan2(direction[0], direction[1])
        self.pitch = math.asin(max(-1, min(1, direction[2])))
        self.changed = True
        return True

    def _shot(self, name):
        if not self._place(*route.pose(STATE.data, name)):
            raise RuntimeError("西城跳转受阻 " + name)

    def invoke(self, ctx, event):
        self.area, self.window, self.space = ctx.area, ctx.window, ctx.space_data
        self.nav = route.viewer(STATE.data)
        region = self.space.region_3d
        aim = region.view_rotation @ Vector((0, 0, -1))
        position = region.view_location - aim * region.view_distance
        if region.view_perspective != "PERSP" or not self._place(position, aim):
            self._shot("south")
        self.tour = None
        self.held = set()
        self.cursor = (event.mouse_x, event.mouse_y)
        self.last = time.perf_counter()
        self.timer = ctx.window_manager.event_timer_add(1 / TICK_HZ, window=self.window)

        self.window.cursor_modal_set("NONE")
        ctx.window_manager.modal_handler_add(self)
        self._display()
        return {"RUNNING_MODAL"}

    def _display(self):
        active = self.tour is not None
        if getattr(self, "header_mode", None) != active:
            text = (
                "西城导览  |  Shift 加速    P 或 WASD 接管    1–7 切换地点    Esc 停步"
                if active
                else "西城  |  WASD 行走    Shift 快走    P 从南门导览    1 南门    2 运输街    3 木轮坊    4 染坊    5 后院    6 住宅    7 内门    Esc 停步"
            )
            self.area.header_text_set(text)
            self.header_mode = active
        c = math.cos(self.pitch)
        aim = (math.sin(self.yaw) * c, math.cos(self.yaw) * c, math.sin(self.pitch))
        view(self.space, self.eyes, aim)
        self.area.tag_redraw()
        self.changed = False

    def _toggle_tour(self):
        self.held.clear()
        if self.tour:
            self.tour = None
        else:
            self.tour = guide.Tour(self.nav, STATE.data["path"])
            self.eyes = self.tour.eyes
            self.yaw = self.tour.heading()
            self.pitch = guide.REST_PITCH
        self.changed = True

    def _guided(self, elapsed, fast):
        desired, elevation = guide.observe(self.eyes, self.tour.heading(), SIGHTS)
        self.pitch = guide.turn(self.pitch, elevation, elapsed)
        self.yaw = guide.turn(self.yaw, desired, elapsed)
        self.eyes = self.tour.advance(elapsed * (RUN_MPS if fast else WALK_MPS))
        if self.tour.complete:
            self.tour = None
            self._shot("south")
        self.changed = True

    def _tick(self, fast):
        now = time.perf_counter()
        elapsed = min(now - self.last, MAX_FRAME)
        if elapsed < 0.5 / TICK_HZ:
            return
        self.last = now
        forward = ("W" in self.held) - ("S" in self.held)
        right = ("D" in self.held) - ("A" in self.held)
        if self.tour:
            self._guided(elapsed, fast)
        elif forward or right:
            distance = (
                elapsed * (RUN_MPS if fast else WALK_MPS) / math.hypot(forward, right)
            )
            s, c = math.sin(self.yaw), math.cos(self.yaw)
            self.eyes = self.nav.advance(
                self.eyes,
                distance * (forward * s + right * c),
                distance * (forward * c - right * s),
            )
            self.changed = True
        if self.changed:
            self._display()

    def _look(self, event):
        # 事件合并或窗口内部模拟时，Blender 有时会把前后坐标都设为当前值。
        x, y = event.mouse_x, event.mouse_y
        dx, dy = x - event.mouse_prev_x, y - event.mouse_prev_y
        if not dx and not dy:
            dx, dy = x - self.cursor[0], y - self.cursor[1]
        self.cursor = x, y
        if abs(dx) > self.area.width / 2 or abs(dy) > self.area.height / 2:
            return
        self.yaw += SENSITIVITY * dx
        self.pitch = min(MAX_PITCH, max(-MAX_PITCH, self.pitch + SENSITIVITY * dy))
        self.changed = True

    def cancel(self, ctx):
        if getattr(self, "timer", None) is not None:
            ctx.window_manager.event_timer_remove(self.timer)
            self.timer = None
            self.window.cursor_modal_restore()
            self.area.header_text_set(None)
            self.area.tag_redraw()

    def modal(self, ctx, event):
        try:
            key = event.type
            pressed = event.value == "PRESS" and not event.is_repeat
            if key == "WINDOW_DEACTIVATE" or (
                pressed and key in {"ESC", "F6", "RET", "RIGHTMOUSE"}
            ):
                self.cancel(ctx)
                return {"FINISHED"}
            if key in ("W", "A", "S", "D"):
                if pressed:
                    self.tour = None
                    self.held.add(key)
                elif event.value == "RELEASE":
                    self.held.discard(key)
            elif pressed and key == "P":
                self._toggle_tour()
            elif pressed and key in KEYS:
                self.tour = None
                self.held.clear()
                self._shot(KEYS[key])
            elif key == "MOUSEMOVE":
                self._look(event)
            elif key == "TIMER":
                self._tick(event.shift)
            return {"RUNNING_MODAL"}
        except Exception:
            self.cancel(ctx)
            raise


def _header(self, ctx):
    if not STATE.valid(ctx):
        return
    row = self.layout.row(align=True)
    row.operator_context = "INVOKE_REGION_WIN"
    row.operator(Walk.bl_idname, text="步行 F6", icon="PLAY")
    for i, (key, (title, _, _)) in enumerate(route.VIEWS.items(), 1):
        row.operator(Place.bl_idname, text=f"{i} {title}").name = key


def enter():
    """从南门以材质色实体预览起步。仅修改当前视口，Z 仍可切换渲染方式。"""
    ctx = bpy.context
    area = next(a for a in ctx.window.screen.areas if a.type == "VIEW_3D")
    region = next(r for r in area.regions if r.type == "WINDOW")
    with ctx.temp_override(area=area, region=region):
        space = ctx.space_data
        space.overlay.show_overlays = False
        space.show_gizmo = False
        ctx.preferences.use_preferences_save = False
        ctx.preferences.system.viewport_aa = "FXAA"
        shade = space.shading
        shade.type = "SOLID"
        shade.color_type = "MATERIAL"
        shade.light = "STUDIO"
        shade.show_shadows = False
        shade.show_cavity = False
        shade.show_object_outline = False
        shade.background_type = "VIEWPORT"
        shade.background_color = (0.43, 0.57, 0.68)
        _choose(ctx, "south")
        STATE.ready = True
        print("WEST_READY", flush=True)


def register(model, folder):
    """在当前 Blender 会话注册入口，文件或步行记录不匹配时中止。"""
    global STATE
    STATE = Session(model, folder)
    for cls in (Place, Walk):
        bpy.utils.register_class(cls)
    bpy.types.VIEW3D_HT_header.prepend(_header)
    config = bpy.context.window_manager.keyconfigs.addon
    if not config:
        raise RuntimeError("无法注册 F6 快捷键")
    mapping = config.keymaps.new(name="3D View", space_type="VIEW_3D")
    mapping.keymap_items.new(Walk.bl_idname, "F6", "PRESS", head=True)
    bpy.app.timers.register(enter, first_interval=0.3)
