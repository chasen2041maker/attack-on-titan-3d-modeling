"""分开核查绘制、加载和离线镜头预算，故障场景不得退化为成功记录。"""

import json
from pathlib import Path

import pytest

from aotgen.qa import walk_report
from aotgen.walk.route import VIEWS


def _dump(out, name, record):
    (out / name).write_text(json.dumps(record), encoding="utf8")


def _sweep(ms):
    views = {camera: dict(median_ms=ms, angles_ms=[ms] * 13) for camera in VIEWS}
    return dict(views=views, median_ms=ms, slowest_view=VIEWS[0])


def _load(mode):
    return dict(
        blend_bytes=42,
        peak_rss_bytes=6000000000,
        ready_s=30,
        file_s=20,
        object_count=90,
        mode=mode,
        texture_count=0,
        texture_bytes=0,
    )


def _gpu():
    return dict(
        status="complete",
        solid=_sweep(33),
        material=_sweep(66),
        warmups_per_view=3,
        yaw_deg=list(range(-6, 7)),
        resolution_px=[1280, 720],
        gpu="fixture",
        blender="4.5.17",
        visible_lods={"LOD1": 2},
        walk=dict(
            frames_ms=[10, 100, 10],
            frame_count=3,
            crossings=[dict(index=1)],
            fps=25,
            max_crossing_ms=100,
            distance_m=0.6,
            median_ms=10,
            p95_ms=100,
            max_ms=100,
            max_interval_m=0.2,
        ),
    )


@pytest.fixture
def folder(tmp_path):
    (tmp_path / walk_report.MODEL).write_bytes(b"x" * 42)
    _dump(
        tmp_path,
        "build_manifest.json",
        dict(
            object_count=90,
            materials=["study"],
            levels={"LOD1": dict(meshes=22, faces=888, triangles=1270)},
        ),
    )
    _dump(tmp_path, "walk_bench.json", _gpu())
    for mode in walk_report.LOADS:
        _dump(tmp_path, f"load_{mode}.json", _load(mode))
    return tmp_path


def test_thresholds_and_unmeasured_renders(folder):
    data = walk_report.write_report(folder)
    assert data["realtime_status"] == "pass"
    assert data["renders"]["G6"]["status"] == "not_measured"
    assert (folder / "bench.md").stat().st_size > 0
    assert json.loads((folder / "bench.json").read_text(encoding="utf8")) == data


def test_budget_failures_preserve_samples(folder):
    gpu = _gpu()
    gpu["solid"] = _sweep(33.1)
    gpu["walk"].update(
        frames_ms=[10, 105, 10], fps=24, max_crossing_ms=105, max_ms=105, p95_ms=105
    )
    _dump(folder, "walk_bench.json", gpu)
    _dump(folder, "load_foreground.json", {**_load("foreground"), "ready_s": 31})
    data = walk_report.collect(folder)
    assert data["realtime_status"] == "fail"
    failed = {k for k, v in data["metrics"].items() if v["status"] == "fail"}
    assert failed == {
        "solid_material_color_ms_max",
        "solid_walk_fps_min",
        "cell_pause_ms_max",
        "foreground_open_s_max",
    }
    assert data["solid"]["views"] == gpu["solid"]["views"]


@pytest.mark.parametrize(
    "device,samples,expected",
    [("CPU", 512, "fail"), ("CUDA", 512, "pass"), ("CUDA", 4, "fail")],
)
def test_renderer_metadata(folder, device, samples, expected):
    shot = dict(
        id="G1",
        device=device,
        samples=samples,
        resolution=[1920, 1080],
        seconds=900,
        threshold=0.017,
        lens_mm=35,
    )
    _dump(folder, "G1.json", shot)
    with pytest.raises(ValueError):
        walk_report.collect(folder)
    (folder / "G1.png").touch()
    report = walk_report.write_report(folder)
    assert report["renders"]["G1"]["status"] == expected
    assert report["realtime_status"] == "pass"


def test_material_repeat_never_replaces_first_sweep(folder):
    data = _gpu()
    data["material"] = _sweep(68)
    data["material_repeat"] = _sweep(41)
    _dump(folder, "walk_bench.json", data)
    result = walk_report.write_report(folder)
    assert result["realtime_status"] == "fail"
    assert result["metrics"]["eevee_preview_ms_max"]["observed"] == 68
    assert result["material_repeat"]["median_ms"] == 41
    data["material_repeat"]["views"]["G1"]["angles_ms"].pop()
    _dump(folder, "walk_bench.json", data)
    with pytest.raises(ValueError):
        walk_report.collect(folder)


def test_duplicate_samples_not_accepted(folder):
    data = _gpu()
    data["yaw_deg"][1] = data["yaw_deg"][0]
    _dump(folder, "walk_bench.json", data)
    with pytest.raises(ValueError):
        walk_report.collect(folder)


def test_missing_or_inconsistent_measurement(folder):
    data = _gpu()
    data["material"]["views"]["G2"]["angles_ms"].pop()
    _dump(folder, "walk_bench.json", data)
    with pytest.raises(ValueError):
        walk_report.collect(folder)
    _dump(folder, "walk_bench.json", _gpu())
    _dump(folder, "load_foreground.json", {**_load("foreground"), "object_count": 20})
    with pytest.raises(ValueError):
        walk_report.collect(folder)


def test_measurement_orchestration(folder, monkeypatch):
    calls = []

    def simulate(args, **opts):
        assert opts["timeout"] > 0 and opts["check"]
        destination = Path(args[args.index("--") + 1])
        assert "--disable-autoexec" in args
        job = Path(args[args.index("-P") + 1]).name
        calls.append(job)
        if job == "walk_bench.py":
            payload = _gpu()
        else:
            payload = _load("background" if "-b" in args else "foreground")
        _dump(destination.parent, destination.name, payload)

    monkeypatch.setattr(walk_report.subprocess, "run", simulate)
    walk_report.measure(Path(__file__), folder)
    assert calls == ["walk_load.py", "walk_load.py", "walk_bench.py"]
    assert walk_report.collect(folder)["realtime_status"] == "pass"


def test_day_does_not_mix_white_model_or_missing_evening(folder):
    day = folder / walk_report.DAY_MODEL
    day.write_bytes(b"x" * 42)
    with pytest.raises(ValueError, match="分目录"):
        walk_report.collect(folder)
    (folder / walk_report.MODEL).unlink()
    for key in VIEWS:
        name = "morning_" + key
        (folder / (name + ".png")).write_bytes(b"fixture")
        _dump(
            folder,
            name + ".json",
            dict(
                id=name,
                device="CUDA",
                samples=512,
                resolution=[1920, 1080],
                seconds=134,
                threshold=0.018,
                lens_mm=35,
            ),
        )
    result = walk_report.write_report(folder)
    assert result["milestone"] == "M3"
    assert len(result["renders"]) == 14
    for key in VIEWS:
        assert result["renders"]["morning_" + key]["status"] == "pass"
        assert result["renders"]["evening_" + key]["status"] == "not_measured"
