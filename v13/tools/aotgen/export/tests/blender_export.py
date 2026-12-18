"""只读复验正式导出。故障注入限于内存里新导入的临时网格。"""

from copy import deepcopy
from hashlib import sha256
import json
from pathlib import Path
import sys

import bmesh
import bpy

if __name__ == "__main__":
    sys.dont_write_bytecode = True
    sys.path.insert(0, str(Path(__file__).resolve().parents[3]))

from aotgen.export import binary, roundtrip, samples, trial


def _check_file(folder, key, digest):
    path = (folder / key).resolve(strict=True)
    assert path.is_relative_to(folder) and path.is_file()
    assert sha256(path.read_bytes()).hexdigest() == digest, key
    return path


def _expect_error(fn, message, *args):
    try:
        fn(*args)
    except ValueError as exc:
        assert message in str(exc), str(exc)
    else:
        raise AssertionError(f"未拒绝错误数据 {message}")


def _faults(sample, record, path, budget):
    damaged = deepcopy(record)
    damaged["lods"].reverse()
    _expect_error(binary.check_file, "顺序", path, sample, damaged)
    damaged = deepcopy(record)
    damaged["collisions"].pop()
    _expect_error(binary.check_file, "根级", path, sample, damaged)
    source = deepcopy(sample)
    source.models[0].verts[0] = (5, 5, 5)
    _expect_error(binary.check_file, "坐标误差", path, source, record)
    group = bpy.data.objects[sample.asset]
    item = record["lods"][0]
    model = bpy.data.objects[item["name"]]
    model.data.uv_layers["UV1"].data[0].uv = (1.25, 1.25)
    _expect_error(
        roundtrip._lod, "有效区域", model, group, item, budget["texel_px_per_m"]
    )
    hull = bpy.data.objects[record["collisions"][0]["name"]]
    edit = bmesh.new()
    try:
        edit.from_mesh(hull.data)
        edit.faces.remove(next(iter(edit.faces)))
        edit.to_mesh(hull.data)
    finally:
        edit.free()
    _expect_error(roundtrip._convex, "开放", hull)


def verify(root):
    assert (
        bpy.app.background
        and bpy.app.version == trial.SUPPORTED_VERSION
        and not bpy.data.filepath
    )
    folder = root / "ue"
    manifest = json.loads((folder / "ue_manifest.json").read_text("utf8"))
    budget = json.loads((root / "spec.json").read_text("utf8"))["budgets"]["quality"]
    inputs = samples.build_samples(root)
    keys, versions = trial._checked_materials(root, inputs)
    records = manifest["materials"]
    assert len(keys) == len(records) and records.keys() == versions.keys()
    textures = set()
    for key, row in records.items():
        assert row["version"] == versions[key]
        assert set(row["textures"]) == {"Normal", "BaseColor", "ORM"}
        for channel, item in row["textures"].items():
            assert item["space"] == ("sRGB" if channel == "BaseColor" else "Non-Color")
            textures.add(_check_file(folder, item["file"], item["sha256"]))
    assert textures == set((folder / "textures").glob("*.png"))
    for sample, record in zip(inputs, manifest["assets"], strict=True):
        path = _check_file(folder, record["fbx"], record["sha256"])
        result = roundtrip.check_roundtrip(path, sample, record, budget)
        assert result == record["check"]
        for lod in record["lods"]:
            assert set(lod["materials"]) <= records.keys()
        _faults(sample, record, path, budget)
    print(
        "M4_EXPORT_REVIEW",
        len(inputs),
        len(records),
        len(textures),
        len(inputs) * 5,
        flush=True,
    )


if __name__ == "__main__":
    verify(Path(sys.argv[sys.argv.index("--") + 1]).resolve(strict=True))
