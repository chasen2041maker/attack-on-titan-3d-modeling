"""按成品网格逐件验证 M4 道具目录，不依赖本机 Blender 或网络。"""

import math

import pytest
from aotgen.core.geometry import cross, dot, sub
from aotgen.materials.life import PALETTE
from aotgen.materials.street import SCANS
from aotgen.props.catalog import LABELS, VARIANTS, VEGETATION, asset_id, make


def test_prop_inventory():
    assert len(LABELS.keys() - VEGETATION) >= 60
    assert 2 <= len(VARIANTS) <= 3
    ids = [asset_id(k, v) for k in LABELS for v in VARIANTS]
    assert len(ids) == len(set(ids))
    assert all(name.isascii() and name.isidentifier() for name in ids)
    assert "PR_Barrel_A" in ids
    assert "VG_Vine_B" in ids


def _nonzero(uv):
    twice = sum(p[0] * q[1] - p[1] * q[0] for p, q in zip(uv, uv[1:] + uv[:1]))
    return math.isfinite(twice) and abs(twice) > 1e-12


@pytest.mark.parametrize("key", list(LABELS))
def test_geometry(key):
    designs = []
    for variant in VARIANTS:
        levels = [make(key, variant, lod) for lod in range(3)]
        first = levels[0]
        designs.append((first.verts, first.keys))
        assert len(first.faces) <= 5000
        assert len(levels[2].faces) <= len(levels[1].faces) < len(first.faces)
        for m in levels:
            assert m.verts and m.faces and not m.placements
            assert len(m.faces) == len(m.keys) == len(m.uv)
            assert set(m.keys) <= SCANS.keys() | PALETTE.keys()
            assert all(
                len(f) == len(uv) and _nonzero(uv) for f, uv in zip(m.faces, m.uv)
            )
            x, y, z = zip(*m.verts)
            assert min(z) == 0 and max(z) > 0
            assert max(x) == pytest.approx(-min(x))
            assert max(y) == pytest.approx(-min(y))
    assert designs[0] != designs[1]


@pytest.mark.parametrize("key", ("clothesline", "weeds", "barrel", "wagon", "stall"))
def test_determinism(key):
    m = make(key, "A")
    p = make(key, "A")
    assert (m.verts, m.faces, m.keys, m.uv) == (p.verts, p.faces, p.keys, p.uv)


@pytest.mark.parametrize(
    "args", (("unknown", "A", 0), ("barrel", "C", 0), ("barrel", "B", 3))
)
def test_reject_invalid(args):
    with pytest.raises(ValueError):
        make(*args)


def test_mounting():
    for variant in VARIANTS:
        for lod in range(3):
            light = make("lantern", variant, lod)
            flag = make("flag", variant, lod)
            assert min(p[1] for p in light.verts) < -0.235
            assert min(p[0] for p in flag.verts) < -0.53


@pytest.mark.parametrize("key", ("sack", "sacks", "rock", "rubble"))
def test_curved_caps(key):
    """非平面布口与石顶逐面展开，避免在最后一圈三角化时压低纹素密度。"""
    for variant in VARIANTS:
        for lod in range(3):
            m = make(key, variant, lod)
            for face in m.faces:
                if len(face) <= 3:
                    continue
                a, b, c, *rest = [m.verts[k] for k in face]
                normal = cross(sub(b, a), sub(c, a))
                assert all(abs(dot(normal, sub(p, a))) < 1e-12 for p in rest)
