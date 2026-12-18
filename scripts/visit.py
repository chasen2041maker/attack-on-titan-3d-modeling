"""临时加载全境及城区机位工具，仅在米制城区启用步行。"""

import importlib.util
import math
import sys
import time
from collections import defaultdict
from pathlib import Path

import bpy
from mathutils import Vector
from mathutils.bvhtree import BVHTree


EYE_HEIGHT = 1.68
BODY_RADIUS = 0.25
STEP_HEIGHT = 0.36
DROP_LIMIT = 0.43
MAX_STRIDE = 0.105
CELL_SIZE = 5.0
NORMAL_SPEED = 2.55
FAST_SPEED = 5.85
MOUSE_SCALE = 0.0022
TIMER_HZ = 30
TICK_INTERVAL = 1 / TIMER_HZ
MIN_TICK = TICK_INTERVAL * 0.9
MAX_DT = 0.095
PITCH_LIMIT = math.radians(85)
VIEW_DEPTH = 2.20
KEYMAP = []
STREAM = None
WALK_REFRESH = 90.0
UP = Vector((0, 0, 1))
DOWN = -UP
DECORATIONS = (
    "水面",
    "野花与草穗",
    "横枝、细枝与当年生小枝",
    "日光下的单叶",
    "沿树皮攀爬的心形小叶",
    "山丘 · 老藤",
)


def cell(x):
    return math.floor(x / CELL_SIZE)


class Collider:
    """物体包围盒使用世界坐标，三角面树按需创建并留在物体本地坐标系。"""

    def __init__(self, obj):
        self.obj = obj
        self.world = obj.matrix_world.copy()
        self.inverse = self.world.inverted_safe()
        self.linear = self.inverse.to_3x3()
        corners = [self.world @ Vector(v) for v in obj.bound_box]
        self.low = tuple(min(axis) for axis in zip(*corners))
        self.high = tuple(max(axis) for axis in zip(*corners))
        self.bvh = None

    def hit(self, graph, start, delta):
        if self.bvh is None:
            self.bvh = BVHTree.FromObject(self.obj, graph)
        local = self.linear @ delta
        point, _, _, _ = self.bvh.ray_cast(self.inverse @ start, local, local.length)
        return self.world @ point if point is not None else None


class Navigation:
    """用于静态米制场景，进入漫游时重建索引，物体变动后退出重进即可。"""

    def __init__(self, context):
        self.graph = context.evaluated_depsgraph_get()
        self.grid = defaultdict(list)
        self.large = []
        for obj in context.visible_objects:
            if obj.type != "MESH" or obj.display_type in {"BOUNDS", "WIRE"}:
                continue
            # 保留可见的房屋、道路及树干代理；这些物体只在渲染时隐藏。
            if any(part in obj.name for part in DECORATIONS):
                continue
            entry = Collider(obj.evaluated_get(self.graph))
            self._insert(entry)

    def _insert(self, entry):
        lo, hi = entry.low, entry.high
        # 把索引范围往外扩展，步行半径和单次步幅跨过网格边界时仍能检测。
        xs = range(cell(lo[0] - 0.7), cell(hi[0] + 0.7) + 1)
        ys = range(cell(lo[1] - 0.7), cell(hi[1] + 0.7) + 1)
        if len(xs) * len(ys) > 600:
            self.large.append(entry)
            return
        for i in xs:
            for j in ys:
                self.grid[i, j].append(entry)

    def _around(self, p):
        x, y, z = p
        nearby = self.grid.get((cell(x), cell(y)), []) + self.large
        return [
            obj
            for obj in nearby
            if obj.low[0] - 0.65 < x < obj.high[0] + 0.65
            and obj.low[1] - 0.65 < y < obj.high[1] + 0.65
            and obj.low[2] < z + 2.4
        ]

    def _floor(self, entries, point, drop):
        start = point + UP * STEP_HEIGHT
        ray = DOWN * (STEP_HEIGHT + drop)
        top = None
        for item in entries:
            if item.low[2] > start.z or item.high[2] < point.z - drop:
                continue
            hit = item.hit(self.graph, start, ray)
            if hit is not None and (top is None or hit.z > top):
                top = hit.z
        # 河槽里的水与河底均不可落脚，低于街面的码头栈道仍可走。
        if top is None or (115.1 < point.x < 144.9 and top < -1.5):
            return None
        return top

    def _clear(self, entries, feet, shift):
        front = shift.normalized()
        side = Vector((-front.y, front.x, 0)) * BODY_RADIUS
        reach = shift + front * BODY_RADIUS
        low = feet.z + STEP_HEIGHT + 0.04
        high = feet.z + EYE_HEIGHT + 0.1
        for item in entries:
            if item.high[2] < low or item.low[2] > high:
                continue
            for level in (low, feet.z + 1.02, high - 0.1):
                if not item.low[2] <= level <= item.high[2]:
                    continue
                p = Vector((feet.x, feet.y, level))
                for start in (p, p + side, p - side):
                    if item.hit(self.graph, start, reach) is not None:
                        return False
            target = feet + shift + UP * 0.395
            if item.hit(self.graph, target, UP * (high - target.z)) is not None:
                return False
        return True

    def place(self, position):
        """以眼睛位置为输入，将人放到脚下可用的表面。无落点返回 None。"""
        feet = Vector(position) - UP * EYE_HEIGHT
        entries = self._around(feet)
        ground = self._floor(entries, feet, 120)
        if ground is None:
            return None
        feet.z = ground + EYE_HEIGHT
        return feet

    def _step(self, eyes, shift):
        feet = eyes - UP * EYE_HEIGHT
        end = feet + shift
        entries = self._around(end)
        level = self._floor(entries, end, DROP_LIMIT)
        if level is None:
            return None
        feet.z = max(feet.z, level)
        if not self._clear(entries, feet, shift):
            return None
        end.z = level + EYE_HEIGHT
        return end

    def advance(self, position, move, delta_time):
        """position 是眼睛坐标。move 是水平米每秒向量，返回移动后的眼睛坐标。"""
        eyes = Vector(position)
        shift = Vector((move[0], move[1], 0)) * delta_time
        if shift.length < 1e-6:
            return eyes
        slices = math.ceil(shift.length / MAX_STRIDE)
        shift /= slices
        for _ in range(slices):
            next_eyes = self._step(eyes, shift)
            if next_eyes is None and abs(shift.x) > 1e-5 and abs(shift.y) > 1e-5:
                # 斜向遇墙时保留可通行的轴向分量。
                next_eyes = self._step(eyes, Vector((shift.x, 0, 0)))
                if next_eyes is None:
                    next_eyes = self._step(eyes, Vector((0, shift.y, 0)))
            if next_eyes is None:
                break
            eyes = next_eyes
        return eyes


