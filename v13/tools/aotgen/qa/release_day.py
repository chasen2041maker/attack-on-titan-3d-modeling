"""从 M3 清单选择打包内容。仅生成本地 ZIP，不操作远端。"""

import argparse
from hashlib import sha256
import json
from pathlib import Path
import tempfile
from zipfile import ZipFile, ZIP_DEFLATED, ZIP_STORED

from .day_report import check_delivery
from .day_review import PRESETS, SHOTS

MODELS = ("shiganshina-m3.blend", "shiganshina-m3-evening.blend")
RUNTIME = (
    "__init__.py",
    "controls.py",
    "haze.py",
    "navigation.py",
    "route.py",
    "start.py",
    "street_height.py",
    "waterfront_height.py",
    "README.md",
)
INVENTORY = (
    "download_manifest",
    "bake_index",
    "street_manifest",
    "street_bakes",
    "paving_mips",
)
RECORDS = (
    "bench",
    "walk_bench",
    "load_foreground",
    "load_background",
    "build_manifest",
    "navigation",
    "lots",
    "spec",
    "density",
)
PAGES = (
    "index.html",
    "materials.html",
    "materials.png",
    "map.html",
    "bench.md",
    "lots.csv",
    "dimensions.csv",
    "Start-Walk.cmd",
    "Start-Walk-Evening.cmd",
)


def _read(file):
    return json.loads(file.read_text(encoding="utf8"))


def _checked(root, relative):
    candidate = root / relative
    path = candidate.resolve(strict=True)
    if (
        path != candidate
        or not path.is_relative_to(root)
        or not path.is_file()
        or not path.stat().st_size
    ):
        raise ValueError("文件越界、为空或使用链接 " + str(relative))
    return path


def _textures(root):
    folder = root / "textures"
    paths = []
    for name in INVENTORY:
        catalog = _checked(folder, name + ".json")
        paths.append(catalog)
        for row in _read(catalog)["textures"]:
            tex = _checked(folder, row["file"])
            if tex.parent != folder or tex.suffix.lower() not in {
                ".jpg",
                ".png",
                ".hdr",
            }:
                raise ValueError("贴图文件类型不符 " + tex.name)
            if (
                not row["license"]
                or sha256(tex.read_bytes()).hexdigest() != row["sha256"]
            ):
                raise ValueError("贴图许可或校验码不符 " + tex.name)
            paths.append(tex)
    return paths


def _assets(root, manifest):
    index = "v13/assets"
    yield index + "/blender_assets.cats.txt"
    yield index + "/cells.json"
    yield index + "/materials/T_SurfaceIndex.blend"
    cells = _read(root / index / "cells.json")["assets"]
    for sub, names in (
        ("kits/building", [r["asset"] for r in cells]),
        ("materials", [m[0] for m in manifest["materials"]]),
    ):
        for name in names:
            if not name.isascii() or not name.replace("_", "").isalnum():
                raise ValueError("库名无效")
            for suffix in (".blend", ".json"):
                yield f"{index}/{sub}/{name}{suffix}"


def _project(root):
    manifest = _read(root / "build_manifest.json")
    if manifest["milestone"] != "M3" or _read(root / "bench.json")["milestone"] != "M3":
        raise ValueError("仅支持独立 M3 区块")
    if _read(root / "density.json")["geometry_sha256"] != manifest["geometry_sha256"]:
        raise ValueError("密度报告与当前网格不匹配")
    check_delivery(root, _read(root / "spec.json"))
    names = [*MODELS, *PAGES, *_assets(root, manifest)]
    names.extend("walk/" + name for name in RUNTIME)
    names.extend(name + ".json" for name in RECORDS)
    if (root / "M3.md").exists():
        names.append("M3.md")
    for preset in PRESETS:
        for key, *_ in (*SHOTS, ("Garrison",)):
            for suffix in (".png", ".json"):
                names.append(preset + "_" + key + suffix)
    return [_checked(root, name) for name in names]


def _pack(root, paths, target, prefix):
    if target.exists():
        raise FileExistsError(target)
    if len(set(paths)) != len(paths):
        raise ValueError("归档包含重复文件")
    with tempfile.TemporaryDirectory(dir=target.parent) as tmp:
        path = Path(tmp) / target.name
        with ZipFile(path, "x") as archive:
            for item in sorted(paths):
                method = (
                    ZIP_STORED
                    if item.suffix in {".blend", ".jpg", ".hdr"}
                    else ZIP_DEFLATED
                )
                archive.write(
                    item,
                    prefix + item.relative_to(root).as_posix(),
                    compress_type=method,
                )
        with ZipFile(path) as check:
            bad = check.testzip()
            if bad is not None:
                raise ValueError("归档 CRC 失败 " + bad)
        path.rename(target)
    print(target.name, target.stat().st_size, len(paths))


def release(root, destination):
    """从已验收数据打两个包。输出必须为空目录，工程内临时文件不纳入清单。"""
    root = root.resolve(strict=True)
    destination = destination.resolve()
    if (
        "第十二版" in destination.parts
        or "第十二版" in root.parts
        or destination.is_relative_to(root)
    ):
        raise ValueError("需要独立的输出目录")
    if destination.exists() and any(destination.iterdir()):
        raise ValueError("请选择空目录")
    files = _project(root)
    images = _textures(root)
    destination.mkdir(parents=True, exist_ok=True)
    _pack(root, files + images, destination / "shiganshina-v13-m3.zip", "M3/")
    _pack(root, images, destination / "textures-v13.zip", "")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("root", type=Path)
    parser.add_argument("destination", type=Path)
    args = parser.parse_args()
    release(args.root, args.destination)
