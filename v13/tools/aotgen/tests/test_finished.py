"""在 M2 规格地块上检验 M3 建筑外壳、临街窗口、瓦片和木纹。"""

import json
from pathlib import Path

import pytest

from aotgen.building import finished, terrace
from aotgen.core.sectors import split
from aotgen.layout.block import plan


@pytest.fixture(scope="module")
def street():
    folder = Path(__file__).resolve().parents[3] / "spec/districts/shiganshina"
    data = {
        k: json.loads((folder / (k + ".json")).read_text(encoding="utf8"))
        for k in ("streets", "district", "sample_block")
    }
    lots = plan(data, 845)
    return list(zip(lots, lots[1:] + [None]))


@pytest.mark.parametrize(
    "kind", ["guild_hall", "workshop", "residence", "shop_house", "warehouse"]
)
def test_built_front_keeps_footprint_and_collision(street, kind):
    lot, other = next((lot, n) for lot, n in street if lot["archetype"] == kind)
    for lod in range(3):
        model, obstacles, top = finished.house(lot, lod, other)
        _, before, ridge = terrace.house(lot, lod, other)
        assert obstacles == before
        assert top == ridge
        assert len(model.faces) == len(model.uv) == len(model.keys)
        assert not model.voids
        assert all(len(f) == len(uv) for f, uv in zip(model.faces, model.uv))
        assert ("curtain" in model.keys) == (lod == 0)
        assert len(model.faces) < 60000


def test_all_front_combinations_unique(street):
    variants = [finished.profile(lot) for lot, _ in street]
    assert len(set(terrace.signature(p) for p in variants)) == len(variants) == 120
    assert len({p["shade"] for p in variants}) == 4
    assert len({p["shutter"] for p in variants}) == 4


def test_near_roof_repeatable_after_cell_clipping(street):
    lot, other = next(
        (lot, n) for lot, n in street if finished.StreetMesh(lot, 0).close_roof
    )
    first = finished.house(lot, 0, other)[0]
    second = finished.house(lot, 0, other)[0]
    assert first.verts == second.verts
    assert first.uv == second.uv
    assert first.keys == second.keys
    assert first.keys.count("shingle") >= 120
    parts = split(first, {"bounds_m": [[-40, -40], [160, 160]], "cell_size_m": 50})
    assert sum(p.keys.count("shingle") for p in parts.values()) >= first.keys.count(
        "shingle"
    )
    assert "shingle" not in finished.house(lot, 1, other)[0].keys


def test_wood_direction_and_variation(street):
    mesh = finished.StreetMesh(street[0][0], 0)
    mesh.box("wood", (0, 0, 1), (0.07, 0.085, 2.0))
    mesh.box("wood", (1, 0, 1), (0.07, 0.085, 2.0))
    u, v = zip(*mesh.uv[2])
    assert max(u) - min(u) == pytest.approx(2 / 1.97)
    assert max(v) - min(v) == pytest.approx(0.07 / 1.97)
    assert mesh.uv[2] != mesh.uv[8]
    mesh.box("wood", (2, 1, 1), (4, 0.15, 0.2))
    ys = [z for x, y, z in mesh.verts if 0.5 < y < 1.5 and abs(x - 2) < 1.0]
    assert min(ys) < 0.9


def test_shop_glazing_has_staged_recess(street):
    lot = next(lot for lot, _ in street if lot["archetype"] == "shop_house")
    mesh = finished.StreetMesh(lot, 0)
    mesh.front = True
    mesh.box("glass", (0, 0.019, 1.705), (1.8, 0.055, 1.69))
    mesh.facade("stone", 6, 9, 0, -0.16, 3.5)

    def limits(key):
        depths = [
            mesh.verts[i][1]
            for kind, face in zip(mesh.keys, mesh.faces)
            if kind == key
            for i in face
        ]
        return min(depths), max(depths)

    near, far = limits("glass")
    assert near == far == 0.019
    assert limits("dark")[1] < limits("trim")[0] < limits("curtain")[0] < near
    assert not mesh.voids