class VIEW3D_OT_shiganshina_walk(bpy.types.Operator):
    """进入街道步行，WASD 移动，鼠标环视，Shift 加速，Esc 停留在当前位置"""

    bl_idname = "view3d.shiganshina_walk"
    bl_label = "希干希纳步行"
    bl_options = {"BLOCKING", "GRAB_CURSOR"}

    @classmethod
    def poll(cls, context):
        return (
            context.area and context.area.type == "VIEW_3D" and context.mode == "OBJECT"
        )

    def invoke(self, context, event):
        rv = context.space_data.region_3d
        if (
            rv.view_perspective != "PERSP"
            or context.scene.unit_settings.scale_length != 1
        ):
            self.report({"WARNING"}, "请切到希干希纳米制场景的主街透视视角")
            return {"CANCELLED"}
        update_zone(context, rv)
        self.navigation = Navigation(context)
        axis = rv.view_rotation @ DOWN
        self.eyes = self.navigation.place(rv.view_location - axis * rv.view_distance)
        if self.eyes is None:
            self.report({"WARNING"}, "脚下没有可行走的地面，请切到主街或石桥")
            return {"CANCELLED"}
        self.yaw = math.atan2(axis.x, axis.y)
        self.anchor = self.eyes.copy()
        if STREAM:
            STREAM.PAUSE_WALK = True
        self.pitch = math.asin(max(-1, min(1, axis.z)))
        self.keys = set()
        self.look_pending = False
        self.area = context.area
        self.window = context.window
        self.rv = rv
        self.stamp = time.perf_counter()
        self.timer = context.window_manager.event_timer_add(
            TICK_INTERVAL, window=self.window
        )
        self.area.header_text_set(
            "步行    WASD 移动    鼠标环视    Shift 加速    Esc / F6 停留退出"
        )
        self.window.cursor_modal_set("NONE")
        context.window_manager.modal_handler_add(self)
        self._draw()
        return {"RUNNING_MODAL"}

    def _draw(self):
        c = math.cos(self.pitch)
        forward = Vector(
            (math.sin(self.yaw) * c, math.cos(self.yaw) * c, math.sin(self.pitch))
        )
        self.rv.view_rotation = forward.to_track_quat("-Z", "Y")
        self.rv.view_distance = VIEW_DEPTH
        self.rv.view_location = self.eyes + forward * VIEW_DEPTH
        self.area.tag_redraw()
        self.look_pending = False

    def _tick(self, fast):
        now = time.perf_counter()
        elapsed = now - self.stamp
        # 4.5 的 Event 不提供定时器来源。合并同一时段的多次计时和鼠标事件。
        if elapsed < MIN_TICK:
            return
        self.stamp = now
        a = ("W" in self.keys) - ("S" in self.keys)
        b = ("D" in self.keys) - ("A" in self.keys)
        if a or b:
            sn, cs = math.sin(self.yaw), math.cos(self.yaw)
            velocity = Vector((sn * a + cs * b, cs * a - sn * b)).normalized()
            velocity *= FAST_SPEED if fast else NORMAL_SPEED
            target = self.navigation.advance(self.eyes, velocity, min(elapsed, MAX_DT))
            if (target - self.eyes).length_squared > 0:
                self.eyes = target
                self._draw()
                return
        if self.look_pending:
            self._draw()

    def cancel(self, context):
        if STREAM:
            STREAM.PAUSE_WALK = False
        if getattr(self, "timer", None) is not None:
            context.window_manager.event_timer_remove(self.timer)
            self.timer = None
            self.window.cursor_modal_restore()
            self.area.header_text_set(None)
            self.area.tag_redraw()
            self.navigation = None

    def modal(self, context, event):
        try:
            if event.type == "WINDOW_DEACTIVATE" or (
                event.type in {"ESC", "F6", "RET", "RIGHTMOUSE"}
                and event.value == "PRESS"
                and not event.is_repeat
            ):
                if self.look_pending:
                    self._draw()
                self.cancel(context)
                return {"FINISHED"}
            if event.type in {"W", "A", "S", "D"}:
                if event.value == "PRESS":
                    self.keys.add(event.type)
                elif event.value == "RELEASE":
                    self.keys.discard(event.type)
            elif event.type == "MOUSEMOVE":
                dx = event.mouse_x - event.mouse_prev_x
                dy = event.mouse_y - event.mouse_prev_y
                if dx or dy:
                    self.yaw += dx * MOUSE_SCALE
                    self.pitch = max(
                        -PITCH_LIMIT, min(PITCH_LIMIT, self.pitch + dy * MOUSE_SCALE)
                    )
                    self.look_pending = True
            elif event.type == "TIMER":
                self._tick(event.shift)
                # 保持步行段内的空间索引稳定，仅离开邻域时刷新。
                if STREAM and (self.eyes - self.anchor).length >= WALK_REFRESH:
                    update_zone(context, self.rv)
                    self.navigation = Navigation(context)
                    self.anchor = self.eyes.copy()
            return {"RUNNING_MODAL"}
        except Exception:
            self.cancel(context)
            raise


