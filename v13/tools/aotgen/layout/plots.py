"""由折线道路的外缘生成可建条带，扣除邻路、市场、河岸和已有地块。"""

from dataclasses import dataclass
from math import hypot, floor
import random

from aotgen.core.geometry import seeded

GRID = 0.25
SETBACK = {"main": 1.0, "branch": 0.90, "alley": 0.82}
SIDE_GAP = 0.50
EDGE_GAP = 0.70
MIN_ROW_LENGTH = 10
EPS = 1e-7


def _dot(a, b):
    return a[0] * b[0] + a[1] * b[1]


def _delta(a, b):
    return a[0] - b[0], a[1] - b[1]


def _step(a, d, t):
    return a[0] + d[0] * t, a[1] + d[1] * t


def _unit(a, b):
    dx, dy = _delta(b, a)
    length = hypot(dx, dy)
    return dx / length, dy / length


def _perp(v):
    return -v[1], v[0]


def _rect(x0, y0, x1, y1):
    return ((x0, y0), (x1, y0), (x1, y1), (x0, y1))


def _segment_clearance(a, b, r):
    d = _unit(a, b)
    n = _perp(d)
    start, end = _step(a, d, -SIDE_GAP), _step(b, d, SIDE_GAP)
    return (
        _step(start, n, r),
        _step(end, n, r),
        _step(end, n, -r),
        _step(start, n, -r),
    )


def _reservations(spec):
    block = spec["sample_block"]
    (x0, y0), (x1, y1) = block["bounds_m"]
    market = block["market"]
    u, v = market["center_m"]
    hw, hh = [s / 2 for s in market["size_m"]]
    yield _rect(u - hw, v - hh, u + hw, v + hh)
    canal = spec["district"]["canal"]
    x = canal["center_x_m"] - canal["width_m"] / 2
    # 东岸的道路外侧不够最小地块进深，沿河保留完整牵道。
    yield _rect(x, y0, x1, y1)
    bx, by = block["bridge"]["center_m"]
    yield _rect(bx - 29.1, by - 3.2, bx + 29.1, by + 3.2)
    yield _rect(bx - 26.1, by - 14.1, bx - 17.9, by + 14.1)
    for road in spec["streets"]["roads"]:
        for a, b in zip(road["points_m"], road["points_m"][1:]):
            yield _segment_clearance(a, b, road["width_m"] / 2 + 0.30)


def _trim(poly, limit, side):
    result = []
    for a, b in zip(poly, poly[1:] + poly[:1]):
        da, db = (a[1] - limit) * side, (b[1] - limit) * side
        if da >= 0:
            result.append(a)
        if da * db < 0:
            result.append(_step(a, _delta(b, a), da / (da - db)))
    return result


def _subtract(intervals, a, b):
    for lo, hi in intervals:
        if a > lo:
            yield lo, min(hi, a)
        if b < hi:
            yield max(lo, b), hi


@dataclass(frozen=True)
class StreetFront:
    road: dict
    start: tuple
    along: tuple
    span: float

    @property
    def facing(self):
        return _perp(self.along)

    def world(self, along, depth=0):
        return _step(_step(self.start, self.along, along), self.facing, -depth)

    def _limits(self, bounds, depth):
        left, right = 0, self.span
        for point in (self.start, self.world(0, depth)):
            for i, change in enumerate(self.along):
                a, b = (
                    bounds[0][i] + EDGE_GAP - point[i],
                    bounds[1][i] - EDGE_GAP - point[i],
                )
                if abs(change) < EPS:
                    if not a <= 0 <= b:
                        return []
                else:
                    lo, hi = sorted((a / change, b / change))
                    left, right = max(lo, left), min(hi, right)
        return [(left, right)] if left < right else []

    def intervals(self, bounds, depth, reserved):
        free = self._limits(bounds, depth)
        for blocker in reserved:
            local = [_delta(p, self.start) for p in blocker]
            points = [(_dot(p, self.along), -_dot(p, self.facing)) for p in local]
            cut = _trim(_trim(points, -SIDE_GAP, 1), depth + SIDE_GAP, -1)
            if cut:
                x = [p[0] for p in cut]
                free = list(_subtract(free, min(x) - SIDE_GAP, max(x) + SIDE_GAP))
            if not free:
                break
        return [(a, b) for a, b in free if b - a >= MIN_ROW_LENGTH]

    def polygon(self, lo, hi, depth):
        return (
            self.world(lo),
            self.world(hi),
            self.world(hi, depth),
            self.world(lo, depth),
        )


def _strip(road, points):
    start, end = points[0], points[-1]
    along = _unit(start, end)
    n = _perp(along)
    support = min(_dot(_delta(p, start), n) for p in points)
    offset = support - road["width_m"] / 2 - SETBACK[road["grade"]]
    return StreetFront(road, _step(start, n, offset), along, hypot(*_delta(end, start)))


