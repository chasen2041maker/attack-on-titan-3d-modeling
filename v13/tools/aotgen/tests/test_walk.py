"""M2 步行与空间索引。离线读取规格并运行真实移动逻辑。"""

import importlib
import json
import math
from pathlib import Path

import pytest

from aotgen.layout.waterfront_height import waterblockers, wharf, WHARF_Z
from aotgen.walk import export_runtime, route
from aotgen.walk.navigation import EYE_M, MAX_STEP_M, Navigation, RADIUS_M


SPEC = Path(__file__).resolve().parents[3] / "spec"
DISTRICT = SPEC / "districts/shiganshina"


def _json(path):
    return json.loads(path.read_text(encoding="utf8"))


@pytest.fixture
def data():
    block = _json(DISTRICT / "sample_block.json")
    result = dict(
        sample_block=block,
        district=_json(DISTRICT / "district.json"),
        bounds_m=block["bounds_m"],
        cell_size_m=block["cell_size_m"],
        roads=_json(DISTRICT / "streets.json")["roads"],
        shots={s["id"]: s for s in _json(SPEC / "cameras/golden.json")["golden"]},
    )
    result["blockers"] = waterblockers(result)
    return result


@pytest.fixture
def doorway(data):
    data["blockers"] = [
        [(9.95, 1), (10.05, 1), (10.05, 5), (9.95, 5)],
        [(5, 9), (5, 12), (16, 12), (16, 9)],
    ]
    return Navigation(data, lambda x, y: 0.0)


def test_clearance_both_directions(doorway):
    assert doorway.place(10, 4) is None
    for start, dx, stop in ((7, 10, 9.95 - RADIUS_M), (16, -15, 10.05 + RADIUS_M)):
        eyes = doorway.place(start, 3)
        end = doorway.advance(eyes, dx, 0)
        assert end[0] == pytest.approx(stop, abs=0.11)
    assert doorway.place(10.3, 5) is not None
    assert doorway.place(10.15, 5.1) is None
    assert doorway.place(1, 1) == (1, 1, EYE_M)
    assert doorway.place(15, 10) is None
    eyes = doorway.place(7, 1)
    end = doorway.advance(eyes, 4, 3)
    assert end[0] < 9.95 - RADIUS_M and end[1] == pytest.approx(4)


def test_cell_transfer_and_reuse(doorway):
    index = doorway.cells
    eyes = doorway.place(3, 3)
    assert index.key(10, 10) == (1, 1)
    assert index.key(160, 160) == (3, 3)
    assert index.loads == 4
    assert (1, 0) in index.active
    near = index.active[1, 0]
    eyes = doorway.advance(eyes, 30, -10)
    assert index.loads == 6
    assert index.active[1, 0] is near
    assert doorway.advance(eyes, 101, 0)[0] == pytest.approx(134)
    assert index.loads == 8
    assert index.evictions == 4
    assert (1, 0) not in index.active
    assert doorway.place(160, 40) is None
    assert doorway.place(-40, 40) is None


@pytest.mark.parametrize("height", [None, -2.0, 2.0, MAX_STEP_M + 1e-4])
def test_unreachable_surface(data, height):
    nav = Navigation(data, lambda x, y: 0 if x < 0 else height)
    start = nav.place(-1, 2)
    assert nav.advance(start, 0, 0) == start
    assert nav.advance(start, 3, 0)[0] < 0


def test_bridge_and_quay(data):
    nav = route.viewer(data)
    bridge = data["sample_block"]["bridge"]
    cx, cy = bridge["center_m"]
    assert nav.place(cx, cy)[2] == pytest.approx(bridge["deck_z_m"] + EYE_M)
    assert nav.place(cx, cy + 7) is None
    bank, start, end, stairs = wharf(data)
    first, last = [sum(span) / 2 for span in stairs]
    eyes = nav.place(bank - 1, first)
    deck = nav.advance(eyes, 4, 0)
    assert deck[:2] == pytest.approx((bank + 3, first))
    assert deck[2] == pytest.approx(WHARF_Z + EYE_M)
    deck = nav.advance(deck, 0, last - first)
    assert deck[1] == pytest.approx(last)
    assert nav.advance(deck, -4, 0)[0] == pytest.approx(bank - 1)
    assert start < first < last < end


def test_walk_route_crossings(data):
    walk = route.viewer(data)
    starts = route.check_starts(data)
    nodes = route.route(data)
    eyes = starts["G1"]
    crossed = []
    for target, forward, length in route.steps(nodes):
        assert 0 < length <= route.MAX_INTERVAL_M
        assert math.hypot(*forward) == pytest.approx(1.0)
        old = walk.cells.key(*eyes[:2])
        after = walk.advance(eyes, target[0] - eyes[0], target[1] - eyes[1])
        assert after[:2] == pytest.approx(target)
        assert abs(after[2] - eyes[2]) <= MAX_STEP_M
        if old != walk.cells.center:
            crossed.append((old, walk.cells.center))
        eyes = after
    assert eyes == pytest.approx(starts["G1"])
    assert len(crossed) == 12
    assert len(set(crossed)) == len(crossed)
    assert all((j, i) in crossed for i, j in crossed)


def test_runtime_relocation(data, tmp_path, monkeypatch):
    with pytest.raises(ValueError):
        export_runtime(tmp_path)
    (tmp_path / "navigation.json").write_text(json.dumps(data), encoding="utf8")
    export_runtime(tmp_path)
    monkeypatch.syspath_prepend(str(tmp_path))
    portable = importlib.import_module("walk.route")
    assert portable.check_starts(portable.load_data(tmp_path)) == route.check_starts(
        data
    )


def test_nav_validation(data, tmp_path):
    data["cell_size_m"] *= 2
    path = tmp_path / "navigation.json"
    path.write_text(json.dumps(data), encoding="utf8")
    with pytest.raises(ValueError):
        route.load_data(tmp_path)
    data["blockers"] = []
    path.write_text(json.dumps(data), encoding="utf8")
    with pytest.raises(ValueError):
        route.load_data(tmp_path)
    with pytest.raises(ValueError):
        next(route.steps([(0, 0), (0, 0)]))
    data["blockers"] = [[(1, 1)]]
    with pytest.raises(ValueError):
        route.viewer(data)
    data["shots"]["G1"]["target_m"] = data["shots"]["G1"]["position_m"]
    with pytest.raises(ValueError):
        route.pose(data, "G1")
