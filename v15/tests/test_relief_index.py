"""在十米格线两边验证三角形、读取器和步行裁剪范围。"""

from math import inf, nan
from struct import pack
from types import SimpleNamespace

import pytest

from reach.ground import Surface, encode


def _mesh(*triangles):
    vertices = [p for tri in triangles for p in tri]
    faces = [(i, i + 1, i + 2) for i in range(0, len(vertices), 3)]
    return SimpleNamespace(verts=vertices, faces=faces)


def _read(tmp_path, data):
    path = tmp_path / "relief.bin"
    path.write_bytes(data)
    return Surface.read(path)


def test_negative_tile_and_shared_edge(tmp_path):
    a, b, c, d = (-10, -10, 3.25), (10, -10, 5.75), (10, 10, 0.75), (-10, 10, -1.75)
    ground = _read(tmp_path, encode([_mesh((a, b, c), (a, c, d))], walk=False))
    for x, y in [
        (-10, -10),
        (10, 10),
        (-10, 10),
        (0, 0),
        (-0.001, 0.001),
        (0.001, -0.001),
        (0, 10),
    ]:
        assert ground.height(x, y) == pytest.approx(2 + x / 8 - y / 4)
    assert ground.height(-10.001, 0) is None
    assert ground.height(0, 10.001) is None


def test_binary_contract_and_partial_footprint(tmp_path):
    triangles = [
        ((x, 0, 1), (x + 2, 0, 2), (x, 3, 2)) for x in (-493, -492, -491, 380, 381)
    ]
    source = _mesh(*triangles)
    crop = encode([source], walk=True)
    assert crop[:8] == pack("<4sI", b"SG15", 3)
    assert len(crop) == 8 + 3 * 36
    walk = _read(tmp_path, crop)
    full = _read(tmp_path, encode([source], walk=False))
    assert walk.height(-493, 0) is None
    assert full.height(-493, 0) == 1
    assert walk.height(-490, 0) is not None
    assert walk.height(380, 0) == 1
    assert full.height(381, 2) == pytest.approx(1 + 2 / 3)
    assert walk.height(381, 2) is None


@pytest.mark.parametrize(
    "bad",
    [
        b"",
        b"SG15",
        b"SG14" + bytes(4),
        b"SG15" + bytes(5),
        pack("<4sI", b"SG15", 1) + bytes(35),
    ],
)
def test_corrupt_relief_is_not_an_empty_tile(tmp_path, bad):
    empty = _read(tmp_path, encode([], walk=True))
    assert empty.height(0, 0) is None
    with pytest.raises(ValueError):
        _read(tmp_path, bad)


@pytest.mark.parametrize("xy", [(2, 0), (0, -1)])
def test_no_degenerate_or_flipped_support(xy):
    with pytest.raises(ValueError):
        Surface([(0, 0, 0, 1, 0, 0, *xy, 0)])


@pytest.mark.parametrize("bad", [nan, inf, -inf])
def test_nonfinite_height_must_fail_before_lookup(tmp_path, bad):
    damaged = pack("<4sI9f", b"SG15", 1, 0, 0, 0, 1, 0, bad, 0, 1, 0)
    with pytest.raises(ValueError):
        _read(tmp_path, damaged)
    with pytest.raises(ValueError):
        encode([_mesh(((0, 0, 0), (1, 0, 0), (0, 1, bad)))], walk=False)
    with pytest.raises(ValueError):
        Surface([]).height(0, bad)
