"""M0 规格阶段回归测试。所有反例只改内存或临时副本。"""

from copy import deepcopy
import json
from pathlib import Path
import shutil
import subprocess
import sys

import pytest

from aotgen.core.plan import run, placement, cells
from aotgen.qa.cameras import validate_cameras
from aotgen.qa.site import project, write_site
from aotgen.qa.spec import (
    read,
    check_specs,
    validate_schema,
    validate_mount,
    validate_roads,
    validate_district,
    validate_sightlines,
)


ROOT = Path(__file__).resolve().parents[3]
SOURCE = ROOT / "spec"
EXAMPLE = ROOT / "docs/examples/asset.example.json"
PLAN = ROOT.parent / "景点/plan.png"


@pytest.fixture(scope="module")
def data():
    return check_specs(SOURCE, ROOT)


def test_clean_double_build_and_scale(tmp_path):
    source = tmp_path / "spec"
    shutil.copytree(SOURCE, source)

    def build(name):
        out = tmp_path / name
        subprocess.run(
            [
                sys.executable,
                str(ROOT / "build.py"),
                "--stage",
                "spec",
                "--target",
                "sample_block",
                "--seed",
                "845",
                "--spec",
                str(source),
                "--out",
                str(out),
            ],
            check=True,
            timeout=60,
            cwd=tmp_path,
        )
        assert read(out / "bench.json")["status"] == "no_scene"
        return (out / "build_manifest.json").read_bytes()

    first = build("first")
    assert first == build("second")
    a = json.loads(first)
    assert a["macro"]["radii_m"] == dict(sina=14000, rose=32000, maria=48000)
    assert a["macro"]["sagitta_m"] == pytest.approx(1.4648661)
    assert a["macro"]["anchors_m"]["shiganshina"] == [0, -48000, 0]
    assert len(a["cell_origins_m"]) == 16
    assert a["cell_origins_m"]["CELL_3_3"] == [110, 110, 0]
    world = read(source / "world.json")
    world["distance_scale"] = 0.05
    (source / "world.json").write_text(json.dumps(world), encoding="utf8")
    b = json.loads(build("third"))
    assert b["macro"]["radii_m"] == dict(sina=7000, rose=16000, maria=24000)
    assert b["macro"]["sagitta_m"] == pytest.approx(2.9298663)
    for key, xyz in a["macro"]["anchors_m"].items():
        assert b["macro"]["anchors_m"][key] == [x / 2 for x in xyz]
    for field in ("assets", "materials", "cell_origins_m", "local_sha256"):
        assert a[field] == b[field]
    for field in ("spec_sha256", "transforms_sha256"):
        assert a[field] != b[field]


@pytest.mark.parametrize(
    "key,path,value",
    [
        ("world", ["distance_scale"], 0),
        ("world", ["wall_height_m"], 5),
        ("world", ["north"], "-Y"),
        ("sample_block", ["plots", "minimum_buildings"], 50),
        ("sample_block", ["wall_artillery"], True),
        ("streets", ["roads", 0, "width_m"], 12.01),
        ("streets", ["roads", 1, "width_m"], 3),
        ("streets", ["roads", -1, "width_m"], 1.49),
        ("budgets", ["realtime", "angles"], 10),
        ("budgets", ["quality", "texel_px_per_m", "near_min"], 128),
        ("budgets", ["realtime", "cell_pause_ms_max"], 200),
        ("district", ["wall_thickness_parameter_m"], 0),
    ],
)
def test_reject_unsafe_spec(data, key, path, value):
    changed = deepcopy(data[key])
    obj = changed
    for step in path[:-1]:
        obj = obj[step]
    obj[path[-1]] = value
    with pytest.raises(ValueError):
        validate_schema(SOURCE, key, changed)


@pytest.mark.parametrize(
    "case",
    ["type", "lod", "grid", "uv", "slot", "evidence", "source", "prefix", "extra"],
)
def test_asset_schema(case):
    a = read(EXAMPLE)
    if case == "type":
        a["record_type"] = "asset"
    elif case == "lod":
        del a["lods"]["LOD1"]
    elif case == "grid":
        a["mount"]["width_m"] = 2.4
    elif case == "uv":
        a["uv_sets"] = ["UV0"]
    elif case == "slot":
        a["material_slots"] = {"M_Fake": "M_Fake"}
    elif case == "evidence":
        a["evidence"] = []
    elif case == "source":
        a["sources"] = []
    elif case == "prefix":
        a["aot_asset_id"] = "PR_Chair"
    else:
        a["unknown_flag"] = 1
    with pytest.raises(ValueError):
        validate_schema(SOURCE, "asset", a)


