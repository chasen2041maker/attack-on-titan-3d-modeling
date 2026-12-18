"""模拟测量数据和最小包，只对执行结果进行断言。"""

import hashlib
import json
from pathlib import Path
import sys

import pytest


def _dependencies():
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    try:
        import package
        import results

        return package, results
    finally:
        sys.path.pop(0)


package, results = _dependencies()


def _write(folder, name, value):
    dest = folder / name
    dest.parent.mkdir(parents=True, exist_ok=True)
    dest.write_text(json.dumps(value), encoding="utf8")


def _trial():
    sample = {"angles_ms": list(range(1, 14)), "median_ms": 7}
    return {
        "views": {k: sample for k in results.VIEWS},
        "median_ms": 7,
        "slowest_view": "G1",
    }


def _walk(count):
    run = {
        "crossings": [{"changed": count, "ms": 11}],
        "max_crossing_ms": 11,
        "frames_ms": [5, 11],
        "fps": 125,
    }
    return {"cold": run, "repeat": run, "rapid": run}


@pytest.fixture()
def experiment(tmp_path):
    src = tmp_path / "source"
    out = tmp_path / "output"
    for name in package.FILES:
        _write(src, name, {"id": name})
    for folder in package.FOLDERS:
        _write(src, folder + "/id.json", {"id": folder})
    package.assemble(src, out)
    identity = {
        name: hashlib.sha256((src / name).read_bytes()).hexdigest()
        for name in package.FILES
        if name != "spec.json"
    }
    common = dict(
        hashes=identity,
        status="complete",
        resolution_px=[1280, 720],
        blender="4.5.17 LTS",
        visible_lods={"LOD1": 46},
        method="offscreen_readback",
        warmups_per_view=3,
    )
    for i, mode in enumerate(("baseline", "optimized")):
        for index in range(3):
            _write(
                out,
                f"{mode}_{index + 1}.json",
                dict(
                    **common,
                    mode=mode,
                    eevee_view_samples=4 // (i + 1),
                    first_draw_ms={"G2": 23},
                    pid=10 * i + index,
                    solid=_trial(),
                    material=_trial(),
                    material_repeat=_trial(),
                ),
            )
    ref = {"sha256": "a", "median_ms": 12}
    variant = {"sha256": "b", "median_ms": 11}
    isolated = dict(control=ref, test=variant, restored=ref, selection=1)
    _write(
        out,
        "isolate_1.json",
        dict(
            **common,
            mode="isolate",
            ablation={k: isolated for k in ("water", "glass", "props")},
        ),
    )
    _write(
        out,
        "cross_1.json",
        dict(**common, mode="cross", walk=_walk(0), mixed_walk=_walk(6)),
    )
    frames = []
    for n in range(1, 17):
        name = f"frames/{n:02}.png"
        _write(out, name, {"frame": n})
        frames.append(
            dict(
                file=name, sha256=hashlib.sha256((out / name).read_bytes()).hexdigest()
            )
        )
    _write(out, "capture_1.json", dict(**common, mode="capture", frames=frames))
    return out


def test_package_and_aggregation(experiment):
    record = results.summarize(experiment)
    assert len(record["baseline"]) == len(record["optimized"]) == 3
    assert record["ablation"]["water"]["restored_hash_match"]
    assert record["walk"]["mixed"]["rapid"]["max_crossing_ms"] == 11
    assert len(record["walk"]["frames"]) == 16
    assert (experiment / "Start-Bridge.cmd").is_file()


@pytest.mark.parametrize("file", ["frames/06.png", "sample/navigation.json"])
def test_changed_asset_fails(experiment, file):
    _write(experiment, file, {"invalid": 1})
    with pytest.raises(ValueError):
        results.summarize(experiment)


@pytest.mark.parametrize(
    "key,value", [("pid", 0), ("eevee_view_samples", 4), ("status", "failed")]
)
def test_mixed_or_incomplete_trials_fail(experiment, key, value):
    name = "optimized_2.json"
    row = json.loads((experiment / name).read_text())
    row[key] = value
    _write(experiment, name, row)
    with pytest.raises(ValueError):
        results.summarize(experiment)


def test_missing_camera_fails(experiment):
    name = "optimized_3.json"
    row = json.loads((experiment / name).read_text())
    row["material"]["views"].pop("G1")
    _write(experiment, name, row)
    with pytest.raises(ValueError):
        results.summarize(experiment)


def test_output_cannot_replace_input(tmp_path):
    with pytest.raises(ValueError):
        package.assemble(tmp_path, tmp_path / "sample")
