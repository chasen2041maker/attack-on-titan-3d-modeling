"""保持原城内地貌、主河段、北闸端排与远郊面数预算。"""

import json
from math import hypot
from pathlib import Path

import pytest

from aotgen.core.geometry import cross, sub
from layout.generate import read_inputs
from quay.river.channel import Channel, TAIL_DEPTH, ground
from quay.river.outflow import outflow
from west.roads import plain, clear_north

from . import features, trim
from .river import shore, MARGIN, JOIN_STEPS, BANK


@pytest.fixture(scope="module")
def setup():
    spec, _ = read_inputs()
    spec["world"] = json.loads(
        (Path(__file__).resolve().parents[3] / "v13/spec/world.json").read_bytes()
    )
    c = Channel.load(spec)
    return spec, c, dict(features(spec, dict(seed=845)))


def test_gate_and_seams(setup):
    spec, c, parts = setup
    base = next(ground(spec, c, 845, 0))[1]
    plain(base, spec)
    before = {p for p in base.verts if p[1] < c.north + TAIL_DEPTH}
    trim("SM_Site", base, spec)
    assert before == {p for p in base.verts if p[1] < c.north + TAIL_DEPTH}
    reaches = outflow(c, 845, 0)
    _, river = next(reaches)
    _, banks = next(reaches)
    clear_north(banks)
    trim("SM_Tailbanks", banks, spec)
    shore_set = set(banks.verts)
    reach = set(parts["BD_Reach"].verts)
    upland = set(parts["BD_Upland"].verts)
    north = c.north + TAIL_DEPTH
    assert all(p in reach for p in river.verts if p[1] == north)
    assert len({p for p in river.verts if p[1] == north}) == 49
    for side in (-1, 1):
        for d in BANK:
            p = shore(c, TAIL_DEPTH, side, d)
            assert p in reach and p in shore_set
        for i in range(JOIN_STEPS + 1):
            p = shore(c, TAIL_DEPTH * i / JOIN_STEPS, side, MARGIN)
            assert p in upland and p in shore_set


def test_limits(setup):
    _, c, parts = setup
    assert sum(len(f) - 2 for m in parts.values() for f in m.faces) <= 120000
    assert all(m.lod == 2 and not m.placements for m in parts.values())
    for name, m in parts.items():
        for x, y, z in m.verts:
            assert (
                y >= c.shape.center or hypot(x, y - c.shape.center) >= c.shape.near
            ), name
            assert -900 < x < 900 and -700 < y < 900 and -3 < z < 55
        assert len(m.faces) == len(m.uv) == len(m.keys)
        for face, uv in zip(m.faces, m.uv, strict=True):
            for j in range(1, len(face) - 1):
                a, b, d = (m.verts[face[k]] for k in (0, j, j + 1))
                value = cross(sub(a, b), sub(a, d))
                if name in {"BD_Reach", "BD_Upland", "BD_Downland"}:
                    assert value[2] > 0
                p, q, r = (uv[k] for k in (0, j, j + 1))
                area = abs(
                    (p[0] - q[0]) * (p[1] - r[1]) - (p[1] - q[1]) * (p[0] - r[0])
                )
                assert abs(area / hypot(*value) - 1 / 16.02**2) < 0.000001


def test_guard(setup):
    spec, _, parts = setup
    with pytest.raises(ValueError):
        trim("SM_Tailbanks", parts["BD_Downland"], spec)


def test_maria_continuity(setup):
    from .rampart import extension, EXTENT

    _, c, parts = setup
    s = c.shape
    wall = parts["BD_Maria"]
    vertices = set(wall.verts)
    for sign in (-1, 1):
        for x in (sign * s.far, sign * EXTENT):
            for d in (0, s.thickness):
                assert s.point(False, x, d, s.top) in vertices
    assert max(p[2] for p in vertices) == s.top
    for x, y, z in parts["BD_Hedges"].verts:
        if abs(x) >= s.far:
            assert not s.front(x) <= y <= s.front(x) + s.thickness
    with pytest.raises(ValueError):
        from dataclasses import replace

        extension(replace(s, radius=EXTENT), 845)


def test_shared_elms(setup):
    from .groves import HEIGHT_FACTORS, locations, prototype
    from .rampart import reserved

    _, c, parts = setup
    positions = list(locations(c, 845, parts))
    assert positions == list(locations(c, 845, parts))
    assert len(positions) == len({point for _, point, _ in positions}) == 810
    assert {i for i, _, _ in positions} == set(range(6))
    models = [prototype(845, i) for i in range(len(HEIGHT_FACTORS))]
    assert (
        sum(len(f) - 2 for m in [*models, *parts.values()] for f in m.faces) <= 120000
    )
    for model in models:
        assert model.lod == 2 and model.keys.count("oakleaf") > 100
        assert len(model.faces) == len(model.uv) == len(model.keys)
        assert not model.placements
    spans = [max(hypot(x, y) for x, y, z in m.verts) for m in models]
    for i, (x, y, z), _ in positions:
        assert not reserved(c.shape, x, y)
        assert -900 < x - spans[i] < x + spans[i] < 900
        if abs(x) + spans[i] >= c.shape.far:
            assert (
                abs(y - c.shape.front(x) - c.shape.thickness / 2)
                > c.shape.thickness / 2 + spans[i]
            )
