"""从目录生成全部器物，检查几何差异、落地、陈列范围和 UV。"""

from collections import Counter
from math import hypot, isfinite
import pytest

from aotgen.core.geometry import cross, sub
from aotgen.materials.life import PALETTE
from aotgen.materials.street import SCANS
from aotgen.props.catalog import LABELS
from . import VARIANTS, catalog, model


ENTRIES = catalog()
KINDS = sorted({entry["type"] for entry in ENTRIES.values()})


def test_inventory():
    assert len(KINDS) >= 54 and len(ENTRIES) == len(KINDS) * 3
    assert not (set(KINDS) & set(LABELS))
    assert all(
        key.isascii() and key.isidentifier() and key.startswith("WI_")
        for key in ENTRIES
    )
    assert all(r["label"] and r["variant"] in VARIANTS for r in ENTRIES.values())
    for room in range(10):
        for variant in VARIANTS:
            mounts = Counter(
                r["mount"]
                for r in ENTRIES.values()
                if r["room"] == room and r["variant"] == variant
            )
            assert mounts == {"counter": 1, "floor": 1, "top": 4}


def _shape(key, entry, mesh):
    assert not mesh.placements and not mesh.prototypes
    assert len(mesh.faces) == len(mesh.keys) == len(mesh.uv) > 0
    assert len(mesh.faces) <= 5000
    assert set(mesh.keys) <= SCANS.keys() | PALETTE.keys() | {
        "teal",
        "crimson",
        "ochre",
        "soot",
    }
    assert "smoke" not in mesh.keys
    x, y, z = zip(*mesh.verts)
    assert max(x) == pytest.approx(-min(x))
    assert max(y) == pytest.approx(-min(y))
    assert min(z) == 0 and max(z) > 0
    assert max(x) * 2 <= entry["width"] + 1e-7, key
    assert max(y) * 2 <= entry["depth"] + 1e-7, key
    assert max(z) <= entry["height"] + 1e-7, key
    if entry["mount"] == "counter":
        assert entry["support"] == pytest.approx([max(z)])
        plane = [(a, b) for a, b, c in mesh.verts if abs(c - max(z)) < 1e-6]
        assert min(a for a, _ in plane) <= -0.75 and max(a for a, _ in plane) >= 0.75
        assert min(b for _, b in plane) <= -0.30 and max(b for _, b in plane) >= 0.30


def _uv(mesh):
    expected = (1.99, 8)[mesh.lod] ** -2
    for face, uv in zip(mesh.faces, mesh.uv, strict=True):
        assert len(face) == len(uv) >= 3
        for j in range(1, len(face) - 1):
            a, b, c = (mesh.verts[face[k]] for k in (0, j, j + 1))
            p, q, r = (uv[k] for k in (0, j, j + 1))
            area = hypot(*cross(sub(a, b), sub(a, c)))
            texel = abs((p[0] - q[0]) * (p[1] - r[1]) - (p[0] - r[0]) * (p[1] - q[1]))
            assert isfinite(area) and area > 1e-10 and texel > 1e-10
            assert abs(texel / area - expected) < 1e-7


@pytest.mark.parametrize("kind", KINDS)
def test_assets(kind):
    levels = (set(), set())
    for key, row in ENTRIES.items():
        if row["type"] != kind:
            continue
        pair = [model(key, lod) for lod in range(2)]
        assert len(pair[0].faces) > len(pair[1].faces)
        for lod, m in enumerate(pair):
            _shape(key, row, m)
            _uv(m)
            levels[lod].add(frozenset(m.verts))
    assert all(len(shapes) == 3 for shapes in levels)


@pytest.mark.parametrize(
    "key", ["WI_Berth_A", "WI_Candelabra_B", "WI_PotRack_C", "WI_ScribeDesk_A"]
)
def test_repeatable(key):
    a, b = model(key, 0), model(key, 0)
    assert (a.verts, a.faces, a.keys, a.uv) == (b.verts, b.faces, b.keys, b.uv)


def test_errors():
    with pytest.raises(KeyError):
        model("unknown", 0)
    with pytest.raises(ValueError):
        model("WI_Berth_A", 2)