def draw_walk(self, context):
    if context.scene.unit_settings.scale_length == 1 and context.mode == "OBJECT":
        layout = self.layout.row(align=True)
        layout.operator_context = "INVOKE_REGION_WIN"
        layout.operator(VIEW3D_OT_shiganshina_walk.bl_idname, text="步行 F6")


def register():
    bpy.utils.register_class(VIEW3D_OT_shiganshina_walk)
    bpy.types.VIEW3D_HT_header.prepend(draw_walk)
    config = bpy.context.window_manager.keyconfigs.addon
    if config is not None:
        mapping = config.keymaps.new(name="3D View", space_type="VIEW_3D")
        key = mapping.keymap_items.new(
            VIEW3D_OT_shiganshina_walk.bl_idname, "F6", "PRESS", head=True
        )
        KEYMAP.append((mapping, key))


def unregister():
    for mapping, key in KEYMAP:
        mapping.keymap_items.remove(key)
    KEYMAP.clear()
    bpy.types.VIEW3D_HT_header.remove(draw_walk)
    bpy.utils.unregister_class(VIEW3D_OT_shiganshina_walk)


def presets(scene):
    return sorted(
        (m for m in scene.timeline_markers if m.camera and m.name != "我的机位"),
        key=lambda m: m.frame,
    )


def supported(context):
    return (
        context.scene.get("展示角色") == 3
        and context.area
        and context.area.type == "VIEW_3D"
    )


def activate_marker(context, marker, moved=False):
    """切帧本身会刷新场景。仅在相同帧重设取景位置时，单独刷新相机。"""
    scene = context.scene
    if scene.frame_current != marker.frame or scene.frame_subframe:
        scene.frame_set(marker.frame)
        moved = False
    if scene.camera != marker.camera:
        scene.camera = marker.camera
        moved = True
    if moved:
        context.view_layer.update()


