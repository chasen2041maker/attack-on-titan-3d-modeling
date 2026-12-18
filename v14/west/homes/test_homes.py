"""以项目地块生成器、前批房屋构造器和真实网格验证形制、碰撞与后院。"""

from collections import Counter
from copy import deepcopy
from math import isfinite

import pytest

from aotgen.layout import plots
from aotgen.building import finished
from aotgen.core.geometry import cross, sub, dot
from layout.generate import read_inputs, _design, build
from west.homes import house, prepare, schedule


@pytest.fixture(scope="module")
def district():
    spec, cfg = read_inputs()
    lots = plots.generate(spec, cfg["seed"])
    for lot in lots:
        _design(lot)
    plan = build(spec, cfg, lots, "compact")
    placed, report = prepare(plan)
    return plan, placed, report


def test_reproducible_shapes_without_color(district):
    plan, placed, report = district
    assert report["total"] == 966
    assert (placed, report) == prepare(plan)
    assert all("front" not in lot and "shed" not in lot for lot in plan["lots"])
    assert all(
        "front" not in lot and lot["design"] == plan["lots"][i]["design"]
        for i, lot in enumerate(placed[:120])
    )
    shapes = Counter(row["digest"] for row in report["records"].values())
    assert len(shapes) == report["unique"] > report["previous_unique"]
    assert len(shapes) / len(placed) >= 0.9
    assert sum(count == 1 for count in shapes.values()) / len(placed) >= 0.9
    assert report["bay_changes"] > 0 and report["roof_changes"] > 0
    for lot in placed:
        changed = deepcopy(lot)
        changed["seed"] += 1
        changed["building_id"] = "other"
        changed["front_center_m"] = [1, 2, 0]
        changed["design"].update(tiles="slate", shade="cream", shutter="trim")
        assert schedule.signature(lot) == schedule.signature(changed)


def test_including_corners_and_sheds(district):
    _, placed, report = district
    records = report["records"]
    assert report["adjacent_pairs"] > sum(not lot["end_right"] for lot in placed)
    assert report["near_shed_pairs"] > 0
    assert set(report["shed_types"]) == set(schedule.SHEDS)
    for row in records.values():
        for key in row["neighbors"]:
            assert row["shape"] != records[key]["shape"]
        for key in row["near_sheds"]:
            assert row["shed"] != records[key]["shed"]


def test_normal_and_lot_validation(district):
    plan, _, _ = district
    with pytest.raises(ValueError, match="样板"):
        prepare({"lots": plan["lots"][:119]})
    with pytest.raises(ValueError, match="楼号重复"):
        prepare({"lots": [plan["lots"][0]] * 120})
    lot = deepcopy(plan["lots"][0])
    lot["street_normal_xy"] = [0.5, 0.5]
    with pytest.raises(ValueError, match="向量"):
        schedule._ends(lot)


def _representative_indices(placed):
    variants = set()
    for i, lot in enumerate(placed):
        keys = set(lot.get("front", {}).items())
        keys.add(("shed", lot.get("shed")))
        if (
            not lot["design"]["gable"]
            and lot["design"]["dormer"]
            and lot["frontage_m"] > 5.734
        ):
            keys.add(("roof", "dormer" if i >= 120 else "core"))
        if keys - variants:
            variants.update(keys)
            yield i


def _validate_mesh(m):
    assert len(m.uv) == len(m.faces) == len(m.keys)
    assert all(isfinite(v) for xyz in m.verts for v in xyz)
    for face, ring in zip(m.faces, m.uv, strict=True):
        assert len(face) == len(ring)
        a, b, c = (m.verts[i] for i in face[:3])
        n = cross(sub(b, a), sub(c, a))
        assert dot(n, n) > 1e-22
        u, v, w = ring[:3]
        assert (
            abs((v[0] - u[0]) * (w[1] - u[1]) - (w[0] - u[0]) * (v[1] - u[1])) > 1e-14
        )


@pytest.mark.parametrize("lod", (0, 1, 2))
def test_colliders_ridge_and_actual_mesh(district, lod):
    plan, placed, _ = district
    for i in _representative_indices(placed):
        lot = placed[i]
        nxt = placed[i + 1] if i + 1 < len(placed) else None
        mesh, colliders, top = house(lot, lod, nxt)
        original, old_colliders, ridge = finished.house(plan["lots"][i], lod, nxt)
        assert colliders == old_colliders
        assert top == ridge == pytest.approx(lot["ridge_m"], abs=0.0001)
        if i < 120:
            assert original.openings == mesh.openings
        if not lod:
            assert len(mesh.faces) < 60000
        _validate_mesh(mesh)


@pytest.mark.parametrize("lod", (0, 1, 2))
def test_same_plot_can_hold_five_physical_sheds(district, lod):
    _, placed, _ = district
    i = next(i for i, lot in enumerate(placed) if "shed" in lot)
    previous = None
    geometries = set()
    for key in schedule.SHEDS:
        lot = dict(placed[i], shed=key)
        m, col, _ = house(lot, lod, placed[i + 1])
        assert previous is None or col == previous
        previous = col
        geometries.add(tuple(m.verts))
    assert len(geometries) == len(schedule.SHEDS)
