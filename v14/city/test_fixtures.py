"""静态街饰回归。常规测试用微型网格，Blender 后台脚本在 07 样版的内存副本上核对所有原件。"""

from collections import Counter
import json
from pathlib import Path
import sys
from types import SimpleNamespace

import numpy as np

if __name__ == "__main__":
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
    sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "v13/tools"))

from city import fixtures


def test_cell_boundaries():
    grid = {"bounds_m": [[-40, -40], [160, 160]], "cell_size_m": 50}
    assert fixtures._cell((-40, -40), grid) == (0, 0)
    assert fixtures._cell((-40.001, 10), grid) == (-1, 1)
    assert fixtures._cell((160, 160), grid) == (4, 4)


def test_vertex_world_matrix_and_topology():
    fields = dict(
        points=np.array([(1, 0, 0), (0, 1, 0), (0, 0, 1)], "f"),
        edges=np.array([(0, 1), (1, 2), (2, 0)], "i"),
        corners=np.array([0, 1, 2], "i"),
        border=np.array([0, 1, 2], "i"),
        faces=np.array([0], "i"),
        materials=np.array([1], "i"),
        smooth=np.array([True]),
        UV0=np.array([(0, 0), (0, 1), (1, 0)], "f"),
        UV1=np.array([(0, 0), (1, 0), (1, 1)], "f"),
    )
    matrix = np.array(
        [[0, -1, 0, 118], [1, 0, 0, -120], [0, 0, 1, 5], [0, 0, 0, 1]], "d"
    )
    anchor = (110, -125, 0)
    result, error = fixtures._part(
        fields,
        matrix,
        anchor,
        Counter(points=4, edges=5, corners=8),
        np.array([7, 5], "i"),
    )
    assert error == 0
    assert np.array_equal(result["points"], [(8, 6, 5), (7, 5, 5), (8, 5, 6)])
    assert np.array_equal(result["corners"], [4, 5, 6])
    assert np.array_equal(result["edges"], [(4, 5), (5, 6), (6, 4)])
    assert np.array_equal(result["border"], [5, 6, 7])
    assert np.array_equal(result["faces"], [8])
    assert np.array_equal(result["materials"], [5])
    for key in ("UV0", "UV1", "smooth"):
        assert np.array_equal(fields[key], result[key])


def test_other_editions_and_repeat_calls_rejected():
    import pytest

    for walk, stage, extras in [
        (False, "V14-08", {}),
        (True, "V14-07", {}),
        (True, "V14-08", dict(fixture_report="old")),
    ]:
        district = SimpleNamespace(
            walk=walk, scene=dict(stage=stage, walk_only=walk, **extras)
        )
        with pytest.raises(ValueError):
            fixtures.merge(district)


def _array(domain, prop, width=1, dtype="i"):
    values = np.empty((len(domain), width), dtype)
    domain.foreach_get(prop, values.ravel())
    return values if width > 1 else values[:, 0]


def _geometry(mesh):
    # 独立读取世界变换前的网格，不借用合并器的索引或数组。
    slots = np.array([m.as_pointer() for m in mesh.materials], dtype="int64")
    return dict(
        xyz=_array(mesh.vertices, "co", 3, "f"),
        vertices=_array(mesh.loops, "vertex_index"),
        counts=_array(mesh.polygons, "loop_total"),
        index=_array(mesh.polygons, "loop_start"),
        materials=slots[_array(mesh.polygons, "material_index")],
        smooth=_array(mesh.polygons, "use_smooth", dtype="?"),
        uv=[_array(mesh.uv_layers[name].data, "uv", 2, "f") for name in ("UV0", "UV1")],
    )


def _capture(scene, groups):
    cache = {}
    source = {}
    for group in groups.values():
        for obj in group.objects:
            if obj.data not in cache:
                cache[obj.data] = _geometry(obj.data)
            source[obj.name] = dict(
                geometry=cache[obj.data],
                matrix=np.array(obj.matrix_world),
                group=group.name,
                cell=obj["aot_cell"],
                kind=obj["aot_item"],
                yaw=obj.rotation_euler.z,
                origin=list(obj.location),
            )
    return source


def _check_item(row, old, obj, combined):
    assert (
        old["group"] == obj.users_collection[0].name and old["cell"] == obj["aot_cell"]
    )
    assert (
        old["origin"] == row["xyz"]
        and old["yaw"] == row["yaw"]
        and old["kind"] == row["kind"]
    )
    points = slice(*row["points"])
    faces = slice(*row["faces"])
    raw = old["geometry"]
    offset = int(combined["index"][faces.start])
    loops = slice(offset, offset + len(raw["vertices"]))
    matrix = old["matrix"]
    target = raw["xyz"] @ matrix[:3, :3].T + matrix[:3, 3]
    actual = combined["xyz"][points] + np.array(obj.location)
    error = float(np.max(np.linalg.norm(target - actual, axis=1)))
    assert error <= 0.000005
    assert np.array_equal(combined["vertices"][loops] - points.start, raw["vertices"])
    for key in ("counts", "smooth", "materials"):
        assert np.array_equal(combined[key][faces], raw[key])
    for a, b in zip(combined["uv"], raw["uv"], strict=True):
        assert np.array_equal(a[loops], b)
    return error


def _other(scene):
    return {
        o.name: (
            o.as_pointer(),
            o.data.as_pointer() if o.data else None,
            tuple(tuple(r) for r in o.matrix_world),
            o.hide_get(),
            o.hide_render,
        )
        for o in scene.objects
        if not o.get("fixture_count")
    }


def pilot():
    """仅用于独立后台进程，退出时丢弃内存中的合并结果，严格不保存原文件。"""
    import bpy
    from layout.generate import read_inputs

    scene = bpy.context.scene
    assert bpy.app.background and scene["stage"] == "V14-07" and scene["walk_only"]
    groups = {key: bpy.data.collections[key] for key in fixtures.COLLECTIONS}
    original = _capture(scene, groups)
    isolated = {name: r for name, r in _other(scene).items() if name not in original}
    before = len(scene.objects)
    district = SimpleNamespace(
        walk=True, scene=scene, spec=read_inputs()[0], groups=groups
    )
    report = fixtures._rebuild(district)
    assert isolated == _other(scene)
    assert len(original) == report["original_objects"] == 1060
    assert len(scene.objects) == len(isolated) + report["objects"]
    peak = 0.0
    for group in groups.values():
        for obj in group.objects:
            rows = json.loads(obj["fixture_index"])
            merged = _geometry(obj.data)
            assert len(rows) == obj["fixture_count"]
            assert obj.visible_get()
            for row in rows:
                peak = max(
                    peak, _check_item(row, original.pop(row["name"]), obj, merged)
                )
    assert not original and report["objects"] == 53
    print(
        "FIXTURES_VERIFIED",
        before,
        len(scene.objects),
        len(isolated),
        peak,
        json.dumps(report),
    )


if __name__ == "__main__":
    pilot()
