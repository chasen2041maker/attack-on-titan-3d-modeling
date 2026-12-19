"""按最终三角形核对米制尺寸、贴图展开、变体与分档预算。"""

from itertools import product
import pytest
import numpy as np

from . import patch, hedge, COLORS, KINDS


FAMILIES = (*KINDS, "hedge")


def _item(kind, variant, lod):
    return hedge(variant, lod) if kind == "hedge" else patch(kind, variant, lod)


def _areas(model, positions):
    loop = [[(0, i, i + 1) for i in range(1, len(face) - 1)] for face in model.faces]
    ids = [
        [f[i] for i in triangle]
        for f, pieces in zip(model.faces, loop, strict=True)
        for triangle in pieces
    ]
    triangles = positions[ids]
    sides = triangles[:, 1:] - triangles[:, :1]
    area = np.linalg.norm(np.cross(sides[:, 0, :], sides[:, 1, :]), axis=1)
    uv = np.array(
        [
            [f[i] for i in triangle]
            for f, pieces in zip(model.uv, loop, strict=True)
            for triangle in pieces
        ],
        dtype=np.float32,
    )
    u, v = (uv[:, i] - uv[:, 0] for i in (1, 2))
    uv_area = np.abs(u[:, 0] * v[:, 1] - u[:, 1] * v[:, 0])
    assert np.all(np.isfinite(uv_area))
    assert np.all(area > 0)
    assert np.all(uv_area > 0)
    period = (1.99, 8, 16.02)[model.lod]
    assert np.allclose(uv_area * period**2, area, rtol=0.003)


@pytest.mark.parametrize(
    ("kind", "variant", "lod"), product(FAMILIES, range(3), range(3))
)
def test_model(kind, variant, lod):
    model = _item(kind, variant, lod)
    assert model.lod == lod and not model.placements and not model.prototypes
    assert len(model.faces) == len(model.keys) == len(model.uv)
    assert 0 < len(model.faces) <= 5000
    assert set(model.keys) <= set(COLORS)
    assert all(len(f) == len(uv) for f, uv in zip(model.faces, model.uv, strict=True))
    xyz = np.asarray(model.verts, dtype=np.float32)
    assert np.isfinite(xyz).all()
    assert np.all(np.abs(xyz[:, :2]) <= 1)
    assert -0.05 <= xyz[:, 2].min() <= -0.02
    if kind == "hedge":
        assert 0.68 <= np.ptp(xyz[:, 1]) <= 1.10
        assert 1.2 < xyz[:, 2].max() < 1.4
        if lod == 0:
            assert {"pg_branch", "pg_fruit", "pg_leaf"} <= set(model.keys)
    elif kind == "flowers" and lod != 2:
        assert {"pg_petal", "pg_gold"} <= set(model.keys)
    elif kind == "wheat":
        assert 0.9 < xyz[:, 2].max() < 1.22
    if kind != "hedge":
        assert np.ptp(xyz[:, 0]) > 1.48
        assert np.ptp(xyz[:, 1]) > 1.48
    low, high = ((3000, 7000), (600, 800), (90, 130))[lod]
    assert low <= sum(len(f) - 2 for f in model.faces) <= high
    _areas(model, xyz)


@pytest.mark.parametrize("kind", FAMILIES)
def test_determinism(kind):
    models = [_item(kind, i, 2) for i in range(3)]
    assert len({tuple(m.verts) for m in models}) == 3
    before = models[1]
    after = _item(kind, 1, 2)
    assert (before.verts, before.faces, before.keys, before.uv) == (
        after.verts,
        after.faces,
        after.keys,
        after.uv,
    )
    assert all(_item(kind, 1, lod).seed == before.seed for lod in (0, 1))


@pytest.mark.parametrize("wrong", [-1, 3, 1.0, True, None])
def test_reject_wrong_variant_or_level(wrong):
    for kind in FAMILIES:
        with pytest.raises(ValueError):
            _item(kind, wrong, 0)
        with pytest.raises(ValueError):
            _item(kind, 0, wrong)


def test_reject_unknown_species():
    with pytest.raises(ValueError):
        patch("algae", 1, 0)
