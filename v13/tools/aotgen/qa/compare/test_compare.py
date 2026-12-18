"""冻结机位、独立交付文件和历史图配准的本地回归。"""

from copy import deepcopy
import json
from pathlib import Path
import runpy
import sys
from types import SimpleNamespace

import numpy as np
import pytest
from PIL import Image
from PIL.PngImagePlugin import PngInfo

from aotgen.qa.compare import IDS, verify
from aotgen.qa.compare.png import sanitized
from aotgen.qa.compare import plates, publish, rig
from aotgen.walk import export_runtime


def _camera(key):
    row = rig.REFS[key]
    data = SimpleNamespace(**{k: row[v] for k, v in rig.FIELDS.items()})
    data.dof = SimpleNamespace(
        focus_object=None, **{k: row["dof"][v] for k, v in rig.DEPTH.items()}
    )
    return SimpleNamespace(
        name=key, matrix_world=deepcopy(row["matrix_world"]), data=data
    )


@pytest.mark.parametrize("key", IDS)
def test_exact_reference(key):
    camera = _camera(key)
    assert verify(camera) == rig.REFS[key]["matrix_world"]
    camera.matrix_world[1][1] += 1e-12
    with pytest.raises(ValueError, match="matrix_world"):
        verify(camera)
    camera = _camera(key)
    camera.data.shift_x = 0.001
    with pytest.raises(ValueError, match="shift_x"):
        verify(camera)
    camera = _camera(key)
    camera.data.dof.use_dof = True
    with pytest.raises(ValueError, match="use_dof"):
        verify(camera)


def _frame(camera, digest=None):
    old = digest is None
    key = camera["id"]
    return dict(
        id=key if old else "morning_" + key,
        camera=key,
        preset="legacy" if old else "morning",
        clock="原场景" if old else "08:30",
        matrix_world=deepcopy(camera["matrix_world"]),
        lens_mm=camera["lens_mm"],
        samples=24 if old else 512,
        seconds=1.0,
        resolution=[1920, 1080],
        source_sha256=rig.GOLDEN["source"]["source_sha256"],
        manifest_sha256=digest,
        device="CPU" if old else "CUDA",
    )


@pytest.mark.parametrize(
    "field,value",
    [
        ("clock", "17:30"),
        ("samples", 24),
        ("manifest_sha256", "other"),
        ("resolution", [1680, 945]),
        ("seconds", float("inf")),
        ("lens_mm", 50),
        ("device", "unknown"),
    ],
)
def test_reject_inconsistent_output(field, value):
    camera = rig.REFS["v12_ref_20"]
    row = _frame(camera, "manifest")
    publish._validate(row, camera, "manifest")
    row[field] = value
    with pytest.raises(ValueError):
        publish._validate(row, camera, "manifest")


def _write(row, base, pixels):
    stem = base / row["id"]
    photo = stem.with_suffix(".png")
    pixels.save(photo)
    row["png_sha256"] = plates.digest(photo)
    stem.with_suffix(".json").write_text(json.dumps(row), encoding="utf8")


def test_contact_sheet_and_corruption(tmp_path, monkeypatch):
    dest = tmp_path / "对比"
    scene = tmp_path / "M4"
    dest.mkdir()
    scene.mkdir()
    key = "v12_ref_extra_14"
    camera = rig.REFS[key]
    monkeypatch.setattr(publish, "REFS", {key: camera})
    monkeypatch.setattr(publish, "VIEWS", {"G1": publish.VIEWS["G1"]})
    receipt = scene / "build_manifest.json"
    receipt.write_text(json.dumps({"milestone": "M4"}), encoding="utf8")
    digest = plates.digest(receipt)
    _write(_frame(camera), dest, Image.new("RGB", rig.FRAME, "white"))
    _write(_frame(camera, digest), scene, Image.new("RGB", rig.FRAME, "blue"))
    _write(
        _frame(publish.VIEWS["G1"], digest), scene, Image.new("RGB", rig.FRAME, "green")
    )
    data = publish.publish(scene, dest)
    files = publish.check_delivery(scene, dest)
    assert len(files) == 9 and len(set(files)) == 9
    pair = dest / data["pairs"][0]["pair"]
    with Image.open(pair) as plate:
        assert plate.getpixel((1919, 1079)) == (255, 255, 255)
        assert plate.getpixel((1920, 1079)) == (0, 0, 255)
    doc = dest / "compare.html"
    saved = doc.read_bytes()
    doc.write_text("x", encoding="utf8")
    with pytest.raises(ValueError, match="compare.html"):
        publish.check_delivery(scene, dest)
    doc.write_bytes(saved)
    blank = Image.new("RGB", (3840, 1080 + plates.BAR_HEIGHT))
    blank.save(pair)
    with pytest.raises(ValueError, match="拼版"):
        publish.check_delivery(scene, dest)
    (scene / "morning_G1.png").write_bytes(b"corrupt")
    with pytest.raises(ValueError, match="摘要"):
        publish.check_delivery(scene, dest)


