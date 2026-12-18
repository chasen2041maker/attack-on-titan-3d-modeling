"""检验墙顶炮与承重面的关系、两处轨道方向和跨段路面细节。"""

import hashlib
from pathlib import Path
import json
import numpy as np
import pytest
from . import artillery, tracks
from .build import prepare


@pytest.fixture(scope="module")
def spec():
    directory = Path(__file__).resolve().parents[2] / "v13/spec"
    return {
        "world": json.loads((directory / "world.json").read_bytes()),
        "district": json.loads(
            (directory / "districts/shiganshina/district.json").read_bytes()
        ),
    }


@pytest.fixture(scope="module", params=(0, 1))
def props(spec, request):
    return list(artillery.models(spec, request.param))


def test_rail_placement(props, spec):
    wall = artillery.Shape.load(spec)
    rails = {k: np.array(m.verts) for _, k, m, _ in props if k.startswith("Rail_")}
    assert len(rails) == 3
    for key, points in rails.items():
        assert points[:, 2].min() == pytest.approx(wall.top)
        span = np.ptp(points, axis=0)
        if key == "Rail_South":
            distance = np.sqrt(points[:, 0] ** 2 + (points[:, 1] - wall.center) ** 2)
            assert span[0] > 10 * span[1]
            assert np.all((distance > wall.near) & (distance < wall.far))
        else:
            assert span[1] > 5 * span[0]
            y = np.array([wall.front(x) for x in points[:, 0]])
            assert np.all((points[:, 1] > y) & (points[:, 1] < y + wall.thickness))


def test_mounts_pair_and_point_out(props):
    for side in [artillery.INNER, artillery.SOUTH]:
        guns = [
            (np.array(m.verts), origin, m.lod)
            for group, name, m, origin in props
            if group == side and name.startswith("Cannon_")
        ]
        assert len(guns) == 2
        assert sorted(origin[0] for _, origin, _ in guns) == [-6.0, 6.0]
        for vertices, origin, lod in guns:
            assert np.isfinite(vertices).all()
            # 精模中随炮架布置的木箱直接落在 50 米墙面，车轮则落在钢轨上。
            # 18 边轮缘的最低点落在两顶点之间。核对离散顶点与轨面的距离。
            rim = 0.217 * np.cos(np.pi / 18)
            minimum = 50.358 - rim if lod else 50.0
            assert vertices[:, 2].min() == pytest.approx(minimum, abs=0.0001)
            tread_height = 50.358 - 0.191 * np.cos(np.pi / 18)
            assert np.any(abs(vertices[:, 2] - tread_height) < 0.0001)
            assert abs(tread_height - 50.167) < 0.003
            assert 52 < vertices[:, 2].max() < 52.5
            mouth = vertices[vertices[:, 1] < origin[1] - 2.2]
            assert len(mouth) > 40 and mouth[:, 2].mean() > 51


def test_crossing_marks_and_puddles_are_reproducible(tmp_path):
    plan = {
        "seed": 845,
        "roads": [{"id": "gate_road", "points_m": [(0, -207), (1, 0), (0, 201)]}],
    }
    hashes = []
    for i in range(2):
        location = tmp_path / str(i)
        location.mkdir()
        tracks.bake(location, plan)
        image = (location / (tracks.NAME + ".png")).read_bytes()
        assert image.startswith(b"\x89PNG")
        hashes.append(hashlib.sha256(image).digest())
    assert len(set(hashes)) == 1


def test_refuse_modified_floorplan(tmp_path):
    (tmp_path / "plan.json").write_text("{}", encoding="utf8")
    with pytest.raises(ValueError, match="compact"):
        prepare(tmp_path, tmp_path, tmp_path / "result")
    assert not (tmp_path / "result").exists()
