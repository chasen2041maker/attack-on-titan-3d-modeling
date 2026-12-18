"""验证 M3 归档清单、校验码、解压结构和目录隔离。"""

from hashlib import sha256
import json
from pathlib import Path
from zipfile import ZipFile
import pytest

from aotgen.qa import release_day as pkg


@pytest.fixture
def sample(tmp_path):
    root = tmp_path / "sample"
    root.mkdir()
    cameras = []
    files = {name + ".json": {} for name in pkg.RECORDS}
    for key, *_ in (*pkg.SHOTS, ("Garrison",)):
        camera = dict(
            id=key,
            lens_mm=50 if key == "Garrison" else 35,
            matrix_world=[[float(i == j) for j in range(4)] for i in range(4)],
        )
        if key != "Garrison":
            cameras.append(camera)
        for time, clock, angle in (("morning", "08:30", 20), ("evening", "17:30", 12)):
            stem = time + "_" + key
            files[stem + ".json"] = {
                **camera,
                "id": stem,
                "preset": time,
                "camera": key,
                "clock": clock,
                "sun_deg": angle,
                "samples": 512,
                "resolution": [1920, 1080],
            }
            (root / (stem + ".png")).write_bytes(b"capture")
    files["spec.json"] = dict(
        golden=dict(golden=cameras),
        budgets=dict(offline=dict(samples_max=512, resolution_px=[1920, 1080])),
    )
    files["build_manifest.json"] = dict(
        milestone="M3", geometry_sha256="sample", materials=[["MI_Test", "M_Master"]]
    )
    files["bench.json"] = dict(milestone="M3")
    files["density.json"] = dict(geometry_sha256="sample")
    files["v13/assets/cells.json"] = dict(assets=[dict(asset="SM_Test")])
    for name in pkg.INVENTORY:
        files["textures/" + name + ".json"] = dict(textures=[])
    files["textures/street_bakes.json"]["textures"].append(
        dict(file="T_Test.png", license="test", sha256=sha256(b"image").hexdigest())
    )
    for name, data in files.items():
        if "camera" in data:
            data["png_sha256"] = sha256(b"capture").hexdigest()
            data["manifest_sha256"] = sha256(
                json.dumps(files["build_manifest.json"]).encode()
            ).hexdigest()
        path = root / name
        path.parent.mkdir(exist_ok=True, parents=True)
        path.write_text(json.dumps(data), encoding="utf8")
    (root / "textures/T_Test.png").write_bytes(b"image")
    for name in (
        *pkg.MODELS,
        *pkg.PAGES,
        *pkg._assets(root, files["build_manifest.json"]),
        *["walk/" + n for n in pkg.RUNTIME],
    ):
        path = root / name
        path.parent.mkdir(exist_ok=True, parents=True)
        if not path.exists():
            path.write_bytes(b"sample")
    return root


def test_expected_content(sample, tmp_path):
    destination = tmp_path / "output"
    (sample / "debug.log").write_text("temporary", encoding="utf8")
    pkg.release(sample, destination)
    with ZipFile(destination / "shiganshina-v13-m3.zip") as archive:
        assert archive.read("M3/textures/T_Test.png") == b"image"
        assert "M3/debug.log" not in archive.namelist()
        assert "M3/start-walk.cmd".lower() in {s.lower() for s in archive.namelist()}
        assert all(".." not in Path(s).parts for s in archive.namelist())
    with ZipFile(destination / "textures-v13.zip") as archive:
        assert archive.read("textures/T_Test.png") == b"image"
        assert len(archive.namelist()) == len(pkg.INVENTORY) + 1
    with pytest.raises(ValueError):
        pkg.release(sample, destination)


def test_fails_closed(sample, tmp_path):
    with pytest.raises(ValueError):
        pkg.release(sample, sample / "copy")
    with pytest.raises(ValueError):
        pkg.release(sample, tmp_path / "第十二版")
    with pytest.raises(ValueError):
        pkg._checked(sample, Path(__file__).resolve())
    (sample / "textures/T_Test.png").write_bytes(b"diff")
    with pytest.raises(ValueError, match="校验码"):
        pkg.release(sample, tmp_path / "output")
    (sample / "density.json").write_text(
        '{"geometry_sha256":"different"}', encoding="utf8"
    )
    with pytest.raises(ValueError, match="密度"):
        pkg.release(sample, tmp_path / "output")


def test_reject_wrong_image(sample, tmp_path):
    (sample / "evening_Garrison.png").write_bytes(b"unrelated")
    with pytest.raises(ValueError, match="evening_Garrison"):
        pkg.release(sample, tmp_path / "changed")
