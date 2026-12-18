"""检查格线切割、户间接缝和碰撞边界，独立于 Blender 运行。"""

import json
from pathlib import Path

import pytest

from aotgen.building.terrace import _partition, _woodpile, profile, signature
from aotgen.core.geometry import Mesh
from aotgen.core.sectors import pieces, split, split_collision
from aotgen.layout.block import plan


GRID = {"bounds_m": [[-40, -40], [160, 160]], "cell_size_m": 50}


def test_corner_geometry_preserves_uv_and_collision():
    model = Mesh(845, 0)
    model.verts = [(8, 8, 0), (12, 8, 0), (12, 12, 0), (8, 12, 0)]
    model.uv = [[(0, 0), (1, 0), (1, 1), (0, 1)]]
    model.faces = [(0, 1, 2, 3)]
    model.keys = ["plaster"]
    cells = split(model, GRID)
    collisions = split_collision([[v[:2] for v in model.verts]], GRID)
    assert cells.keys() == collisions.keys() == {(0, 0), (0, 1), (1, 0), (1, 1)}
    for key, part in cells.items():
        assert part.keys == ["plaster"]
        assert len(part.verts) == 4
        assert part.uv[0][part.verts.index((10, 10, 0))] == (0.5, 0.5)
        assert [v[:2] for v in part.verts] == collisions[key][0]


def test_face_on_grid_edge_stored_once():
    face = [(10, 1, 0), (10, 4, 0), (10, 4, 7), (10, 1, 7)]
    assert list(pieces(face, (-40, -40), 50)) == [((1, 0), face)]


@pytest.fixture(scope="module")
def street():
    path = Path(__file__).resolve().parents[3] / "spec/districts/shiganshina"
    return plan(
        {
            key: json.loads((path / (key + ".json")).read_text("utf8"))
            for key in ("streets", "sample_block", "district")
        },
        845,
    )


def test_shared_wall_joins_every_row_without_capping_alleys(street):
    assert len({signature(profile(lot)) for lot in street}) == len(street) == 120
    count = 0
    for lot, other in zip(street, street[1:] + [None]):
        m = Mesh(lot["seed"], 0)
        _partition(m, lot, profile(lot), other)
        if lot["end_right"]:
            assert not m.verts
            continue
        count += 1
        half = lot["frontage_m"] / 2
        assert min(x for x, y, z in m.verts) < half - 0.007
        assert max(x for x, y, z in m.verts) > half + 0.007
        assert max(z for x, y, z in m.verts) > 5
        nx, ny = lot["street_normal_xy"]
        dx = half + other["frontage_m"] / 2
        x, y, _ = lot["front_center_m"]
        assert other["front_center_m"][:2] == pytest.approx(
            [x + ny * dx, y - nx * dx], abs=0.0001
        )
    assert count == 90
    with pytest.raises(ValueError):
        _partition(Mesh(1, 0), street[0], profile(street[0]), None)


def test_alley_racks_share_collision_for_all_levels(street):
    lot = next(
        item
        for item in street
        if item["archetype"] == "workshop" and item["grade"] == "alley"
    )
    blockers = []
    counts = []
    for level in range(3):
        m = Mesh(lot["seed"], level)
        solids = []
        _woodpile(m, lot, profile(lot), solids)
        assert len(solids) == 1
        counts.append(len(m.faces))
        blockers.append(solids)
    assert blockers[0] == blockers[1] == blockers[2]
    assert counts[0] > counts[1] > 0


def test_opening_and_floor_histograms(street):
    from aotgen.qa.block_review import survey

    lots = [dict(lot, design=profile(lot)) for lot in street]
    counts = survey(lots)
    total = 0
    for (kind, width, height), n in counts.items():
        if kind == "door":
            assert 2 <= height <= 2.3
            total += n
        if kind == "window":
            assert width > 0 and height > 0
    assert total == 123
    assert sum(n for (kind, _, _), n in counts.items() if kind == "floor") == sum(
        lot["floors"] for lot in lots
    )
    assert counts["window", 1.23, 1.47] == 659
