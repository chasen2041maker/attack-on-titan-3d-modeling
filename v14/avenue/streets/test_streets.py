"""门洞、车行带、沿街开间、路面接触与稳定重建的几何回归。"""

from copy import deepcopy
from collections import Counter, defaultdict
import math
import pytest
from aotgen.layout.plots import generate
from layout.generate import read_inputs, build
from . import avenue
from .pavement import Axis


@pytest.fixture(scope="module")
def layout():
    spec, cfg = read_inputs()
    core = generate(spec, cfg["seed"])
    return spec, build(spec, cfg, core, "compact")


@pytest.fixture(scope="module", params=(0, 1))
def lane(layout, request):
    spec, plan = layout
    return Axis(spec, plan), dict(avenue(spec, plan, request.param))


def test_opening_and_centerline(lane):
    axis, parts = lane
    model = parts["AV_Road"]
    rows = defaultdict(list)
    for pt in model.verts:
        rows[pt[1]].append(pt)
    assert sorted(rows)[0] == -207 and sorted(rows)[-1] == 201
    assert axis.north - axis.south == pytest.approx(375)
    for y, xz in rows.items():
        assert axis.point(0, y, 0) in xz
        assert -0.047 < min(p[2] for p in xz) < -0.04
        assert max(p[2] for p in xz) == 0
        width = xz[-1][0] - xz[0][0]
        assert 10 <= width <= 10.01
    for x, y in axis.points:
        assert (x, y, 0) in rows[y]
    for gate in (axis.north, axis.south):
        assert (-5, gate, -0.031) in rows[gate]
        assert (5, gate, -0.031) in rows[gate]
        assert not any(
            abs(y - gate) < axis.half_gate for x, y, z in parts["AV_Curb"].verts
        )


def test_road_surface_has_no_internal_edges_open(lane):
    _, parts = lane
    m = parts["AV_Road"]
    edges = Counter()
    for face in m.faces:
        for i, j in zip(face, face[1:] + face[:1]):
            edges[tuple(sorted((i, j)))] += 1
    x0, y0, _ = m.verts[0]
    x1, y1, _ = m.verts[-1]
    assert (x0, y0, x1, y1) == (-5, -207, 5, 201)
    row_count = len({p[1] for p in m.verts})
    row_size = len(m.verts) // row_count
    assert set(edges.values()) == {1, 2}
    for (a, b), count in edges.items():
        if count == 2:
            continue
        assert a % row_size == b % row_size in (
            0,
            row_size - 1,
        ) or a // row_size == b // row_size in (0, row_count - 1)


def test_clearance_uv_and_m4(lane):
    axis, parts = lane
    for name, m in parts.items():
        assert len(m.faces) == len(m.keys) == len(m.uv)
        assert all(len(f) == len(uv) for f, uv in zip(m.faces, m.uv))
        if name in ("AV_Road", "AV_Curb", "AV_Leaves"):
            continue
        assert all(abs(x - axis.point(0, y, 0)[0]) >= 4.6 for x, y, z in m.verts)
        assert all(y <= -40 or y >= 160 for x, y, z in m.verts)
    assert {"teal", "crimson", "ochre", "brass", "apple", "flower"} <= set(
        k for m in parts.values() for k in m.keys
    )


def test_shipments_do_not_close_doors(lane, layout):
    _, plan = layout
    _, parts = lane
    curb = parts["AV_Curb"]
    paving = []
    for f, k in zip(curb.faces, curb.keys):
        if k != "paving" or len(f) != 4:
            continue
        coords = [curb.verts[i] for i in f]
        if min(p[2] for p in coords) > 0.02:
            paving.append(coords)
    southern = [lot for lot in plan["lots"] if lot["road_id"] == "gate_south"]
    assert len(southern) == 21
    for lot in southern:
        m = parts["AV_Shop_" + lot["building_id"]]
        x0, y0, _ = lot["front_center_m"]
        nx, ny = lot["street_normal_xy"]
        d = lot["design"]
        mid = lot["frontage_m"] * ((d["entry"] + 0.5) / d["bays"] - 0.5)
        rows = [
            (min(p[1] for p in f), max(p[1] for p in f))
            for f in paving
            if f[0][0] * x0 > 0 and abs(f[0][1] - y0) < 9
        ]
        for x, y, z in m.verts:
            if 0 < z < 2:
                assert abs((x - x0) * ny - (y - y0) * nx - mid) >= 0.64
            if 0 < z < 0.055:
                assert any(lo - 0.006 <= y <= hi + 0.006 for lo, hi in rows)


def test_invalid(layout):
    spec, plan = layout
    with pytest.raises(ValueError, match="精模"):
        next(avenue(spec, plan, 3))
    roads = deepcopy(plan["roads"])
    core = next(r for r in roads if r["id"] == "gate_road")
    core["width_m"] = 7
    with pytest.raises(ValueError, match="十米"):
        Axis(spec, dict(roads=roads))
    core["width_m"] = 10
    core["points_m"][0][0] += 1
    with pytest.raises(ValueError, match="断开"):
        Axis(spec, dict(roads=roads))
    core["points_m"][0][0] -= 1
    core["points_m"][1][1] = core["points_m"][0][1]
    with pytest.raises(ValueError, match="逆行"):
        Axis(spec, dict(roads=roads))
    with pytest.raises(ValueError, match="路面"):
        Axis(spec, plan).road_z(6.1, 100)
    shifted = deepcopy(
        next(lot for lot in plan["lots"] if lot["road_id"] == "gate_south")
    )
    shifted["front_center_m"][0] = 0
    with pytest.raises(ValueError, match="侵入"):
        dict(avenue(spec, dict(plan, lots=[shifted]), 1))


def test_consistent(layout):
    spec, plan = layout
    first = next(avenue(spec, plan, 0))[1]
    second = next(avenue(spec, plan, 0))[1]
    assert (first.verts, first.keys, first.faces, first.uv) == (
        second.verts,
        second.keys,
        second.faces,
        second.uv,
    )
    route = sum(
        math.dist(a, b)
        for a, b in zip(Axis(spec, plan).points, Axis(spec, plan).points[1:])
    )
    assert 408 < route < 408.1
