"""水岸白模的几何、通行和坐标变换回归。"""

from copy import deepcopy
from math import hypot, isfinite, sqrt
from pathlib import Path
import json

import pytest

from aotgen.layout.waterfront import features, walk_height, waterblockers
from aotgen.layout.waterfront_height import (
    DECK_HALF,
    RAIL_INSIDE,
    WATER_Z,
    WHARF_Z,
    bridge_profile,
    moorings,
    wharf,
)
from aotgen.layout.waterfront_wall import wall_features

SPEC = Path(__file__).resolve().parents[3] / "spec"
DISTRICT = SPEC / "districts" / "shiganshina"


@pytest.fixture(scope="module")
def spec():
    return {
        p.stem: json.loads(p.read_text(encoding="utf8"))
        for p in (
            DISTRICT / "district.json",
            DISTRICT / "sample_block.json",
            SPEC / "world.json",
        )
    }


@pytest.fixture(scope="module")
def harbor(spec):
    return {key: (mesh, blockers) for key, mesh, blockers in features(spec, 845, 0)}


def _obstructed(blockers, x, y):
    # 所有平面阻挡轮廓为按逆时针排列的凸多边形。
    def inside(poly):
        return all(
            (b[0] - a[0]) * (y - a[1]) >= (b[1] - a[1]) * (x - a[0])
            for a, b in zip(poly, poly[1:] + poly[:1], strict=True)
        )

    return any(inside(poly) for poly in blockers)


def test_lod_and_repeatability(spec, harbor):
    expected = set(harbor)
    assert len(expected) == 9
    faces = []
    for lod in (0, 1, 2):
        count = 0
        keys = set()
        for key, mesh, collision in features(spec, 845, lod):
            ref, stop = harbor[key]
            keys.add(key)
            assert len(mesh.faces) == len(mesh.uv) == len(mesh.keys)
            assert not mesh.placements and not mesh.prototypes
            assert collision == stop
            if lod == 0:
                assert mesh.verts == ref.verts
                assert mesh.faces == ref.faces
                assert mesh.uv == ref.uv
            assert all(
                hypot(*p) < spec["world"]["hero_vertex_radius_max_m"]
                for p in mesh.verts
            )
            for uv in mesh.uv:
                area = sum(
                    a * d - b * c
                    for (a, b), (c, d) in zip(uv, uv[1:] + uv[:1], strict=True)
                )
                assert isfinite(area) and abs(area) > 1e-12
            count += len(mesh.faces)
        assert keys == expected
        faces.append(count)
    assert faces[0] > faces[1] > faces[2] > 0


def test_wall_curvature_only_applies_to_layout(spec, harbor):
    wall = harbor["KW_Maria"][0]
    assert min(p[2] for p in wall.verts) == 0
    assert max(p[2] for p in wall.verts) == 50
    assert max(p[2] for p in harbor["KW_InnerGate"][0].verts) == 50
    assert max(p[2] for p in harbor["KW_Watergate"][0].verts) == 50
    changed = deepcopy(spec)
    changed["world"]["distance_scale"] *= 2
    _, second, _ = next(wall_features(changed, 845, 0))
    assert wall.faces == second.faces
    for i in range(0, len(wall.verts), 411):
        x, y, z = wall.verts[i]
        a, b, c = second.verts[i]
        expected = 48000 - sqrt(48000**2 - x**2) - 96000 + sqrt(96000**2 - x**2)
        assert (x, z) == (a, c)
        assert y - b == pytest.approx(expected, abs=1e-9)


def test_bridge_ramps_and_collision_envelope(spec, harbor):
    merged = [poly for _, coll in harbor.values() for poly in coll]
    blockers = waterblockers(spec)
    assert sorted(merged) == sorted(blockers)
    cx, cy, top, half = bridge_profile(spec)
    assert walk_height(cx, cy, spec) + 1.65 == pytest.approx(3.95)
    assert walk_height(cx + half, cy, spec) == top
    assert walk_height(cx - half, cy, spec) == top
    for sign in (-1, 1):
        rail = cy + sign * (DECK_HALF + RAIL_INSIDE) / 2
        assert _obstructed(blockers, cx, rail)
        assert _obstructed(blockers, cx, cy + sign * 6)
    for i in range(233):
        x = cx - 29 + i * 0.25
        assert not _obstructed(blockers, x, cy)
        assert 0 <= walk_height(x, cy, spec) <= top
    for x in (108, 150):
        heights = []
        for i in range(113):
            y = cy - 14 + i * 0.25
            assert not _obstructed(blockers, x, y)
            heights.append(walk_height(x, y, spec))
        assert (heights[0], heights[-1]) == pytest.approx((0, 0), abs=1e-12)
        assert max(abs(q - p) for p, q in zip(heights, heights[1:])) < 0.05
    assert walk_height(130, 88, spec) is None


def test_quay_steps_bollards_and_boats(spec, harbor):
    bank, start, end, stairs = wharf(spec)
    blockers = waterblockers(spec)
    assert _obstructed(blockers, bank, (start + end) / 2)
    for a, b in stairs:
        for i in range(6):
            x = bank + 0.175 + 0.35 * i
            y = (a + b) / 2
            assert walk_height(x, y, spec) == pytest.approx(-0.16 * (i + 1))
            assert not _obstructed(blockers, x, y)
        assert walk_height(bank + 3, y, spec) == WHARF_Z
        assert _obstructed(blockers, bank + 4.5, y)
    for x, y in moorings(spec):
        assert _obstructed(blockers, x, y)
    for key in ("PR_Lighter01", "PR_Lighter02", "PR_Lighter03"):
        hull = harbor[key][0]
        assert len(hull.faces) <= 5000
        assert min(v[2] for v in hull.verts) < WATER_Z < max(v[2] for v in hull.verts)
        assert all(start < y < 115 for _, y, _ in hull.verts)


def test_reject_misaligned_bridge_or_lod(spec):
    changed = deepcopy(spec)
    changed["sample_block"]["bridge"]["center_m"][0] += 1.5
    with pytest.raises(ValueError):
        bridge_profile(changed)
    with pytest.raises(ValueError):
        next(features(spec, 845, 3))
