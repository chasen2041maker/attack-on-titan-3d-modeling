"""M4 计时结果必须同轮同工程。用临时项目模拟所有子进程，不启动 Blender。"""

from hashlib import sha256
import json
from pathlib import Path

import pytest

from aotgen.qa import walk_report as report
from aotgen.qa.compare import IDS
from .test_walk_report import _dump, _gpu, _load


def _fake_process(args, **options):
    assert options["timeout"] > 0 and options["check"]
    file = Path(args[args.index("--") + 1])
    if file.stem == "walk_bench":
        data = _gpu()
        data["visible_lods"] = {"LOD1": 7}
    else:
        data = _load("background" if "-b" in args else "foreground")
    _dump(file.parent, file.name, data)


@pytest.fixture
def project(tmp_path, monkeypatch):
    monkeypatch.setattr(report.subprocess, "run", _fake_process)
    (tmp_path / report.LIFE_MODEL).write_bytes(b"x" * 42)
    _dump(
        tmp_path,
        "build_manifest.json",
        dict(
            milestone="M4",
            cell_count=4,
            object_count=90,
            materials=["study"],
            levels={
                "LOD1": dict(
                    meshes=21,
                    unique_meshes=9,
                    unique_faces=400,
                    faces=1010,
                    triangles=1780,
                )
            },
        ),
    )
    _dump(tmp_path, "navigation.json", {"sample": 1})
    report.measure(Path(__file__), tmp_path)
    return tmp_path


def _shot(out, key):
    name = "morning_" + key
    image = out / (name + ".png")
    image.write_bytes(name.encode("ascii"))
    _dump(
        out,
        name + ".json",
        dict(
            id=name,
            camera=key,
            preset="morning",
            seconds=100,
            samples=512,
            threshold=0.018,
            device="CUDA",
            resolution=[1920, 1080],
            lens_mm=35,
            manifest_sha256=sha256(
                (out / "build_manifest.json").read_bytes()
            ).hexdigest(),
            png_sha256=sha256(image.read_bytes()).hexdigest(),
        ),
    )


def _edit(out, file, **changes):
    data = json.loads((out / file).read_text(encoding="utf8"))
    _dump(out, file, {**data, **changes})


def test_partial_then_full(project):
    _shot(project, "G1")
    partial = report.collect(project)
    assert partial["milestone"] == "M4"
    assert partial["renders"]["morning_G1"]["status"] == "pass"
    assert partial["renders"]["morning_G2"]["status"] == "not_measured"
    assert partial["visible_lods"] == {"LOD1": 7}
    assert partial["levels"]["LOD1"]["unique_meshes"] == 9
    for row in partial["loads"].values():
        assert row["measurement_ns"] == partial["measurement_ns"]
        assert (
            row["manifest_sha256"]
            == partial["renders"]["morning_G1"]["manifest_sha256"]
        )
    for key in (*report.VIEWS, *IDS):
        _shot(project, key)
    result = report.write_report(project)
    assert len(result["renders"]) == 11
    assert all(row["status"] == "pass" for row in result["renders"].values())
    assert json.loads((project / "bench.json").read_text(encoding="utf8")) == result
    assert result["measurement_ns"] == partial["measurement_ns"]


@pytest.mark.parametrize(
    "file", ("navigation.json", "build_manifest.json", report.LIFE_MODEL)
)
def test_project_data_changed(project, file):
    if file == report.LIFE_MODEL:
        (project / file).write_bytes(b"z" * 42)
    else:
        _edit(project, file, changed=True)
    with pytest.raises(ValueError, match="同一轮"):
        report.collect(project)


def test_merge_of_independent_measurements(project, monkeypatch):
    old = (project / "load_foreground.json").read_bytes()
    monkeypatch.setattr(report.time, "time_ns", lambda: 1)
    report.measure(Path(__file__), project)
    assert report.collect(project)["measurement_ns"] == 1
    (project / "load_foreground.json").write_bytes(old)
    with pytest.raises(ValueError, match="同一轮"):
        report.collect(project)


def test_project_changes_during_measurement(project, monkeypatch):
    previous = (project / "walk_bench.json").read_bytes()

    def interfere(args, **options):
        _fake_process(args, **options)
        _edit(project, "navigation.json", updated=True)

    monkeypatch.setattr(report.subprocess, "run", interfere)
    with pytest.raises(ValueError, match="测速期间"):
        report.measure(Path(__file__), project)
    assert (project / "walk_bench.json").read_bytes() == previous


@pytest.mark.parametrize(
    "visible", ({}, {"LOD1": 3}, {"LOD2": 7}, {"LOD1": 6, "LOD0": 1})
)
def test_other_view_cannot_replace_m4(project, visible):
    _edit(project, "walk_bench.json", visible_lods=visible)
    with pytest.raises(ValueError, match="LOD1"):
        report.collect(project)


@pytest.mark.parametrize(
    "replacement",
    [
        {"manifest_sha256": "old"},
        {"png_sha256": "different"},
        {"preset": "evening"},
        {"camera": "G2"},
        {"seconds": 0},
    ],
)
def test_stale_or_invalid_capture(project, replacement):
    _shot(project, "G1")
    _edit(project, "morning_G1.json", **replacement)
    with pytest.raises(ValueError, match="morning_G1"):
        report.collect(project)


def test_changed_image(project):
    _shot(project, "G1")
    (project / "morning_G1.png").write_bytes(b"other")
    with pytest.raises(ValueError, match="morning_G1"):
        report.collect(project)


def test_legacy_records_rejected_for_m4(project):
    _dump(project, "load_background.json", _load("background"))
    with pytest.raises(ValueError, match="同一轮"):
        report.collect(project)
    _edit(project, "walk_bench.json", measurement_ns=None)
    with pytest.raises(ValueError, match="本轮"):
        report.collect(project)


def test_mismatched_milestone(project):
    _edit(project, "build_manifest.json", milestone="M3")
    with pytest.raises(ValueError, match="清单版本"):
        report.measure(Path(__file__), project)


@pytest.mark.parametrize(
    "stage,expected",
    [
        ({}, "实体视图"),
        ({"solid": {}}, "步行"),
        ({"solid": {}, "walk": {}}, "材质预览"),
    ],
)
def test_interruption_retains_previous_run(project, monkeypatch, stage, expected):
    previous = (project / "walk_bench.json").read_bytes()

    def early_exit(args, **options):
        path = Path(args[args.index("--") + 1])
        if path.stem == "walk_bench":
            _dump(path.parent, path.name, dict(status="running", **stage))
        else:
            _fake_process(args, **options)

    monkeypatch.setattr(report.subprocess, "run", early_exit)
    with pytest.raises(RuntimeError, match=expected):
        report.measure(Path(__file__), project)
    assert (project / "walk_bench.json").read_bytes() == previous
