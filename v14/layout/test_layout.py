"""以 845 的 V13 原始记录、米制几何和连通图校验两套城区试排。"""

import hashlib
import json
import math
import random
from collections import defaultdict

import pytest

from aotgen.building import terrace

from .generate import _validate, baseline, build, read_inputs, widths

# 在 M4 成品 lots.json 和 spec.json 的 roads 列表上按同样规则取得。
CORE_LOTS_SHA256 = "a757bf85cdc2ec8c3c509238273c004af097f97a69eca947ad721d96253fb472"
CORE_ROADS_SHA256 = "5229e2c7fec89f542abd5b8d2f9a522a27f35537ec3d2401ad1aa400456b6ecc"


def _digest(data):
    return hashlib.sha256(
        json.dumps(data, sort_keys=True, separators=(",", ":")).encode()
    ).hexdigest()


@pytest.fixture(scope="module")
def district():
    spec, cfg = read_inputs()
    core = baseline(spec, cfg)
    return spec, cfg, core


@pytest.fixture(scope="module", params=["compact", "wide"])
def plan(district, request):
    return build(*district, request.param)


def test_invalid_spec_is_rejected():
    spec, cfg = read_inputs()
    cfg["vertical"].append(cfg["vertical"][0])
    with pytest.raises(ValueError, match="重复"):
        _validate(spec, cfg)
    cfg["vertical"][-1] = ["isolated", 4, [[300, 100], [301, 110]]]
    with pytest.raises(ValueError, match="未连入"):
        _validate(spec, cfg)
    cfg["vertical"].pop()
    cfg["wide"]["frontage_m"] = 3
    with pytest.raises(ValueError, match="越界"):
        _validate(spec, cfg)
    spec, cfg = read_inputs()
    spec["district"]["outer_gate_m"][0] += 3
    with pytest.raises(ValueError, match="缺少道路接点"):
        _validate(spec, cfg)


def test_m4_and_repeatable(district, plan):
    assert _digest(plan["lots"][:120]) == CORE_LOTS_SHA256
    assert _digest(plan["roads"][:10]) == CORE_ROADS_SHA256
    assert plan == build(*district, plan["mode"])
    assert (
        len({row["stable_id"] for row in plan["lots"][120:]}) == len(plan["lots"]) - 120
    )


def test_segments_and_building_counts(plan):
    roads = plan["roads"]
    segments = plan["segments"]
    lots = plan["lots"]
    if plan["mode"] == "compact":
        assert len(lots) >= 900
    assert len({road["id"] for road in roads}) == len(roads)
    assert len(segments) == sum(len(road["points_m"]) - 1 for road in roads)
    assert sum(row["lot_count"] for row in segments) == len(lots)
    assert sum(row["built_m"] for row in segments) == pytest.approx(
        sum(lot["frontage_m"] for lot in lots)
    )
    for row in segments:
        assert 0 <= row["built_m"] <= row["buildable_m"] + 1e-7
        assert row["buildable_m"] <= row["length_m"] * 2 + 1e-7
        if not row["lot_count"]:
            assert row["reasons"]


def test_district_connectivity(plan, district):
    cfg = district[0]["district"]
    origin = tuple(cfg["inner_gate_m"][:2])
    destination = tuple(cfg["outer_gate_m"][:2])
    graph = defaultdict(set)
    for road in plan["roads"]:
        points = list(map(tuple, road["points_m"]))
        for a, b in zip(points, points[1:]):
            assert a != b
            graph[a].add(b)
            graph[b].add(a)
    visited = set()
    queue = [origin]
    while queue:
        node = queue.pop()
        if node in visited:
            continue
        queue.extend(graph[node])
        visited.add(node)
    assert destination in visited
    assert visited == set(graph)


def _extent(poly):
    x, y = zip(*poly)
    return min(x), min(y), max(x), max(y)


