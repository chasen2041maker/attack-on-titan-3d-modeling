"""桥面、岸坡与码头的米制规格。随步行脚本分发，坐标均在城区局部空间。"""

from math import floor

RAMP_LIMIT = 29.0
DECK_HALF = 3.10
RAIL_INSIDE = 2.75
SHOULDER_LIMIT = 14.0
STAIRS_RUN = 2.10
STAIRS_COUNT = 6
RISER = 0.16
WHARF_WIDTH = 4.10
WHARF_Z = -RISER * STAIRS_COUNT
WATER_Z = WHARF_Z - 0.74


def bridge_profile(spec):
    """读取桥中心、桥顶高程和半跨。桥位必须与运河对齐。"""
    bridge = spec["sample_block"]["bridge"]
    canal = spec["district"]["canal"]
    x, y = bridge["center_m"]
    half = canal["width_m"] / 2
    if x != canal["center_x_m"] or not 0 < half < RAMP_LIMIT:
        raise ValueError("运河中心或桥跨超出桥面定义")
    return x, y, bridge["deck_z_m"], half


def wharf(spec):
    """返回岸线 X、栈桥起讫 Y、两组台阶 Y 区间。"""
    canal = spec["district"]["canal"]
    a, b = canal["quay_y_m"]
    if b - a < 16:
        raise ValueError("码头长度不足以容纳两处台阶")
    return (
        canal["center_x_m"] - canal["width_m"] / 2,
        a,
        b,
        ((a + 4, a + 7), (b - 7, b - 4)),
    )


def crossings(cx):
    return ((cx - 26, cx - 18), (cx + 16, cx + 24))


def deck_z(x, profile):
    cx, _, top, half = profile
    return top * min(1.0, max(0.0, (RAMP_LIMIT - abs(x - cx)) / (RAMP_LIMIT - half)))


def walk_height(x, y, spec):
    """返回主桥、侧坡或码头的落脚高度，其他区域返回 None。阻挡边界另查碰撞索引。"""
    profile = bridge_profile(spec)
    cx, cy, _, _ = profile
    dy = abs(y - cy)
    if abs(x - cx) <= RAMP_LIMIT and dy <= DECK_HALF:
        return deck_z(x, profile)
    if dy <= SHOULDER_LIMIT and any(a <= x <= b for a, b in crossings(cx)):
        return deck_z(x, profile) * (SHOULDER_LIMIT - dy) / (SHOULDER_LIMIT - DECK_HALF)
    bank, a, b, stairs = wharf(spec)
    if a <= y <= b and bank <= x <= bank + WHARF_WIDTH:
        if any(lo <= y <= hi for lo, hi in stairs):
            step = min(STAIRS_COUNT, 1 + floor((x - bank) * STAIRS_COUNT / STAIRS_RUN))
            return -step * RISER
        return WHARF_Z
    return None


def _rect(x0, x1, y0, y1):
    if x1 <= x0 or y1 <= y0:
        raise ValueError("碰撞体边界反转")
    return [(x0, y0), (x1, y0), (x1, y1), (x0, y1)]


def bridge_blockers(spec):
    cx, cy, _, _ = bridge_profile(spec)
    (a, b), (c, d) = crossings(cx)
    result = []
    for s in (-1, 1):
        lo, hi = sorted((cy + s * RAIL_INSIDE, cy + s * DECK_HALF))
        result.extend(
            _rect(u, v, lo, hi)
            for u, v in ((cx - RAMP_LIMIT, a), (b, c), (d, cx + RAMP_LIMIT))
        )
        lo, hi = sorted((cy + s * DECK_HALF, cy + s * SHOULDER_LIMIT))
        result.extend(_rect(x - 0.12, x + 0.12, lo, hi) for x in (a, b, c, d))
    return result


def canal_blockers(spec):
    cx, cy, _, half = bridge_profile(spec)
    x, a, b, _ = wharf(spec)
    (_, lo), (_, hi) = spec["sample_block"]["bounds_m"]
    return [
        _rect(x, cx + half, lo, cy - DECK_HALF),
        _rect(x, cx + half, cy + DECK_HALF, a),
        _rect(x + WHARF_WIDTH, cx + half, a, b),
        _rect(x, cx + half, b, hi),
    ]


def moorings(spec):
    x, a, b, _ = wharf(spec)
    return [
        (x + WHARF_WIDTH - 0.28, a + 0.45 + (b - a - 0.90) * i / 8) for i in range(9)
    ]


def wharf_blockers(spec):
    x, a, b, ((j, k), (u, v)) = wharf(spec)
    result = [_rect(x - 0.12, x + 0.12, lo, hi) for lo, hi in ((a, j), (k, u), (v, b))]
    for y in (j, k, u, v):
        result.append(_rect(x + 0.12, x + STAIRS_RUN, y - 0.08, y + 0.08))
    result.extend(
        _rect(u - 0.20, u + 0.20, v - 0.20, v + 0.20) for u, v in moorings(spec)
    )
    return result


def waterblockers(spec):
    """返回运河、水边设施、桥栏及护坡的全部凸多边形。"""
    return canal_blockers(spec) + bridge_blockers(spec) + wharf_blockers(spec)
