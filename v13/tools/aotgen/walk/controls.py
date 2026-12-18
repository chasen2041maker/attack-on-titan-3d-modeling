"""M2 临时视口工具。机位、步行与整组细节切换互不改动原始相机。"""

import math
from pathlib import Path
import time

import bpy
from mathutils import Vector

from . import REFERENCES
from .navigation import RUN_MPS, WALK_MPS
from .route import VIEWS, check_starts, load_data, pose, viewer


TICK_HZ = 60
MAX_FRAME_S = 0.09
ROTATION_RATE = 0.0022
MAX_PITCH = math.radians(85)
FOCUS_M = 2.5
VIEW_LENS_MM = 48
SHOT_KEYS = dict(zip(("ONE", "TWO", "THREE", "FOUR"), VIEWS[:4]))
LABELS = ("主街", "石桥", "背巷", "集市", "屋顶", "鸟瞰")
DATA = None
MODEL = None


def _supported(context):
    return (
        MODEL is not None
        and bpy.data.filepath
        and Path(bpy.data.filepath) == MODEL
        and context.area
        and context.area.type == "VIEW_3D"
        and context.mode == "OBJECT"
    )


def _view(space, eye, forward, lens):
    region = space.region_3d
    space.lens = lens
    space.clip_start = 0.04
    space.clip_end = 2000
    region.view_perspective = "PERSP"
    region.view_rotation = Vector(forward).to_track_quat("-Z", "Y")
    region.view_distance = FOCUS_M
    region.view_location = Vector(eye) + Vector(forward) * FOCUS_M


def _select(context, name):
    camera = context.scene.objects[name]
    if name == "Garrison" or name in REFERENCES:
        eye = camera.matrix_world.translation
        forward = camera.matrix_world.to_3x3() @ Vector((0, 0, -1))
    else:
        eye, forward = pose(DATA, name)
    context.scene.camera = camera
    if context.scene.get("aot_light") in ("morning", "evening"):
        from .haze import frame

        frame(context.scene, name)
    _view(context.space_data, eye, forward, camera.data.lens * 2)
    if name in REFERENCES:
        # 旧机位以相机取景框显示，防止宽屏视口剪裁及锁定相机后滚轮移动原位。
        space = context.space_data
        space.lock_camera = False
        space.camera = camera
        space.region_3d.view_perspective = "CAMERA"
        space.region_3d.view_camera_offset = (0, 0)
        space.region_3d.view_camera_zoom = 0
    context.area.tag_redraw()


class ChooseView(bpy.types.Operator):
    """转到街区的预设机位，不移动镜头本身"""

    bl_idname = "view3d.m2_view"
    bl_label = "M2 机位"
    view_id: bpy.props.StringProperty()

    @classmethod
    def poll(cls, context):
        return bool(_supported(context))

    def execute(self, context):
        _select(context, self.view_id)
        return {"FINISHED"}


def detail(context, level):
    """按属性切换整组链接实例。切换仅用于浏览，渲染保持原有 LOD0。"""
    objects = [
        ob
        for ob in context.view_layer.objects
        if ob.get("aot_kind") in {"cell", "instance"}
        and ob.get("aot_lod") in {"LOD0", "LOD1", "LOD2"}
        and ob.instance_type == "COLLECTION"
    ]
    coverage = {ob["aot_cell"] for ob in objects}
    if (
        not coverage
        or {ob["aot_cell"] for ob in objects if ob["aot_lod"] == level} != coverage
    ):
        raise ValueError(f"{level} 单元数据不完整，保持原显示")
    for ob in objects:
        hidden = ob["aot_lod"] != level
        if ob.hide_get() != hidden:
            ob.hide_set(hidden)
    context.view_layer.update()


