"""步行探针和铺路脚本共享路面断面与路缘中断位置。只依赖 Python 标准库。"""

from math import hypot

BASE = -0.06
CURB_IN = 0.015
CURB_OUT = 0.18
KERB_Z = 0.048
PAVE = 0.75
PAVE_Z = 0.035
SQUARE_Z = 0.012
CROWN_Z = 0
ROAD_EDGE = -0.031
DRAIN_Z = -0.046
DRAIN = 0.10
CHANNEL = 0.22


def crown(width):
    """返回半幅道路依次由拱顶、车辙、排水沟至路缘的横断面。"""
    half = width / 2
    return (
        (0, CROWN_Z),
        (half * 0.47, -0.008),
        (half - CHANNEL, ROAD_EDGE),
        (half - DRAIN, DRAIN_Z),
        (half, ROAD_EDGE),
    )


def _within_market(x, y, block):
    market = block["market"]
    a, b = market["center_m"]
    w, d = market["size_m"]
    return abs(x - a) <= w / 2 and abs(y - b) <= d / 2


def _segment_position(x, y, a, b):
    dx, dy = b[0] - a[0], b[1] - a[1]
    run = hypot(dx, dy)
    rx, ry = x - a[0], y - a[1]
    s = (rx * dx + ry * dy) / run
    return s, abs(rx * dy - ry * dx) / run, run


def _near(x, y, points):
    return min(
        hypot(max(-s, s - length, 0), d)
        for s, d, length in (
            _segment_position(x, y, a, b) for a, b in zip(points, points[1:])
        )
    )


def crosswalk(x, y, road, roads, block):
    """在桥坡、广场和路口处断开路缘，让车行道与行人通路连通。"""
    bx, by = block["bridge"]["center_m"]
    if abs(y - by) <= 14.5 and abs(x - bx) <= 30:
        return True
    if _within_market(x, y, block):
        return True
    return any(
        other["id"] != road["id"]
        and _near(x, y, other["points_m"]) < other["width_m"] / 2 + PAVE
        for other in roads
    )


def _road_at(x, y, road, roads, block):
    d = _near(x, y, road["points_m"])
    half = road["width_m"] / 2
    if d > half + PAVE:
        return BASE
    if d > half:
        if crosswalk(x, y, road, roads, block):
            return BASE
        return KERB_Z if d <= half + CURB_OUT else PAVE_Z
    profile = crown(road["width_m"])
    for (a, h), (b, j) in zip(profile, profile[1:]):
        if d <= b:
            return h + (j - h) * (d - a) / (b - a)
    return ROAD_EDGE


def floor_height(x, y, roads, sample_block):
    """估算非桥面的脚下铺装高度。路口取各断面并集，桥与码头高度由水岸模块优先覆盖。"""
    if _within_market(x, y, sample_block):
        return SQUARE_Z
    return max(_road_at(x, y, r, roads, sample_block) for r in roads)
