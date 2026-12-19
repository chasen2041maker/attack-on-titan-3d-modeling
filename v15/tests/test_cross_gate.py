"""用一条真实米制路拱和两片稀疏斜坡复核城内外导航，按交付环境的名称装载接口。"""

from hashlib import sha256
import importlib.util
import json
from math import nan
from pathlib import Path
import sys
from types import ModuleType, SimpleNamespace

import pytest

from aotgen.walk import navigation
from city.walk import route as base_route
import probe_route
from reach import ground


@pytest.fixture
def route(monkeypatch):
    # 便携包将这两份文件重命名。直接挂接真实模块，避免依赖已有交付物。
    package = ModuleType("walk")
    package.__path__ = []
    package.navigation = navigation
    package.base_route = base_route
    package.ground = ground
    monkeypatch.setitem(sys.modules, "walk", package)
    for dependency in ("base_route", "navigation", "ground"):
        monkeypatch.setitem(
            sys.modules, "walk." + dependency, getattr(package, dependency)
        )
    spec = importlib.util.spec_from_file_location(
        "walk.route", Path(ground.__file__).with_name("route.py")
    )
    module = importlib.util.module_from_spec(spec)
    monkeypatch.setitem(sys.modules, "walk.route", module)
    package.route = module
    spec.loader.exec_module(module)
    monkeypatch.setattr(sys, "path", list(sys.path))
    return module


def _road():
    block = dict(cell_size_m=50, bounds_m=[[-100, -250], [100, 250]])
    path = [[0, 196], [0, -202]]
    index = base_route.index([dict(width_m=10, points_m=path)], block)
    inside = dict(
        rooms={}, street_m=[[0, 0], [1, 0]], street_width_m=10, path=path, stops={}
    )
    city = dict(
        **block,
        sample_block=block,
        road_grid=index,
        inside=inside,
        quay={},
        blockers=[[[-22, 20], [-21, 20], [-21, 21], [-22, 21]]],
        routes={key: path for key in base_route.PASSES},
    )
    center = base_route.viewer(city).place(0, 0)
    city["shots"] = {"G1": dict(eye_m=center, target_m=[0, 10, 3], lens=35)}
    return city


def _slope(start, end):
    # 外门起点与门槛平接，向外每 10 米升高 1 米。
    def row(y):
        z = -0.012 + abs(y - start) / 10
        return [(-500, y, z), (400, y, z)]

    lower, upper = sorted((start, end))
    return SimpleNamespace(verts=row(lower) + row(upper), faces=[(0, 1, 3), (0, 3, 2)])


@pytest.fixture
def parcel(route, monkeypatch, tmp_path):
    # 样品只需要一个城内落脚点。实际碰撞器、路拱和书签解析仍来自交付代码。
    monkeypatch.setattr(base_route, "OUTDOOR", ("G1",))
    monkeypatch.setattr(base_route, "ROOMS", ())
    monkeypatch.setattr(route, "VIEWS", ("G1", "G5", "G6", *route.FIELDS.values()))
    folder = tmp_path / "walk"
    folder.mkdir()
    (folder / "city.json").write_text(json.dumps(_road()), encoding="utf8")
    (folder / "relief.bin").write_bytes(
        ground.encode([_slope(201, 1210), _slope(-207, -1230)], walk=True)
    )
    eye = [0, 206, route.EYE_M + 0.488]
    field = dict(
        routes=dict(
            hill=[[0, 196], [0, 201], [0, 206]],
            mill=[[0, 196], [0, 201], [1, 207]],
            north_fields=[[0, 196], [0, 201], [0, 211]],
            south_fields=[[0, -202], [0, -207], [0, -217]],
        ),
        shots={
            name: dict(eye_m=eye, target_m=[0, 211, 3], lens=32)
            for name in route.FIELDS.values()
        },
        blockers=[[[2, 220], [3, 220], [3, 221], [2, 221]]],
    )
    (folder / "exterior.json").write_text(json.dumps(field), encoding="utf8")
    return folder


def test_bookmarks_and_guided_routes(parcel, route):
    data = route.load(parcel)
    assert route.group("Tree") == "hill"
    assert route.group("Farm") == "mill"
    assert route.group("inner") == "gates"
    assert route.group("wheel") == "west"
    assert route.lens(data, "Tree") == 32
    assert route.lens(data, "G1") == 35
    assert route.pose(data, "Tree")[0] == pytest.approx([0, 206, route.EYE_M + 0.488])
    assert route.trip(data, "hill") == dict(
        path=[[0, 196], [0, 201], [0, 206], [0, 201], [0, 196]], stops={}
    )
    assert route.trip(data, "gates")["path"] == [[0, 196], [0, -202], [0, 196]]
    assert route.trip(data, "inside")["rooms"] == {}
    assert len(data["routes"]["hill"]) == 3
    assert data["index_offset"] == [-9, -24]
    assert len(data["blockers"]) == 2
    viewer = route.viewer(data)
    assert viewer.place(2.5, 220.5) is None
    assert viewer.place(1.6, 220.5)


def test_thresholds_and_widening(parcel, route):
    nav = route.viewer(route.load(parcel))
    crest = nav.floor(0, 0)
    assert crest is not None
    for start, sign in ((196, 1), (-202, -1)):
        assert nav.floor(0, start) == pytest.approx(crest)
        sill = start + sign * 2.5
        assert nav.floor(4.149, sill) == pytest.approx(-0.012)
        assert nav.floor(4.15, sill) is None
        # 过门槛两米后路宽加 1.28 m。
        ramp = start + 7 * sign
        assert nav.floor(5.42, ramp) == pytest.approx(0.188, abs=1e-5)
        assert nav.floor(5.44, ramp) is None


def test_field_limit_and_blockers(parcel, route):
    nav = route.viewer(route.load(parcel))
    for y in (-1220, 1200):
        assert nav.floor(-479.9, y) is not None
        assert nav.floor(369.9, y) is not None
        assert nav.floor(-480, y) is None
        assert nav.floor(370, y) is None
    assert nav.floor(0, -1220.1) is None
    assert nav.floor(0, 1200.1) is None


def test_two_way_probe_and_relief_digest(parcel):
    report = probe_route.verify(parcel.parent)
    assert report["relief"] == sha256((parcel / "relief.bin").read_bytes()).hexdigest()
    forward, reverse = report["routes"]["traverse"]
    assert forward["distance_m"] == reverse["distance_m"] == 428
    assert forward["crossings"] == reverse["crossings"] > 0
    assert 0 < forward["max_dz_m"] < 0.26


@pytest.mark.parametrize(
    ("field", "value"),
    [
        ("eye_m", [0, 206, 2.4]),
        ("eye_m", [0, 206, nan]),
        ("eye_m", [0, 1210, 1.65]),
        ("target_m", [0, 211, nan]),
    ],
)
def test_bad_bookmarks_do_not_pass(parcel, field, value):
    filename = parcel / "exterior.json"
    body = json.loads(filename.read_bytes())
    body["shots"]["Tree"][field] = value
    filename.write_text(json.dumps(body), encoding="utf8")
    with pytest.raises(ValueError, match="书签"):
        probe_route.verify(parcel.parent)
