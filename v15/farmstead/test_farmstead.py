"""验证 7 类 × 3 个造型 × 3 档网格的可用性。"""

from math import hypot, isfinite

import pytest
from aotgen.core.geometry import sub, cross
from . import KINDS, FOOTPRINT, ENVELOPE, build


# 材料取自 M4 样板嵌入库。允许表不加载完整外部工程。
SURFACES = set(
    """
brass bread cream curb dark fabric glass iron linen linen2 plaster plaster_ochre quay
roof shingle shutter_blue shutter_green sign sky slate stone tile trim wall wood
""".split()
)


def check_obj(m, kind):
    assert m.faces and len(m.faces) == len(m.keys) == len(m.uv)
    assert set(m.keys) <= SURFACES
    assert len(m.faces) <= (60000 if kind in ("mill", "barn", "cottage") else 5000)
    assert not m.placements and not m.prototypes
    assert min(z for x, y, z in m.verts) <= 0
    assert max(z for x, y, z in m.verts) < 25
    width, depth = ENVELOPE[kind]
    foot_x, foot_y = FOOTPRINT[kind]
    for x, y, z in m.verts:
        assert isfinite(z)
        assert abs(x) <= width and abs(y) <= depth
        if z <= 2.3:
            assert abs(x) <= foot_x and abs(y) <= foot_y
    for face, uv in zip(m.faces, m.uv, strict=True):
        assert len(set(face)) == len(face) == len(uv)
        assert all(isfinite(u) and isfinite(v) for u, v in uv)
        p = m.verts[face[0]]
        u, v = uv[0]
        for i in range(2, len(face)):
            b, c = m.verts[face[i - 1]], m.verts[face[i]]
            assert hypot(*cross(sub(b, p), sub(c, p))) > 1e-9
            (u1, v1), (u2, v2) = uv[i - 1 : i + 1]
            assert abs((u1 - u) * (v2 - v) - (u2 - u) * (v1 - v)) > 1e-12


@pytest.mark.parametrize("kind", KINDS)
@pytest.mark.parametrize("variant", range(3))
def test_mesh(kind, variant):
    counts = []
    for lod in range(3):
        mesh = build(kind, variant, lod)
        check_obj(mesh, kind)
        other = build(kind, variant, lod)
        assert mesh.verts == other.verts and mesh.faces == other.faces
        assert mesh.keys == other.keys and mesh.uv == other.uv
        counts.append(sum(len(f) - 2 for f in mesh.faces))
    assert counts[0] > counts[1] > counts[2]


@pytest.mark.parametrize("kind", KINDS)
def test_different_variants(kind):
    forms = [build(kind, i, 1) for i in range(3)]
    assert len({tuple(m.verts) for m in forms}) == 3


@pytest.mark.parametrize(
    "args",
    [
        ("mill", 0, 3),
        ("barn", -1, 2),
        ("cart", 0, 1.0),
        ("cart", True, 0),
        ("ruin", 0, 1),
    ],
)
def test_invalid(args):
    with pytest.raises(ValueError):
        build(*args)


@pytest.mark.parametrize("lod", range(3))
def test_mill_threshold(lod):
    model = build("mill", 0, lod)
    for mat, indices in zip(model.keys, model.faces, strict=True):
        if mat not in ("quay", "curb"):
            continue
        xs, ys, zs = zip(*(model.verts[i] for i in indices))
        # 两扇门前净宽内的低矮石座不能穿过门扇。
        if max(zs) <= 0.68 and min(abs(y) for y in ys) >= 3.47:
            assert max(xs) <= -0.68 or min(xs) >= 0.68


@pytest.mark.parametrize("lod", range(3))
def test_cart_contact(lod):
    model = build("cart", 0, lod)
    for sign in (-1, 1):
        lowest = min(z for x, y, z in model.verts if x * sign > 0.8)
        assert -0.04 <= lowest <= 0
