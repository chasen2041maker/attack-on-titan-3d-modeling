"""使用西集街实际规格生成十户，逐段试走并核对门洞、台阶、手动碰撞和停靠。"""

import json
from math import dist, hypot
import pytest

from aotgen.layout import plots
from aotgen.walk.route import steps
from layout.generate import _design, build, read_inputs
from west.homes import prepare
from inside import rooms
from inside.walk import package, route, guide


@pytest.fixture(scope="module")
def inputs():
    spec, cfg = read_inputs()
    lots = plots.generate(spec, cfg["seed"])
    for lot in lots:
        _design(lot)
    plan = build(spec, cfg, lots, "compact")
    placed, _ = prepare(plan)
    houses = {key: [outline["body_m"]] for key, outline in plan["outlines"].items()}
    details = [[(-190, 122), (-189, 122), (-189, 123), (-190, 123)]]
    return plan, houses, details, rooms.plan(placed)


@pytest.fixture(scope="module")
def data(inputs):
    return package.compose(*inputs)


def test_crossing(data):
    path = data["path"]
    assert path[0] == path[-1]
    assert sum(dist(a, b) for a, b in zip(path, path[1:])) == pytest.approx(
        827.84, abs=0.1
    )
    for segment, expected in [(path, 22), (path[::-1], 22), (route.turn_path(), 6)]:
        nav = route.viewer(data)
        eye = nav.place(*segment[0])
        changes = 0
        for point, _, _ in steps(segment):
            previous = nav.cells.center
            eye = nav.advance(eye, point[0] - eye[0], point[1] - eye[1])
            assert dist(point, eye[:2]) < 0.0001
            changes += nav.cells.center != previous
        assert changes == expected


def test_visits_and_return(data):
    nav = route.viewer(data)
    true = guide.Visit(nav, data)
    yaw, pitch = 0, 0
    stops = []
    for _ in range(5700):
        if true.complete:
            break
        yaw, pitch = true.aim(yaw, pitch, 0.08)
        true.tick(0.08, 2.45)
        if true.look and true.look not in stops:
            assert true.eyes == pytest.approx(route.pose(data, true.look)[0])
            stops.append(true.look)
    assert true.complete
    assert true.eyes == pytest.approx(route.start(data)[0])
    assert sorted(stops) == sorted(route.VIEWS)
    with pytest.raises(ValueError):
        true.tick(1, -2)


def test_thresholds(data):
    nav = route.viewer(data)
    for key, building in route.VIEWS.items():
        room = data["rooms"][building]
        eye, aim = route.pose(data, key)
        assert nav.place(*eye[:2]) == pytest.approx(eye)
        assert hypot(*aim) == pytest.approx(1)
        for area in ("step", "threshold"):
            midpoint = [sum(p[i] for p in room[area]) / 4 for i in range(2)]
            height = room["step_z"] if area == "step" else room["floor_z"]
            assert nav.place(*midpoint)[2] == pytest.approx(height + route.EYE_M)
        for polygon in room["furniture"] + room["walls"]:
            center = [sum(p[i] for p in polygon) / len(polygon) for i in range(2)]
            assert nav.place(*center) is None


def test_archived_data(inputs, tmp_path):
    for name, obj in zip(package.DATA, inputs):
        (tmp_path / name).write_text(json.dumps(obj), encoding="utf8")
    package.assemble(tmp_path)
    archive = tmp_path / "walk"
    data = route.load(archive)
    assert len(data["stops"]) == 10
    assert all(
        (archive / name).is_file()
        for name in (
            *package.ARCHIVE,
            "tour.py",
            "navigation.py",
            "street_height.py",
            "start.py",
        )
    )
    data["path"].pop()
    (archive / "inside.json").write_text(json.dumps(data), encoding="utf8")
    with pytest.raises(ValueError):
        route.load(archive)


def test_rejected_inputs(inputs):
    plan, houses, details, rooms = inputs
    with pytest.raises(ValueError):
        package.compose(plan, houses, details, {})
    with pytest.raises(ValueError):
        package.compose(plan, {}, details, rooms)
    with pytest.raises(ValueError):
        route._rectangle([(1, 0)] * 4)
