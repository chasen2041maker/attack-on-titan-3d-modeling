"""检查图册路线与精模测速的来源约束，在临时目录验证离线打包。"""

import hashlib
import json
from zipfile import ZipFile
import pytest

from quay import pack, metrics, gallery


def test_transport_checks_bytes_and_repeatability(tmp_path):
    image = b"raster"
    digest = hashlib.sha256(image).hexdigest()
    texture = dict(source="V14", file="t.png", sha256=digest)
    archive = tmp_path / (pack.TEXTURES + ".zip")
    files = {
        pack.MANIFEST: json.dumps({"t": texture}).encode(),
        "textures/t.png": image,
    }
    hash_a = pack._archive(archive, files)
    assert pack._archive(archive, files) == hash_a
    with ZipFile(archive) as zipped:
        assert zipped.read(pack.TEXTURES + "/textures/t.png") == image
        assert digest.encode() in zipped.read(pack.TEXTURES + "/" + pack.SUMS)
    files["textures/t.png"] = image + b"changed"
    with pytest.raises(ValueError):
        pack._archive(archive, files)


def test_catalog_rejects_unmeasured_route(tmp_path):
    shots = tmp_path / "shots"
    shots.mkdir()
    images = tmp_path / "walk-frames"
    images.mkdir()
    (tmp_path / "walk").mkdir()
    for key, *_ in gallery.STILLS + gallery.DETAILS:
        info = dict(
            key=key,
            position_m=[112, 27, 3.2],
            seconds=124,
            width=1920,
            height=1080,
            lens_mm=32,
        )
        (shots / (key + ".json")).write_text(json.dumps(info))
        (shots / (key + ".png")).touch()
    views = {}
    for key, _ in gallery.STOPS:
        views[key] = dict(eye_m=[112, 27, 3.2], p50_ms=8)
        (images / (key + ".png")).touch()
    path = [[0, 0], [3, 4], [3, 0]]
    nav = tmp_path / "walk/quay.json"
    nav.write_text(json.dumps(dict(path=path)))
    (tmp_path / "walk_bench.json").write_text(
        json.dumps(dict(views=views, route_m=path))
    )
    assert gallery.catalog(tmp_path)["distance"] == 9
    nav.write_text(json.dumps(dict(path=path[:2])))
    with pytest.raises(ValueError):
        gallery.catalog(tmp_path)


def test_preview_budget_records_slow_first_pass(tmp_path):
    model = tmp_path / "shiganshina-quay.blend"
    model.write_bytes(b"test")
    limits = dict(
        angles=3,
        solid_material_color_ms_max=33,
        eevee_preview_ms_max=66,
        resolution_px=[1280, 720],
    )
    bench = dict(yaw_deg=[-6, 0, 6], views={"bridge": dict(eye_m=[1, 2, 3])})
    data = dict(
        **bench,
        status="complete",
        model_sha256=hashlib.sha256(model.read_bytes()).hexdigest(),
        resolution_px=[1280, 720],
    )
    for key, timing in zip(("solid", "material", "repeat"), (30, 71, 56), strict=True):
        row = dict(eye_m=[1, 2, 3], p50_ms=timing, frames_ms=[timing, 1, 99])
        data[key] = dict(views={"bridge": row})
    file = tmp_path / "viewport.json"
    file.write_text(json.dumps(data))
    result = metrics.precise(tmp_path, bench, limits)
    assert result["solid"]["passed"] and result["repeat"]["passed"]
    assert not result["material"]["passed"]
    data["material"]["views"]["bridge"]["frames_ms"] = [1, 2, 3]
    file.write_text(json.dumps(data))
    with pytest.raises(ValueError):
        metrics.precise(tmp_path, bench, limits)
    model.write_bytes(b"other")
    with pytest.raises(ValueError):
        metrics.precise(tmp_path, bench, limits)
