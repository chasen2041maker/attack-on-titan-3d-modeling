"""按观察点分区。临时视口状态在保存之前恢复，渲染不读取浏览网格。"""

import bpy
import numpy as np
from mathutils import Vector
import traceback

POLL = 0.2
RUN = None
PAUSE_WALK = False


def eye(rv):
    return rv.view_location + rv.view_rotation @ Vector((0, 0, rv.view_distance))


def box(ob):
    coords = np.array(ob.bound_box, dtype=float)
    world = np.asarray(ob.matrix_world)
    corners = coords @ world[:3, :3].T + world[:3, 3]
    return corners.min(0), corners.max(0)


class WindowCache:
    def __init__(self, context):
        self.scene = context.scene
        self.layer = context.view_layer
        self.local = self.scene.unit_settings.scale_length == 1
        self.wid = context.window.as_pointer() if context.window else 0
        self.last = None
        self.active = True
        self.keys = []
        self.hidden = set()
        self.saved = False
        groups = []
        overview = []
        skip = []
        bbox = []
        for o in self.layer.objects:
            if o.type != "MESH":
                continue
            is_overview = bool(o.get("远眺层"))
            if not is_overview and (
                o.hide_viewport or o.hide_get(view_layer=self.layer)
            ):
                continue
            self.keys.append(o.name)
            bbox.append(box(o))
            groups.append(o.get("浏览分区", "") or o.name.split(" · ")[0])
            overview.append(is_overview)
            skip.append(
                o.data.name.startswith(
                    (
                        "民居原型",
                        "等距采样",
                        "丘上大树",
                        "北坡 ·",
                        "老树 ·",
                        "分枝与",
                        "城外旧道 ·",
                        "街心 ·",
                        "荒原巨人",
                        "河岸 ·",
                        "城市立面",
                        "街树  /",
                    )
                )
                or o.name.startswith(
                    (
                        "无名巨人",
                        "近景  ·",
                        "山丘 ·",
                        "山丘上的",
                        "街屋配件",
                        "铜檐和门饰",
                        "主街石",
                        "地下街",
                    )
                )
            )
        points = np.array(bbox)
        self.lo = points[:, 0, :]
        self.hi = points[:, 1, :]
        self.groups = np.array(groups)
        self.infras = np.array(
            [
                k.startswith(
                    (
                        "西纳 · 墙身",
                        "罗塞 · 墙身",
                        "玛利亚 · 墙身",
                        "南弧  ·",
                        "内墙  ·",
                        "01  山脉与河床",
                        "02  径向水面",
                        "环街、",
                        "希干希纳 · 运河水面",
                        "主墙北面",
                        "街区地坪",
                        "连接相邻村落",
                        "内城",
                        "希干希纳外 · 旧道",
                    )
                )
                for k in self.keys
            ]
        )
        self.tiny = (self.hi - self.lo).max(1)
        self.preview = np.isin(
            self.groups, ["环城住宅", "街坊", "山林", "疏林", "行道树", "希干希纳"]
        )
        self.macro = np.array(overview, dtype=bool)
        self.fast_land = np.array([k.startswith("远眺 · 大陆地形") for k in self.keys])
        self.fine_land = np.array([k.startswith("01  山脉与河床") for k in self.keys])
        self.far_residential = np.array(
            [k.startswith(("远眺 · 聚落", "远眺 · 林地")) for k in self.keys]
        )
        self.royal_houses = np.array([k.startswith("王都市街") for k in self.keys])
        self.normal = set(np.flatnonzero(self.macro).tolist())
        self.hidden = self.normal.copy()
        self.far_off = np.array(skip, dtype=bool) | self.preview

    def set_mask(self, off):
        if self.hidden == off:
            return
        diff = self.hidden.symmetric_difference(off)
        objects = bpy.data.objects
        indices = {ob.name: j for j, ob in enumerate(objects)}
        mask = np.empty(len(objects), dtype=bool)
        objects.foreach_get("hide_viewport", mask)
        for i in diff:
            j = indices.get(self.keys[i])
            if j is not None:
                mask[j] = i in off
        objects.foreach_set("hide_viewport", mask)
        # 批量写入不刷新依赖图。最后通过一个受影响的对象触发一次刷新。
        trigger = next(
            (objects.get(self.keys[i]) for i in diff if self.keys[i] in indices), None
        )
        if trigger is not None:
            trigger.hide_viewport = trigger.hide_viewport
        self.hidden = off

    def restore(self):
        self.last = None
        self.set_mask(self.normal.copy())

    def apply(self, rv, force=False):
        isortho = rv.view_perspective == "ORTHO"
        distance = rv.view_distance
        if rv.view_perspective == "CAMERA":
            self.restore()
            return
        pos = np.asarray(rv.view_location if isortho else eye(rv), dtype=float)
        limit = 216 if self.local else 19
        radius = max(limit, distance * (1.7 if isortho else 2.5))
        if not self.local:
            radius = max(radius, 4 * max(0, pos[2] - 21))
        if self.last is not None and not force:
            q, rad, ortho = self.last
            if (
                ortho == isortho
                and abs(rad - radius) < rad * 0.09
                and np.linalg.norm(pos - q) < max(2, rad * 0.12)
            ):
                return
        self.last = (pos, radius, isortho)
        delta = np.maximum(np.maximum(pos - self.hi, self.lo - pos), 0)
        if isortho:
            delta[:, 2] = 0
        dst2 = np.einsum("ij,ij->i", delta, delta)
        range2 = (np.where(self.preview, radius * 1.68, radius)) ** 2
        off = ((dst2 > range2) & ~self.infras) | self.macro
        if not self.local:
            if radius > 420 and self.normal:
                off = (self.far_off | ((self.tiny < 1.75) & ~self.infras)) & ~self.macro
            elif self.normal:
                around_capital = np.linalg.norm(pos[:2]) < 58
                if around_capital or (abs(pos[0]) < 19 and -514 < pos[1] < -478):
                    off = (off | self.fine_land) & ~self.fast_land
                if around_capital and radius > 55:
                    off = (
                        off | self.preview | self.royal_houses
                    ) & ~self.far_residential
                if pos[1] < -440 and not isortho and radius < 80:
                    off |= (
                        (dst2 > (radius * 0.78) ** 2)
                        & (self.tiny < 2.9)
                        & (~self.infras)
                        & (~self.preview)
                        & (~self.macro)
                    )
        self.set_mask(set(np.flatnonzero(off).tolist()))

    def update(self, context):
        if self.saved or not self.active or PAUSE_WALK:
            return
        win = next(
            (w for w in context.window_manager.windows if w.as_pointer() == self.wid),
            None,
        )
        if win is None or win.scene != self.scene or win.view_layer != self.layer:
            self.restore()
            return
        if context.mode != "OBJECT" or len(context.window_manager.windows) > 1:
            self.restore()
            return
        views = [a for a in win.screen.areas if a.type == "VIEW_3D"]
        if not views:
            return
        a = max(views, key=lambda a: a.width * a.height)
        sp = a.spaces.active
        if sp.local_view or sp.shading.type != "SOLID":
            self.restore()
            return
        self.apply(sp.region_3d)


