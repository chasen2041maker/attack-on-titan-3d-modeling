"""步行版独立分格控制器。仅在主线程同步切换视层眼睛，下一帧前核对楼号。"""

from math import hypot, isfinite, floor
from time import perf_counter


# 相对单元边长计。50 米格留 3 米进格余量，9 米退出余量。
EDGE_LOAD = 1.06
EDGE_RELEASE = 1.18
LEAD = 0.62
KEEP_SECONDS = 0.48
# 石桥机位所在的水域格没有住宅，停步时也要能看到河岸的精档。
HIGH_EDGE = 0.65
HIGH_KEEP = 0.81
HIGH_LIMIT = 2
TIERS = ("H", "M", "L")


class Group:
    """同一格的所有档位包含同一组楼号。常驻室内只有一档。"""

    def __init__(self, obj):
        self.key = obj["city_key"]
        self.ids = tuple(obj["city_ids"].split())
        self.xy = tuple(obj["city_xy"])
        self.nodes = {}
        self.last_near = None
        self.last_high = None
        self.tier = None
        self.add(obj)

    def add(self, obj):
        tag = obj["city_lod"]
        if tag not in TIERS or tag in self.nodes:
            raise ValueError("格档重复或标记错误 " + self.key)
        if self.ids != tuple(obj["city_ids"].split()) or self.xy != tuple(
            obj["city_xy"]
        ):
            raise ValueError("分档楼号或格坐标不相同 " + self.key)
        self.nodes[tag] = obj

    def read(self, layer):
        return [
            tag
            for tag, obj in self.nodes.items()
            if not obj.hide_get(view_layer=layer) and not obj.hide_viewport
        ]

    def validate(self, layer):
        if not self.ids or set(self.nodes) not in ({"M"}, {"M", "L"}, set(TIERS)):
            raise ValueError("档位不完整 " + self.key)
        active = self.read(layer)
        self.tier = active[0] if len(active) == 1 else None

    def show(self, tag, layer):
        # 先开后关。两个操作间不渲染、不让出主线程、不强制刷新依赖图。
        target = self.nodes[tag]
        if target.hide_get(view_layer=layer):
            target.hide_set(False, view_layer=layer)
        for level, obj in self.nodes.items():
            if level != tag and not obj.hide_get(view_layer=layer):
                obj.hide_set(True, view_layer=layer)
        self.tier = tag


def _groups(scene, layer):
    groups = {}
    for obj in scene.objects:
        key = obj.get("city_key")
        if not key:
            continue
        if key in groups:
            groups[key].add(obj)
        else:
            groups[key] = Group(obj)
    ids = []
    for g in groups.values():
        g.validate(layer)
        ids.extend(g.ids)
    expected = scene["city_houses"].split()
    if (
        len(set(ids)) != len(ids)
        or sorted(expected) != sorted(ids)
        or len(ids) != scene["building_count"]
    ):
        raise ValueError("步行楼号清单缺楼或重复")
    return groups


def _flat(vector):
    x, y = vector[0], vector[1]
    if not isfinite(x) or not isfinite(y):
        raise ValueError("视点或朝向非有限数")
    return x, y


def _near(sx, sy):
    return max(abs(sx), abs(sy)) - 0.5


def _fresh(last, now):
    return last is not None and now - last < KEEP_SECONDS


class Controller:
    """初始化一次，逐帧在绘制前传入米制眼点和世界朝向，停步由调用端确认。"""

    def __init__(self, scene, view_layer):
        self.layer = view_layer
        self.groups = _groups(scene, view_layer)
        self.origin = tuple(scene["city_origin"])
        self.size = scene["city_size"]
        if self.size <= 0:
            raise ValueError("无效格宽")
        self.active = [g for g in self.groups.values() if "L" in g.nodes]
        self.total = scene["building_count"]
        self.last = None
        self.latest = None

    def _select(self, pos, direction, now, moving, all_medium):
        a, b = pos
        x = (a - self.origin[0]) / self.size
        y = (b - self.origin[1]) / self.size
        u, v = direction
        length = hypot(u, v)
        lead = LEAD / length if length > 1e-6 else 0
        jump = (
            self.last is None or hypot(a - self.last[0], b - self.last[1]) > self.size
        )
        self.last = pos
        goals = {}
        higher = []
        ahead = 0
        for g in self.active:
            if all_medium or jump:
                g.last_near = g.last_high = None
            if all_medium:
                goals[g.key] = "M"
                continue
            dx = x - g.xy[0] - 0.5
            dy = y - g.xy[1] - 0.5
            d = _near(dx, dy)
            if d <= EDGE_LOAD or _near(dx + u * lead, dy + v * lead) <= 1:
                g.last_near = now
                ahead += int(d > EDGE_LOAD)
            retain = not jump and g.tier in ("H", "M") and d <= EDGE_RELEASE
            goals[g.key] = "M" if retain or _fresh(g.last_near, now) else "L"
            if "H" not in g.nodes:
                continue
            if not moving and d <= HIGH_EDGE:
                g.last_high = now
            if _fresh(g.last_high, now) and d <= HIGH_KEEP:
                higher.append((hypot(dx, dy), g.key))
        for _, key in sorted(higher)[:HIGH_LIMIT]:
            goals[key] = "H"
        return goals, ahead, [floor(x), floor(y)]

    def audit(self):
        """检查实际眼睛状态，按事先逐档核对过的楼号分组计算缺楼和重复。"""
        levels = dict.fromkeys(TIERS, 0)
        missing = duplicates = 0
        for g in self.groups.values():
            active = g.read(self.layer)
            n = len(g.ids)
            if not active:
                missing += n
            elif len(active) > 1:
                duplicates += n * (len(active) - 1)
            if len(active) != 1 or g.tier != active[0]:
                raise ValueError("分格可见性异常 " + g.key + " " + str(active))
            levels[active[0]] += n
        visible = sum(levels.values())
        if visible != self.total or missing or duplicates:
            raise ValueError((visible, missing, duplicates))
        return dict(
            visible=visible, missing=missing, duplicates=duplicates, level_counts=levels
        )

    def update(self, position, forward, *, moving=True, all_medium=False):
        """同步切档。返回脚本耗时、交换格数、当前格和楼号核验。绘制耗时由窗口端另测。"""
        start = perf_counter()
        goals, ahead, cell = self._select(
            _flat(position), _flat(forward), start, moving, all_medium
        )
        swaps = 0
        for g in self.groups.values():
            target = goals.get(g.key, "M")
            if g.tier != target:
                g.show(target, self.layer)
                swaps += 1
        if swaps or self.latest is None:
            self.latest = self.audit()
        current = sum(v == "M" for v in goals.values())
        return dict(
            self.latest,
            swaps=swaps,
            current=current,
            cell=cell,
            prefetch=ahead,
            ms=(perf_counter() - start) * 1000,
        )