def test_reject_unregistered_gallery_and_keep_pixels(tmp_path):
    image = np.random.default_rng(845).integers(0, 256, (360, 640, 3), dtype=np.uint8)
    src = tmp_path / "src.png"
    ref = tmp_path / "ref.png"
    archived = tmp_path / "archive.png"
    info = PngInfo()
    info.add_text("Local", "private metadata")
    Image.fromarray(image).save(src, pnginfo=info)
    Image.fromarray(image).save(ref)
    report = plates.attach_archive(src, ref, archived)
    assert report["matches"] == 20
    assert plates.attach_archive(src, ref, archived, check=True) == report
    with Image.open(archived) as clean:
        assert "Local" not in clean.info
        assert np.array_equal(image, np.asarray(clean))
    Image.fromarray(np.roll(image, 1, axis=0)).save(ref)
    with pytest.raises(ValueError, match="定位"):
        plates.attach_archive(src, ref, archived)


def test_reject_wrong_render_camera_or_truncated_png(tmp_path):
    path = tmp_path / "legacy.png"
    meta = PngInfo()
    meta.add_text("Camera", "Original")
    Image.new("RGB", (80, 45)).save(path, pnginfo=meta)
    data = path.read_bytes()
    assert b"Original" not in sanitized(data, camera="Original", resolution=[80, 45])
    with pytest.raises(ValueError, match="机位"):
        sanitized(data, camera="Timeline")
    with pytest.raises(ValueError, match="分辨率"):
        sanitized(data, resolution=[80, 46])
    with pytest.raises(ValueError, match="PNG"):
        sanitized(data[:-1])
    with pytest.raises(ValueError, match="PNG"):
        sanitized(data + b"suffix")
    with pytest.raises(ValueError, match="校验"):
        sanitized(data.replace(b"Original", b"Modified"))


@pytest.mark.parametrize("failure", ["override", "cancel", None])
def test_legacy_frame_binding_restored(tmp_path, monkeypatch, failure):
    row = rig.REFS["v12_ref_extra_23"]
    reference = _camera(row["id"])
    reference.name = row["display_name_zh"]
    other = _camera("v12_ref_10")
    frame = rig.GOLDEN["source"]["frame_current"]
    active = SimpleNamespace(camera=other, frame=frame)
    next_shot = SimpleNamespace(camera=other, frame=frame + 1)
    scene = SimpleNamespace(
        frame_set=lambda f: setattr(scene, "frame_current", f),
        objects={reference.name: reference},
        timeline_markers=[active, next_shot],
        cycles=SimpleNamespace(samples=24, device="CPU", adaptive_threshold=0.037),
        render=SimpleNamespace(),
    )

    def render(*, write_still):
        assert write_still and scene.frame_current == frame
        assert active.camera is reference and next_shot.camera is other
        if failure == "override":
            scene.camera = other
        if failure:
            return {"CANCELLED"} if failure == "cancel" else {"FINISHED"}
        info = PngInfo()
        info.add(b"tEXt", b"Camera\0" + reference.name.encode("utf8"))
        Image.new("RGB", rig.FRAME).save(scene.render.filepath, pnginfo=info)
        return {"FINISHED"}

    mock = SimpleNamespace(
        context=SimpleNamespace(view_layer=SimpleNamespace(update=lambda: None)),
        ops=SimpleNamespace(render=SimpleNamespace(render=render)),
    )
    monkeypatch.setitem(sys.modules, "bpy", mock)
    monkeypatch.setattr(sys, "path", sys.path.copy())
    shoot = runpy.run_path(str(Path(__file__).with_name("legacy.py")))["_shoot"]
    raw = tmp_path / "raw"
    raw.mkdir()
    target = tmp_path / (row["id"] + ".png")
    if failure:
        message = "时间线" if failure == "override" else row["id"]
        with pytest.raises(RuntimeError, match=message):
            shoot(scene, row, tmp_path, raw)
        assert not target.exists() and not target.with_suffix(".json").exists()
    else:
        shoot(scene, row, tmp_path, raw)
        receipt = json.loads(target.with_suffix(".json").read_text(encoding="utf8"))
        publish._validate(receipt, row, None)
        assert receipt["png_sha256"] == plates.digest(target)
    assert active.camera is other and next_shot.camera is other


@pytest.mark.parametrize("version", ("M2", "M3", "M4"))
def test_walk_versions(tmp_path, monkeypatch, version):
    (tmp_path / "navigation.json").write_text("{}", encoding="utf8")
    export_runtime(tmp_path, version)
    package = tmp_path / "walk"
    registry = runpy.run_path(str(package / "__init__.py"))["REFERENCES"]
    assert tuple(registry) == (IDS if version == "M4" else ())
    monkeypatch.setitem(sys.modules, "bpy", SimpleNamespace())
    validate = runpy.run_path(str(package / "start.py"))["_check_model"]
    model = tmp_path / ("shiganshina-" + version.lower() + ".blend")
    model.touch()
    validate(model, tmp_path, None if version == "M2" else "morning")
    with pytest.raises(RuntimeError):
        validate(model, tmp_path, "wrong")
    if version != "M2":
        evening = model.with_name(model.stem + "-evening.blend")
        evening.touch()
        validate(evening, tmp_path, "evening")
        with pytest.raises(RuntimeError):
            validate(evening, tmp_path, "morning")