def tick():
    try:
        if not RUN:
            return None
        if not bpy.app.is_job_running("RENDER"):
            RUN.update(bpy.context)
        return POLL
    except Exception:
        traceback.print_exc()
        if RUN:
            RUN.active = False
            RUN.restore()
        return None


def before_save(*args):
    if RUN:
        RUN.saved = True
        RUN.restore()


def after_save(*args):
    if RUN:
        RUN.saved = False


def before_load(*args):
    global RUN
    RUN = None
    bpy.types.VIEW3D_HT_header.remove(draw_scope)
    bpy.utils.unregister_class(VIEW3D_OT_locality)


class VIEW3D_OT_locality(bpy.types.Operator):
    bl_idname = "view3d.wall_scope"
    bl_label = "随视角加载附近街区"
    bl_description = "关闭后同时显示所有分区，方便编辑。渲染始终读取原件"

    def execute(self, context):
        if not RUN:
            return {"CANCELLED"}
        RUN.active = not RUN.active
        if not RUN.active:
            RUN.restore()
        else:
            RUN.update(context)
        return {"FINISHED"}


def draw_scope(self, context):
    if RUN and context.scene.get("浏览分区数"):
        self.layout.operator(
            "view3d.wall_scope",
            text="分区浏览" if RUN.active else "全部载入",
            icon="VIEW_PAN",
            depress=RUN.active,
        )


def register(context, workspace=None):
    global RUN
    if not context.scene.get("浏览分区数"):
        return
    RUN = WindowCache(context)
    if workspace:
        spaces = [
            a.spaces.active
            for scr in workspace.screens
            for a in scr.areas
            if a.type == "VIEW_3D"
        ]
        if spaces:
            RUN.apply(spaces[0].region_3d, True)
    bpy.utils.register_class(VIEW3D_OT_locality)
    bpy.types.VIEW3D_HT_header.prepend(draw_scope)
    bpy.app.handlers.save_pre.append(before_save)
    bpy.app.handlers.save_post.append(after_save)
    bpy.app.handlers.save_post_fail.append(after_save)
    bpy.app.handlers.load_pre.append(before_load)
    bpy.app.timers.register(tick, first_interval=0.25)
