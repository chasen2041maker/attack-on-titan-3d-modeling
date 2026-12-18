"""货运平台几何、贴图与通行净空。"""

import pytest
from aotgen.layout.plots import generate
from aotgen.layout.waterfront_height import RISER, STAIRS_COUNT, STAIRS_RUN, WHARF_Z
from layout.generate import build, read_inputs
from . import features
from .deck import BANK, STAIRS


@pytest.fixture(scope="module")
def district():
    spec, cfg = read_inputs()
    core = generate(spec, cfg["seed"])
    return spec, build(spec, cfg, core, "compact")


@pytest.fixture(scope="module", params=(0, 1))
def quay(district, request):
    return dict(features(*district, request.param))


def test_geometry_and_uv(quay):
    assert {"Cargo_Deck", "Cargo_Hoist", "Cargo_Transit", "Cargo_Exchange"} <= set(quay)
    assert len(quay) == 23
    for key, model in quay.items():
        assert model.faces and len(model.faces) == len(model.keys) == len(model.uv), key
        assert all(len(face) == len(uv) for face, uv in zip(model.faces, model.uv)), key
        assert all(model.keys), key
    if quay["Cargo_Deck"].lod:
        assert sum(len(m.faces) for m in quay.values()) < 50000


def test_steps_top_faces(quay):
    deck = quay["Cargo_Deck"]
    tops = set()
    for face, key in zip(deck.faces, deck.keys):
        if key != "quay":
            continue
        x, y, z = zip(*(deck.verts[i] for i in face))
        if min(z) == max(z) and max(y) - min(y) > 2.5:
            tops.add(tuple(round(sum(line) / len(face), 5) for line in (x, y, z)))
    for a, b in STAIRS:
        for i in range(STAIRS_COUNT):
            x = BANK - (i + 0.5) * STAIRS_RUN / STAIRS_COUNT
            z = -(i + 1) * RISER
            assert (round(x, 5), (a + b) / 2, round(z, 5)) in tops
    assert -RISER * STAIRS_COUNT == pytest.approx(WHARF_Z)


def test_clear_walkways(quay):
    # 中线两侧各留 72 cm，额外预留 24 cm 身体半径。
    for key, model in quay.items():
        if key == "Cargo_Deck":
            continue
        for x, y, z in model.verts:
            if not WHARF_Z + 0.02 < z < 1.92:
                continue
            if 68.54 < y < 111.46 and z < 0.91:
                assert abs(x - 141.34) >= 0.96, (key, x, y, z)
            if 141.34 < x < 151:
                assert min(abs(y - 69.5), abs(y - 110.5)) >= 0.96, (key, x, y, z)
            if 27.2 < y < 160:
                assert x <= 148.65 or x >= 152.31, (key, x, y, z)


def test_rejects_unsupported_inputs(district):
    spec, plan = district
    with pytest.raises(ValueError, match="精度"):
        next(features(spec, plan, 2))
    with pytest.raises(ValueError, match="种子"):
        next(features(spec, dict(plan, seed=0), 0))
    moved = {"district": {"canal": {"center_x_m": 0, "width_m": 2}}}
    with pytest.raises(ValueError, match="边线"):
        next(features(moved, plan, 0))
