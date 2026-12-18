"""验证西翼四处布景的通行净空、占地和细节预算。"""

from math import hypot, isfinite

import pytest

from aotgen.core.geometry import cross, sub
from aotgen.layout.street_height import BASE, _near
from layout.generate import read_inputs, roads_for
from . import SITES, features, footprints


@pytest.fixture(scope="module", params=(0, 1))
def collection(request):
    spec, config = read_inputs()
    plan = dict(seed=config["seed"], mode="compact")
    entries = list(features(spec, plan, request.param))
    assert len(entries) == len(dict(entries))
    return request.param, dict(entries)


def test_boundaries(collection):
    _, models = collection
    counts = 0
    for site, outline in zip(SITES, footprints(), strict=True):
        (left, bottom), _, (right, top), _ = outline
        parts = [
            m for k, m in models.items() if k.startswith("Trade_" + site.name + "_")
        ]
        assert parts
        counts += len(parts)
        for mesh in parts:
            assert all(
                left <= x <= right and bottom <= y <= top and BASE - 0.1 <= z <= 7
                for x, y, z in mesh.verts
            )
        assert min(v[2] for m in parts for v in m.verts) <= BASE + 0.01
    assert counts == len(models)


def test_road_passage():
    """即使按整个外包矩形阻挡，最窄巷道的中心线两侧仍可各通过一个人。"""
    _, cfg = read_inputs()
    roads = list(roads_for(cfg))
    for points in footprints():
        for a, b in zip(points, points[1:] + points[:1], strict=True):
            for index in range(101):
                x, y = tuple(
                    u + (v - u) * index / 100 for u, v in zip(a, b, strict=True)
                )
                assert min(_near(x, y, r["points_m"]) for r in roads) > 0.85


def test_triangle_and_face_counts(collection):
    lod, models = collection
    assert all(0 < len(m.faces) <= 5000 for m in models.values())
    assert (
        sum(len(f) - 2 for m in models.values() for f in m.faces) < (300000, 50000)[lod]
    )


def test_surface_area_and_uv(collection):
    lod, models = collection
    for key, m in models.items():
        assert len(m.faces) == len(m.keys) == len(m.uv)
        for face, uv in zip(m.faces, m.uv, strict=True):
            assert len(face) == len(uv) >= 3
            for i in range(1, len(face) - 1):
                a, b, c = (m.verts[face[j]] for j in (0, i, i + 1))
                p, q, r = (uv[j] for j in (0, i, i + 1))
                area = hypot(*cross(sub(b, a), sub(c, a)))
                texel = abs(
                    (p[0] - q[0]) * (p[1] - r[1]) - (p[0] - r[0]) * (p[1] - q[1])
                )
                assert (
                    area > 1e-10
                    and isfinite(texel)
                    and texel / area > (0.24, 0.014)[lod]
                ), key


@pytest.mark.parametrize(
    "seed,mode,lod", [(844, "compact", 0), (845, "loose", 0), (845, "compact", 2)]
)
def test_incompatible_inputs(seed, mode, lod):
    spec, _ = read_inputs()
    with pytest.raises(ValueError):
        list(features(spec, dict(seed=seed, mode=mode), lod))
