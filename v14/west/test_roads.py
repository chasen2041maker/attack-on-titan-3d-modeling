"""对岸坡避让和道路接合的几何回归。"""

from types import SimpleNamespace
import pytest
from . import roads


def test_north_slope_spanning_carriageway():
    m = SimpleNamespace(
        verts=[
            (x, y, z)
            for x in (-5.54, 17.46)
            for y in (193.62, 196)
            for z in (-0.4, 0.72)
        ]
    )
    roads.clear_north(m)
    assert all(z <= -0.16 for _, _, z in m.verts)
    assert min(z for _, _, z in m.verts) == -0.4


def test_north_shoulder_falloff():
    m = SimpleNamespace(verts=[(17, 211.5, 0.16), (17, 217, 0.55), (99, 192, 0.72)])
    roads.clear_north(m)
    assert m.verts[0] == pytest.approx((17, 211.5, 0))
    assert m.verts[1:] == [(17, 217, 0.55), (99, 192, 0.72)]


def test_join_detection(monkeypatch):
    road = dict(id="west", points_m=[(-40, 90), (35, 91)], width_m=6)
    plan = dict(roads=[road])
    block = {"bounds_m": [[-40, -40], [160, 160]]}
    verts = [v for row in roads._start(road, block) for v in row]
    monkeypatch.setattr(roads, "EXTENSIONS", {"new": "west"})
    parts = dict(ST_new=verts, ST_west=verts)
    spec = {"sample_block": block}
    assert roads.join_report(parts, spec, plan)[0]["distance_m"] == 0
    parts["ST_new"] = [(x, y, z + 0.03) for x, y, z in verts]
    with pytest.raises(ValueError):
        roads.join_report(parts, spec, plan)
