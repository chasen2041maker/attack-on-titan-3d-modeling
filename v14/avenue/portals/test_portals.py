"""通行截面、接头边、外门曲率与驻屯盾徽朝向的几何回归。"""

from copy import deepcopy
import math
import json
from pathlib import Path

import pytest

from aotgen.core.geometry import Mesh
from aotgen.layout.garrison import crest
from . import check_walls, walls
from .shell import Shape
from .verify import _topology


@pytest.fixture(scope="module")
def spec():
    path = Path(__file__).resolve().parents[3] / "v13/spec"
    return {
        "world": json.loads((path / "world.json").read_text(encoding="utf8")),
        "district": json.loads(
            (path / "districts/shiganshina/district.json").read_text(encoding="utf8")
        ),
    }


@pytest.fixture(scope="module", params=[0, 1])
def parts(request, spec):
    return dict(walls(spec, request.param))


def test_gates(spec, parts):
    stats = check_walls(spec, parts)
    assert stats["height_m"] == 50 and stats["verified_clear_height_m"] == 4.5
    assert stats["m4_emblems"] == 4
    assert stats["Inner_clear_width_m"] >= 10
    assert stats["South_clear_width_m"] >= 10
    assert stats["unmatched_edges"] == 0
    assert stats["duplicate_faces"] == 0
    assert stats["paired_edges"] == 2 * stats["core_faces"]
    assert stats["joint_pairs"] == {"KW_Arc_West": 6, "KW_Arc_East": 6}
    assert all(q["max_deviation_m"] < 1e-8 for q in stats["joints"])
    assert all(len(m.uv) == len(m.keys) == len(m.faces) for m in parts.values())


def test_crest_orientation(parts):
    # 对照 M4 原始顶点，检查四块盾徽只绕竖轴旋转、没有镜像、缩放或扭曲。
    old = Mesh(845, parts["KW_Inner_Garrison_City"].lod)
    crest(old, 0)
    for gate, y, sign in [("Inner", 184.282, 1), ("South", -190.718, -1)]:
        for side, turn in [("City", 1), ("Outer", -1)]:
            emblem = parts["KW_" + gate + "_Garrison_" + side]
            assert old.keys == emblem.keys
            assert old.faces == emblem.faces
            error = max(
                math.dist((x * turn * sign, y + (v - 7.76) * turn * sign, z), p)
                for (x, v, z), p in zip(old.verts, emblem.verts, strict=True)
            )
            assert error < 1e-9


def test_shell_intersection(spec, parts):
    s = Shape.load(spec)
    for label, side in [("East", 1), ("West", -1)]:
        arc = set(parts["KW_Arc_" + label].verts)
        maria = set(parts["KW_Maria"].verts)
        assert len(arc & maria) == 6
        for x, y, _ in arc:
            chord = (
                s.front(s.near)
                + (s.front(s.far) - s.front(s.near)) * (x * side - s.near) / s.thickness
            )
            assert y <= chord + 1e-9
        assert all(y >= s.front(x) - 1e-8 for x, y, z in maria)


def test_reject_open_edges(parts):
    m = deepcopy(parts["KW_Maria"])
    m.faces.pop()
    with pytest.raises(ValueError, match="开边"):
        _topology({**parts, "KW_Maria": m})


def test_reject_duplicate(parts):
    m = deepcopy(parts["KW_Arc_East"])
    m.faces.append(m.faces[-1])
    with pytest.raises(ValueError, match="重复"):
        _topology({**parts, "KW_Arc_East": m})


def test_reject_obstruction(spec, parts):
    m = Mesh(3, 1)
    m.box("wood", (0, 185, 1), (2, 0.1, 2), 0)
    with pytest.raises(ValueError, match="净空异常"):
        check_walls(spec, {**parts, "KW_Inner_Leaves": m})


def test_bad_geometry(spec):
    bad = deepcopy(spec)
    bad["district"]["outer_gate_m"][1] += 1
    with pytest.raises(ValueError, match="中心"):
        Shape.load(bad)
    with pytest.raises(ValueError, match="两档"):
        list(walls(spec, 3))
    bad = deepcopy(spec)
    bad["district"]["wall_thickness_parameter_m"] = 1
    with pytest.raises(ValueError, match="范围"):
        list(walls(bad))
