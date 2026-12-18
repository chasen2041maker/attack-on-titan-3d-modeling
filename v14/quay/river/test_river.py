"""第 04 批水道接缝、物理净空与原桥回归。"""

import json
from copy import copy
from math import isfinite
from pathlib import Path

import pytest

from aotgen.core.geometry import Mesh, seeded, cross, sub, dot
from aotgen.layout import finish
from aotgen.layout.street_height import BASE
from aotgen.layout.waterfront_bridge import build_bridge
from aotgen.layout.waterfront_canal import build_wharf
from aotgen.layout.waterfront_height import WATER_Z, wharf
from layout.generate import read_inputs
from quay.cargo.deck import SOUTH, NORTH, EDGE, STAIRS
from . import features, check_water
from .channel import Channel
from .lock import _chain, _wheel
from .shore import banks


@pytest.fixture(scope="module")
def spec():
    inputs, _ = read_inputs()
    path = Path(__file__).resolve().parents[3] / "v13/spec/world.json"
    inputs["world"] = json.loads(path.read_text(encoding="utf8"))
    return inputs


@pytest.fixture(scope="module", params=[0, 1])
def parts(request, spec):
    return dict(features(spec, {"seed": 845}, request.param))


def test_seams(spec, parts):
    report = check_water(spec, parts)
    assert report["pitch_m"] == 50
    assert report["bank_x_m"] == pytest.approx([115.46, 144.54], abs=1e-9)
    assert report["joints"] == 7
    assert report["height_error_m"] == 0
    assert report["world_uv_gap"] == 0
    for cell in report["cells"]:
        mesh = parts[cell["key"]]
        assert max(abs(z - WATER_Z) for _, _, z in mesh.verts) <= 0.031
        for face in mesh.faces:
            a, b, c = [mesh.verts[i] for i in face]
            assert cross(sub(b, a), sub(c, a))[2] > 0


def test_broken_water(spec, parts):
    key, _, _ = list(Channel.load(spec).spans())[1]
    damaged = copy(parts[key])
    damaged.verts = list(damaged.verts)
    x, y, z = damaged.verts[0]
    damaged.verts[0] = x, y, z - 0.008
    with pytest.raises(ValueError, match="拼缝"):
        check_water(spec, {**parts, key: damaged})
    damaged.verts[0] = x, y, z
    damaged.uv = list(damaged.uv)
    damaged.uv[0] = [(0, 0), *damaged.uv[0][1:]]
    with pytest.raises(ValueError, match="UV"):
        check_water(spec, {**parts, key: damaged})


def test_tailwater(spec, parts):
    channel = Channel.load(spec)
    m = parts["SM_Tailwater"]
    assert set(m.keys) == {"water"}
    assert min(y for x, y, z in m.verts) == channel.north
    depth = max(y for _, y, _ in m.verts) - channel.north
    assert depth == pytest.approx(186)
    assert min(x for x, y, z in m.verts) < channel.west - 39
    assert max(x for x, y, z in m.verts) > channel.east + 10
    slope = parts["SM_Tailbanks"]
    assert min(z for _, _, z in slope.verts) < WATER_Z - 0.2
    assert max(z for _, _, z in slope.verts) > 8
    assert max(z for _, _, z in parts["SM_Tailgrove"].verts) > 12
    # 内外分段分别检查，避免同名汇总掩盖交接缝。
    internal = {k: v for k, v in parts.items() if k.startswith("SM_Water_")}
    assert check_water(spec, internal) == check_water(spec, parts)
    damaged = copy(m)
    damaged.verts = list(m.verts)
    x, y, z = damaged.verts[0]
    damaged.verts[0] = x, y, z + 0.002
    with pytest.raises(ValueError, match="内外"):
        check_water(spec, {**parts, "SM_Tailwater": damaged})


