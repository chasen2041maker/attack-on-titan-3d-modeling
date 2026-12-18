"""检查跨格索引、路口、比例、南弧收口和旧样板保留区。"""

from collections import Counter
import math
import pytest

from layout.generate import read_inputs
from grid import area, cell_xy, inventory
from clay.geometry import boundary, _arc_point, roads


def example():
    spec, _ = read_inputs()
    ring = [[3.0, 6.0], [15.0, 6.0], [15.0, 13.0], [3.0, 13.0]]
    plan = {
        "lots": [{"building_id": "H001", "front_center_m": [9, 6, 0]}],
        "outlines": {"H001": {"lot_m": ring}},
        "roads": spec["streets"]["roads"],
    }
    return plan, spec, {"H001": [ring]}


def test_index():
    plan, spec, colliders = example()
    record = inventory(plan, spec, colliders)
    data = record["summary"]
    assert data["sources"] == {"core": 16, "backdrop": 14, "added": 81}
    assert data["candidate"] == 111 and data["full"] == 65
    assert data["multi_cell"] == 1 and data["occupied"] == 4
    assert data["gross_m2"] == pytest.approx(math.pi * 375**2 / 2, abs=0.2)
    cells = record["cells"]
    assert Counter(h for g in cells for h in g["owners"]) == {"H001": 1}
    assert sum(
        area(p["polygon_m"]) for g in cells for p in g["blockers"]
    ) == pytest.approx(84)
    assert all(g["land_before_lots_m2"] >= 0 for g in cells)
    assert all(g["land_before_lots_m2"] <= g["gross_m2"] + 1e-5 for g in cells)


def test_probe():
    route = inventory(*example())["east_probe"]
    resident = set()
    for step in route:
        resident.difference_update(step["release"])
        resident.update(step["load"])
        assert sorted(resident) == step["resident"]
        assert step["cell"] in resident
        assert len(resident) == 9
    assert route[0]["cell"] == route[-1]["cell"] == "CELL_2_1"
    assert "CELL_5_1" in {step["cell"] for step in route}


def test_corner_and_failure():
    plan, spec, colliders = example()
    assert cell_xy(-40.01, -40, spec["sample_block"]) == (-1, 0)
    assert cell_xy(160, 110, spec["sample_block"]) == (4, 3)
    with pytest.raises(ValueError, match="碰撞键"):
        inventory(plan, spec, {})
    plan["outlines"]["H001"]["lot_m"] = [
        [2000, 2000],
        [2001, 2000],
        [2001, 2001],
        [2000, 2001],
    ]
    with pytest.raises(ValueError, match="地块覆盖格"):
        inventory(plan, spec, colliders)


def test_arc_and_road():
    plan, spec, _ = example()
    spec["world"] = {
        "wall_height_m": 50,
        "wall_radius_real_km": {"maria": 480},
        "distance_scale": 0.1,
    }
    radius, gy, t, top, maria = boundary(spec)
    assert _arc_point(0, t / 2, 0, spec) == pytest.approx((0, -190.718, 0))
    for s in (-1, 1):
        x, y, z = _arc_point(s * math.pi * radius / 2, t / 2, top, spec)
        assert (x, z) == pytest.approx((-s * 375, 50))
        assert y == pytest.approx(
            gy - t / 2 + maria - math.sqrt(maria**2 - x**2) + 0.055
        )
    plan["roads"] = plan["roads"] + [
        dict(
            id="link",
            grade="branch",
            width_m=5,
            points_m=[[160, 27.282], [165, 27.282], [198, 29]],
        )
    ]
    parts = dict(roads(spec, plan))
    assert len(parts["ST_link"].faces) > 0
    assert parts["SM_MarketFloor"].verts
    assert all(len(m.faces) == len(m.uv) for m in parts.values())
