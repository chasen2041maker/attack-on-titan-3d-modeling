"""以独立的二维分离轴检查 M2 的地块、路网、市场通行和镜头净空。"""

from collections import Counter
from copy import deepcopy
from itertools import combinations, groupby
import json
import math
from pathlib import Path

import pytest

from aotgen.layout.block import features, plan
from aotgen.layout.street_height import (
    BASE,
    KERB_Z,
    ROAD_EDGE,
    DRAIN_Z,
    SQUARE_Z,
    floor_height,
)


SPEC = Path(__file__).resolve().parents[3] / "spec/districts/shiganshina"
SEED = 845
TOL = 1e-6


@pytest.fixture(scope="module")
def district():
    return {
        key: json.loads((SPEC / (key + ".json")).read_text("utf8"))
        for key in ("district", "sample_block", "streets")
    }


@pytest.fixture(scope="module")
def lots(district):
    return plan(district, SEED)


def _outline(lot):
    x, y, z = lot["front_center_m"]
    nx, ny = lot["street_normal_xy"]
    w = lot["frontage_m"] / 2
    d = lot["depth_m"]
    return [
        (x + ny * u - nx * v, y - nx * u - ny * v)
        for u, v in ((-w, 0), (w, 0), (w, d), (-w, d))
    ]


def _separated(a, b):
    for ring in (a, b):
        for (x, y), (u, v) in zip(ring, ring[1:] + ring[:1]):

            def values(poly):
                return [(u - x) * (j - y) - (v - y) * (i - x) for i, j in poly]

            p, q = values(a), values(b)
            if max(p) <= min(q) + TOL or max(q) <= min(p) + TOL:
                return True
    return False


def _roads(district):
    for road in district["streets"]["roads"]:
        points = road["points_m"]
        for a, b in zip(points, points[1:]):
            delta = road["width_m"] / 2 / math.dist(a, b)
            dx = -(b[1] - a[1]) * delta
            dy = (b[0] - a[0]) * delta
            yield [
                (x + sign * dx, y + sign * dy)
                for (x, y), sign in ((a, -1), (b, -1), (b, 1), (a, 1))
            ]


def test_repeatable_and_local(district, lots):
    source = deepcopy(district)
    assert lots == plan(source, SEED)
    assert source == district
    assert lots != plan(source, SEED + 1)
    assert json.loads(json.dumps(lots, allow_nan=False)) == lots


def test_numbers_and_sizes(district, lots):
    limits = district["sample_block"]["plots"]
    lo, hi = limits["target_buildings"]
    assert lo <= len(lots) <= hi
    assert len({lot["building_id"] for lot in lots}) == len(lots)
    assert len({lot["lot_id"] for lot in lots}) == len(lots)
    kinds = Counter(lot["archetype"] for lot in lots)
    assert kinds[limits["public_building"]] == limits["public_building_count"]
    assert set(kinds) == {*limits["types"], limits["public_building"]}
    assert {lot["floors"] for lot in lots} == {2, 3, 4}
    for lot in lots:
        assert math.hypot(*lot["street_normal_xy"]) == pytest.approx(1)
        assert 9 <= lot["body_depth_m"] <= 11
        assert lot["depth_m"] - lot["body_depth_m"] >= 3
        for key in ("depth_m", "frontage_m", "floors"):
            assert limits[key][0] <= lot[key] <= limits[key][1]
            assert lot[key] * 4 == int(lot[key] * 4)
        if lot["grade"] == "main":
            assert lot["floors"] >= 3
        if lot["grade"] == "alley":
            assert lot["floors"] == 2


def test_party_walls(lots):
    for key, group in groupby(lots, key=lambda lot: lot["row_id"]):
        row = list(group)
        assert len(row) >= 2
        assert row[0]["end_left"] and row[-1]["end_right"]
        for left, right in zip(row, row[1:]):
            assert not left["end_right"] and not right["end_left"]
            assert left["street_normal_xy"] == right["street_normal_xy"]
            first, second = _outline(left), _outline(right)
            assert math.dist(first[1], second[0]) < TOL
            assert math.dist(first[2], second[3]) < TOL


def test_no_conflicting_footprints(district, lots):
    bounds = district["sample_block"]["bounds_m"]
    footprints = list(map(_outline, lots))
    for poly in footprints:
        assert all(
            bounds[0][0] <= x <= bounds[1][0] and bounds[0][1] <= y <= bounds[1][1]
            for x, y in poly
        )
        assert (
            max(x for x, _ in poly)
            < district["district"]["canal"]["center_x_m"]
            - district["district"]["canal"]["width_m"] / 2
        )
        assert all(_separated(poly, road) for road in _roads(district))
    for first, second in combinations(footprints, 2):
        assert _separated(first, second)


def test_must_reject_obstructed_hall(district):
    blocked = deepcopy(district)
    blocked["sample_block"]["market"]["center_m"] = [0, 76]
    with pytest.raises(ValueError, match="会馆"):
        plan(blocked, SEED)


def test_camera_corridors(lots):
    entrance_side = [
        r
        for r in lots
        if r["road_id"] == "gate_road" and -28 < r["front_center_m"][1] < 8
    ]
    assert {r["street_normal_xy"][0] > 0 for r in entrance_side} == {False, True}
    # 近处屋顶与 G5 视线。屋脊和烟囱由建筑模块另行检查。
    frame = [(24, -17), (36, -17), (36, 12), (24, 12)]
    nearest = [lot for lot in lots if not _separated(frame, _outline(lot))]
    assert nearest and all(lot["floors"] == 2 for lot in nearest)
    hall = next(r for r in lots if r["archetype"] == "guild_hall")
    assert hall["street_normal_xy"] == [0, -1]
    assert hall["front_center_m"] == [64, 110.75, 0]


def test_camber_and_drain(district):
    roads = district["streets"]["roads"]
    block = district["sample_block"]

    def ground(x):
        return floor_height(x, -21, roads, block)

    assert ground(0) == pytest.approx(0)
    assert ground(4.90) == pytest.approx(DRAIN_Z)
    assert ground(5) == pytest.approx(ROAD_EDGE)
    assert ground(5.12) == pytest.approx(KERB_Z)
    assert ground(5.61) < KERB_Z
    assert ground(5.99) == pytest.approx(BASE)
    assert floor_height(64, 100, roads, block) == pytest.approx(SQUARE_Z)


def test_road_and_stall_levels(district):
    last = {}
    for lod in range(3):
        entries = list(features(district, SEED, lod))
        assert len(entries) == 2
        for key, m, polys in entries:
            assert len(m.faces) < last.get(key, math.inf)
            last[key] = len(m.faces)
            assert len(m.faces) == len(m.keys) == len(m.uv)
            assert all(
                -40 - TOL <= x <= 160 + TOL and -40 - TOL <= y <= 160 + TOL
                for x, y, z in m.verts
            )
            for uv in m.uv:
                assert (
                    abs(
                        sum(
                            a * d - b * c for (a, b), (c, d) in zip(uv, uv[1:] + uv[:1])
                        )
                    )
                    > 1e-11
                )
            if polys:
                assert len(polys) == 6
                assert all(_separated(a, b) for a, b in combinations(polys, 2))
                for obstacle in polys:
                    assert all(_separated(obstacle, road) for road in _roads(district))
