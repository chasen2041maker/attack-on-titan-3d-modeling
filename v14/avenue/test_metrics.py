"""预算检查拒绝误用小样、错误机位以及交付物变动。"""

import json
from pathlib import Path
import struct
import zlib

import pytest
from . import metrics
from .build import FROZEN, manifest


def _chunk(tag, data):
    return (
        struct.pack(">I", len(data))
        + tag
        + data
        + struct.pack(">I", zlib.crc32(tag + data))
    )


def _raster(width, height):
    head = struct.pack(">IIBBBBB", width, height, 8, 0, 0, 0, 0)
    pixels = zlib.compress(bytes((width + 1) * height))
    return (
        b"\x89PNG\r\n\x1a\n"
        + _chunk(b"IHDR", head)
        + _chunk(b"IDAT", pixels)
        + _chunk(b"IEND", b"")
    )


def _frames(folder):
    spec = metrics.read(metrics.SPEC)["offline"]
    (folder / "shots").mkdir()
    for key in metrics.HERO + metrics.INSPECTION:
        preview = key in metrics.INSPECTION
        width, height = (80, 45) if preview else spec["resolution_px"]
        meta = dict(
            width=width,
            height=height,
            key=key,
            engine=spec["engine"],
            preview=preview,
            samples=24 if preview else spec["samples_max"],
            seconds=10.8,
        )
        (folder / "shots" / (key + ".json")).write_text(
            json.dumps(meta), encoding="utf8"
        )
        (folder / "shots" / (key + ".png")).write_bytes(_raster(width, height))
    return spec


def test_shot_budget(tmp_path):
    spec = _frames(tmp_path)
    frames = metrics.shots(tmp_path, spec)
    assert frames["SouthBattery"]["time_s"]["passed"]
    assert frames["WestJoint"]["time_s"] is None
    spec["reference_seconds_max"] = 5
    assert not metrics.shots(tmp_path, spec)["Rose"]["time_s"]["passed"]


@pytest.mark.parametrize(
    "field,value", [("width", 80), ("key", "Rose"), ("preview", True), ("samples", 16)]
)
def test_reject_mixed_shots(tmp_path, field, value):
    spec = _frames(tmp_path)
    path = tmp_path / "shots/Cannon.json"
    data = metrics.read(path)
    data[field] = value
    path.write_text(json.dumps(data), encoding="utf8")
    with pytest.raises(ValueError, match="Cannon"):
        metrics.shots(tmp_path, spec)


def test_first_visit_budget_separate_from_fps(tmp_path):
    for kind in ["walk", "avenue"]:
        (tmp_path / f"shiganshina-{kind}.blend").write_bytes(bytes(16))
    bench = dict(
        walk={
            "cold": dict(fps=80, max_crossing_ms=121),
            "hot": dict(fps=21, max_crossing_ms=4),
        },
        max_static_ms=27,
        open_s=3,
        peak_working_set_bytes=1000000,
    )
    info = metrics.runtime(tmp_path, bench, metrics.read(metrics.SPEC)["realtime"])
    assert info["open_s"]["passed"] and info["static_median_ms"]["passed"]
    assert not info["walk_min_fps"]["passed"] and not info["crossing_ms"]["passed"]
    assert info["eevee_preview_ms"] is None


def test_manifest_requires_independent_scene(tmp_path):
    first = tmp_path / "one"
    second = tmp_path / "two"
    for folder in (first, second):
        (folder / "walk").mkdir(parents=True)
        for name in [
            *FROZEN,
            "walk/avenue.json",
            "audit-walk.json",
            "audit-avenue.json",
            "T_AvenueTracks.png",
            "textures-avenue.json",
            "gates-avenue.json",
            "gates-walk.json",
            "street_blockers.json",
        ]:
            (folder / name).write_bytes(b"{}")
    manifest(first)
    manifest(second, first)
    with pytest.raises(ValueError):
        manifest(first, first)
    (second / Path("walk/avenue.json")).write_bytes(b'{"moved":true}')
    with pytest.raises(ValueError):
        manifest(second, first)
