"""西翼步行离线回归。读取规格并在测试目录生成独立步行包，不需要场景文件。"""

from math import dist, hypot, pi
import json
import pytest

from aotgen.walk.route import steps
from layout.generate import read_inputs, roads_for
from west import trade
from west.walk import guide, package, route


@pytest.fixture
def inputs():
    spec, cfg = read_inputs()
    plan = dict(
        roads=[*spec["streets"]["roads"], *roads_for(cfg)],
        lots=[dict(building_id="H001")],
    )
    houses = {"H001": [[(-80, 5), (-79, 5), (-79, 10), (-80, 10)]]}
    props = [[(-80, 1), (-79, 1), (-79, 4), (-80, 4)]]
    return plan, houses, props


@pytest.fixture
def data(inputs):
    return package.compose(*inputs, list(trade.footprints()))


def test_loop_is_continuous(data):
    path = data["path"]
    assert path[0] == path[-1] == route.START
    assert path.index(route.NORTH) < path.index(route.SOUTH)
    assert sum(dist(a, b) for a, b in zip(path, path[1:])) == pytest.approx(
        1365.55, abs=0.03
    )
    arc = route.ARC_LINK[1:-1]
    for x, y in arc:
        assert hypot(x, y - route.CENTER) == pytest.approx(
            route.ARC_RADIUS, abs=0.000001
        )
    assert path[path.index(route.WHEAT) : path.index(route.BREWERS) + 1] == list(
        route.ARC_LINK
    )
    assert data["input_trade_polygons"] >= 4
    assert len(data["blockers"]) >= 8


def test_turns_and_trips(data):
    for path, transitions in [
        (data["path"], 32),
        (data["path"][::-1], 32),
        (route.turn_path(), 6),
    ]:
        nav = route.viewer(data)
        eyes = nav.place(*path[0])
        crossed = []
        for point, _, _ in steps(path):
            cell = nav.cells.center
            eyes = nav.advance(eyes, point[0] - eyes[0], point[1] - eyes[1])
            assert dist(eyes[:2], point) < 0.0001
            if nav.cells.center != cell:
                crossed.append((cell, nav.cells.center))
            assert len(nav.cells.active) <= 9
        assert len(crossed) == transitions
    assert len({c for _, c in crossed}) == 4
    assert sum(a[0] != b[0] and a[1] != b[1] for a, b in crossed) == 4


def test_tour_and_angles(data):
    nav = route.viewer(data)
    tour = guide.Tour(nav, data["path"])
    assert tour.heading() == 0
    with pytest.raises(ValueError):
        tour.advance(-0.1)
    for _ in range(3300):
        if tour.complete:
            break
        assert -pi <= tour.heading() <= pi
        tour.advance(0.45)
    assert tour.complete
    assert tour.eyes[:2] == pytest.approx(route.START, abs=0.00001)
    assert guide.turn(pi - 0.01, -pi + 0.01, 1) == pytest.approx(pi + 0.01)
    assert guide.turn(0, pi, 0.01) == pytest.approx(0.032)


def test_gates_and_arc_have_edges(data):
    nav = route.viewer(data)
    for xy in (route.SOUTH, route.NORTH):
        for sign in (-1, 1):
            eye = nav.advance(nav.place(*xy), sign * 10, 0)
            assert 4.15 <= eye[0] * sign <= 4.30
    x, y = route.ARC_LINK[7]
    eye = nav.advance(nav.place(x, y), -10, 0)
    assert 1 < x - eye[0] < 2
    assert nav.place(x - 5, y) is None


def test_tour_cannot_bypass_blocker(data):
    data["blockers"].append([(-2, -161), (2, -161), (2, -160), (-2, -160)])
    nav = route.viewer(data)
    tour = guide.Tour(nav, data["path"])
    with pytest.raises(ValueError, match="受阻"):
        tour.advance(12)
    assert nav.place(0, -160.5) is None
    with pytest.raises(ValueError, match="起点"):
        guide.Tour(nav, [(0, -160.5), (0, -170)])
    with pytest.raises(ValueError, match="节点"):
        guide.Tour(nav, [route.START] * 2)


def test_bad_plan(inputs):
    plan, houses, props = inputs
    stalls = list(trade.footprints())
    with pytest.raises(ValueError, match="房屋"):
        package.compose(plan, {}, props, stalls)
    with pytest.raises(ValueError, match="陈设"):
        package.compose(plan, houses, props, [])
    street = next(row for row in plan["roads"] if row["id"] == "willow")
    street["points_m"][0] = (-1, -137)
    with pytest.raises(ValueError, match="街段"):
        route.paths(plan)


def test_portable_package(inputs, tmp_path):
    for name, value in zip(("plan", "house_colliders", "street_blockers"), inputs):
        (tmp_path / (name + ".json")).write_text(json.dumps(value), encoding="utf8")
    package.assemble(tmp_path)
    walk = tmp_path / "walk"
    assert all(
        (walk / f).is_file()
        for f in (*package.FILES, "navigation.py", "street_height.py")
    )
    assert all((tmp_path / f).is_file() for f in ("Start-Walk.cmd", "Start-Detail.cmd"))
    data = route.load(walk)
    nav = route.viewer(data)
    assert list(route.VIEWS) == [
        "south",
        "haul",
        "wheel",
        "dye",
        "yard",
        "homes",
        "inner",
    ]
    for key in route.VIEWS:
        eye, aim = route.pose(data, key)
        assert nav.place(*eye[:2]) == eye
        assert hypot(*aim) == pytest.approx(1)
    data["blockers"].append([(-1, -171), (1, -171), (1, -169), (-1, -169)])
    (walk / "west.json").write_text(json.dumps(data), encoding="utf8")
    with pytest.raises(ValueError, match="预设点"):
        route.load(walk)
    data["path"].pop()
    (walk / "west.json").write_text(json.dumps(data), encoding="utf8")
    with pytest.raises(ValueError, match="导航"):
        route.load(walk)


@pytest.mark.parametrize("point", ["haul", "wheel", "dye", "yard"])
def test_tour_look_at(data, point):
    eyes, aim = route.pose(data, point)
    sights = (route.VIEWS[point][1:],)
    from math import sin, cos

    yaw, pitch = guide.observe(eyes, 0, sights)
    assert (sin(yaw) * cos(pitch), cos(yaw) * cos(pitch), sin(pitch)) == pytest.approx(
        aim
    )
    assert guide.observe((0, -137, 1.65), 0.32, sights) == (0.32, guide.REST_PITCH)
    assert guide.observe(
        (eyes[0] - guide.LOOK_RADIUS_M, eyes[1], eyes[2]), 0, sights
    ) == pytest.approx((0, guide.REST_PITCH))