class ChooseDetail(bpy.types.Operator):
    """切换浏览层。步行推荐中档，渲染始终保留最高细节"""

    bl_idname = "view3d.m2_detail"
    bl_label = "M2 浏览层级"
    level: bpy.props.StringProperty()

    @classmethod
    def poll(cls, context):
        return bool(_supported(context))

    def execute(self, context):
        detail(context, self.level)
        context.area.tag_redraw()
        return {"FINISHED"}


def _reference_buttons(layout):
    layout.operator_context = "INVOKE_REGION_WIN"
    for key, label in REFERENCES.items():
        layout.operator(
            ChooseView.bl_idname, text=label, icon="CAMERA_DATA"
        ).view_id = key


class ReferenceMenu(bpy.types.Menu):
    """从五个旧版机位查看当前新版布局"""

    bl_idname = "VIEW3D_MT_shiganshina_reference"
    bl_label = "旧机位"

    def draw(self, context):
        _reference_buttons(self.layout)


class ReferencePanel(bpy.types.Panel):
    """小窗口下的独立机位入口"""

    bl_idname = "VIEW3D_PT_shiganshina_reference"
    bl_label = "原位对照"
    bl_space_type = "VIEW_3D"
    bl_region_type = "UI"
    bl_category = "街区"

    @classmethod
    def poll(cls, context):
        return bool(_supported(context))

    def draw(self, context):
        _reference_buttons(self.layout.column(align=True))
        row = self.layout.row(align=True)
        row.operator_context = "INVOKE_REGION_WIN"
        row.operator(ChooseView.bl_idname, text="回主街").view_id = "G1"
        row.operator(ChooseView.bl_idname, text="双玫瑰").view_id = "Garrison"


class Walk(bpy.types.Operator):
    """F6 进出步行，WASD 移动，鼠标环视，Shift 加速，数字行 1 至 4 跳转"""

    bl_idname = "view3d.m2_walk"
    bl_label = "希干希纳步行"
    bl_options = {"BLOCKING", "GRAB_CURSOR"}

    @classmethod
    def poll(cls, context):
        return bool(_supported(context))

    def _place(self, eye, direction):
        eyes = self.walk.place(*eye[:2])
        if not eyes:
            return False
        self.eyes = eyes
        self.yaw = math.atan2(direction[0], direction[1])
        self.pitch = math.asin(max(-1.0, min(1.0, direction[2])))
        self.look = True
        return True

    def invoke(self, context, event):
        self.area = context.area
        self.window = context.window
        self.space = context.space_data
        view = self.space.region_3d
        self.walk = viewer(DATA)
        aim = view.view_rotation @ Vector((0, 0, -1))
        eye = view.view_location - aim * view.view_distance
        close = view.view_perspective == "PERSP" and self._place(eye, aim)
        if not close or abs(self.eyes[2] - eye.z) > 1:
            if not self._place(*pose(DATA, "G1")):
                self.report({"ERROR"}, "主街起点被阻挡")
                return {"CANCELLED"}
        self.keys = set()
        self.last = time.perf_counter()
        self.area.header_text_set(
            "M2    WASD 移动    鼠标环视    Shift 快走    1 主街    2 石桥    3 背巷    4 集市    Esc / F6 停下"
        )
        self.timer = context.window_manager.event_timer_add(
            1 / TICK_HZ, window=self.window
        )
        self.window.cursor_modal_set("NONE")
        context.window_manager.modal_handler_add(self)
        self._display()
        return {"RUNNING_MODAL"}

    def _display(self):
        c = math.cos(self.pitch)
        aim = (math.sin(self.yaw) * c, math.cos(self.yaw) * c, math.sin(self.pitch))
        _view(self.space, self.eyes, aim, VIEW_LENS_MM)
        self.area.tag_redraw()
        self.look = False

    def _tick(self, fast):
        now = time.perf_counter()
        elapsed = min(now - self.last, MAX_FRAME_S)
        if elapsed < 0.5 / TICK_HZ:
            return
        self.last = now
        a = ("W" in self.keys) - ("S" in self.keys)
        b = ("D" in self.keys) - ("A" in self.keys)
        if a or b:
            move = (RUN_MPS if fast else WALK_MPS) * elapsed / math.hypot(a, b)
            s, c = math.sin(self.yaw), math.cos(self.yaw)
            self.eyes = self.walk.advance(
                self.eyes, (a * s + b * c) * move, (a * c - b * s) * move
            )
            self.look = True
        if self.look:
            self._display()

    def cancel(self, context):
        if getattr(self, "timer", None) is not None:
            context.window_manager.event_timer_remove(self.timer)
            self.timer = None
            self.window.cursor_modal_restore()
            self.area.header_text_set(None)
            self.area.tag_redraw()

    def modal(self, context, event):
        try:
            key = event.type
            pressed = event.value == "PRESS" and not event.is_repeat
            if key == "WINDOW_DEACTIVATE" or (
                key in {"ESC", "F6", "RET", "RIGHTMOUSE"} and pressed
            ):
                self.cancel(context)
                return {"FINISHED"}
            if key in {"W", "A", "S", "D"}:
                if event.value == "RELEASE":
                    self.keys.discard(key)
                elif pressed:
                    self.keys.add(key)
            elif key in SHOT_KEYS and pressed:
                self._place(*pose(DATA, SHOT_KEYS[key]))
            elif key == "MOUSEMOVE":
                self.yaw += (event.mouse_x - event.mouse_prev_x) * ROTATION_RATE
                pitch = (
                    self.pitch + (event.mouse_y - event.mouse_prev_y) * ROTATION_RATE
                )
                self.pitch = max(-MAX_PITCH, min(MAX_PITCH, pitch))
                self.look = True
            elif key == "TIMER":
                self._tick(event.shift)
            return {"RUNNING_MODAL"}
        except Exception:
            self.cancel(context)
            raise


