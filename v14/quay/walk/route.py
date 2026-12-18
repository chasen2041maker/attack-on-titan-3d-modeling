"""跨越样板边界的连续步行。预设视点和自动走测共享台阶、桥面、道路与阻挡。"""

import json
from math import hypot, floor, isclose, dist

if __package__ == "walk":
    from .navigation import Navigation, EYE_M, RADIUS_M
    from .street_height import BASE, crown, floor_height
    from .waterfront_height import walk_height, WHARF_Z, STAIRS_COUNT, STAIRS_RUN, RISER
else:
    from aotgen.walk.navigation import Navigation, EYE_M, RADIUS_M
    from aotgen.layout.street_height import BASE, crown, floor_height
    from aotgen.layout.waterfront_height import (
        walk_height,
        WHARF_Z,
        STAIRS_COUNT,
        STAIRS_RUN,
        RISER,
    )

BRIDGE_HALF = 2.54 - RADIUS_M
FOCUS_M = 2.5
LENS = 50.0
EAST_EDGE = 144.54
WEST_EDGE = 115.46
BRIDGE_Y = 27.282
BOUNDARY = 160.0
NORTH = 165.0
CARGO_X = 141.34
CARGO_Y = (69.5, 110.5)
WEST_STAIRS = (53.587, 82.973)
PIER_LEFT = 118.2
WEST_LANE = 108.6
EAST_LIMIT = 184.0
ROUNDING_M = 1e-7
RAMP_END = 162.0
TOE = 173.612
VIEWS = {
    "bridge": ("沿桥东行", (111.0, BRIDGE_Y), (164, BRIDGE_Y, 7.0)),
    "east": ("桥东新街", (163.2, BRIDGE_Y), (182, 28.6, 4.6)),
    "return": ("回望码头", (150.0, 32.8), (113, 61, 1.95)),
    "wharf": ("西岸石阶", (112.9, WEST_STAIRS[0]), (121, 54, -0.5)),
    "ferry": ("西码头", (PIER_LEFT, WEST_STAIRS[1]), (120.5, 60, 0.45)),
    "cargo": ("东岸货栈", (CARGO_X, 72.8), (141.2, 94.5, 1.5)),
    "sluice": ("北水闸", (146.4, NORTH), (130, 176, 5.3)),
}


def _interpolate(a, b, axis, value):
    fraction = (value - a[axis]) / (b[axis] - a[axis])
    return a[1 - axis] + fraction * (b[1 - axis] - a[1 - axis])


def east_center(y):
    """取自紧凑版 east_bank 的中心线，桥北至样板北界。"""
    if y <= 104:
        return _interpolate((150, BRIDGE_Y), (151, 104), 1, y)
    return _interpolate((151, 104), (149, BOUNDARY), 1, min(y, BOUNDARY))


def street_center(x):
    if x <= 165:
        return BRIDGE_Y
    return _interpolate((165, BRIDGE_Y), (197.2, 29.7), 0, x)


def paths(plan):
    """横穿桥头新旧格，在两岸分别上下六级台阶并走到水闸前。"""
    rows = {r["id"]: r["points_m"] for r in plan["roads"]}
    if rows["bridge_east"][:3] != [[160, BRIDGE_Y], [165, BRIDGE_Y], [197.2, 29.7]]:
        raise ValueError("东街桥头交点已经变化")
    if rows["east_bank"][1:] != [[150, BRIDGE_Y], [151, 104], [149, 160]]:
        raise ValueError("东岸道路折点已经变化")
    if rows["bridge_road"][-1] != rows["bridge_east"][0]:
        raise ValueError("桥路未接入扩建段")
    # 西栈桥中部绕过袋货、渔箱与缆绳。靠岸段穿过储物区中间的通道。
    a, b = WEST_STAIRS
    low, high = CARGO_Y
    return [
        (WEST_LANE, BRIDGE_Y),
        (WEST_LANE, a),
        (PIER_LEFT, a),
        (PIER_LEFT, 55.85),
        (117.03, 55.85),
        (117.03, 70.44),
        (116.68, 70.69),
        (116.68, 72.27),
        (117.14, 72.46),
        (117.14, 80.14),
        (PIER_LEFT, 80.14),
        (PIER_LEFT, b),
        (WEST_LANE, b),
        (WEST_LANE, BRIDGE_Y),
        (159.0, BRIDGE_Y),
        (BOUNDARY, BRIDGE_Y),
        (165.0, BRIDGE_Y),
        (EAST_LIMIT, street_center(EAST_LIMIT)),
        (165.0, BRIDGE_Y),
        (150.0, BRIDGE_Y),
        (150.0, 41.282),
        (east_center(low), low),
        (CARGO_X, low),
        (CARGO_X, high),
        (east_center(high), high),
        (149.0, BOUNDARY),
        (149.0, NORTH),
        (146.4, NORTH),
    ]


def turn_path():
    """在东桥头反复穿过 X=160 样板分界线，验证两个方向的切格。"""
    left, right = (BOUNDARY - 0.8, BRIDGE_Y), (BOUNDARY + 0.8, BRIDGE_Y)
    return [left] + [right, left] * 3