class VIEW3D_OT_wall_preset(bpy.types.Operator):
    bl_idname = "view3d.wall_preset"
    bl_label = "转到场景机位"
    frame: bpy.props.IntProperty(min=1, max=100)

    def execute(self, context):
        scene = context.scene
        if not supported(context):
            return {"CANCELLED"}
        marker = next((m for m in presets(scene) if m.frame == self.frame), None)
        if marker is None:
            return {"CANCELLED"}
        activate_marker(context, marker)
        c = scene.camera
        sp = context.space_data
        rv = sp.region_3d
        sp.use_local_camera = True
        sp.camera = c
        rv.view_perspective = "PERSP"
        sp.lens = c.data.lens * 2
        rv.view_rotation = c.matrix_world.to_quaternion()
        rv.view_distance = 4 if scene.unit_settings.scale_length == 1 else 0.4
        rv.view_location = c.matrix_world.translation + rv.view_rotation @ Vector(
            (0, 0, -rv.view_distance)
        )
        sp.clip_start = 0.044 if scene.unit_settings.scale_length == 1 else 0.003
        sp.clip_end = 3200
        return {"FINISHED"}


class VIEW3D_MT_wall_views(bpy.types.Menu):
    bl_idname = "VIEW3D_MT_wall_views"
    bl_label = "选机位"

    def draw(self, context):
        for m in presets(context.scene):
            label = str(m.frame).rjust(2, "0") + "   " + m.name.split("  ", 1)[-1]
            self.layout.operator("view3d.wall_preset", text=label).frame = m.frame


class VIEW3D_OT_wall_capture(bpy.types.Operator):
    bl_idname = "view3d.wall_capture"
    bl_label = "此处取景"
    bl_description = "以当前透视图建立个人相机，更新近景树。然后按 F12 查看高清效果"
    bl_options = {"REGISTER", "UNDO"}

    def execute(self, context):
        if not supported(context):
            return {"CANCELLED"}
        scene = context.scene
        sp = context.space_data
        rv = sp.region_3d
        if rv.view_perspective != "PERSP":
            self.report({"WARNING"}, "请先回到普通透视图")
            return {"CANCELLED"}
        q = rv.view_rotation.copy()
        pos = rv.view_location + q @ Vector((0, 0, rv.view_distance))
        marker = next(
            (
                m
                for m in scene.timeline_markers
                if m.name == "我的机位" and m.camera and m.camera.get("临时视角")
            ),
            None,
        )
        if not marker:
            c = bpy.data.objects.new("我的机位", bpy.data.cameras.new("个人相机"))
            c["临时视角"] = True
            scene.collection.objects.link(c)
            frame = (
                max([scene.frame_end] + [m.frame for m in scene.timeline_markers]) + 1
            )
            marker = scene.timeline_markers.new("我的机位", frame=frame)
            marker.camera = c
            scene.frame_end = frame
        c = marker.camera
        c.rotation_euler = q.to_euler()
        c.location = pos
        c.data.clip_start = sp.clip_start
        c.data.clip_end = sp.clip_end
        c.data.lens = sp.lens * 0.5
        c.data.sensor_width = 36
        activate_marker(context, marker, moved=True)
        sp.use_local_camera = True
        sp.camera = c
        self.report({"INFO"}, "已同步个人相机和近景树。按 F12 渲染。")
        return {"FINISHED"}


def draw_tools(self, context):
    if supported(context):
        row = self.layout.row(align=True)
        row.menu("VIEW3D_MT_wall_views", icon="CAMERA_DATA")
        row.operator("view3d.wall_capture", text="此处取景")


def register_views():
    for cls in (VIEW3D_OT_wall_preset, VIEW3D_MT_wall_views, VIEW3D_OT_wall_capture):
        bpy.utils.register_class(cls)
    bpy.types.VIEW3D_HT_header.prepend(draw_tools)


def start_workspace(metric, args):
    """只识别 Blender 参数分隔符后、与当前工程匹配的启动视角。"""
    if "--" not in args:
        return None
    option, prefix = ("--street", "03 ") if metric else ("--overview", "02 ")
    if option not in args[args.index("--") + 1 :]:
        return None
    return next((ws for ws in bpy.data.workspaces if ws.name.startswith(prefix)), None)


def update_zone(context, rv):
    if STREAM and STREAM.RUN and STREAM.RUN.active:
        STREAM.RUN.apply(rv, True)
        context.view_layer.update()


def enable_streaming(context, workspace):
    global STREAM
    path = Path(__file__).resolve().with_name("stream.py")
    if not path.is_file():
        print("未找到分区浏览脚本，使用普通实体视图。")
        return
    spec = importlib.util.spec_from_file_location("wall_stream", path)
    controller = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(controller)
    controller.register(context, workspace)
    STREAM = controller


def start(args):
    """仅为当前会话启用浏览功能和指定的初始工作区。"""
    register_views()
    metric = bpy.context.scene.unit_settings.scale_length == 1
    if metric:
        register()
    workspace = start_workspace(metric, args)
    if workspace is not None and bpy.context.window is not None:
        bpy.context.window.workspace = workspace
    if bpy.context.scene.get("浏览分区数"):
        enable_streaming(bpy.context, workspace)


if __name__ == "__main__":
    start(sys.argv)
