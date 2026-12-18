"""晨昏交付中的可移植数据、镜头记录、铺石投影与贴图密度检查。"""

import json
from types import SimpleNamespace

import numpy as np
import pytest

from aotgen.layout import finish
from aotgen.qa import day_report, day_review, texels
from aotgen.walk import export_runtime, haze


@pytest.fixture
def capture(tmp_path):
    matrix = np.eye(4).tolist()
    cameras = []
    for key, *_ in day_review.SHOTS:
        camera = dict(id=key, matrix_world=matrix, lens_mm=35)
        cameras.append(camera)
        for preset, (clock, sun) in day_report.LIGHT.items():
            stem = preset + "_" + key
            row = dict(
                **camera,
                seconds=111.0,
                samples=512,
                resolution=[1920, 1080],
                threshold=0.018,
                preset=preset,
                camera=key,
                clock=clock,
                sun_deg=sun,
            )
            row["id"] = stem
            (tmp_path / (stem + ".png")).write_bytes(b"fixture")
            (tmp_path / (stem + ".json")).write_text(json.dumps(row), encoding="utf8")
    return dict(
        golden=dict(golden=cameras),
        budgets=dict(offline=dict(samples_max=512, resolution_px=[1920, 1080])),
    )


def test_verify_all_cameras(tmp_path, capture):
    day_report.check_shots(tmp_path, capture)
    shots = day_review._shots(tmp_path)
    assert [s["key"] for s in shots] == [f"G{i}" for i in range(1, 7)]
    assert shots[4]["evening"]["file"] == "evening_G5.png"


@pytest.mark.parametrize(
    "field,new",
    [
        ("clock", "08:30"),
        ("lens_mm", 26),
        ("sun_deg", 20),
        ("matrix_world", np.zeros((4, 4)).tolist()),
        ("resolution", [640, 360]),
        ("samples", 64),
        ("preset", "morning"),
        ("id", "G2"),
    ],
)
def test_refuse_stale_or_preview_data(tmp_path, capture, field, new):
    file = tmp_path / "evening_G2.json"
    row = json.loads(file.read_text(encoding="utf8"))
    row[field] = new
    file.write_text(json.dumps(row), encoding="utf8")
    with pytest.raises(ValueError, match="evening_G2"):
        day_report.check_shots(tmp_path, capture)


def test_reject_mixed_lighting_or_missing_shot(tmp_path, capture):
    (tmp_path / "morning_G1.png").unlink()
    with pytest.raises(FileNotFoundError):
        day_review._shots(tmp_path)
    capture["golden"]["golden"].pop()
    with pytest.raises(ValueError):
        day_report.check_shots(tmp_path, capture)


@pytest.mark.parametrize("lod", [0, 1, 2])
@pytest.mark.parametrize(
    "name,key", [("SM_StoneBridge", "cobble"), ("SM_Market", "paving")]
)
def test_vertical_bridge_paving_uses_local_uv(lod, name, key):
    uv = [(0.0, 0.0), (1.0, 0.0), (0.0, 1.0)]
    mesh = SimpleNamespace(
        verts=[(0, 0, 0), (1, 0, 0), (0, 0, 1), (0, 1, 0.01)],
        keys=["paving", "paving"],
        faces=[(0, 1, 2), (0, 1, 3)],
        uv=[uv.copy(), uv.copy()],
        lod=lod,
    )
    finish.assign(name, mesh)
    assert mesh.keys == ["curb", key if lod == 0 else f"{key}_L{lod}"]
    assert mesh.uv[0] == uv
    mats = {k: {"uv_repeat": 1.0} for k in mesh.keys}
    finish.balance(mesh, mats, {"mid": 256, "far": [64, 128]})
    assert mesh.uv[1] == [(0, 0), (1 / 1.5, 0), (0, 1 / 1.5)]
    density = np.sqrt(texels.area2(np.asarray(mesh.uv)) / 0.5) * np.asarray(
        [2048, [2048, 400, 168][lod]]
    )
    assert density[1] == pytest.approx([2048, 400, 168][lod] / 1.5)
    assert np.min(density) >= [512, 256, 64][lod]
    if lod == 2:
        assert np.max(density) <= 128


def test_measure_collapsed_and_over_limit():
    stats = texels.stats(
        np.asarray([2.0, 5.0, 3.0]), np.asarray([0.0, 80.0, 200.0]), 64, 128
    )
    assert stats["collapsed"] == 1
    assert stats["in_range_pct"] == 50
    assert stats["above_pct"] == 30
    assert stats["weighted_median"] == 80


def test_day_walk(tmp_path):
    (tmp_path / "navigation.json").write_text("{}", encoding="utf8")
    export_runtime(tmp_path, "M3")
    for stem in ("Start-Walk", "Start-Walk-Evening"):
        assert (tmp_path / (stem + ".cmd")).is_file()
    with pytest.raises(ValueError):
        export_runtime(tmp_path, "M0")


def test_fog_range_restored():
    mist = SimpleNamespace()
    fade = SimpleNamespace(inputs=[SimpleNamespace() for i in range(3)])
    sc = SimpleNamespace(
        world=SimpleNamespace(mist_settings=mist),
        node_tree=SimpleNamespace(nodes={"DepthFade": fade}),
    )
    for k, expected in [("G1", (12, 307)), ("G6", (353, 604)), ("G2", (12, 307))]:
        haze.frame(sc, k)
        assert (fade.inputs[1].default_value, fade.inputs[2].default_value) == expected
