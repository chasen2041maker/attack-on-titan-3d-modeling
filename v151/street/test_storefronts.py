"""使用项目地块、门窗组件与三档实体网格复核临街改动。"""

from copy import deepcopy
from pathlib import Path
import sys

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "v14"))
sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "v13/tools"))
from aotgen.building import fronts, quiet, finished
from aotgen.layout import plots
from aotgen.core.geometry import cross, dot, sub
from inside import rooms
from inside.rooms.layout import SITES
from layout.generate import read_inputs, _design, build
from west import homes
from west.homes.storefronts import revise


@pytest.fixture(scope="module")
def block():
    spec, cfg = read_inputs()
    lots = plots.generate(spec, cfg["seed"])
    for lot in lots:
        _design(lot)
    plan = build(spec, cfg, lots, "compact")
    current, report = homes.prepare(plan)
    baseline = deepcopy(current)
    revise(current, {site[0] for site in SITES}, report)
    return baseline, current, report


def test_display_density_and_rooms(block):
    old, current, report = block
    assert rooms.plan(old) == rooms.plan(current)
    review = report["street_review"]
    assert review["before"]["display"] == 439
    counts = review["after"]
    assert counts["display"] == 242
    assert counts["awnings"] == 118
    assert counts["roof_materials"] == {"roof": 328, "tile": 327, "slate": 311}
    assert counts["by_zone"] == {
        "avenue": 53,
        "quay_bridge": 66,
        "market": 92,
        "other": 31,
    }
    assert report["unique"] >= 0.9 * len(current)
    for lot in current:
        row = report["records"][lot["building_id"]]
        assert row["digest"] == lot["facade_signature"]
        assert all(
            report["records"][key]["digest"] != row["digest"]
            for key in row["neighbors"]
        )
        m = fronts.StudyMesh(lot["seed"], 2)
        fronts.ground(m, lot, lot["design"])
        assert any(o[0] == "display" for o in m.openings) == (
            row["shape"]["ground"] == "display"
        )


class FrameInventory(fronts.StudyMesh):
    def __init__(self):
        super().__init__(845)
        self.diagonals = 0

    def beam(self, mat, a, b, *args, **kwargs):
        if mat == "wood" and a[0] != b[0] and a[2] != b[2]:
            self.diagonals += 1
        return super().beam(mat, a, b, *args, **kwargs)


def braces(lots):
    total = 0
    for lot in lots:
        if lot["grade"] != "main":
            continue
        d = lot["design"]
        m = FrameInventory()
        z = 0
        for i, height in enumerate(d["levels"]):
            fronts.trim_floor(
                m,
                d["extension"] * i,
                z,
                height,
                lot["frontage_m"] - 0.014,
                d["bays"],
                d["pattern"],
                d["extension"] if i + 1 < lot["floors"] else 0,
                lot.get("quiet_avenue", False),
            )
            z += height
        total += m.diagonals
    return total


def test_actual_avenue_diagonals(block):
    old, current, report = block
    counts = report["street_review"]
    assert braces(old) == counts["before"]["avenue_face_braces"] == 706
    assert braces(current) == counts["after"]["avenue_face_braces"] == 353


@pytest.mark.parametrize("style", [1, 2])
@pytest.mark.parametrize("lod", [0, 1])
@pytest.mark.parametrize("span", [1.94, 2.125, 2.75, 3.12])
def test_flat_panels_clear_timber(style, lod, span, block):
    _, current, _ = block
    m = finished.StreetMesh(current[11], lod)
    m.design["shutter"] = "shutter_blue"
    fronts.window(m, 0, 0, 0.85, 1.23, 1.47, style, wall_bay=span)
    width = m.openings[0][1]
    panels = [
        m.verts[j]
        for i, f in enumerate(m.faces)
        if m.keys[i] == "shutter_blue"
        for j in f
    ]
    assert max(abs(p[0]) for p in panels) < span / 2 - 0.1
    assert max(p[1] for p in panels) < 0.12
    for sign in (-1, 1):
        side = [p[0] for p in panels if sign * p[0] > 0]
        assert (max(side) - min(side)) * 2 + quiet.CASEMENT_GAP == pytest.approx(width)


@pytest.mark.parametrize("lod", [0, 1, 2])
def test_signs_and_collision(block, lod):
    old, current, _ = block
    for i in (5, 11, 13):
        m, c, r = homes.house(current[i], lod, current[i + 1])
        before, b, old_r = homes.house(old[i], lod, old[i + 1])
        assert c == b and old_r == r
        if lod < 2:
            assert (
                m.keys.count("sign") > before.keys.count("sign")
                or not current[i]["design"]["round"]
            )
        for face, uv in zip(m.faces, m.uv, strict=True):
            a, b, c = (m.verts[j] for j in face[:3])
            n = cross(sub(b, a), sub(c, a))
            assert dot(n, n) > 1e-22
            a, b, c = uv[:3]
            assert (
                abs((b[0] - a[0]) * (c[1] - a[1]) - (b[1] - a[1]) * (c[0] - a[0]))
                > 1e-14
            )