def _fronts(spec):
    roads = {r["id"]: r for r in spec["streets"]["roads"]}
    # 相连的近直线段组成同一排房屋，主街与码头先占临街面。
    runs = (
        ("gate_road", (0, 3, 4, 6), 14.5),
        ("mill_road", (3, 4), 16),
        ("quay_lane", (0, 2, 4, 6), 17),
        ("back_lane", (2, 3, 5), 14.5),
        ("market_road", (0, 1, 2, 3, 4, 5), 15),
        ("mill_road", (0, 1, 3, 5), 16.5),
        ("back_lane", (0, 1), 18),
        ("bridge_road", (0, 1, 2, 3, 4), 17.25),
        ("back_lane", (5, 6), 14.5),
        ("upper_road", (0, 1, 2, 3), 15.5),
        ("tree_lane", (0, 2, 3), 14),
        ("potters_lane", (0, 2, 3), 14),
    )
    for name, indices, depth in runs:
        road = roads[name]
        for lo, hi in zip(indices, indices[1:]):
            points = road["points_m"][lo : hi + 1]
            yield _strip(road, points), depth
            yield _strip(road, points[::-1]), depth


def _split(span, rng, rules):
    lo, hi = [int(s / GRID) for s in rules["frontage_m"]]
    slots = floor(span / GRID)
    count = min(slots // lo, max(2, (slots + hi - 1) // hi))
    units = min(count * hi, slots)
    # 在保证后方每栋仍可合法分配的前提下，随机分配开间数。
    result = []
    for i in reversed(range(count)):
        n = rng.randint(max(lo, units - hi * i), min(hi, units - lo * i))
        result.append(n * GRID)
        units -= n
    rng.shuffle(result)
    return result


def _kind(road, center, rng):
    name = road["id"]
    if road["grade"] == "main":
        return rng.choice(("shop_house",) * 4 + ("residence",)), rng.choice(
            (3, 3, 3, 4)
        )
    if name == "quay_lane":
        return rng.choice(
            ("warehouse", "warehouse", "workshop", "residence")
        ), rng.choice((2, 3))
    if road["grade"] == "alley":
        return rng.choice(("residence", "residence", "workshop")), 2
    kind = rng.choice(("residence", "residence", "workshop", "shop_house"))
    x, y, _ = center
    # 屋顶机位朝北，焦平面前的一排不超过两层。
    if 15 < x < 45 and y <= 35:
        return kind, 2
    return kind, rng.choice((2, 2, 3))


def _row(front, widths, lo, depth, row, lots, seed, guild=False):
    for i, w in enumerate(widths):
        center = [*front.world(lo + w / 2), 0]
        number = len(lots) + 1
        name = f"H{number:03}"
        child_seed = seeded(seed, name) % 2**31
        rng = random.Random(child_seed)
        kind, levels = _kind(front.road, center, rng)
        if guild and i == len(widths) // 2:
            kind, levels = "guild_hall", 3
        lots.append(
            dict(
                lot_id=f"P{number:03}",
                building_id=name,
                road_id=front.road["id"],
                front_center_m=center,
                street_normal_xy=list(front.facing),
                frontage_m=w,
                depth_m=depth,
                grade=front.road["grade"],
                floors=levels,
                archetype=kind,
                seed=child_seed,
                body_depth_m=min(
                    depth - 3,
                    11 if kind == "guild_hall" else rng.choice((9, 9.5, 10, 10.5, 11)),
                ),
                row_id=f"R{row:02}",
                end_left=i == 0,
                end_right=i == len(widths) - 1,
            )
        )
        lo += w


def _guild(spec):
    market = spec["sample_block"]["market"]
    u, v = market["center_m"]
    w, d = market["size_m"]
    road = next(r for r in spec["streets"]["roads"] if r["id"] == "market_road")
    return StreetFront(road, (u + w / 2, v + d / 2 + 0.75), (-1, 0), w)


def generate(spec, seed):
    """把已校验的街道规格转为带朝向的地块。若公共建筑和最少户数无法满足则报错。"""
    block = spec["sample_block"]
    rules = block["plots"]
    bounds = block["bounds_m"]
    strips = list(_reservations(spec))
    lots = []
    rng = random.Random(seeded(seed, "lots"))
    guild = _guild(spec)
    widths = [6, 9, 6]
    start = (guild.span - sum(widths)) / 2
    if not any(
        a <= start and b >= start + sum(widths)
        for a, b in guild.intervals(bounds, 16, strips)
    ):
        raise ValueError("市场北侧无法容纳会馆")
    _row(guild, widths, start, 16, 1, lots, seed, True)
    strips.append(guild.polygon(start, start + sum(widths), 16))
    row = 1
    for front, target in _fronts(spec):
        candidates = []
        for depth in (target, 13.5, 12):
            free = front.intervals(bounds, depth, strips)
            value = sum(b - a for a, b in free) * (1 + depth / 50)
            candidates.append((value, depth, free))
        _, depth, free = max(candidates)
        for a, b in free:
            widths = _split(b - a, rng, rules)
            if len(lots) + len(widths) > rules["target_buildings"][1]:
                continue
            lo = a + (b - a - sum(widths)) / 2
            row += 1
            _row(front, widths, lo, depth, row, lots, seed)
            strips.append(front.polygon(lo, lo + sum(widths), depth))
    if len(lots) < rules["minimum_buildings"]:
        raise ValueError(f"户数不足 {len(lots)}")
    return lots
