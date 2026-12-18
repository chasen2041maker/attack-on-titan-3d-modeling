"""导出层纯数据测试。只生成临时数组和几何，不访问外部服务。"""

import json
import numpy as np
from PIL import Image
import pytest

from aotgen.building.terrace import signature
from aotgen.building.finished import profile
from aotgen.export import atlas, channels, packing, samples
from aotgen.materials.street import SCANS


def test_transform_flips_only_green():
    rgb = np.array([[[0, 0, 0], [5, 255, 7], [20, 80, 99]]], dtype=np.uint8)
    saved = rgb.copy()
    converted = channels.direct_x(rgb)
    np.testing.assert_array_equal(saved, rgb)
    np.testing.assert_array_equal(converted[0], [[0, 255, 0], [5, 0, 7], [20, 175, 99]])
    np.testing.assert_array_equal(channels.direct_x(converted), rgb)


@pytest.mark.parametrize(
    "invalid",
    [
        np.zeros((2, 2, 3)),
        np.zeros((3, 3), dtype=np.uint8),
        np.zeros((1, 1, 4), dtype=np.uint8),
    ],
)
def test_invalid_format(invalid):
    with pytest.raises(ValueError):
        channels.direct_x(invalid)
    with pytest.raises(ValueError):
        channels.pack(invalid, SCANS["iron"])


def test_orm_uses_ao_calibrated_roughness_and_master_metallic():
    arm = np.array([[[83, 0, 255], [244, 255, 0]]], dtype=np.uint8)
    iron = channels.pack(arm, SCANS["iron"])
    stone = channels.pack(arm, SCANS["stone"])
    np.testing.assert_array_equal(iron[:, :, 0], arm[:, :, 0])
    assert iron[0, 1, 1] > iron[0, 0, 1]
    assert np.all(iron[:, :, 2] == 189)
    assert np.all(stone[:, :, 2] == 0)
    assert arm[0, 0, 2] == 255


def test_pbr_lossless_roundtrip(tmp_path):
    (tmp_path / "textures").mkdir()
    array = np.asarray([[[12, 210, 80], [210, 235, 194]]], dtype=np.uint8)
    diffuse = channels._tone(array, SCANS["cream"])
    item = channels._save(tmp_path, "T_Test", diffuse, "sRGB")
    assert item["dimensions_px"] == [2, 1]
    assert item["space"] == "sRGB"
    with Image.open(tmp_path / item["file"]) as image:
        np.testing.assert_array_equal(np.asarray(image), diffuse)
    assert np.any(diffuse != array)


def _square():
    return np.asarray(
        [[[0.1, 0.1], [0.7, 0.1], [0.1, 0.7]], [[0.7, 0.1], [0.1, 0.7], [0.7, 0.7]]]
    )


def test_lightmap_accepts_touching_edges_both_windings():
    faces = _square()
    assert packing.verify_lightmap(faces) == 0.36
    assert packing.verify_lightmap(faces[:, ::-1]) == 0.36


@pytest.mark.parametrize(
    "overlap",
    [
        [[0.1, 0.1], [0.7, 0.1], [0.1, 0.7]],
        [[0.2, 0.2], [0.3, 0.2], [0.2, 0.3]],
        [[0.3, 0.01], [0.3, 0.8], [0.35, 0.8]],
    ],
)
def test_lightmap_rejects_positive_area_overlap(overlap):
    faces = _square()
    faces[1] = overlap
    with pytest.raises(ValueError, match="重叠"):
        packing.verify_lightmap(faces)


@pytest.mark.parametrize("corner", [(1.0, 0.3), (0.7, 0.1), (float("nan"), 0.3)])
def test_lightmap_rejects_bad_uv(corner):
    faces = _square()
    faces[0, 0] = corner
    with pytest.raises(ValueError):
        packing.verify_lightmap(faces)


def test_lightmap_packing_preserves_gutters_and_is_repeatable():
    faces = _square() * np.array([1.0, 2.0])
    count = np.array([3, 3])
    index = np.array([0, 0, 0, 1, 1, 1])
    uv = faces.reshape(-1, 2)
    islands = atlas._lightmap(uv, index, count, 128)
    np.testing.assert_array_equal(atlas._lightmap(uv, index, count, 128), islands)
    assert islands.min() >= 2 / 128
    assert islands.max() <= 1 - 2 / 128
    assert packing.verify_lightmap(islands.reshape(-1, 3, 2)) > 0
    with pytest.raises(ValueError):
        atlas._lightmap(uv, index, count, 3)


def test_face_winding_rejects_self_overlap():
    with pytest.raises(ValueError, match="折叠"):
        atlas._check_winding(np.array([0.5, -0.1]), np.array([0, 0]), 1)


def _lot():
    lot = dict(
        building_id="H010",
        archetype="shop_house",
        grade="main",
        seed=1455670274,
        frontage_m=8.5,
        body_depth_m=9,
        front_center_m=[-5.56677, 10.04373, 0],
        end_left=True,
        end_right=False,
        floors=3,
    )
    lot["design"] = profile(lot)
    lot["facade_signature"] = signature(lot["design"])
    return lot


def test_catalog_reuses_design_and_all_three_lods(tmp_path):
    lot = _lot()
    path = tmp_path / "lots.json"
    path.write_text(json.dumps([lot]), encoding="utf8")
    models = samples.build_samples(tmp_path)
    assert [s.asset for s in models] == [
        "KB_ShopWindow_A",
        "SM_ShopHouse_H010",
        "PR_Barrel_A",
    ]
    assert [len(s.hulls) for s in models] == [4, 2, 1]
    for item in models:
        assert [m.lod for m in item.models] == [0, 1, 2]
        a, b, c = [len(m.faces) for m in item.models]
        assert a > b > c > 0
        assert set(item.models[0].keys) <= SCANS.keys()
    assert models[1].source["facade_signature"] == lot["facade_signature"]


@pytest.mark.parametrize(
    "lots",
    [
        [],
        [_lot(), _lot()],
        [dict(_lot(), facade_signature="bad")],
        [dict(_lot(), archetype="warehouse")],
    ],
)
def test_changed_lot_is_refused(tmp_path, lots):
    (tmp_path / "lots.json").write_text(json.dumps(lots), encoding="utf8")
    with pytest.raises(ValueError):
        samples.build_samples(tmp_path)