def _separate(a, b):
    for edge in [a, b]:
        for (x, y), (u, v) in zip(edge, edge[1:] + edge[:1]):
            p = [s * (y - v) + t * (u - x) for s, t in a]
            q = [s * (y - v) + t * (u - x) for s, t in b]
            if max(p) <= min(q) + 1e-7 or max(q) <= min(p) + 1e-7:
                return True
    return False


def _road_footprints(roads):
    for road in roads:
        points = road["points_m"]
        for i, (a, b) in enumerate(zip(points, points[1:])):
            x, y = a
            s, t = b
            r = road["width_m"] / (2 * math.dist(a, b))
            u, v = (y - t) * r, (s - x) * r
            yield (
                f"{road['id']}_{i}",
                [(x + u, y + v), (s + u, t + v), (s - u, t - v), (x - u, y - v)],
            )


def test_lots_disjoint(plan):
    """把道路、公共空场、地块一起沿 X 扫描，用两组本地轴排除仅共边的相邻户。"""
    polygons = list(_road_footprints(plan["roads"])) + list(plan["commons"].items())
    polygons.extend((key, shape["lot_m"]) for key, shape in plan["outlines"].items())
    active = []
    for (left, bottom, right, top), key, poly in sorted(
        (_extent(p), key, p) for key, p in polygons
    ):
        active = [e for e in active if e[0] > left]
        for _, low, high, other, shape in active:
            if (
                (key not in plan["outlines"] and other not in plan["outlines"])
                or low >= top
                or high <= bottom
            ):
                continue
            assert _separate(poly, shape), (key, other)
        active.append((right, bottom, top, key, poly))


def test_meter_setbacks(plan, district):
    spec, cfg, _ = district
    district_spec = spec["district"]
    canal = district_spec["canal"]
    gate = district_spec["inner_gate_m"][:2]
    clearance = district_spec["wall_thickness_parameter_m"] / 2 + cfg["wall_clear_m"]
    arc = district_spec["district_arc"]["span_m"] / 2
    for lot in plan["lots"]:
        assert 5 <= lot["frontage_m"] <= 9
        assert 12 <= lot["depth_m"] <= 25
        assert lot["depth_m"] - lot["body_depth_m"] >= 3
        poly = plan["outlines"][lot["building_id"]]
        assert poly["body_m"][2:] == list(reversed(poly["yard_m"][:2]))
        for x, y in poly["lot_m"]:
            assert math.dist([x, y], gate) <= arc - clearance
            assert y <= gate[1] - clearance
            assert (
                abs(x - canal["center_x_m"])
                >= canal["width_m"] / 2 + cfg["bank_clear_m"]
            )


def test_facade_and_profiles(plan):
    lots = plan["lots"]
    for lot, neighbor in zip(lots, lots[1:] + [None]):
        if not lot["end_right"]:
            assert neighbor["row_id"] == lot["row_id"]
            assert neighbor["facade_signature"] != lot["facade_signature"]
            left = plan["outlines"][lot["building_id"]]["lot_m"][1]
            right = plan["outlines"][neighbor["building_id"]]["lot_m"][0]
            assert left == pytest.approx(right)
    # 抽取每类街级和屋顶的首栋，使用实际白模建网函数核对屋脊。
    seen = set()
    for lot, neighbor in zip(lots[120:], lots[121:] + [None]):
        key = lot["grade"], lot["design"]["gable"]
        if key in seen:
            continue
        seen.add(key)
        _, _, top = terrace.house(lot, 1, neighbor)
        assert lot["ridge_m"] == pytest.approx(top, abs=0.0001)


@pytest.mark.parametrize("span", [0, 4.999, 5, 5.25, 9, 9.99, 10, 17.73, 36.51, 200])
def test_split_widths(span):
    pieces = widths(span, 0.25, {"frontage_m": [5, 9]}, 6.5, random.Random(845))
    assert sum(pieces) <= span
    assert all(5 <= width <= 9 and (4 * width).is_integer() for width in pieces)
    assert bool(pieces) == (span >= 5)
