"""验证比较器可区分两次构建的内容差异、无关时间戳与无效数据。"""

import json
from hashlib import sha256
from shutil import copytree

import pytest

from .compare_builds import MODES, ROUTES, SHOTS, compare, digest, load


def write(root, name, record):
    (root / (name + ".json")).write_text(json.dumps(record), encoding="utf-8")


def scene(root, mode, hero):
    sign = "1" * 64
    libs = {f"fields-{mode}.blend": None}
    if mode == "city":
        libs["scenery.blend"] = "fields-city.blend"
    for name in [*libs, f"shiganshina-{mode}.blend"]:
        (root / name).write_bytes(b"BLENDER")
    counts = {"ancient": 1, "oak": 1}
    record = {
        "mode": mode,
        "seed": 845,
        "stage": "V15",
        "meters_per_unit": 1,
        "buildings": 966,
        "libraries": libs,
        "materials_sha256": sign,
        "transforms_sha256": sign,
        "images": {"packed": True},
        "cameras": {"names": sorted(SHOTS)},
        "gates": dict.fromkeys(
            ["KW_InnerGate", "KW_SouthGate", "KW_Maria", "KW_Watergate"], 50
        ),
        "geometry": {
            "sha256": sign,
            "degenerate": 0,
            "dual_uv_meshes": 2,
            "countryside_meshes": 2,
        },
        "landscape": {
            "gn_evaluated": True,
            "gn_points": 1,
            "instances": 2,
            "types": counts,
            "sites_sha256": sign,
            "hero": {"prototype": hero, "triangles": 42},
            "expanded_asset_triangles": 84,
        },
    }
    record["scene_sha256"] = digest(record)
    write(root, "check-" + mode, record)
    write(
        root,
        "layout-" + mode,
        [[kind, 0, [x, 0, 0], [0, 0, 0]] for x, kind in enumerate(counts)],
    )
    write(
        root,
        "land-" + mode,
        {
            "geometry": {"North": {}},
            "shots": dict.fromkeys(sorted(SHOTS), [0, 0, 0]),
            "population": {"instances": {hero: 1, "AS_oak_0_L3": 1}, "types": counts},
        },
    )


@pytest.fixture
def builds(tmp_path):
    a, b = tmp_path / "A", tmp_path / "B"
    (a / "walk").mkdir(parents=True)
    terrain = b"hill"
    (a / "walk/relief.bin").write_bytes(terrain)
    row = {"distance_m": 4.2, "steps": 25, "max_dz_m": 0.01, "crossings": 0}
    write(
        a,
        "probe",
        {
            "relief": sha256(terrain).hexdigest(),
            "routes": dict.fromkeys(sorted(ROUTES), [row, row]),
        },
    )
    write(a, "plan", {"seed": 845, "lots": list(range(966))})
    write(a, "levels", {"count": 966})
    write(a, "walk/city", {"input_buildings": 966})
    write(a, "walk/exterior", {"shots": sorted(SHOTS)})
    mesh = {"uv": 3, "triangles": 42, "vertices": 36}
    write(a, "assets", {"items": dict.fromkeys([*MODES.values(), "AS_oak_0_L3"], mesh)})
    for mode, hero in MODES.items():
        scene(a, mode, hero)
    copytree(a, b)
    return a, b


def test_relocated_archive(builds):
    a, b = builds
    data = load(b, "land-city")
    data.update(timestamp=1234567, absolute_path=str(b))
    write(b, "land-city", data)
    write(b, "layout-walk", list(reversed(load(b, "layout-walk"))))
    assert compare(a, b)["match"]
    assert load(a, "comparison")["status"] == "MATCH"
    assert not (b / "comparison.json").exists()
    assert str(b) not in str(load(a, "comparison"))


def test_scene_changed_even_with_valid_checksum(builds):
    a, b = builds
    data = load(b, "check-walk")
    del data["scene_sha256"]
    data["materials_sha256"] = "2" * 64
    data["scene_sha256"] = digest(data)
    write(b, "check-walk", data)
    with pytest.raises(ValueError, match="modes"):
        compare(a, b)
    assert load(a, "comparison")["status"] == "MISMATCH"


def test_bad_report_cannot_preserve_previous_match(builds):
    a, b = builds
    compare(a, b)
    data = load(b, "check-city")
    data["scene_sha256"] = "0" * 64
    write(b, "check-city", data)
    with pytest.raises(ValueError, match="scene_sha256"):
        compare(a, b)
    assert not load(a, "comparison")["match"]


def test_different_route(builds):
    a, b = builds
    data = load(b, "probe")
    data["routes"]["hill"][1]["distance_m"] += 1
    write(b, "probe", data)
    with pytest.raises(ValueError, match="probe"):
        compare(a, b)


@pytest.mark.parametrize(
    "name", ["walk/relief.bin", "scenery.blend", "check-city.json", "land-walk.json"]
)
def test_missing_file(builds, name):
    a, b = builds
    (b / name).unlink()
    with pytest.raises((ValueError, FileNotFoundError)):
        compare(a, b)
    assert load(a, "comparison")["status"] == "INVALID"


def test_reject_same_folder(builds):
    a, _ = builds
    with pytest.raises(ValueError, match="independent"):
        compare(a, a)
