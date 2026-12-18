"""在真实 966 栋规划上验证按格合并、回折滞回、透明度无关的实体切换和清单。"""

from copy import deepcopy
from collections import Counter
from math import floor

import pytest

from aotgen.core.sectors import label, origin
from aotgen.layout import plots
from layout.generate import read_inputs, _design, build
from inside import rooms
from west import homes
from west.walk.route import paths, turn_path
from city.levels import assembly, switch


class Node(dict):
    hide_viewport = False
    hidden = False

    def hide_get(self, *, view_layer):
        assert view_layer is not None
        return self.hidden

    def hide_set(self, value, *, view_layer):
        assert view_layer is not None
        self.hidden = value


class Scene(dict):
    def __init__(self, groups, fixed, fine, grid):
        super().__init__(city_origin=grid["bounds_m"][0], city_size=grid["cell_size_m"])
        self.objects = []
        ids = []
        for p, rows in groups.items():
            members = [lot["building_id"] for lot, _ in rows]
            ids.extend(members)
            for tag in ("M", "L", "H") if p in fine else ("M", "L"):
                obj = Node()
                assembly._tag(obj, p, members, label(p), tag)
                self.objects.append(obj)
        for key, (p, _, _) in fixed.items():
            ids.append(key)
            obj = Node()
            assembly._tag(obj, p, [key], key, "M")
            self.objects.append(obj)
        self["city_houses"] = " ".join(ids)
        self["building_count"] = len(ids)


@pytest.fixture(scope="module")
def compact():
    spec, cfg = read_inputs()
    lots = plots.generate(spec, cfg["seed"])
    for lot in lots:
        _design(lot)
    district = build(spec, cfg, lots, "compact")
    ready, _ = homes.prepare(district)
    fixed = rooms.plan(ready)
    grid = spec["sample_block"]
    groups = assembly.partitions(ready, fixed, grid)
    return district, ready, fixed, grid, groups


@pytest.fixture
def control(compact):
    *_, grid, parts = compact
    scene = Scene(*parts, grid)
    return scene, switch.Controller(scene, object())


def _visible(scene):
    counts = Counter(
        key for o in scene.objects if not o.hidden for key in o["city_ids"].split()
    )
    assert counts == Counter(scene["city_houses"].split())


def test_partitions_and_rejection(compact):
    _, lots, rooms, grid, (groups, fixed, high) = compact
    assert len(groups) == 84
    assert len(fixed) == 10 and set(fixed) == set(rooms)
    assert set(groups) >= high and (0, 0) in high and (2, 1) in high
    assert sum(len(groups[p]) for p in high) <= assembly.MAX_HIGH_BUILDINGS
    assert sum(map(len, groups.values())) + len(fixed) == 966
    for pair, rows in groups.items():
        x, y, _ = origin(pair, grid)
        for lot, nxt in rows:
            a, b, _ = lot["front_center_m"]
            assert x <= a < x + 50 and y <= b < y + 50
            if not lot["end_right"]:
                assert nxt["row_id"] == lot["row_id"]
    with pytest.raises(ValueError, match="重复"):
        assembly.partitions(lots + lots[:1], rooms, grid)
    with pytest.raises(ValueError, match="室内"):
        assembly.partitions(lots[:1], rooms, grid)


@pytest.mark.parametrize("tier", [0, 1, 2])
def test_merged_matches_original(compact, tier):
    district, _, fixed, _, (groups, _, _) = compact

    class District:
        plan = district

        @staticmethod
        def building(lot, lod, nxt):
            return rooms.house(lot, lod, nxt, fixed)

    rows = groups[0, 0][:2]
    combined, ranges = assembly.combine(District(), rows, "Test", tier)
    offset = 0
    for lot, nxt in rows:
        original = District.building(lot, tier, nxt)[0]
        start, end = ranges[lot["building_id"]]
        assert start == offset
        assert combined.keys[start:end] == original.keys
        assert combined.uv[start:end] == original.uv
        for i, j in zip(combined.faces[start:end], original.faces, strict=True):
            assert [combined.verts[a] for a in i] == [original.verts[b] for b in j]
        offset = end
    assert offset == len(combined.faces)


