"""M1 下载与确定性遮罩的离线验证。"""

import hashlib
from contextlib import contextmanager

import pytest

from aotgen.materials import library, prepare
from aotgen.materials.weather_bake import bake_mask


def test_m1_source_records():
    scans = prepare.records(prepare.SOURCES)
    assert len({row["file"] for row in scans}) == len(scans)
    assert any(
        row["channel"] == "Environment" and row["dimensions_px"] == [4096, 2048]
        for row in scans
    )
    assert {
        "M_Timber",
        "M_Cobble",
        "M_Stone",
        "M_RoofTile",
        "M_Plaster",
        "M_Water",
        "M_WallMasonry",
        "M_Glass",
        "M_Metal",
        "M_DirtRoad",
    } <= set(library.MASTER_SLOTS)
    for key in library.MASTER:
        sources = library.sources(key)
        external = [r for r in sources if r["kind"] == "external"]
        assert len({s["reference"] for s in external}) == 3
        assert {s["license"] for s in external} == {"CC0-1.0"}
        assert all(len(s["sha256"]) == 64 for s in sources)
    with pytest.raises(KeyError):
        library.sources("missing")
    with pytest.raises(ValueError):
        prepare.records("unregistered.json")


def test_weather_is_reproducible():
    (expected,) = prepare.records(prepare.BAKES)
    png = bake_mask()
    assert png == bake_mask()
    assert png.startswith(b"\x89PNG\r\n\x1a\n")
    assert hashlib.sha256(png).hexdigest() == expected["sha256"]


def test_local_mirror(tmp_path, monkeypatch):
    payload = b"M1 test data"
    sample = dict(
        prepare.records(prepare.SOURCES)[0],
        bytes=len(payload),
        sha256=hashlib.sha256(payload).hexdigest(),
    )
    (baked,) = prepare.records(prepare.BAKES)

    def stub(which):
        return [sample] if which == prepare.SOURCES else [baked]

    calls = []

    @contextmanager
    def fake_urlopen(request, timeout):
        import io

        calls.append((request.full_url, timeout))
        yield io.BytesIO(payload)

    monkeypatch.setattr(prepare, "records", stub)
    monkeypatch.setattr(prepare, "urlopen", fake_urlopen)
    with pytest.raises(FileNotFoundError):
        prepare.prepare(tmp_path, offline=True)
    assert not calls
    assert prepare.prepare(tmp_path) == 2
    assert prepare.prepare(tmp_path, offline=True) == 2
    assert calls == [(sample["url"], prepare.TIMEOUT_S)]
    target = tmp_path / sample["file"]
    target.write_bytes(b"corrupt")
    with pytest.raises(ValueError, match="SHA-256"):
        prepare.prepare(tmp_path)
    assert target.read_bytes() == b"corrupt"
    with pytest.raises(ValueError):
        prepare._download(dict(sample, url="file:///no"))
    assert len(calls) == 1
