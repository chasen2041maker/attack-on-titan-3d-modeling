"""沿西集街逐门进入十处商铺、民居、作坊和货仓，所有坐标以米计。"""

from math import dist, hypot, isfinite
import json
from pathlib import Path

if __package__ == "walk":
    from .navigation import Navigation, EYE_M, RADIUS_M
    from .street_height import (
        BASE,
        KERB_Z,
        CURB_OUT,
        CURB_IN,
        ROAD_EDGE,
        PAVE,
        PAVE_Z,
        crown,
    )
else:
    from aotgen.walk.navigation import Navigation, EYE_M, RADIUS_M
    from aotgen.layout.street_height import (
        BASE,
        KERB_Z,
        CURB_OUT,
        CURB_IN,
        ROAD_EDGE,
        PAVE,
        PAVE_Z,
        crown,
    )

ORDER = ("H174", "H180", "H198", "H206", "H177", "H186", "H172", "H169", "H191", "H220")
VIEWS = {f"room{i:02d}": house for i, house in enumerate(ORDER, 1)}
LABELS = (
    "面包店",
    "布店",
    "陶店",
    "书铺",
    "民居",
    "宅邸",
    "渔家",
    "木工",
    "铜匠",
    "货仓",
)
LENS = 35.0
FOCUS_M = 1.55
WEST_X = -314.0
EAST_X = -48.0
ROAD_MARGIN_M = RADIUS_M + 0.18
EPS = 1e-6


def _rectangle(ring):
    if len(ring) != 4:
        raise ValueError("需要四个顶点的矩形支撑面")
    (x, y), b, _, d = ring
    ux, uy = b[0] - x, b[1] - y
    vx, vy = d[0] - x, d[1] - y
    u, v = hypot(ux, uy), hypot(vx, vy)
    if u < EPS or v < EPS or abs(ux * vx + uy * vy) > 0.001:
        raise ValueError("支撑面退化或不正交")
    return x, y, ux / u, uy / u, u, vx / v, vy / v, v


def _inside(rect, x, y):
    ox, oy, ux, uy, u, vx, vy, v = rect
    dx, dy = x - ox, y - oy
    return -EPS <= dx * ux + dy * uy <= u + EPS and -EPS <= dx * vx + dy * vy <= v + EPS


def _door(room):
    tile = []
    for name in ("floor", "threshold", "step"):
        z = room["floor_z"] if name != "step" else room["step_z"]
        tile.append((_rectangle(room[name]), z))
    x, y = room["route"][0][:2]
    center = tuple(sum(p[i] for p in room["threshold"]) / 4 for i in range(2))
    dx, dy = center[0] - x, center[1] - y
    run = hypot(dx, dy)
    half = room["door_width"] / 2 - RADIUS_M
    if run < 1 or half < 0.05:
        raise ValueError(f"{room['id']} 门洞或通道宽度过小")
    return (x, y, dx / run, dy / run, run, half, tile)


def _section(a, b, x):
    f = (x - a[0]) / (b[0] - a[0])
    return x, a[1] + f * (b[1] - a[1])


def street(plan):
    """从实际西集街折线裁取十间门脸覆盖的路段。"""
    line = next(r for r in plan["roads"] if r["id"] == "market_west")
    points = line["points_m"]

    def at(x):
        return next(
            _section(a, b, x) for a, b in zip(points, points[1:]) if b[0] <= x <= a[0]
        )

    return line["width_m"], [
        at(EAST_X),
        *(tuple(p) for p in points if WEST_X < p[0] < EAST_X),
        at(WEST_X),
    ]


def _sections(points):
    for a, b in zip(points, points[1:]):
        dx, dy = b[0] - a[0], b[1] - a[1]
        length = hypot(dx, dy)
        yield a[0], a[1], dx / length, dy / length, length


def _distance(sections, x, y):
    return min(
        hypot(max(0, -t, t - run), dx * (y - oy) - dy * (x - ox))
        for ox, oy, dx, dy, run in sections
        for t in ((x - ox) * dx + (y - oy) * dy,)
    )


