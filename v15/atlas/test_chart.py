"""单位、方位、主街、接缝与离线输出回归。"""

import json
from math import dist, hypot, sqrt

import pytest

from .chart import read_specs, review, write


@pytest.fixture
def result():
    return review(read_specs())


def entries(result):
    return {a["id"]: a for a in result["anchors"]}


def test_world(result):
    assert len(result["anchors"]) == 12
    assert sum(a["template_only"] for a in result["anchors"]) == 11
    assert result["units"] == "m" and result["scale_length"] == 1
    assert result["north"] == "+Y" and result["up"] == "+Z"
    assert [w["radius_real_km"] for w in result["walls"]] == [140, 320, 480]
    assert [w["radius_m"] for w in result["walls"]] == [14000, 32000, 48000]
    assert [w["gap_to_inner_m"] for w in result["walls"]] == [None, 18000, 16000]


@pytest.mark.parametrize(
    ("key", "world_xy"),
    [
        ("shiganshina", (0, -48000)),
        ("quinta", (-48000, 0)),
        ("maria_north", (0, 48000)),
        ("maria_east", (48000, 0)),
        ("trost", (0, -32000)),
        ("krolva", (-32000, 0)),
        ("utopia", (0, 32000)),
        ("karanes", (32000, 0)),
        ("ehrmich", (0, -14000)),
        ("yarckel", (-14000, 0)),
        ("orvud", (0, 14000)),
        ("stohess", (14000, 0)),
    ],
)
def test_sites(result, key, world_xy):
    a = entries(result)[key]
    assert a["inner"]["world_m"] == [*world_xy, 0]
    assert a["site_basis"] == "推断"
    assert a["template_only"] == (key != "shiganshina")
    assert a["outer"]["radius_real_km"] - a["inner"]["radius_real_km"] == pytest.approx(
        0.375
    )
    assert dist(a["inner"]["world_m"], a["outer"]["world_m"]) == 375
    dx, dy = a["frame"]["outward_xy"]
    assert a["outer"]["world_m"] == [world_xy[0] + 375 * dx, world_xy[1] + 375 * dy, 0]
    for gate in ("inner", "outer"):
        assert a[gate]["top_world_m"] == [*a[gate]["world_m"][:2], 50]
    tx, ty = a["frame"]["local_x_xy"]
    ux, uy = a["frame"]["local_y_xy"]
    assert tx * uy - ty * ux == 1


def test_evidence(result):
    a = entries(result)
    assert a["shiganshina"]["direction_basis"] == "原作明确"
    assert a["quinta"]["name_basis"] == "衍生"
    assert a["maria_east"]["name_basis"] == "未知"
    assert a["yarckel"]["name_basis"] == "待核"
    assert a["karanes"]["direction_basis"] == "推断"


def test_gates(result):
    a = entries(result)["shiganshina"]
    assert a["inner"]["local_m"] == [0, 184.282, 0]
    assert a["outer"]["local_m"] == [0, -190.718, 0]
    assert a["review_span_world_m"] == [[0, -47000, 0], [0, -49375, 0]]
    roads = result["shiganshina_streets"]
    assert roads["checked_road_count"] == 44
    assert roads["bridge"]["center_m"] == [130, 27.282]
    path = roads["gate_path_world_m"]
    assert path[0] == a["inner"]["world_m"] and path[-1] == a["outer"]["world_m"]
    assert all(p[1] > q[1] for p, q in zip(path, path[1:]))
    assert sum(dist(p, q) for p, q in zip(path, path[1:])) == pytest.approx(
        375.0552852564673
    )


def test_joints(result):
    for row in result["anchors"]:
        r = row["inner"]["radius_m"]
        assert len(row["joints"]) == 2
        for s, side in zip((-1, 1), row["joints"], strict=True):
            x, y, z = side["local_centerline_m"]
            assert (x, z) == (375 * s, 0)
            assert y == pytest.approx(184.282 + r - sqrt(r * r - x * x))
            assert hypot(*side["world_centerline_m"][:2]) == pytest.approx(r)
            assert 0 < side["chord_midpoint_offset_m"] < 0.003
            for i, point in enumerate(side["chord_points"]):
                u, v, z = point["local_m"]
                assert u == pytest.approx(s * (375 + (2 * i - 1) * 7.76))
                assert v == pytest.approx(184.282 - 7.76 + r - sqrt(r * r - u * u))
                assert point["top_world_m"][2] == 50


@pytest.mark.parametrize(
    "key", ["units", "north", "up", "scale_length", "origin", "wall_height_m"]
)
def test_invalid_units(key):
    data = read_specs()
    data["world"][key] = 0
    with pytest.raises(ValueError):
        review(data)


def test_bad_gate():
    data = read_specs()
    data["world"]["anchors"][0]["direction"] = "north"
    with pytest.raises(ValueError, match="方位"):
        review(data)


def test_bad_axis():
    data = read_specs()
    data["district"]["outer_gate_m"][0] = 1
    with pytest.raises(ValueError, match="门轴"):
        review(data)


def test_break():
    data = read_specs()
    data["extension"]["vertical"][0][2][0][0] = 1
    with pytest.raises(ValueError, match="断开"):
        review(data)


def test_bad_bridge():
    data = read_specs()
    data["sample"]["bridge"]["center_m"][0] = 129
    with pytest.raises(ValueError, match="石桥"):
        review(data)


def test_bad_street():
    data = read_specs()
    data["streets"]["roads"][2]["points_m"][0] = [0, 0]
    data["streets"]["roads"][2]["points_m"][1] = [0, 0]
    with pytest.raises(ValueError, match="零长"):
        review(data)


def test_rebuild(tmp_path):
    a = write(tmp_path)
    html = (tmp_path / "atlas.html").read_bytes()
    assert json.loads((tmp_path / "anchors.json").read_bytes()) == a
    b = write(tmp_path)
    assert a == b and html == (tmp_path / "atlas.html").read_bytes()
    assert sorted(p.name for p in tmp_path.iterdir()) == ["anchors.json", "atlas.html"]
