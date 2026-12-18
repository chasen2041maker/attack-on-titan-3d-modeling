"""全城共用同一套格网、支撑面和碰撞索引。各段原始走测折线保持独立。"""

from math import dist, hypot
from pathlib import Path
import json

if __package__ == "walk":
    from . import western, quayside, interior
    from .navigation import Navigation, EYE_M as EYE_M, RADIUS_M
    from .street_height import crown
    from .waterfront_height import walk_height
else:
    from west.walk import route as western
    from quay.walk import route as quayside
    from inside.walk import route as interior
    from aotgen.walk.navigation import Navigation, EYE_M as EYE_M, RADIUS_M
    from aotgen.layout.street_height import crown
    from aotgen.layout.waterfront_height import walk_height

LENS = 39.0
FOCUS_M = 1.75
OUTDOOR = ("G1", "G2", "G3", "G4", "inner", "south", "wheel", "yard", "ferry", "sluice")
ROOMS = tuple(interior.VIEWS)
AERIAL = ("G5", "G6")
VIEWS = OUTDOOR + ROOMS + AERIAL
LABELS = (
    "主街",
    "桥上",
    "小巷",
    "广场",
    "内门",
    "南门",
    "木轮",
    "后院",
    "码头",
    "水闸",
)
TRIPS = ("m4", "gates", "quay", "west", "inside")
PASSES = (*TRIPS, "turns", "bridge_turns")
ROUND_TRIPS = ("gates", "quay")


def group(key):
    """按书签选择导览。室内共用十户路线。"""
    if key in ROOMS:
        return "inside"
    if key in ("wheel", "yard"):
        return "west"
    if key in ("ferry", "sluice"):
        return "quay"
    if key in ("inner", "south"):
        return "gates"
    return "m4"


def index(roads, block):
    """为可走道路建立稀疏索引，桥和室内的高度随后由各区域独立细化。"""
    grid = {}
    size = block["cell_size_m"]
    ox, oy = block["bounds_m"][0]
    for road in roads:
        width = road["width_m"]
        half = width / 2
        points = road["points_m"]
        for (x, y), (u, v) in zip(points, points[1:]):
            dx, dy = u - x, v - y
            record = (
                x,
                y,
                dx,
                dy,
                1 / (dx * dx + dy * dy),
                min(4.3, half - western.WALK_BUFFER_M),
                crown(width),
            )
            xmin, xmax = (
                int((min(x, u) - half - ox) // size),
                int((max(x, u) + half - ox) // size),
            )
            ymin, ymax = (
                int((min(y, v) - half - oy) // size),
                int((max(y, v) + half - oy) // size),
            )
            for i in range(xmin, xmax + 1):
                for j in range(ymin, ymax + 1):
                    grid.setdefault(f"{i}_{j}", []).append(record)
    return grid


def viewer(data):
    """共用街道网格。台阶、桥面、室内和封闭河道优先于普通铺装。"""
    inside = interior._height_query(data["inside"])
    quay = data["quay"]

    def surface(x, y):
        if (
            y < western.SOUTH[1] - quayside.ROUNDING_M
            or y > western.NORTH[1] + quayside.ROUNDING_M
        ):
            return None
        if x < interior.EAST_X + 2 and 66 < y < 137:
            z = inside(x, y)
            if z is not None:
                return z
        if 101 <= x < 186:
            z = quayside.height(quay, x, y)
            if z is not None:
                return z
            if (
                101 <= x <= 159
                and quayside.BRIDGE_HALF < abs(y - quayside.BRIDGE_Y) <= 3.10
            ):
                return None
            if quayside.WEST_EDGE - RADIUS_M <= x <= quayside.EAST_EDGE + RADIUS_M:
                return None
            if 101 <= x <= 159 and abs(y - quayside.BRIDGE_Y) <= 14.0:
                z = walk_height(x, y, quay)
                if z is not None:
                    return z
        return western.height(data, x, y)

    return Navigation(data, surface)


def pose(data, key):
    """返回实走机位；原样板按原有方向，脚下取当前合并后的路面。"""
    if key in ROOMS:
        return interior.pose(data.get("inside", data), key)
    view = data["shots"][key]
    eye = tuple(view["eye_m"])
    if not eye:
        raise ValueError("机位受阻 " + key)
    delta = [b - a for a, b in zip(eye, view["target_m"])]
    return eye, tuple(d / hypot(*delta) for d in delta)


def trip(data, name):
    """为步行控制器装配一次导览。单程线路返回出发地点。"""
    points = data["routes"][name]
    if name in ROUND_TRIPS:
        points = points + points[-2::-1]
    result = dict(path=points, stops={})
    if name == "inside":
        result.update(rooms=data["inside"]["rooms"], stops=data["inside"]["stops"])
    return result


def load(folder):
    """装载便携数据，缺路段、门槛错位或机位受阻时终止。"""
    data = json.loads((Path(folder) / "city.json").read_bytes())
    if not data["blockers"] or set(data["routes"]) != set(PASSES):
        raise ValueError("全城导航数据不完整")
    if data["routes"]["inside"] != data["inside"]["path"]:
        raise ValueError("室内导览与动线不一致")
    nav = viewer(data)
    for key in OUTDOOR + ROOMS:
        eye = pose(data, key)[0]
        actual = nav.place(*eye[:2])
        if not actual or abs(actual[2] - eye[2]) > 0.06:
            raise ValueError("机位落脚不符 " + key)
    for name, path in data["routes"].items():
        if len(path) < 2 or any(dist(a, b) == 0 for a, b in zip(path, path[1:])):
            raise ValueError("动线折点错误 " + name)
    return data


def lens(data, key):
    """参考镜头保留各自焦距，十间屋使用相同的短焦镜头。"""
    return interior.LENS if key in ROOMS else data["shots"][key]["lens"]