def _on_step(y, centers):
    return any(abs(y - c) <= 0.76 for c in centers)


def _open(x, y):
    """限定行人脚心所在的通行带，实际障碍还需通过碰撞圆盘。"""
    if y < BRIDGE_Y - BRIDGE_HALF or y > NORTH + 1.1:
        return False
    if x < EAST_EDGE:
        if 103.5 <= x and abs(y - BRIDGE_Y) <= BRIDGE_HALF:
            return True
        if WEST_LANE - 1.6 <= x <= WEST_LANE + 1.32 and BRIDGE_Y <= y <= 84:
            return True
        if _on_step(y, WEST_STAIRS) and WEST_LANE <= x <= 118.65:
            return True
        if 115.96 <= x <= 118.65 and 52.88 <= y <= 83.7:
            return True
        if abs(x - CARGO_X) <= 0.72 and CARGO_Y[0] - 0.72 <= y <= CARGO_Y[1] + 0.72:
            return True
        return x >= CARGO_X and _on_step(y, CARGO_Y)
    if x <= EAST_LIMIT + ROUNDING_M and abs(y - street_center(x)) <= (
        BRIDGE_HALF if x < 159 else 1.55
    ):
        return True
    if _on_step(y, CARGO_Y) and x <= east_center(y):
        return True
    if NORTH - 1 <= y <= NORTH + 1 and 146.05 <= x <= 150:
        return True
    return BRIDGE_Y <= y and abs(x - east_center(y)) <= 1.02


def _rise(x, y):
    base = BASE * (TOE - y) / (TOE - BOUNDARY)
    if y > RAMP_END:
        return base
    end = BASE * (TOE - RAMP_END) / (TOE - BOUNDARY)
    return end * (y - BOUNDARY) / (RAMP_END - BOUNDARY)


def _west_quay(x, y):
    # 宽踏面正好止于木板；非梯口的临水压顶石另有障碍多边形。
    return WEST_EDGE <= x <= 118.65 and 48.087 <= y <= 88.473


def _surface(x, y, triangles):
    height = BASE
    for (px, py, pz), (ax, ay, az), (bx, by, bz) in triangles:
        u, v = x - px, y - py
        ax -= px
        ay -= py
        bx -= px
        by -= py
        det = ax * by - bx * ay
        a = (u * by - v * bx) / det
        b = (ax * v - ay * u) / det
        if min(a, b, 1 - a - b) >= -1e-9:
            height = max(height, pz + (az - pz) * a + (bz - pz) * b)
    return height


def height(data, x, y):
    """返回实际可通行表面的海拔。水域、护栏以外及未开放地块一律无落脚点。"""
    if not _open(x, y):
        return None
    if _west_quay(x, y):
        return walk_height(x, y, data)
    if abs(y - BRIDGE_Y) <= 14 and x <= 159:
        value = walk_height(x, y, data)
        if value is not None:
            return value
    if CARGO_X - 0.72 <= x <= EAST_EDGE and CARGO_Y[0] - 0.76 <= y <= CARGO_Y[1] + 0.76:
        if _on_step(y, CARGO_Y):
            step = min(
                STAIRS_COUNT, 1 + floor((EAST_EDGE - x) * STAIRS_COUNT / STAIRS_RUN)
            )
            return -step * RISER
        return WHARF_Z
    if y >= BOUNDARY:
        return _rise(x, y)
    if 159 <= x < 160:
        profile = crown(5.0)
        offset = abs(y - BRIDGE_Y)
        for (a, z), (b, h) in zip(profile, profile[1:]):
            if offset <= b:
                return z + (h - z) * (offset - a) / (b - a)
    for (xmin, xmax, ymin, ymax), triangles in data["landings"]:
        if xmin <= x <= xmax and ymin <= y <= ymax:
            return _surface(x, y, triangles)
    return floor_height(x, y, data["roads"], data["sample_block"])


def viewer(data):
    """静态街景保留，按 50 米格增量刷新碰撞边。"""
    return Navigation(data, lambda x, y: height(data, x, y))


def pose(data, key):
    """以脚下海拔加 1.65 米得到眼高，返回无倾斜的朝向向量。"""
    _, (x, y), target = VIEWS[key]
    z = height(data, x, y)
    if z is None:
        raise ValueError("机位离开本批步道 " + key)
    eye = (x, y, z + EYE_M)
    delta = [b - a for a, b in zip(eye, target)]
    length = hypot(*delta)
    return eye, tuple(d / length for d in delta)


def load(folder):
    """检查交付包的桥位、楼房和每个预设的落脚点。"""
    data = json.loads((folder / "quay.json").read_text(encoding="utf8"))
    if not data["blockers"] or len(data["path"]) < 4 or not data["roads"]:
        raise ValueError("河岸导航不完整")
    if not isclose(data["sample_block"]["bridge"]["center_m"][1], BRIDGE_Y):
        raise ValueError("桥心已变更")
    nav = viewer(data)
    for key in VIEWS:
        eye = pose(data, key)[0]
        reached = nav.place(*eye[:2])
        if not reached or dist(reached, eye) > 0.001:
            raise ValueError("机位受阻 " + key)
    return data
