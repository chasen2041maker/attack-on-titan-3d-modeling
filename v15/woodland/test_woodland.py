"""按 Blender 单精度网格逐面检查曲面面积和 UV，包络包含向阳侧的叶尖。"""

import hashlib

import numpy as np
import pytest

from . import SPECIES, ancient, tree


LEAF_MATERIALS = {"oakshade", "oakleaf", "oaklight", "leaf2"}
MATERIALS = LEAF_MATERIALS | {"wood", "dark"}


def _faces(model, order):
    slots = [i for i, face in enumerate(model.faces) if len(face) == order]
    indices = np.asarray([model.faces[i] for i in slots], dtype=np.int32)
    uv = np.asarray([model.uv[i] for i in slots], dtype=np.float32)
    keys = np.asarray([model.keys[i] in LEAF_MATERIALS for i in slots], dtype=bool)
    return indices, uv, keys


def _assert_density(points, uv, lod):
    # 单精度存储会使窄叶脉的面积略微波动，中档使用 0.05% 的数值精度界限。
    a, b, c = points
    world = np.linalg.norm(np.cross(b - a, c - a), axis=1)
    u, v, w = uv
    x, y = v - u, w - u
    mapped = np.abs(x[:, 0] * y[:, 1] - x[:, 1] * y[:, 0])
    assert np.all(world > 0)
    assert np.all(mapped > 0)
    density = 2048 * np.sqrt(mapped / world)
    if lod == 0:
        assert density.min() >= 512
    elif lod == 1:
        np.testing.assert_allclose(density, 256, rtol=0.0005)
    else:
        assert density.min() >= 64 and density.max() <= 128


def _model_stats(model, lod):
    assert model.lod == min(2, lod)
    assert not model.prototypes and not model.placements
    assert len(model.faces) == len(model.uv) == len(model.keys)
    assert set(model.keys) <= MATERIALS
    assert "wood" in model.keys
    assert set(model.keys) & LEAF_MATERIALS
    assert {len(face) for face in model.faces} <= {3, 4}
    vertices = np.asarray(model.verts, dtype=np.float32)
    assert np.isfinite(vertices).all()
    assert -0.6 < vertices[:, 2].min() < 0
    assert 9 < vertices[:, 2].max() < 25
    for order in (3, 4):
        indices, tex, leaf = _faces(model, order)
        if not len(indices):
            continue
        assert indices.min() >= 0 and indices.max() < len(vertices)
        assert np.isfinite(tex).all()
        assert np.all(vertices[indices[leaf], 2] > 0)
        for j in range(1, order - 1):
            ids = (0, j, j + 1)
            _assert_density(
                [vertices[indices[:, k]] for k in ids], [tex[:, k] for k in ids], lod
            )
    return sum(len(f) - 2 for f in model.faces), vertices


@pytest.mark.parametrize("species", SPECIES)
def test_tree(species):
    variants = set()
    for variant in range(3):
        heights = []
        for lod in range(4):
            faces, pts = _model_stats(tree(species, variant, lod), lod)
            assert (
                (15000, 3000, 700, 125)[lod] <= faces <= (40000, 6400, 1400, 256)[lod]
            )
            assert np.hypot(pts[:, 0], pts[:, 1]).max() <= 8.5
            heights.append(pts[:, 2].max())
            if not lod:
                variants.add(hashlib.sha256(pts.tobytes()).digest())
        assert max(heights) - min(heights) < 0.24 * max(heights)
    assert len(variants) == 3


@pytest.mark.parametrize("lod", range(4))
def test_ancient(lod):
    model = ancient(lod)
    faces, pts = _model_stats(model, lod)
    assert (350000, 26000, 4000, 700)[lod] <= faces <= (700000, 34000, 5400, 950)[lod]
    # 倾斜老干的根颈不能将封口带到地表上方。
    assert np.all(pts[: (168, 18, 9, 4)[lod], 2] < 0)
    assert 16.7 <= pts[:, 2].max() <= 18.3
    assert 14 <= np.hypot(pts[:, 0], pts[:, 1]).max() <= 15.6
    if not lod:
        assert sum(key in LEAF_MATERIALS for key in model.keys) > 400000
        assert "dark" in model.keys


def test_rebuild():
    for species in SPECIES:
        # 其他树种的生成顺序不影响局部种子。
        first = tree(species, 2, 1)
        ancient(3)
        again = tree(species, 2, 1)
        for name in ("verts", "faces", "keys", "uv"):
            assert getattr(first, name) == getattr(again, name)
    elder = ancient(1)
    tree("oak", 0, 1)
    assert elder.verts == ancient(1).verts


def test_invalid():
    for key, index, lod in (
        ("", 0, 1),
        ("oak", 3, 1),
        ("oak", -1, 1),
        ("birch", True, 0),
        ("willow", 0, 4),
        ("spruce", 0, -1),
    ):
        with pytest.raises(ValueError):
            tree(key, index, lod)
    for bad in (-1, 4, None, False, 2.0):
        with pytest.raises(ValueError):
            ancient(bad)
