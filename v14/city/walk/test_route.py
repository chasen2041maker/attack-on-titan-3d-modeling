"""从地块和道路规格生成统一步行带，不需要现成模型。"""

from math import dist, hypot
import json
from pathlib import Path
import pytest

from aotgen.layout import plots
from aotgen.walk.route import steps
from layout.generate import _design, build, read_inputs
from west.homes import prepare
from inside import rooms
from inside.walk import guide
from city.walk import cases, route, package


@pytest.fixture(scope="module")
def inputs():
    spec, cfg = read_inputs()
    lots = plots.generate(spec, cfg["seed"])
    for lot in lots:
        _design(lot)
    plan = build(spec, cfg, lots, "compact")
    placed, _ = prepare(plan)
    houses = {key: [row["body_m"]] for key, row in plan["outlines"].items()}
    details = [[(-190, 122), (-189, 122), (-189, 123), (-190, 123)]]
    locs = [
        [0, -16, 1.65],
        [130, 27.282, 3.95],
        [37, 51, 1.65],
        [54, 91, 1.65],
        [30, -14, 15],
        [60, -370, 120],
    ]
    shots = {
        f"G{i}": dict(position_m=eye, target_m=[0, 182, 6], lens_mm=35)
        for i, eye in enumerate(locs, 1)
    }
    m4 = dict(
        shots=shots, roads=spec["streets"]["roads"], sample_block=spec["sample_block"]
    )
    return plan, houses, details, rooms.plan(placed), m4


@pytest.fixture(scope="module")
def data(inputs):
    return package.compose(*inputs)


def _walk(data, path):
    nav = route.viewer(data)
    eye = nav.place(*path[0])
    crossings = []
    for point, _, _ in steps(path):
        old = nav.cells.center
        eye = nav.advance(eye, point[0] - eye[0], point[1] - eye[1])
        assert dist(eye[:2], point) < 0.00001
        assert len(nav.cells.active) <= 9
        if old != nav.cells.center:
            crossings.append((old, nav.cells.center))
    return crossings


def test_segments(data):
    lengths = {
        "m4": 651.7893,
        "gates": 398.0553,
        "quay": 401.7999,
        "west": 1365.5476,
        "inside": 827.8439,
    }
    expected = {
        "m4": 12,
        "gates": 8,
        "quay": 10,
        "west": 32,
        "inside": 22,
        "turns": 6,
        "bridge_turns": 6,
    }
    for name, path in data["routes"].items():
        if name in lengths:
            assert sum(dist(a, b) for a, b in zip(path, path[1:])) == pytest.approx(
                lengths[name], abs=0.01
            )
        assert len(_walk(data, path)) == expected[name]
        if name in route.TRIPS:
            assert len(_walk(data, path[::-1])) == expected[name]
    assert len(list(cases.trials(data))) == 12


def test_repeated_crossings(data):
    rows = dict(cases.trials(data, True))
    assert rows["outbound"] == rows["return"][::-1] == rows["repeat"]
    for key in ("outbound", "return", "repeat"):
        changes = _walk(data, rows[key])
        assert sum(a[0] != b[0] for a, b in changes) == 3
    short = dict(cases.trials(data, segments=["west"]))
    assert short["west"] == short["west_return"][::-1]
    with pytest.raises(ValueError):
        list(cases.trials(data, segments=["unknown"]))


def test_unified_bridge_and_canal(data):
    nav = route.viewer(data)
    assert nav.floor(130, 27.282) == pytest.approx(2.30)
    assert nav.place(146.27, 24.482) is None
    assert nav.place(104, 29.7) is None
    assert nav.place(130, 75) is None
    assert nav.place(141.34, 87)[2] == pytest.approx(0.69)
    assert nav.place(-140, 110)


def test_bookmarks_and_routes(data):
    assert len(route.VIEWS) == 22
    assert {route.group(k) for k in route.VIEWS} == set(route.TRIPS)
    for key in route.VIEWS:
        eye, aim = route.pose(data, key)
        assert hypot(*aim) == pytest.approx(1)
        assert route.lens(data, key) > 0
        if key not in route.AERIAL:
            assert route.viewer(data).place(*eye[:2]) == pytest.approx(eye, abs=0.02)
    for trip in route.TRIPS:
        journey = route.trip(data, trip)
        assert journey["path"][0] == journey["path"][-1]
        assert len(journey["stops"]) == (10 if trip == "inside" else 0)
        tour = guide.Visit(route.viewer(data), journey)
        for _ in range(3800):
            if tour.complete:
                break
            tour.tick(0.08, 5)
        assert tour.complete


def test_archive(inputs, tmp_path):
    for name, item in zip((*package.indoor.DATA, "navigation.json"), inputs):
        (tmp_path / name).write_text(json.dumps(item), encoding="utf8")
    package.assemble(tmp_path)
    directory = Path(tmp_path) / "walk"
    for name in (
        "tour",
        "interior",
        "western",
        "quayside",
        "switch",
        "controls",
        "navigation",
        "street_height",
        "waterfront_height",
    ):
        assert (directory / (name + ".py")).is_file()
    data = route.load(directory)
    data["routes"].pop("gates")
    (directory / "city.json").write_text(json.dumps(data), encoding="utf8")
    with pytest.raises(ValueError):
        route.load(directory)


def test_smoke_and_integrity(data):
    from city.walk import verify

    paths = dict(cases.trials(data, smoke=True))
    report = dict(smoke=True, routes=paths, interval_m=0.2, walk={})
    tiers = {"L": 894, "M": 72, "H": 0}
    for name, path in paths.items():
        cells = _walk(data, path)
        frames = list(steps(path))
        crossed = [
            dict(
                from_cell=a,
                to_cell=b,
                previous_levels=tiers,
                levels=dict(visible=966, missing=0, duplicates=0, level_counts=tiers),
                frame=i,
                ms=1,
                sha256="1" * 64,
            )
            for i, (a, b) in enumerate(cells)
        ]
        report["walk"][name] = dict(
            distance_m=sum(row[2] for row in frames),
            frames_ms=[1] * len(frames),
            crossings=crossed,
            changes=crossed[:1],
        )
    verify._pass(data, report)
    first = report["walk"]["outbound"]["crossings"][0]
    first["levels"]["missing"] = 1
    with pytest.raises(ValueError, match="楼号"):
        verify._pass(data, report)
    first["levels"]["missing"] = 0
    report["walk"]["return"]["frames_ms"].pop()
    with pytest.raises(ValueError, match="帧数"):
        verify._pass(data, report)
