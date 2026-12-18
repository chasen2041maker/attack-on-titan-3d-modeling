"""确保换档不破坏东岸路缘石密度、落脚标高与旧桥中心线。"""

from copy import deepcopy
from math import dist
import pytest
from layout.generate import read_inputs, roads_for
from quay import lanes


@pytest.fixture(scope="module")
def inputs():
    spec, cfg = read_inputs()
    roads = spec["streets"]["roads"] + list(roads_for(cfg))
    return spec, dict(roads=roads, seed=845)


def test_curb_uv_physical_scale(inputs):
    close = dict(lanes.district_roads(*inputs, 0))
    other = dict(lanes.district_roads(*inputs, 1))
    checked = 0
    for key, model in close.items():
        if key.removeprefix("ST_") not in lanes.NEAR:
            continue
        assert model.lod == 0
        if key in other:
            assert other[key].lod == 1
            assert model.verts == other[key].verts
        edges = []
        for face, ring, material in zip(model.faces, model.uv, model.keys, strict=True):
            if material not in {"curb", "stone"}:
                continue
            length = dist(model.verts[face[0]], model.verts[face[1]])
            if length > 1e-5:
                edges.append(dist(ring[0], ring[1]) / length)
        if edges:
            assert min(edges) >= 0.49, key
            checked += 1
    assert checked >= 8


def test_alignment_and_abort(inputs):
    spec, plan = inputs
    ramp = lanes.join_bridge(spec, plan, 0)
    u = [p[0] for p in ramp.verts]
    assert min(u) == pytest.approx(159)
    assert max(u) == pytest.approx(160)
    bad = deepcopy(plan)
    road = next(r for r in bad["roads"] if r["id"] == "bridge_east")
    road["points_m"][0][1] += 0.2
    with pytest.raises(ValueError):
        lanes.join_bridge(spec, bad, 0)
    segment = lanes.bank_end(spec, plan, 1)
    assert max(p[1] for p in segment.verts) == pytest.approx(162)


@pytest.mark.parametrize(
    "point,removed",
    [
        ((148.9, 157.9), True),
        ((148.2, 158), True),
        ((110, 80), False),
        ((142, 92), True),
    ],
)
def test_keep_steps_and_lanes_clear(point, removed):
    assert (
        lanes.displaced(dict(asset="VG_Weeds_B", key="weeds", xyz=[*point, 0]))
        is removed
    )


def test_market_retains_walk_space():
    for name, x, y, _ in lanes.placements():
        assert abs(y - 27.282) > 4, name
    for x, y, detail, walk in [
        (142, 70, 0, 1),
        (181, 27, 0, 1),
        (20, 85, 1, None),
        (241, 90, 2, 2),
    ]:
        lot = dict(front_center_m=(x, y, 0), archetype="workshop")
        assert lanes.home_level(lot, False) == detail
        assert lanes.home_level(lot, True) == walk
