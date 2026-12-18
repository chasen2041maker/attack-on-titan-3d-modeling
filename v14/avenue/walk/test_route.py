"""路线、碰撞和便携数据的正反例。"""

import json
from math import dist, hypot
from pathlib import Path
import pytest
from aotgen.walk.route import steps
from . import route, package


def _plan():
    zone = Path(__file__).resolve().parents[3] / "v13/spec/districts/shiganshina"
    roads = json.loads((zone / "streets.json").read_text(encoding="utf8"))["roads"]
    for name, pts in (
        ("gate_south", [[0, -40], [0, -190.718]]),
        ("gate_north", [[0, 160], [0, 184.282]]),
    ):
        roads.append(dict(id=name, width_m=10, grade="main", points_m=pts))
    return dict(lots=[dict(building_id="H001")], roads=roads)


@pytest.fixture
def packed(tmp_path):
    (tmp_path / "plan.json").write_text(json.dumps(_plan()), encoding="utf8")
    (tmp_path / "house_colliders.json").write_text(
        json.dumps(dict(H001=[[[7, 15], [7, 17], [15, 17], [15, 15]]])), encoding="utf8"
    )
    (tmp_path / "street_blockers.json").write_text(
        json.dumps([[[3, 0], [4, 0], [4, -1], [3, -1]]]), encoding="utf8"
    )
    package.assemble(tmp_path)
    return tmp_path / "walk"


def test_views(packed):
    data = route.load(packed)
    assert (packed.parent / "Start-Walk.cmd").is_file()
    assert data["input_buildings"] == 1
    assert data["input_street_polygons"] == 1
    for key in route.VIEWS:
        eye, direction = route.pose(data, key)
        assert hypot(*direction) == pytest.approx(1)
        if key in route.LOOKOUTS:
            assert eye[2] > 50
            assert route.viewer(data).place(*eye[:2]) is None
        else:
            assert eye[2] == 1.65


def test_turns_and_walls(packed):
    data = route.load(packed)
    nav = route.viewer(data)
    assert nav.place(3.5, -0.5) is None
    assert nav.place(4.95, route.SOUTH) is None
    assert nav.place(0, route.NORTH + 0.1) is None
    seat = nav.place(0, -0.5)
    assert 2.60 < nav.advance(seat, 5, 0)[0] < 2.8
    assert nav.place(4.2, 0.5)
    assert nav.place(0, route.SOUTH)[2] == 1.65
    assert nav.place(0, route.NORTH)[2] == 1.65


def test_forward_and_reverse(packed):
    data = route.load(packed)
    nav = route.viewer(data)
    for path in (data["path"], data["path"][::-1]):
        eye = nav.place(*path[0])
        seen = set()
        for target, _, _ in steps(path):
            eye = nav.advance(eye, target[0] - eye[0], target[1] - eye[1])
            assert dist(target, eye[:2]) < 0.00001
            seen.add(nav.cells.center)
        assert len(seen) == 9
        assert eye[:2] == pytest.approx(path[-1])
    assert nav.cells.loads and nav.cells.evictions


def test_reject_gaps():
    for field, value in (
        ("width_m", 8),
        ("points_m", [[0, 144], [0, 184.282]]),
        ("points_m", [[0, 160], [0, 181]]),
        ("points_m", [[0, 160], [0, 165], [0, 163], [0, 184.282]]),
    ):
        plan = _plan()
        plan["roads"][-1][field] = value
        with pytest.raises(ValueError):
            route.paths(plan)


def test_branch_margin():
    center = (-4.22, 76.30)
    tree = [
        [center[0] + dx, center[1] + dy]
        for dx, dy in ((1, 1), (-1, 1), (-1, -1), (1, -1))
    ]
    cart = [[1, 1], [1, 2], [3, 2]]
    expanded, preserved = package._branches([tree, cart])
    assert expanded[0] == pytest.approx((center[0] + 1.20, center[1] + 1.20))
    assert preserved == cart


def test_missing_props(packed):
    details = packed.parent / "street_blockers.json"
    details.write_text("[]", encoding="utf8")
    with pytest.raises(ValueError, match="陈设"):
        package.assemble(packed.parent)


def test_reject_bad_package(packed):
    data = route.load(packed)
    data["blockers"] = []
    (packed / "avenue.json").write_text(json.dumps(data), encoding="utf8")
    with pytest.raises(ValueError, match="不完整"):
        route.load(packed)
    (packed.parent / "house_colliders.json").write_text("{}", encoding="utf8")
    with pytest.raises(ValueError, match="索引"):
        package.assemble(packed.parent)
