"""从南门运输街穿行西翼作坊，贴南弧墙脚绕行后由北门回到原处。"""

import json
from math import atan2, cos, sin, hypot, dist, floor

if __package__ == "walk":
    from .navigation import Navigation, EYE_M, RADIUS_M
    from .street_height import crown
else:
    from aotgen.walk.navigation import Navigation, EYE_M, RADIUS_M
    from aotgen.layout.street_height import crown

CENTER = 184.282
ARC_RADIUS = 363.0
ARC_WIDTH = 3.0
WHEAT = (-254.3, -65.6)
BREWERS = (-289.0, -25.0)
ARC_STEPS = 14
FOCUS_M = 2.5
LENS = 50.0


def _corner():
    a, b = (atan2(y - CENTER, x) for x, y in (WHEAT, BREWERS))
    for i in range(ARC_STEPS + 1):
        angle = a + (b - a) * i / ARC_STEPS
        yield (
            round(ARC_RADIUS * cos(angle), 6),
            round(CENTER + ARC_RADIUS * sin(angle), 6),
        )


ARC_LINK = (WHEAT, *_corner(), BREWERS)
START = (0, -170)
NORTH = (0, 196)
SOUTH = (0, -202)
WALK_BUFFER_M = RADIUS_M + 0.21
VIEWS = {
    "south": ("南门起点", START, (0, -137, 4)),
    "haul": ("运输街", (-6, -136.86), (-17, -146, 2.4)),
    "wheel": ("木轮作坊", (-101.33, -106), (-94, -99, 2.38)),
    "dye": ("染坊街", (-158.3, -56.64), (-153.4, -50.7, 2.04)),
    "yard": ("墙根后院", (-286.8, -39.1), (-279.6, -27.6, 2.5)),
    "homes": ("西侧住宅", (-292.13, 53), (-290, 80, 5)),
    "inner": ("返回内门", (0, 152), (0, 184, 12)),
}


def lines(plan):
    """按现有道路折点切分步行带，保持原有路口与宽度。"""
    roads = {r["id"]: r for r in plan["roads"]}

    def street(key, a=None, b=None):
        row = roads[key]
        pts = row["points_m"][a:b]
        return row["width_m"], list(map(tuple, pts))

    main, avenue = street("gate_road")
    _, north = street("gate_north")
    _, south = street("gate_south")
    if avenue[0] != south[0] or avenue[-1] != north[0] or main != 10:
        raise ValueError("主街接口与规格不符")
    return [
        (main, [START, south[2]]),
        street("willow", 0, 4),
        street("drapers", 1, 3),
        street("commons", 3),
        (ARC_WIDTH, list(ARC_LINK)),
        street("brewers", 0, 4),
        (roads["market_west"]["width_m"], street("market_west", 0, 9)[1][::-1]),
        street("market_road", 0, 2),
        (main, [*avenue[4:], north[-1], NORTH]),
        (main, [NORTH, north[-1], *avenue[::-1], *south[1:], SOUTH, START]),
    ]


def paths(plan):
    """自外门进城，经西墙到北门，穿城原路回到起点。"""
    result = []
    for _, points in lines(plan):
        if not result:
            result.append(points[0])
        if points[0] != result[-1]:
            raise ValueError(f"街段错位 {result[-1]} 到 {points[0]}")
        result.extend(points[1:])
    return result


def turn_path():
    """市场西街的四格相接点，斜穿两组对角格后折返。"""
    x, y = -140, 110
    a, b, c, d = (
        (x + i * 0.32, y + j * 0.32) for i, j in [(-1, -1), (1, 1), (-1, 1), (1, -1)]
    )
    return [a, b, a, d, c, d, a]


def index(plan, block):
    """仅为路线覆盖的格记录线段，避免每一步遍历整张路网。"""
    grid = {}
    size = block["cell_size_m"]
    x0, y0 = block["bounds_m"][0]
    for width, points in lines(plan):
        half = width / 2
        for (ax, ay), (bx, by) in zip(points, points[1:]):
            xspan = range(
                floor((min(ax, bx) - half - x0) / size),
                floor((max(ax, bx) + half - x0) / size) + 1,
            )
            yspan = range(
                floor((min(ay, by) - half - y0) / size),
                floor((max(ay, by) + half - y0) / size) + 1,
            )
            record = (
                ax,
                ay,
                bx - ax,
                by - ay,
                1 / ((bx - ax) ** 2 + (by - ay) ** 2),
                min(4.3, half - WALK_BUFFER_M),
                crown(width),
            )
            for i in xspan:
                for j in yspan:
                    grid.setdefault(f"{i}_{j}", []).append(record)
    return grid


def height(data, x, y):
    """限定步行者在安全道路带内，重叠处取更高的路拱。"""
    x0, y0 = data["sample_block"]["bounds_m"][0]
    size = data["cell_size_m"]
    key = f"{floor((x - x0) / size)}_{floor((y - y0) / size)}"
    best = None
    for ax, ay, dx, dy, inv, limit, profile in data["road_grid"].get(key, ()):
        t = max(0, min(1, ((x - ax) * dx + (y - ay) * dy) * inv))
        delta = hypot(x - ax - t * dx, y - ay - t * dy)
        if delta > limit:
            continue
        for (a, z), (b, h) in zip(profile, profile[1:]):
            if delta <= b:
                ground = z + (h - z) * (delta - a) / (b - a)
                best = ground if best is None else max(best, ground)
                break
    return best


def viewer(data):
    """用既有 50 米格加载西区的碰撞边。"""
    return Navigation(data, lambda x, y: height(data, x, y))


def pose(data, key):
    """按实际脚下铺装读出人眼位置和单位朝向。"""
    _, (x, y), target = VIEWS[key]
    z = height(data, x, y)
    if z is None:
        raise ValueError("预设点不在步行街内 " + key)
    eye = (x, y, z + EYE_M)
    delta = [b - a for a, b in zip(eye, target)]
    length = hypot(*delta)
    return eye, tuple(d / length for d in delta)


def load(folder):
    """校验路线闭合且七个预设点都能正常放置。"""
    data = json.loads((folder / "west.json").read_bytes())
    if (
        not data["blockers"]
        or len(data["path"]) < 5
        or data["path"][0] != data["path"][-1]
    ):
        raise ValueError("西区导航不完整")
    nav = viewer(data)
    for key in VIEWS:
        eye = pose(data, key)[0]
        actual = nav.place(*eye[:2])
        if not actual or dist(eye, actual) > 0.001:
            raise ValueError("预设点受阻 " + key)
    return data