def test_full_route_and_all_medium(compact, control):
    district, _, fixed, grid, _ = compact
    scene, ctrl = control
    path = paths(district)
    ox, oy = grid["bounds_m"][0]
    for a, b in zip(path, path[1:]):
        forward = b[0] - a[0], b[1] - a[1]
        for step in range(4):
            x, y = a[0] + step * forward[0] / 4, a[1] + step * forward[1] / 4
            row = ctrl.update((x, y), forward)
            assert (
                row["visible"] == 966 and not row["duplicates"] and not row["missing"]
            )
            i, j = floor((x - ox) / 50), floor((y - oy) / 50)
            for g in ctrl.groups.values():
                if g.key in fixed:
                    assert g.tier == "M"
                if max(abs(i - g.xy[0]), abs(j - g.xy[1])) <= 1:
                    assert g.tier != "L"
            if row["swaps"]:
                _visible(scene)
    ref = ctrl.update((0, -16), (0, 1), all_medium=True)
    assert ref["level_counts"] == {"H": 0, "M": 966, "L": 0}
    _visible(scene)


def test_prefetch_and_hysteresis(control, monkeypatch):
    scene, ctrl = control
    clock = [0.0]
    monkeypatch.setattr(switch, "perf_counter", lambda: clock[0])
    high = ctrl.update((0, -16), (0, 1), moving=False)
    assert high["level_counts"]["H"] > 0 and high["prefetch"] > 0
    clock[0] += 0.1
    assert ctrl.update((1, -15), (0, 1))["level_counts"]["H"] > 0
    clock[0] += 1
    assert not ctrl.update((1, -15), (0, 1))["level_counts"]["H"]
    assert (
        ctrl.update((130, 27.282), (-11, 37.718), moving=False)["level_counts"]["H"] > 0
    )
    _visible(scene)
    samples = []
    for i, p in enumerate(turn_path() * 3):
        clock[0] += 0.12
        row = ctrl.update(p, (1 if i % 2 else -1, 1))
        samples.append(row["swaps"])
        _visible(scene)
    assert max(samples[1:]) == 0


def test_fault_detection(control):
    scene, ctrl = control
    ctrl.update((0, 0), (1, 1))
    next(o for o in scene.objects if not o.hidden).hidden = True
    with pytest.raises(ValueError, match="可见性"):
        ctrl.audit()
    altered = deepcopy(scene)
    altered.objects[0]["city_ids"] = "Invalid"
    with pytest.raises(ValueError, match="楼号"):
        switch.Controller(altered, object())
    with pytest.raises(ValueError, match="非有限"):
        ctrl.update((float("nan"), 0), (0, 1))


def test_group_report_and_fixed_house(compact):
    district, _, rooms_by_id, grid, (groups, fixed, fine) = compact
    objects = {}

    class District:
        spec = {"sample_block": grid}
        plan = district

        @staticmethod
        def building(lot, lod, nxt):
            return rooms.house(lot, lod, nxt, rooms_by_id)

        @staticmethod
        def mesh(group, key, model, point):
            node = Node(group=group, origin=point, faces=len(model.faces))
            node.name = key
            objects[key] = node
            return node

    report = dict(cells={}, fixed={}, buildings={})
    pair = (0, 0)
    selected = groups[pair][:2]
    assembly._cell_meshes(District(), pair, selected, fine, report)
    cell = report["cells"][label(pair)]
    for tag, record in cell["levels"].items():
        obj = objects[record["object"]]
        assert obj["city_lod"] == tag
        assert obj["city_ids"].split() == cell["ids"]
        assert obj["faces"] == record["faces"] == record["ranges"][cell["ids"][-1]][1]
        assert obj["origin"] == origin(pair, grid)
        assert obj.hide_render == (tag != "M")
        for key in cell["ids"]:
            assert report["buildings"][key]["levels"][tag] == obj.name
    key = next(iter(fixed))
    inventory = {key: {"digest": "sample"}}
    assembly._fixed(District(), {key: fixed[key]}, inventory, report)
    obj = objects[report["fixed"][key]]
    assert obj["building_id"] == obj["city_ids"] == key
    assert obj["origin"] == fixed[key][1]["front_center_m"]
    assert report["buildings"][key]["fixed"]
    assert not obj.hide_render
