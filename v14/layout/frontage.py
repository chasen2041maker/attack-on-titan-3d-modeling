"""按街段两侧的实际深度裁剪连续沿街面。坐标、单位与 V13 相同。"""

from dataclasses import dataclass
from math import dist, sqrt

from aotgen.layout.plots import StreetFront


def dot(a, b):
    return a[0] * b[0] + a[1] * b[1]


def delta(a, b):
    return a[0] - b[0], a[1] - b[1]


def bounds(poly):
    x, y = zip(*poly)
    return min(x), min(y), max(x), max(y)


def rect(x0, y0, x1, y1):
    return [(x0, y0), (x1, y0), (x1, y1), (x0, y1)]


def outline(lot):
    cx, cy, _ = lot["front_center_m"]
    nx, ny = lot["street_normal_xy"]
    half = lot["frontage_m"] / 2

    def corners(a, b):
        return [
            [cx + ny * u - nx * v, cy - nx * u - ny * v]
            for u, v in ((-half, a), (half, a), (half, b), (-half, b))
        ]

    body = lot["body_depth_m"]
    depth = lot["depth_m"]
    return {
        "lot_m": corners(0, depth),
        "body_m": corners(0, body),
        "yard_m": corners(body, depth),
    }


def corridor(a, b, r):
    length = dist(a, b)
    u, v = (z / length for z in delta(b, a))
    return [
        (a[0] + u * x - v * y, a[1] + v * x + u * y)
        for x, y in rect(-r, -r, length + r, r)
    ]


def front_for(road, a, b, cfg):
    length = dist(a, b)
    u, v = (z / length for z in delta(b, a))
    offset = road["width_m"] / 2 + cfg["front_clear_m"][road["grade"]]
    return StreetFront(road, (a[0] + v * offset, a[1] - u * offset), (u, v), length)


def _wall_limits(front, depth, district, cfg):
    """每侧两条边各与南半圆作直线求交，北边界按主墙切线保守裁切。"""
    h = district["inner_gate_m"][1]
    clear = cfg["wall_clear_m"] + district["wall_thickness_parameter_m"] / 2
    radius = district["district_arc"]["span_m"] / 2 - clear
    lo, hi = 0, front.span
    for point in [front.start, front.world(0, depth)]:
        p = delta((0, h), point)
        if abs(front.along[1]) < 1e-8:
            if p[1] < clear:
                return []
        else:
            t = (p[1] - clear) / front.along[1]
            if front.along[1] > 0:
                hi = min(hi, t)
            else:
                lo = max(lo, t)
        center = dot(p, front.along)
        width2 = radius**2 - dot(p, front.facing) ** 2
        if width2 <= 0:
            return []
        lo = max(lo, center - sqrt(width2))
        hi = min(hi, center + sqrt(width2))
    return [(lo, hi)] if hi > lo else []


def _cut(points, edge, sign):
    result = []
    for a, b in zip(points, points[1:] + points[:1]):
        x = (a[1] - edge) * sign
        y = (b[1] - edge) * sign
        if x >= 0:
            result.append(a)
        if x * y < 0:
            result.append((a[0] + (b[0] - a[0]) * x / (x - y), edge))
    return result


def _exclude(intervals, left, right):
    for a, b in intervals:
        if left > a:
            yield a, min(b, left)
        if right < b:
            yield max(a, right), b


@dataclass
class Reserve:
    box: tuple
    poly: list
    reason: str

    def within(self, box, gap):
        x, y, s, t = self.box
        a, b, c, d = box
        return s >= a - gap and c >= x - gap and t >= b - gap and d >= y - gap


class Land:
    def __init__(self, spec, cfg, roads):
        self.spec = spec
        self.cfg = cfg
        self.items = []
        (x, y), (s, t) = spec["sample_block"]["bounds_m"]
        self.add(rect(x, y, s, spec["district"]["inner_gate_m"][1]), "样板保留")
        canal = spec["district"]["canal"]
        center = canal["center_x_m"]
        width = canal["width_m"] / 2 + cfg["bank_clear_m"]
        self.add(
            rect(
                center - width, spec["district"]["outer_gate_m"][1], center + width, t
            ),
            "河道与岸带",
        )
        for road in roads:
            points = road["points_m"]
            for a, b in zip(points, points[1:]):
                self.add(corridor(a, b, road["width_m"] / 2), "路口与通道")

    def add(self, poly, reason):
        self.items.append(Reserve(bounds(poly), poly, reason))

    def allowed(self, front, depth):
        gap = self.cfg["side_clear_m"]
        valid = _wall_limits(front, depth, self.spec["district"], self.cfg)
        reasons = set()
        if not valid or valid[0] != (0, front.span):
            reasons.add("退墙")
        box = bounds(front.polygon(0, front.span, depth))
        for item in self.items:
            if not valid:
                break
            if not item.within(box, gap * 2):
                continue
            vectors = [delta(pt, front.start) for pt in item.poly]
            points = [(dot(p, front.along), -dot(p, front.facing)) for p in vectors]
            cut = _cut(_cut(points, -gap, 1), depth + gap, -1)
            if cut:
                edges = [p[0] for p in cut]
                clipped = list(_exclude(valid, min(edges) - gap, max(edges) + gap))
                if clipped != valid:
                    reasons.add(item.reason)
                    valid = clipped
        return valid, reasons
