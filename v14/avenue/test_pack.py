"""使用完全独立的小文件验证发布路径、来源、回读校验和失败隔离。"""

import hashlib
import json
from pathlib import Path
import subprocess
import sys
from zipfile import ZipFile

import pytest

from . import pack


def _hash(data):
    return hashlib.sha256(data).hexdigest()


def _record(file, source, data):
    file.write_bytes(data)
    return {
        "file": file.name,
        "source": source,
        "bytes": len(data),
        "sha256": _hash(data),
    }


@pytest.fixture
def assets(tmp_path):
    scene, m4, target = tmp_path / "第十四版-03", tmp_path / "M4", tmp_path / "dist"
    for name in pack.REQUIRED | {
        "预览.html",
        "cache/cache",
        "walk/__pycache__/start.pyc",
        "a.blend2",
        "x.zip",
        pack.SUMS,
    }:
        path = scene / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(name.encode())
    base = m4 / "textures"
    base.mkdir(parents=True)
    track = _record(scene / pack.TRACKS, "V14", b"track")
    image = _record(base / "wood.jpg", "M4", b"wood")
    extra = _record(base / "extra.jpg", "M4", b"extra")
    info = dict(
        image, author="Author", license="CC0-1.0", asset="source", license_url="license"
    )
    (base / "download_manifest.json").write_text(
        json.dumps({"textures": [info, extra]})
    )
    (scene / pack.MANIFEST).write_text(
        json.dumps({"Wood": image, "Copy": image, "Mask": track})
    )
    return scene, m4, target


def _check(path):
    with ZipFile(path) as archive:
        assert archive.testzip() is None
        assert all(name.startswith(path.stem + "/") for name in archive.namelist())
        files = {
            name.split("/", 1)[1]: archive.read(name) for name in archive.namelist()
        }
    sums = files.pop(pack.SUMS).decode().splitlines()
    assert sums == [f"{_hash(files[name])}  {name}" for name in sorted(files)]
    return files


def test_distribution(assets):
    scene, m4, target = assets
    run = subprocess.run(
        [
            sys.executable,
            "-B",
            str(Path(pack.__file__)),
            "--output",
            str(scene),
            "--m4",
            str(m4),
            "--target",
            str(target),
        ],
        check=True,
        capture_output=True,
        text=True,
        timeout=15,
    )
    checksums = (target / f"{pack.SCENE}-{pack.SUMS}").read_text()
    assert checksums == run.stdout
    archives = sorted(target.glob("*.zip"))
    assert checksums.splitlines() == [
        f"{_hash(path.read_bytes())}  {path.name}" for path in archives
    ]
    main = _check(target / f"{pack.SCENE}.zip")
    assert set(main) == pack.REQUIRED | {"预览.html", pack.TRACKS}
    files = _check(target / f"{pack.TEXTURES}.zip")
    assert set(files) == {
        "README.md",
        "sources.json",
        pack.MANIFEST,
        "textures/wood.jpg",
        "textures/" + pack.TRACKS,
    }
    assert b"Author" in files["README.md"]
    assert files[pack.MANIFEST] == main[pack.MANIFEST]
    assert len(json.loads(files["sources.json"])["textures"]) == 2
    assert b"extra" not in files["sources.json"]
    assert (scene / pack.SUMS).read_bytes() == pack.SUMS.encode()
    assert pack.package(*assets) == {p.name: _hash(p.read_bytes()) for p in archives}
    assert (target / f"{pack.SCENE}-{pack.SUMS}").read_text() == checksums


@pytest.mark.parametrize(
    "issue",
    [
        "mismatch",
        "missing",
        "outside",
        "no_author",
        "no_license",
        "empty",
        "missing_scene",
    ],
)
def test_reject_bad_inputs(assets, issue):
    scene, m4, target = assets
    manifest = scene / pack.MANIFEST
    base = m4 / "textures"
    data = json.loads(manifest.read_bytes())
    if issue == "mismatch":
        (base / "wood.jpg").write_bytes(b"fake")
    elif issue == "missing":
        (scene / pack.TRACKS).unlink()
    elif issue == "outside":
        data["Wood"]["file"] = "../wood.jpg"
    elif issue.startswith("no_"):
        path = base / "download_manifest.json"
        source = json.loads(path.read_bytes())
        del source["textures"][0][issue[3:]]
        path.write_text(json.dumps(source))
    elif issue == "empty":
        data.clear()
    elif issue == "missing_scene":
        (scene / "shiganshina-avenue.blend").unlink()
    manifest.write_text(json.dumps(data))
    with pytest.raises((ValueError, FileNotFoundError)):
        pack.package(*assets)
    assert not target.exists()


def test_output_inside_source(assets):
    scene, m4, _ = assets
    for target in (scene, m4 / "textures"):
        with pytest.raises(ValueError, match="目录之外"):
            pack.package(scene, m4, target)


def test_recheck_archive_payload(tmp_path):
    path = tmp_path / "scene.zip"
    expected = {"scene.blend": _hash(b"good")}
    pack._write(path, {"scene.blend": b"bad"}, pack._sums(expected))
    with pytest.raises(ValueError, match="SHA256"):
        pack._verify(path, expected)


def test_previous_delivery_survives_missing_source(assets):
    scene, m4, target = assets
    old = pack.package(*assets)
    (scene / pack.TRACKS).write_bytes(b"wrong")
    with pytest.raises(ValueError):
        pack.package(scene, m4, target)
    assert {p.name: _hash(p.read_bytes()) for p in target.glob("*.zip")} == old
