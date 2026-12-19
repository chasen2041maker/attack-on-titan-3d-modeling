"""向最小静态网格样品注入几何和纹理错误，测试回读与文件头核对。"""

from dataclasses import replace
import json
import struct

import numpy as np
import pytest

from .checks import Sample, bounds, compare, glb_header


@pytest.fixture
def model():
    uv = np.array(
        [[0.0, 0.0], [1.0, 0.0], [1.0, 1.0], [0.0, 0.0], [1.0, 1.0], [0.0, 1.0]]
    )
    vertices = np.column_stack((uv, uv[:, 0] * 0.5))
    return Sample(vertices, (uv, uv * 0.6 + 0.1), ("UV0", "UV1"), ("oak", "oak"))


def _reorder(sample, ids):
    return replace(sample, xyz=sample.xyz[ids], uv=tuple(uv[ids] for uv in sample.uv))


def test_reordered_triangles_keep_winding(model):
    assert (
        compare(model, _reorder(model, [4, 5, 3, 2, 0, 1]))["position_max_error_m"] == 0
    )
    with pytest.raises(ValueError, match="绕序"):
        compare(model, _reorder(model, [0, 2, 1, 3, 4, 5]))


def test_wrong_scale_and_position(model):
    with pytest.raises(ValueError, match="包围盒"):
        compare(model, replace(model, xyz=model.xyz * 100))
    altered = model.xyz.copy()
    altered[1, 0] = 0.88
    with pytest.raises(ValueError, match="世界坐标"):
        compare(model, replace(model, xyz=altered))


def test_corrupt_and_missing_layers(model):
    x, y = model.uv
    cases = (
        replace(model, uv=(x,)),
        replace(model, uv=(x, y * 2)),
        replace(model, uv=(x + 0.01, y)),
        replace(model, uv=(x, y + 0.01)),
        replace(model, uv=(x, x * 0)),
        replace(model, materials=("stone", "oak")),
        replace(model, xyz=model.xyz * 0),
        replace(model, xyz=model.xyz + np.nan),
    )
    for damaged in cases:
        with pytest.raises(ValueError):
            compare(model, damaged)


def test_bounds_reject_invalid_input():
    for xyz in ([], [[2, 3]], [[0, 0, np.inf]]):
        with pytest.raises(ValueError):
            bounds(xyz)


def _write(path, document):
    body = json.dumps(document).encode()
    body += b" " * (-len(body) % 4)
    path.write_bytes(
        struct.pack("<4sIII4s", b"glTF", 2, len(body) + 20, len(body), b"JSON") + body
    )


def test_glb_header(tmp_path, model):
    path = tmp_path / "face.glb"
    attributes = {"POSITION": 0, "TEXCOORD_0": 1, "TEXCOORD_1": 2}
    data = {
        "meshes": [{"primitives": [{"attributes": attributes}]}],
        "accessors": [{"min": [0.0, 0.0, -1.0], "max": [1.0, 0.5, 0.0]}],
        "buffers": [{"byteLength": 72}],
    }
    _write(path, data)
    assert glb_header(path, model)["file_bounds_error_m"] == 0
    data["buffers"][0]["uri"] = "external.bin"
    _write(path, data)
    with pytest.raises(ValueError, match="自包含"):
        glb_header(path, model)
    data["buffers"] = []
    del attributes["TEXCOORD_1"]
    _write(path, data)
    with pytest.raises(ValueError, match="UV"):
        glb_header(path, model)
    path.write_bytes(b"?" * 20)
    with pytest.raises(ValueError, match="文件头"):
        glb_header(path, model)