def test_damaged_cells(spec, parts):
    key, _, _ = next(Channel.load(spec).spans())
    damaged = copy(parts[key])
    cells = {**parts, key: damaged}
    damaged.keys = list(damaged.keys)
    damaged.keys[0] = "stone"
    with pytest.raises(ValueError, match="材质"):
        check_water(spec, cells)
    damaged.keys[0] = "water"
    damaged.verts = list(damaged.verts)
    x, y, z = damaged.verts[0]
    damaged.verts[0] = x, y + 0.1, z
    with pytest.raises(ValueError, match="宽度"):
        check_water(spec, cells)
    damaged.verts[0] = x, y, z
    index = len(damaged.verts) // 2
    x, y, z = damaged.verts[index]
    damaged.verts[index] = x, y, z + 0.005
    with pytest.raises(ValueError, match="波形"):
        check_water(spec, cells)
    damaged.uv = list(damaged.uv)
    damaged.uv[1] = [(0, 0), *damaged.uv[1][1:]]
    with pytest.raises(ValueError, match="同一排"):
        check_water(spec, cells)


def test_cargo_anchor(spec):
    from dataclasses import replace

    channel = Channel.load(spec)
    wrong = replace(channel, east=channel.east + 0.2)
    with pytest.raises(ValueError, match="货运岸线"):
        list(banks(spec, wrong, 845, 1))


def test_mesh_data(parts):
    for m in parts.values():
        assert len(m.keys) == len(m.faces) == len(m.uv) > 0
        assert all(isfinite(value) for point in m.verts for value in point)
        for face, uv in zip(m.faces, m.uv, strict=True):
            assert len(face) == len(uv)
            assert all(isfinite(value) for point in uv for value in point)


@pytest.mark.parametrize(
    ("key", "build"), [("SM_StoneBridge", build_bridge), ("SM_Quay", build_wharf)]
)
def test_old_landmarks_match(spec, parts, key, build):
    model = parts[key]
    reference = Mesh(seeded(845, key), model.lod)
    build(reference, spec)
    finish.assign(key, reference)
    assert model.verts == reference.verts
    assert model.faces == reference.faces
    assert model.uv == reference.uv
    assert model.keys == reference.keys


def test_east_wharf_clear(parts):
    boats = [m for name, m in parts.items() if name.startswith("PR_Lighter")]
    assert len(boats) == 3
    for boat in boats:
        assert (
            max(p[0] for p in boat.verts) < EDGE
            or min(p[1] for p in boat.verts) > NORTH
        )
    assert not any(
        SOUTH <= y <= NORTH and z > 0.05 for _, y, z in parts["SM_Bank_East"].verts
    )


def test_bank_entries(spec, parts):
    # 台阶口的岸墙应与上岸地面齐平，任何压顶或护栏都不得挡住首级。
    _, _, _, west = wharf(spec)
    channel = Channel.load(spec)
    for bank, side, x, stairs in (
        ("East", 1, channel.east, STAIRS),
        ("West", -1, channel.west, west),
    ):
        m = parts["SM_Bank_" + bank]
        for a, b in stairs:
            for face in m.faces:
                p = [m.verts[i] for i in face]
                if max(v[1] for v in p) <= a + 1e-6 or min(v[1] for v in p) >= b - 1e-6:
                    continue
                assert max(v[2] for v in p) <= BASE + 1e-6
                assert min((v[0] - x) * side for v in p) >= -1e-6


def test_sluice_passage(spec, parts):
    center = Channel.load(spec).shape.water
    # 按每个面的包围盒查最窄的中央槽，不只查那些顶点位于槽内的面。
    low = []
    for tag in ("Lift", "Gallery", "Watch"):
        m = parts["SM_Sluice_" + tag]
        for face in m.faces:
            points = [m.verts[i] for i in face]
            if (
                max(v[0] for v in points) > center - 8.8
                and min(v[0] for v in points) < center + 8.8
            ):
                low.append(min(v[2] for v in points))
    assert min(low) >= 3.52
    assert min(low) - WATER_Z >= 5.2


@pytest.mark.parametrize(
    ("builder", "args"), [(_wheel, (0, 0, 0, 1)), (_chain, (0, 0, 0, 1.25))]
)
def test_metal_volume(builder, args):
    m = Mesh(1)
    builder(m, *args)
    # 单独检查首个闭合轮圈或链环，不与后续实心轴的体积抵消。
    faces = m.faces[: 144 if builder == _wheel else 50]
    volume = 0
    for face in faces:
        a, b, c, d = [m.verts[i] for i in face]
        volume += dot(a, cross(b, c)) + dot(a, cross(c, d))
    assert volume > 0


def test_invalid_lod(spec):
    with pytest.raises(ValueError, match="两档"):
        list(features(spec, {"seed": 845}, 2))
