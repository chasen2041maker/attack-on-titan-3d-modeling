"""内门到南门的步行中心线、预设视点和有限宽的通行带。"""

import json
from math import hypot, isclose, sqrt

if __package__ == "walk":
    from .navigation import Navigation, EYE_M, RADIUS_M
    from .street_height import crown
else:
    from aotgen.walk.navigation import Navigation, EYE_M, RADIUS_M
    from aotgen.layout.street_height import crown


NORTH = 196.0
SOUTH = -202.0
CENTER_LIMIT = 4.3
FOCUS_M = 2.5
LENS = 54.0
LOOKOUTS = {
    "cannons": ((10.9, 175.0, 53.1), "rose"),
    "south_cannons": ((12.0, -193.1, 54.5), "outer"),
}
VIEWS = {
    "inner": ("内门出发", NORTH, (0, 160, 6)),
    "avenue": ("南向主街", 64, (0, -40, 8)),
    "south": ("南门", -133, (0, -190.718, 16.8)),
    "return": ("外门回望", SOUTH, (0, -137, 12.0)),
    "rose": ("内门双玫瑰", 153, (0, 175, 18.0)),
    "outer": ("外门双玫瑰", -158, (0, -182, 18.0)),
    "cannons": ("内门炮", None, (4.6, 178.5, 51.0)),
    "south_cannons": ("外门炮", None, (1.0, -196.53, 50.9)),
}


def _center(data, y):
    """计算中心线的水平位置和 X 方向偏差到真实路宽的修正。"""
    points = data["path"]
    for (x0, y0), (x1, y1) in zip(points, points[1:]):
        if y0 >= y >= y1:
            slope = (x1 - x0) / (y1 - y0)
            return x0 + slope * (y - y0), sqrt(1 + slope * slope)
    raise ValueError("纵向坐标超出开放路段")


def paths(plan):
    """返回从北到南的连续折线，不接受跳点、非单调段或变更的门位。"""
    roads = {r["id"]: r for r in plan["roads"]}
    parts = []
    for key in ("gate_north", "gate_road", "gate_south"):
        road = roads[key]
        if not isclose(road["width_m"], 10.0) or road["grade"] != "main":
            raise ValueError(f"主街规格已变化 {key}")
        points = road["points_m"]
        if points[0][1] < points[-1][1]:
            points = points[::-1]
        if parts and parts[-1] != points[0]:
            raise ValueError(f"主街未连接 {key}")
        parts += points[1:] if parts else points
    if parts[0] != [0, 184.282] or parts[-1] != [0, -190.718]:
        raise ValueError("门心与本批步行起点不符")
    route = [[0, NORTH], *parts, [0, SOUTH]]
    if any(a[1] <= b[1] for a, b in zip(route, route[1:])):
        raise ValueError("主街必须逐段向南")
    return route


def viewer(data):
    """用相同 50 米格加载碰撞，只有本批主街宽度内有脚下支撑。"""
    profile = crown(data["width_m"])

    def floor(x, y):
        if y < SOUTH or y > NORTH:
            return None
        center, factor = _center(data, y)
        distance = abs(x - center) / factor
        if distance > min(CENTER_LIMIT, data["width_m"] / 2 - RADIUS_M):
            return None
        for (a, z), (b, h) in zip(profile, profile[1:]):
            if distance <= b:
                return z + (h - z) * (distance - a) / (b - a)
        return None

    return Navigation(data, floor)


def pose(data, key):
    """返回行人双眼所在位置和单位朝向，不修改渲染相机。"""
    _, y, target = VIEWS[key]
    eye = LOOKOUTS[key][0] if key in LOOKOUTS else (_center(data, y)[0], y, EYE_M)
    delta = [b - a for a, b in zip(eye, target)]
    length = hypot(*delta)
    return eye, tuple(d / length for d in delta)


def load(folder):
    """读取已打包导航，实测六个视点都能落脚，拒绝使用不完整数据。"""
    data = json.loads((folder / "avenue.json").read_text(encoding="utf8"))
    if not data["blockers"] or len(data["path"]) < 4:
        raise ValueError("导航数据不完整")
    nav = viewer(data)
    for name in VIEWS:
        eye, _ = pose(data, name)
        if name not in LOOKOUTS and not nav.place(*eye[:2]):
            raise ValueError(f"起点受阻 {name}")
    return data
