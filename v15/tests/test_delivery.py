"""便携校验、图册和多档计时的轻量回归。"""

import json
from hashlib import sha256
from zipfile import ZipFile

import pytest

from deliver import verify, write, named, CHECKSUM
from gallery.album import plate, PLATES
from performance.measure import verify as check_measurement


def test_zip_roundtrip(tmp_path):
    folder = tmp_path / "含 空格"
    folder.mkdir()
    scene = folder / "场景.blend"
    scene.write_bytes(b"assembly")
    desc = folder / "note.md"
    desc.write_text("漫游", encoding="utf8")
    pack = tmp_path / "demo.zip"
    write(pack, named(folder, "新目录", [scene, desc]))
    new = tmp_path / "复核"
    verify(pack, new)
    assert (new / "新目录/场景.blend").read_bytes() == scene.read_bytes()
    assert (new / "新目录/note.md").read_bytes() == desc.read_bytes()
    assert (
        (tmp_path / "demo-SHA256SUMS.txt")
        .read_text()
        .startswith(sha256(pack.read_bytes()).hexdigest())
    )
    with pytest.raises(FileExistsError):
        verify(pack, new)
    with pytest.raises(FileExistsError):
        write(pack, {})


@pytest.mark.parametrize("entry", ["../a.txt", "x.exe:alternate", "x\\z", "good.txt"])
def test_reject_forged_archives(tmp_path, entry):
    pack = tmp_path / "bad.zip"
    with ZipFile(pack, "w") as f:
        f.writestr(CHECKSUM, "0" * 64 + "  " + entry + "\n")
        f.writestr(entry, "wrong")
    with pytest.raises(ValueError):
        verify(pack, tmp_path / "新目录")
    assert not (tmp_path / "a.txt").exists()


def test_manifest_required(tmp_path):
    pack = tmp_path / "partial.zip"
    with ZipFile(pack, "w") as f:
        f.writestr(CHECKSUM, "")
        f.writestr("unregistered", "...")
    with pytest.raises(ValueError):
        verify(pack, tmp_path / "result")


def test_plate_checks_real_png_header(tmp_path):
    from PIL import Image

    folder = tmp_path / "frames"
    folder.mkdir()
    key = PLATES[0][0]
    meta = dict(
        name=key,
        mode="final",
        camera_matrix=[[1, 0, 0, -2], [0, 1, 0, 3], [0, 0, 1, 4], [0, 0, 0, 1]],
        lens=32,
        samples=512,
    )
    (folder / (key + ".json")).write_text(json.dumps(meta))
    image = folder / (key + ".png")
    Image.new("RGB", (1920, 1080)).save(image)
    item = plate(tmp_path, PLATES[0])
    assert (item["key"], item["x"], item["y"], item["z"]) == ("F1", -2, 3, 4)
    Image.new("RGB", (1920, 1079)).save(image)
    with pytest.raises(ValueError):
        plate(tmp_path, PLATES[0])
    image.write_bytes(b"invalid")
    with pytest.raises(ValueError):
        plate(tmp_path, PLATES[0])


def test_stage_sampling(tmp_path):
    model = tmp_path / "scene"
    model.write_bytes(b"artwork")
    views = {str(k): dict(frames_ms=list(range(13)), p50_ms=6) for k in range(27)}
    (tmp_path / "walk_input.json").write_text(json.dumps({"events": list(views)}))
    data = dict(
        status="complete",
        stage="V15",
        start_utc=3,
        model_sha256=sha256(model.read_bytes()).hexdigest(),
    )
    for name in ("solid", "material", "repeat"):
        data[name] = dict(views=views.copy())
    check_measurement(data, model, 3)
    with pytest.raises(ValueError):
        check_measurement(data, model, 4)
    data["repeat"]["views"]["0"] = dict(frames_ms=[1], p50_ms=1)
    with pytest.raises(ValueError):
        check_measurement(data, model, 3)
    del data["repeat"]["views"]["0"]
    with pytest.raises(ValueError):
        check_measurement(data, model, 3)