def _header(self, context):
    if not _supported(context):
        return
    row = self.layout.row(align=True)
    row.operator_context = "INVOKE_REGION_WIN"
    row.operator(Walk.bl_idname, text="步行 F6")
    for name, label in zip(VIEWS, LABELS):
        row.operator(ChooseView.bl_idname, text=label).view_id = name
    if context.scene.objects.get("Garrison") is not None:
        row.operator(ChooseView.bl_idname, text="双玫瑰").view_id = "Garrison"
    if REFERENCES:
        row.menu(ReferenceMenu.bl_idname)
    for i, label in enumerate(("精", "中", "远")):
        row.operator(ChooseDetail.bl_idname, text=label).level = f"LOD{i}"


def _enter():
    ctx = bpy.context
    area = next(a for a in ctx.window.screen.areas if a.type == "VIEW_3D")
    region = next(r for r in area.regions if r.type == "WINDOW")
    with ctx.temp_override(area=area, region=region):
        _select(ctx, "G1")


def register(model):
    """注册当前 M2 包的临时命令。实际进入步行前检查四个落点。"""
    global DATA, MODEL
    DATA = load_data(model.parent)
    MODEL = model
    check_starts(DATA)
    if REFERENCES:
        cameras = bpy.context.scene.objects
        if any(
            key not in cameras or cameras[key].type != "CAMERA" for key in REFERENCES
        ):
            raise RuntimeError("缺少原位对照相机，请核对 M4 工程")
    for cls in (Walk, ChooseView, ChooseDetail):
        bpy.utils.register_class(cls)
    if REFERENCES:
        bpy.utils.register_class(ReferenceMenu)
        bpy.utils.register_class(ReferencePanel)
    bpy.types.VIEW3D_HT_header.prepend(_header)
    keymaps = bpy.context.window_manager.keyconfigs.addon
    if keymaps is not None:
        mapping = keymaps.keymaps.new(name="3D View", space_type="VIEW_3D")
        mapping.keymap_items.new(Walk.bl_idname, "F6", "PRESS", head=True)
    bpy.app.timers.register(_enter, first_interval=0.25)
