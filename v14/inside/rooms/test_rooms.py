"""以真实地块和三档生成网格复测入户、门宽、屋脊及器物接触。"""

import json
from math import hypot, isfinite
from collections import Counter

import pytest
from aotgen.layout import plots
from aotgen.layout.street_height import _near
from aotgen.walk.navigation import _hit, _edges, RADIUS_M, EYE_M
from layout.generate import read_inputs, _design, build
from west import homes
from inside import rooms, wares


@pytest.fixture(scope="module")
def sample():
    spec, cfg = read_inputs()
    base = plots.generate(spec, cfg["seed"])
    for lot in base:
        _design(lot)
    district = build(spec, cfg, base, "compact")
    lots, _ = homes.prepare(district)
    street = next(r for r in district["roads"] if r["id"] == "market_west")
    return lots, rooms.plan(lots), street["points_m"]


def test_routes_and_catalog(sample):
    lots, plan, road = sample
    assert len(plan) == 10
    assert json.loads(json.dumps(plan)) == rooms.plan(lots)
    assert Counter(
        item["key"] for r in plan.values() for item in r["items"]
    ) == Counter(wares.catalog().keys())
    for room in plan.values():
        assert _near(*room["route"][0][:2], road) < 1e-6
        assert room["camera"][2] == room["floor_z"] + EYE_M
        assert room["door_width"] >= 1.10
        assert len(room["furniture"]) == 6
        edges = [_edges(p) for p in room["walls"] + room["furniture"]]
        for a, b in zip(room["route"], room["route"][1:]):
            for j in range(51):
                x, y, _ = [u + (v - u) * j / 50 for u, v in zip(a, b)]
                assert not any(_hit(e, x, y) for e in edges)


def _back(lot, p):
    nx, ny = lot["street_normal_xy"]
    x0, y0, _ = lot["front_center_m"]
    x, y = p[:2]
    return (x - x0) * ny - (y - y0) * nx, (x - x0) * nx + (y - y0) * ny


def _box(lot, outline):
    x, y = zip(*(_back(lot, p) for p in outline))
    return min(x), min(y), max(x), max(y)


def test_spacing_and_worktops(sample):
    lots, plan, _ = sample
    catalog = wares.catalog()
    for key, r in plan.items():
        lot = next(row for row in lots if row["building_id"] == key)
        a, b, c, d = _box(lot, r["floor"])
        boxes = []
        for poly in r["furniture"]:
            x, y, u, v = _box(lot, poly)
            assert a < x < u < c and b < y < v < d
            assert not any(
                max(x, m) < min(u, p) and max(y, n) < min(v, q) for m, n, p, q in boxes
            )
            boxes.append((x, y, u, v))
        placements = {item["key"]: item for item in r["items"]}
        for item in placements.values():
            height = r["floor_z"]
            if "support" in item:
                host = placements[item["support"]]
                height += catalog[host["key"]]["support"][0]
                assert item["yaw"] == host["yaw"]
            assert item["xyz"][2] == pytest.approx(height)


def _verify_clearance(lot, room, m):
    route = [_back(lot, p) for p in room["route"]]
    path = [
        (u + (a - u) * j / 16, v + (b - v) * j / 16)
        for (u, v), (a, b) in zip(route, route[1:])
        for j in range(17)
    ]
    verts = [(*_back(lot, p), p[2]) for p in m.verts]
    for face in m.faces:
        xs, ys, zs = zip(*(verts[q] for q in face))
        if min(zs) > 2.0 or max(zs) < 0.18:
            continue
        a, b, c, d = min(xs), max(xs), min(ys), max(ys)
        assert not any(
            hypot(max(a - x, x - b, 0), max(c - y, y - d, 0)) < RADIUS_M
            for x, y in path
        )


def _roof(m, z):
    return Counter(
        (mat, tuple(m.verts[j] for j in f))
        for mat, f in zip(m.keys, m.faces)
        if min(m.verts[j][2] for j in f) > z
    )


@pytest.mark.parametrize("lod", [0, 1, 2])
def test_meshes(sample, lod):
    lots, plan, _ = sample
    for lot, nxt in zip(lots, lots[1:]):
        key = lot["building_id"]
        if key not in plan:
            continue
        m, solids, top = rooms.house(lot, lod, nxt, plan)
        assert top == pytest.approx(lot["ridge_m"], abs=0.0001)
        assert solids[:13] == plan[key]["walls"] + plan[key]["furniture"]
        assert len(m.faces) == len(m.keys) == len(m.uv)
        assert all(isfinite(u) for face in m.uv for uv in face for u in uv)
        _verify_clearance(lot, plan[key], m)
        original = homes.house(lot, lod, nxt)[0]
        z = lot["design"]["levels"][0] + 0.11
        assert _roof(original, z) == _roof(m, z)


def test_street_fallback_and_validation(sample):
    lots, plan, _ = sample
    old = homes.house(lots[0], 2, lots[1])[0]
    assert rooms.house(lots[0], 2, lots[1], plan)[0].verts == old.verts
    with pytest.raises(ValueError, match="重复"):
        rooms.plan(lots + [lots[1]])
    with pytest.raises(KeyError):
        rooms.plan(lots[:120])
