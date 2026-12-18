"""M4 三个本地归档的目录隔离、数据关联、完整性和失败路径。"""

from hashlib import sha256
import json
from pathlib import Path
from zipfile import ZipFile

import pytest

from aotgen.qa import release_life as pkg


def _write(file, data=b"sample"):
    file.parent.mkdir(parents=True, exist_ok=True)
    if isinstance(data, bytes):
        file.write_bytes(data)
    else:
        file.write_text(json.dumps(data), encoding="utf8")


def _edit(file, **changes):
    _write(file, {**pkg._read(file), **changes})


def _ue(root):
    files = {}
    value = sha256(b"sample").hexdigest()
    for channel in pkg.UE_CHANNELS:
        name = f"textures/T_{channel}.png"
        files[channel] = dict(file=name, sha256=value)
        _write(root / name)
    assets = []
    for kind, key in (
        ("prop", "PR_Test"),
        ("building_module", "KB_Test"),
        ("static_mesh", "SM_Test"),
    ):
        name = f"fbx/{key}.fbx"
        _write(root / name)
        assets.append(
            dict(
                aot_asset_id=key,
                aot_kind=kind,
                fbx=name,
                sha256=value,
                collisions=[{}],
                lods=[
                    dict(level=level, materials=["MI_Test", "MI_Test2"])
                    for level in pkg.LODS
                ],
                uv_sets=["UV0", "UV1"],
                check={"status": "pass"},
            )
        )
    _write(root / "report.md")
    _write(
        root / "ue_manifest.json",
        dict(
            milestone="M4",
            fbx_units="cm",
            assets=assets,
            materials={key: dict(textures=files) for key in ("MI_Test", "MI_Test2")},
        ),
    )


def _assets(root):
    names = (
        ("kits/building", "SM_Test"),
        ("props", "PR_Box"),
        ("vegetation", "VG_Grass"),
        ("materials", "MI_Test"),
    )
    for folder, key in names:
        _write(root / f"{folder}/{key}.json", dict(aot_asset_id=key))
        _write(root / f"{folder}/{key}.blend")
    catalog = dict(
        assets=[
            dict(asset=key, group=folder)
            for folder, key in names
            if folder in pkg.MODEL_GROUPS
        ]
    )
    _write(root / "street_library.json", catalog)
    _write(
        root / "cells.json", dict(assets=[dict(asset="SM_Test")], sha256=pkg.digest({}))
    )
    _write(root / "blender_assets.cats.txt")
    _write(root / "materials/T_SurfaceIndex.blend")
    return catalog, [[name, 1] for _, name in names]


@pytest.fixture
def sample(tmp_path, monkeypatch):
    root = tmp_path / "M4"
    gallery = tmp_path / "对比"
    output = tmp_path / "下载"
    # 替身只接管像素核验。真实配对和相机由 compare.publish 的集成测试覆盖。
    monkeypatch.setattr(pkg, "check_delivery", lambda project, dest: pkg.COMPARISON)
    for name in pkg.COMPARISON:
        _write(gallery / name)
    for name in (*pkg.MODELS, *pkg.GUIDES, *("walk/" + name for name in pkg.RUNTIME)):
        _write(root / name)
    for shot in pkg.CAPTURES:
        _write(
            root / (shot + ".json"),
            dict(id=shot, png_sha256="png", manifest_sha256="manifest"),
        )
        _write(root / (shot + ".png"))
    catalog, assets = _assets(root / pkg.LIBRARY)
    _ue(root / "ue")
    value = sha256(b"sample").hexdigest()
    for name in pkg.CATALOGS:
        index = (
            [dict(file="T_Test.png", id="T_Test", license="sample", sha256=value)]
            if name == "life_maps"
            else []
        )
        _write(root / f"textures/{name}.json", dict(textures=index))
    _write(root / "textures/T_Test.png")
    empty = pkg.digest({})
    placed = [dict(asset="PR_Box")]
    manifest = dict(
        milestone="M4",
        geometry_sha256="geometry",
        spec_sha256=empty,
        navigation_sha256=empty,
        layout_sha256=empty,
        materials=[["MI_Test", "M_Master"]],
        textures={"T_Test.png": value},
        assets=assets,
        dressing=dict(hash=pkg.digest(placed), placements=1, catalog=2),
        cell_count=1,
        object_count=4,
        levels={},
    )
    records = {name: {} for name in pkg.RECEIPTS}
    records.update(
        bench=dict(milestone="M4", object_count=4),
        build_manifest=manifest,
        density=dict(geometry_sha256="geometry"),
        dressing=dict(items=placed, library=pkg.digest(catalog)),
    )
    for mode in ("foreground", "background"):
        records["load_" + mode] = dict(
            mode=mode, object_count=4, blend_bytes=len(b"sample")
        )
    for name, row in records.items():
        _write(root / (name + ".json"), row)
    return root, gallery, output