def test_sockets():
    asset = read(EXAMPLE)
    asset["mount"]["width_m"] = 2.75
    with pytest.raises(ValueError, match="width_m"):
        validate_mount(asset)
    asset = read(EXAMPLE)
    asset["sockets"]["front"]["normal"] = "-Y"
    with pytest.raises(ValueError, match="front"):
        validate_mount(asset)


@pytest.mark.parametrize(
    "case",
    [
        "matrix",
        "crop",
        "swap",
        "legacy",
        "vertical",
        "dof",
        "roll",
        "lens",
        "resolution",
    ],
)
def test_camera_immutability_and_framing(data, case):
    changed = deepcopy(data["golden"])
    refs, archive = changed["references"], changed["archive"]
    shots = {c["id"]: c for c in changed["golden"]}
    if case == "swap":
        refs[0], archive[0] = archive[0], refs[0]
    elif case == "legacy":
        refs[0]["shift_x"] += 1e-8
    elif case == "matrix":
        shots["G1"]["matrix_world"][0][3] += 1
    elif case == "crop":
        shots["G6"]["clip_end_m"] = 510
    elif case == "dof":
        shots["G3"]["dof"]["enabled"] = False
    elif case == "roll":
        shots["G5"]["shift_y"] = 0.01
    elif case == "vertical":
        shots["G1"]["target_m"] = shots["G1"]["position_m"]
    elif case == "resolution":
        changed["comparison"]["resolution_px"] = [1680, 945]
    else:
        shots["G2"]["lens_mm"] = 24
    with pytest.raises(ValueError):
        validate_cameras(changed, data["sample_block"]["bounds_m"])


def test_projection_and_site(data, tmp_path):
    projection = data["sample_block"]["plan_projection"]
    assert project(projection, [-40, -40, 0]) == pytest.approx(
        [1447.44, 1025.55], abs=0.02
    )
    assert project(projection, [160, 160, 0]) == pytest.approx(
        [2173.57, 337.04], abs=0.02
    )
    write_site(data, PLAN, tmp_path / "site.html")
    assert (tmp_path / "site.html").stat().st_size > PLAN.stat().st_size
    with pytest.raises(ValueError):
        write_site(data, EXAMPLE, tmp_path / "bad.html")


def test_cross_checks(data):
    world = deepcopy(data["world"])
    district = data["district"]
    block = deepcopy(data["sample_block"])
    world["distance_scale"] = 0.0001
    with pytest.raises(ValueError):
        placement(world, district)
    world["anchors"][1] = world["anchors"][0]
    with pytest.raises(ValueError):
        validate_district(world, district)
    block["bridge"]["road_id"] = "tree_lane"
    with pytest.raises(ValueError):
        validate_roads(data["streets"]["roads"], district, block)
    block["bounds_m"][0][0] -= 1
    with pytest.raises(ValueError):
        cells(block)


@pytest.mark.parametrize("case", ["deck", "rail", "gate", "quay"])
def test_sightline_conflicts(data, case):
    edited = deepcopy(data)
    block, district = edited["sample_block"], edited["district"]
    roads = edited["streets"]["roads"]
    if case == "deck":
        block["bridge"]["deck_z_m"] = 12
    elif case == "rail":
        next(r for r in roads if r["id"] == block["bridge"]["road_id"])["width_m"] = 4
    elif case == "gate":
        district["inner_gate_m"][1] += 10
    else:
        district["canal"]["quay_y_m"] = [90, 120]
    with pytest.raises(ValueError):
        validate_sightlines(edited["golden"], district, block, roads)


def test_errors_cannot_pass(tmp_path):
    file = tmp_path / "bad.json"
    file.write_text('{"units":"m","units":"km"}', encoding="utf8")
    with pytest.raises(ValueError, match="重复"):
        read(file)
    with pytest.raises(FileNotFoundError):
        run(tmp_path, 845, tmp_path / "missing", ROOT)
    with pytest.raises(ValueError):
        run(SOURCE, 845, tmp_path / "第十二版", ROOT)
    assert not (tmp_path / "第十二版").exists()
