"""按真实地形与测试格点检查散布、分区、近景约束和曲线城墙。"""

import csv
import io
from math import hypot
import xml.etree.ElementTree as xml

import numpy as np
import pytest
from v151.biomes import report
from v151.biomes.heatmap import histogram, draw
from reach import design, groves, ground, relief
from reach.scrub import shrub


@pytest.fixture(scope="module")
def landscape():
    c = report.river()
    tiles = [relief.north(c, 845, False), relief.south(c, 845)]
    buf = ground.encode(tiles, walk=False)
    h = ground.Surface(ground.ROW.iter_unpack(buf[8:]))
    plan = design.Planting(c, h, 845)
    plan.create()
    return c, plan


def test_curved_limit():
    c = report.river()
    assert report.inside(c, (0, 0, 0))
    assert report.inside(c, (-211, 505, 12))
    assert not report.inside(c, (74, -552, 9))
    assert not report.inside(c, (414, -38, 0))
    assert not report.inside(c, (1234, c.shape.front(1234) - 1, 0))
    assert report.inside(c, (1234, c.shape.front(1234) + 2, 0))
    assert not report.inside(c, (0, c.shape.center - c.shape.far, 0))


def test_external_no_cultivation(landscape):
    c, plan = landscape
    outside = [k for k, v, p, a in plan.items if not report.inside(c, p)]
    assert not set(outside) & report.CULTIVATED
    assert {
        "scrub",
        "meadow",
        "fern",
        "flowers",
        "oak",
        "beech",
        "birch",
        "spruce",
    } <= set(outside)
    assert report.CULTIVATED <= {k for k, v, p, a in plan.items}
    counts, _ = report.account(
        c, plan.items + [("wheat", 0, (74, -552, 7.9), (0, 0, 0))]
    )
    assert counts["outside_count"] == 1 and counts["outside_forbidden"] == {"wheat": 1}


def test_bands_and_canopy(landscape):
    c, plan = landscape
    counts, pts = report.account(c, plan.items)
    assert counts["trees"] == sum(n for n in histogram(pts).values())
    assert (
        counts["fern"] > 200 and counts["scrub"] > 200 and counts["dense_cell_pct"] > 35
    )
    for key, values in report.SUITED.items():
        assert set(values) == set(counts["zone_species"][key])
    for k, (x, y, z) in pts:
        if k in groves.BANK_TREES:
            assert 4 <= groves.bank_distance(c, x, y) < groves.SHORE_LIMIT
        if k in groves.HIGHLAND_TREES:
            assert z > 20


def test_routes(landscape):
    c, plan = landscape
    assert plan.paths == design.paths(c)
    trees = [p for k, v, p, a in plan.items if k in report.TREES]
    for x, y, z in trees:
        assert all(
            hypot(x - a, y - b) > 2 for path in plan.paths.values() for a, b in path
        )


@pytest.mark.parametrize("walk", [True, False])
def test_near_lod(landscape, walk):
    c, plan = landscape
    eyes = {name: shot["eye_m"] for name, shot in plan.shots.items()}
    near = report.inspect(
        c, plan.items, eyes, "walk" if walk else "city", csv.writer(io.StringIO())
    )
    assert "Tree" in near and all("L3" not in n for n in near.values())
    for x, y in design.CLOSE_VIEWS:
        assert design.precision("pine", (x + 50, y, 0), walk) < 3
    assert design.precision("pine", (-1200, -1200, 0), walk) == 3


def test_vegetation_origin(landscape):
    _, plan = landscape
    for k, v, (x, y, z), a in plan.items:
        assert abs(z - plan.h.height(x, y)) < 0.001


def test_angle_in_signature():
    a = [("scrub", 0, (0, 10, 0), (0, 0, 0))]
    b = [("scrub", 0, (0, 10, 0), (0, 0, 1))]
    counts, first = report.resolve(a, True)
    assert counts == {"AS_scrub_0_L2": 1}
    assert first != report.resolve(b, True)[1]


@pytest.mark.parametrize("k", range(3))
def test_scrub(k):
    sizes = []
    for lod in range(3):
        m = shrub(k, lod)
        xyz = np.array(m.verts)
        faces = np.array([f[:3] for f in m.faces])
        a, b, c = xyz[faces[:, 0]], xyz[faces[:, 1]], xyz[faces[:, 2]]
        assert xyz[:, 2].min() <= 0 < xyz[:, 2].max() < 3
        assert np.linalg.norm(np.cross(b - a, c - a), axis=1).min() > 1e-8
        sizes.append(len(m.faces))
    assert sizes[0] > sizes[1] > sizes[2] and sizes[2] < 100
    with pytest.raises(ValueError):
        shrub(k, 3)


def test_heatmap(landscape, tmp_path):
    c, plan = landscape
    counts, pts = report.account(c, plan.items)
    diagram = tmp_path / "planting.svg"
    draw(c, pts, pts, counts, counts, diagram)
    assert xml.parse(diagram).getroot().get("viewBox") == "0 0 1560 798"
    with pytest.raises(ValueError):
        histogram([("oak", (1503, 6, 2))])