def test_complete(sample):
    root, gallery, output = sample
    for file in (
        root / "walk/__pycache__/unused.pyc",
        root / "private.png",
        root / "ue/test.fbx",
        root / "v13/assets/props/PR_Box.blend1",
        gallery / "draft.png",
        root / "textures/debug.png",
    ):
        _write(file)
    pkg.release(*sample)
    assert sorted(file.name for file in output.iterdir()) == sorted(
        (pkg.MAP_ZIP, pkg.MODEL_ZIP, pkg.UE_ZIP)
    )
    with ZipFile(output / pkg.MODEL_ZIP) as zipfile:
        names = zipfile.namelist()
        assert all(
            name.startswith(("M4/", "对比/")) and ".." not in Path(name).parts
            for name in names
        )
        assert not any(
            name.endswith((".pyc", ".blend1", "private.png", "draft.png", "debug.png"))
            or "ue/" in name
            for name in names
        )
        assert all("对比/" + file in names for file in pkg.COMPARISON)
        assert len([name for name in names if name.startswith("对比/")]) == 41
        assert all("M4/" + file in names for file in pkg.FRAMES)
        assert "M4/v13/assets/vegetation/VG_Grass.blend" in names
        assert "M4/v13/assets/props/PR_Box.json" in names
        assert "M4/textures/life_maps.json" in names
        assert "M4/walk/start.py" in names
    with ZipFile(output / pkg.MAP_ZIP) as zipfile:
        assert len(zipfile.namelist()) == len(pkg.CATALOGS) + 1
        assert zipfile.read("textures/T_Test.png") == b"sample"
    with ZipFile(output / pkg.UE_ZIP) as zipfile:
        assert len(zipfile.namelist()) == 8
        assert zipfile.read("ue/fbx/KB_Test.fbx") == b"sample"
        assert all(name.startswith("ue/") for name in zipfile.namelist())
    with pytest.raises(ValueError, match="空"):
        pkg.release(*sample)


@pytest.mark.parametrize(
    "source,changes,reason",
    [
        ("build_manifest", dict(milestone="M3"), "M4"),
        ("density", dict(geometry_sha256="old"), "密度"),
        ("spec", dict(seed=1), "spec"),
        ("load_foreground", dict(blend_bytes=10), "加载"),
        ("bench", dict(object_count=99), "测速"),
        ("bench", dict(renders={"morning_G1": {"png_sha256": "old"}}), "渲染"),
        ("dressing", dict(items=[]), "摆放"),
        ("morning_G1", dict(test_fixture=True), "测试帧"),
        ("v13/assets/props/PR_Box", dict(aot_asset_id="another"), "资产编号"),
        ("build_manifest", dict(assets=[]), "清单"),
        ("build_manifest", dict(textures={"T_Missing.png": "unknown"}), "外链"),
        ("ue/ue_manifest", dict(fbx_units="m"), "厘米制"),
        ("ue/ue_manifest", dict(materials={}), "UE 材质"),
    ],
)
def test_reject_mismatch(sample, source, changes, reason):
    root, _, output = sample
    _edit(root / (source + ".json"), **changes)
    with pytest.raises(ValueError, match=reason):
        pkg.release(*sample)
    assert not output.exists()


@pytest.mark.parametrize(
    "file", ["ue/fbx/PR_Test.fbx", "ue/textures/T_Normal.png", "textures/T_Test.png"]
)
def test_mismatched_hash(sample, file):
    root, _, _ = sample
    _write(root / file, b"changed")
    with pytest.raises(ValueError, match="校验码"):
        pkg.release(*sample)


def test_reject_gallery(sample, monkeypatch):
    root, gallery, output = sample
    monkeypatch.setattr(pkg, "check_delivery", lambda r, g: ("not_expected.png",))
    with pytest.raises(ValueError, match="对比"):
        pkg.release(root, gallery, output)
    (gallery / "compare.html").unlink()
    with pytest.raises(FileNotFoundError):
        pkg.release(*sample)
    assert not output.exists()


def test_reject_unsafe_location(sample, tmp_path):
    root, gallery, output = sample
    for forbidden in (root / "tmp", gallery / "tmp", tmp_path / "第十二版", tmp_path):
        with pytest.raises(ValueError, match="独立"):
            pkg.release(root, gallery, forbidden)
    with pytest.raises(ValueError, match="独立"):
        pkg.release(root, root, output)
    with pytest.raises(ValueError, match="库名"):
        pkg._asset_paths(root, "props", "../../PR_Test")
    index = root / "textures/life_maps.json"
    data = pkg._read(index)
    data["textures"][0]["file"] = "../T_Test.png"
    _write(index, data)
    with pytest.raises(ValueError, match="贴图名称"):
        pkg.release(*sample)


def test_reject_ue_links(sample):
    root, _, _ = sample
    index = root / "ue/ue_manifest.json"
    data = pkg._read(index)
    data["assets"][0]["fbx"] = "../elsewhere.fbx"
    _write(index, data)
    with pytest.raises(ValueError, match="FBX"):
        pkg.release(*sample)
    data["assets"][0]["fbx"] = "fbx/PR_Test.fbx"
    data["materials"]["MI_Test2"]["textures"]["Normal"]["sha256"] = "changed"
    _write(index, data)
    with pytest.raises(ValueError, match="共享摘要"):
        pkg.release(*sample)


def test_stage_failure(sample, monkeypatch):
    root, _, output = sample

    def fail_write(job, entries):
        if job.name == pkg.UE_ZIP:
            raise OSError("测试写入错误")
        job.write_bytes(b"sample")

    monkeypatch.setattr(pkg, "_archive", fail_write)
    with pytest.raises(OSError):
        pkg.release(*sample)
    assert not output.exists()
    assert {file.name for file in root.parent.iterdir()} == {"M4", "对比"}


def test_reject_duplicate(tmp_path):
    path = tmp_path / "dup.zip"
    with pytest.raises(ValueError, match="重复"):
        pkg._archive(path, [("M4/A", tmp_path), ("M4/a", tmp_path)])
    assert not path.exists()