def paths(points, rooms):
    """将门前投影插入真实道路折线，经过室内末点后逐段原路出门。返回路径及停靠编号。"""
    sections = list(_sections(points))
    visits = [(tuple(p), None) for p in points]
    for key, building in VIEWS.items():
        line = rooms[building]["route"]
        anchor = tuple(line[0][:2])
        if len(line) < 3 or _distance(sections, *anchor) > 0.02:
            raise ValueError("入口与西集街中线不相接 " + building)
        visits.append((anchor, key))
    stops = {}
    result = []
    for p, key in sorted(visits, key=lambda item: -item[0][0]):
        result.append(p)
        if not key:
            continue
        inside = [tuple(q[:2]) for q in rooms[VIEWS[key]]["route"]]
        result.extend(inside[1:])
        stops[str(len(result) - 1)] = key
        result.extend(inside[-2::-1])
    result.extend(map(tuple, points[-2::-1]))
    if any(dist(a, b) < EPS for a, b in zip(result, result[1:])):
        raise ValueError("室内路线出现零长度路段")
    return result, stops


def turn_path():
    """在西集街的四格交点反复折返。"""
    a, b, c, d = [
        (-140 + i * 0.32, 110 + j * 0.32)
        for i, j in [(-1, -1), (1, 1), (-1, 1), (1, -1)]
    ]
    return [a, b, a, d, c, d, a]


def _sidewalk(distance, half):
    if distance <= half + CURB_IN:
        return ROAD_EDGE + (distance - half) / CURB_IN * (KERB_Z - 0.018 - ROAD_EDGE)
    if distance <= half + CURB_OUT:
        return KERB_Z
    if distance <= half + PAVE:
        return PAVE_Z
    return BASE


def _height_query(data):
    """预计算正交基。室内可走面和门厅优先于街道，家具与墙体另由碰撞单元处理。"""
    doors = [_door(room) for room in data["rooms"].values()]
    route = list(_sections(data["street_m"]))
    road_width = data["street_width_m"]
    profile = crown(road_width)
    half = road_width / 2

    def height(x, y):
        if not WEST_X - 2 <= x <= EAST_X + 2:
            return None
        approach = False
        for ax, ay, dx, dy, run, limit, tiles in doors:
            if abs(x - ax) > 23 or abs(y - ay) > 23:
                continue
            for bounds, z in tiles:
                if _inside(bounds, x, y):
                    return z
            u, v = x - ax, y - ay
            if 0 <= u * dx + v * dy <= run and abs(v * dx - u * dy) <= limit:
                approach = True
        d = _distance(route, x, y)
        if d > half - ROAD_MARGIN_M and not approach:
            return None
        if d > half:
            return _sidewalk(d, half)
        for (a, z), (b, h) in zip(profile, profile[1:]):
            if d <= b:
                return z + (h - z) * (d - a) / (b - a)
        raise ValueError("街道断面没有覆盖实际路宽")

    return height


def viewer(data):
    """返回由个人步行和导览共用的足迹、路面及台阶碰撞器。"""
    return Navigation(data, _height_query(data))


def pose(data, key):
    """取得相机对应的人眼与正前方单位向量。无效相机抛出定位错误。"""
    if key == "street":
        return start(data)
    room = data["rooms"][VIEWS[key]]
    eye = tuple(room["camera"])
    aim = room["target"]
    length = dist(eye, aim)
    if not isfinite(length) or length < EPS or len(eye) != 3:
        raise ValueError("室内视线无效 " + key)
    return eye, tuple((b - a) / length for a, b in zip(eye, aim))


def start(data):
    """从西集街东段向西起步。"""
    a, b = data["path"][:2]
    length = dist(a, b)
    return (*a, EYE_M), ((b[0] - a[0]) / length, (b[1] - a[1]) / length, 0.0)


def load(folder):
    """核对十间室内路线、停靠点、脚下地面与机位。缺少数据或受阻时拒绝启动。"""
    data = json.loads((Path(folder) / "inside.json").read_bytes())
    if set(data["rooms"]) != set(ORDER) or not data["blockers"]:
        raise ValueError("十间室内或碰撞资料不全")
    path, stops = paths(data["street_m"], data["rooms"])
    if path != [tuple(p) for p in data["path"]] or stops != data["stops"]:
        raise ValueError("室内导览路线不符")
    nav = viewer(data)
    for key in VIEWS:
        eye = pose(data, key)[0]
        actual = nav.place(*eye[:2])
        if not actual or dist(eye, actual) > 0.01:
            raise ValueError("室内预设受阻 " + key)
    for index, point in enumerate(path):
        if not nav.place(*point):
            raise ValueError(f"导览折点 {index} 受阻 {point}")
    return data
