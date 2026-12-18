"""核对 M4 街区、完整对比与 UE 样品。在独立空目录打三个本地包，不接触远端。"""

import argparse
from pathlib import Path
import re
import tempfile
from zipfile import ZIP_DEFLATED, ZIP_STORED, ZipFile

from aotgen.core.plan import digest
from .compare import IDS
from .compare.plates import digest as file_digest
from .compare.publish import VIEWS, check_delivery
from .release_day import INVENTORY, RECORDS, RUNTIME, _checked, _read

MODELS = ("shiganshina-m4.blend", "shiganshina-m4-evening.blend")
GUIDES = (
    "M4.md",
    "bench.md",
    "map.html",
    "lots.csv",
    "dimensions.csv",
    "Start-Walk.cmd",
    "Start-Walk-Evening.cmd",
)
RECEIPTS = (*RECORDS, "dressing")
CATALOGS = (*INVENTORY, "life_maps")
CAPTURES = tuple("morning_" + key for key in (*VIEWS, *IDS))
FRAMES = tuple(name + ext for name in CAPTURES for ext in (".png", ".json"))
COMPARISON = (
    *FRAMES,
    "archive_10.png",
    "archive_20.png",
    "comparison.json",
    "compare.html",
    *(name for key in IDS for name in (key + ".png", key + ".json", f"pair_{key}.png")),
)
LIBRARY = "v13/assets"
MODEL_GROUPS = {"props", "vegetation"}
FBX_KINDS = {"building_module", "static_mesh", "prop"}
UE_CHANNELS = {"BaseColor", "Normal", "ORM"}
LODS = ["LOD0", "LOD1", "LOD2"]
MODEL_ZIP = "shiganshina-v13-m4.zip"
MAP_ZIP = "textures-v13.zip"
UE_ZIP = "ue-v13-m4.zip"
STORE_AS_IS = {".blend", ".fbx", ".jpg", ".hdr", ".png"}


def _verify_project(root, records):
    m = records["build_manifest"]
    bench = records["bench"]
    if m["milestone"] != "M4" or bench["milestone"] != "M4":
        raise ValueError("仅打包 M4 工程和对应实测数据")
    if records["density"]["geometry_sha256"] != m["geometry_sha256"]:
        raise ValueError("密度报告与几何不匹配")
    for file, key in (
        ("lots", "layout"),
        ("spec", "spec"),
        ("navigation", "navigation"),
    ):
        if digest(records[file]) != m[key + "_sha256"]:
            raise ValueError(file + " 与构建清单不匹配")
    summary = {
        "object_count": m["object_count"],
        "material_count": len(m["materials"]),
        "levels": m["levels"],
    }
    for key, value in summary.items():
        if key in bench and bench[key] != value:
            raise ValueError("测速报告与场景不匹配 " + key)
    for mode in ("foreground", "background"):
        load = records["load_" + mode]
        if (
            load["mode"] != mode
            or load["object_count"] != m["object_count"]
            or load["blend_bytes"] != (root / MODELS[0]).stat().st_size
        ):
            raise ValueError("工程加载记录不匹配 " + mode)
    for shot in CAPTURES:
        row = _read(root / (shot + ".json"))
        if row.get("test_fixture") or m.get("test_fixture"):
            raise ValueError("禁止打包测试帧 " + shot)
        logged = bench.get("renders", {}).get(shot)
        if logged and any(
            logged[key] != row[key] for key in ("png_sha256", "manifest_sha256")
        ):
            raise ValueError("渲染记录与实测报告不匹配 " + shot)


def _asset_paths(root, sub, name):
    if not re.fullmatch(r"(?:SM|PR|MI|VG)_[a-zA-Z0-9_]+", name):
        raise ValueError("库名无效 " + name)
    base = f"{LIBRARY}/{sub}/{name}"
    meta = _checked(root, base + ".json")
    if _read(meta)["aot_asset_id"] != name:
        raise ValueError("库文件与资产编号不匹配 " + name)
    return [meta, _checked(root, base + ".blend")]


def _assets(root, manifest, dressing):
    cells = _checked(root, LIBRARY + "/cells.json")
    street = _checked(root, LIBRARY + "/street_library.json")
    files = [
        cells,
        street,
        _checked(root, LIBRARY + "/materials/T_SurfaceIndex.blend"),
        _checked(root, LIBRARY + "/blender_assets.cats.txt"),
    ]
    block, catalog = _read(cells), _read(street)
    summary = manifest["dressing"]
    if (
        len(block["assets"]) != manifest["cell_count"]
        or block["sha256"] != manifest["spec_sha256"]
        or digest(catalog) != dressing["library"]
        or len(catalog["assets"]) != summary["catalog"]
        or len(dressing["items"]) != summary["placements"]
        or digest(dressing["items"]) != summary["hash"]
    ):
        raise ValueError("单元、道具库或摆放明细与工程不匹配")
    ids = [(row["asset"], "kits/building") for row in block["assets"]]
    ids.extend((name, "materials") for name, _ in manifest["materials"])
    for row in catalog["assets"]:
        if row["group"] not in MODEL_GROUPS:
            raise ValueError("未知的道具库目录")
        ids.append((row["asset"], row["group"]))
    if sorted(name for name, _ in ids) != sorted(
        name for name, _ in manifest["assets"]
    ):
        raise ValueError("库清单未覆盖全部资产")
    for name, sub in ids:
        files.extend(_asset_paths(root, sub, name))
    return files


def _by_hash(root, name, expected):
    file = _checked(root, name)
    if file_digest(file) != expected:
        raise ValueError("文件校验码不符 " + name)
    return file


def _textures(root, manifest):
    files, maps = [], {}
    for name in CATALOGS:
        index = _checked(root, "textures/" + name + ".json")
        files.append(index)
        for row in _read(index)["textures"]:
            file = row["file"]
            if (
                not re.fullmatch(r"T_[A-Za-z0-9_]+\.(?:jpg|png|hdr)", file)
                or row["id"] != Path(file).stem
                or not row["license"]
                or file in maps
            ):
                raise ValueError("贴图名称、许可或唯一性不符 " + file)
            maps[file] = row["sha256"]
            files.append(_by_hash(root, "textures/" + file, row["sha256"]))
    # 下载清单中可含备用天空。所有实际外链贴图都必须在包内，且校验值一致。
    if not manifest["textures"].items() <= maps.items():
        raise ValueError("贴图目录与实际外链不匹配")
    return files


def _project(root):
    names = [
        *MODELS,
        *GUIDES,
        *FRAMES,
        *("walk/" + name for name in RUNTIME),
        *(name + ".json" for name in RECEIPTS),
    ]
    paths = [_checked(root, name) for name in names]
    records = {key: _read(root / (key + ".json")) for key in RECEIPTS}
    _verify_project(root, records)
    manifest = records["build_manifest"]
    paths.extend(_assets(root, manifest, records["dressing"]))
    return paths, _textures(root, manifest)


def _comparison(root, gallery):
    # 先审路径，再交给逐幅校验。所有旧图、新图及拼版均核对，不从目录递归添加。
    paths = [_checked(gallery, name) for name in COMPARISON]
    if sorted(check_delivery(root, gallery)) != sorted(COMPARISON):
        raise ValueError("对比资料未覆盖全部机位")
    return paths


def _ue_files(root):
    index = _checked(root, "ue/ue_manifest.json")
    files = [index, _checked(root, "ue/report.md")]
    manifest = _read(index)
    if (
        manifest["milestone"] != "M4"
        or manifest["fbx_units"] != "cm"
        or sorted(row["aot_kind"] for row in manifest["assets"]) != sorted(FBX_KINDS)
    ):
        raise ValueError("仅打包 M4 三种厘米制 FBX 样品")
    required = set()
    for row in manifest["assets"]:
        key = row["aot_asset_id"]
        if (
            not re.fullmatch(r"(?:PR|KB|SM)_[A-Za-z0-9_]+", key)
            or row["fbx"] != f"fbx/{key}.fbx"
            or row["check"]["status"] != "pass"
            or [level["level"] for level in row["lods"]] != LODS
            or not row["collisions"]
            or row["uv_sets"] != ["UV0", "UV1"]
        ):
            raise ValueError("FBX 文件名或回读验收不符 " + key)
        for level in row["lods"]:
            required.update(level["materials"])
        files.append(_by_hash(root, "ue/" + row["fbx"], row["sha256"]))
    if not required or set(manifest["materials"]) != required:
        raise ValueError("UE 材质未覆盖全部样品")
    maps = {}
    for material in manifest["materials"].values():
        textures = material["textures"]
        if set(textures) != UE_CHANNELS:
            raise ValueError("UE 纹理通道缺失")
        for row in textures.values():
            path = row["file"]
            if (
                not re.fullmatch(r"textures/T_[A-Za-z0-9_]+\.png", path)
                or maps.setdefault(path, row["sha256"]) != row["sha256"]
            ):
                raise ValueError("UE 纹理路径无效或共享摘要不一致 " + path)
    files.extend(_by_hash(root, "ue/" + file, value) for file, value in maps.items())
    return files


def _entries(root, paths, prefix=""):
    return [(prefix + f.relative_to(root).as_posix(), f) for f in paths]


def _archive(target, entries):
    names = sorted(name for name, _ in entries)
    if len(set(name.casefold() for name in names)) != len(names):
        raise ValueError("压缩包内文件名重复")
    with ZipFile(target, "x") as archive:
        for name, file in sorted(entries):
            method = ZIP_STORED if file.suffix in STORE_AS_IS else ZIP_DEFLATED
            archive.write(file, name, compress_type=method)
    with ZipFile(target) as archive:
        if archive.namelist() != names or archive.testzip() is not None:
            raise ValueError("压缩包路径或 CRC 校验失败 " + target.name)


def _directories(root, gallery, destination):
    dirs = [
        Path(root).resolve(strict=True),
        Path(gallery).resolve(strict=True),
        Path(destination).resolve(),
    ]
    for path in dirs:
        if "第十二版" in path.parts or sum(path.is_relative_to(p) for p in dirs) != 1:
            raise ValueError("需要独立的工程、对比和下载目录")
    target = dirs[-1]
    if target.exists() and (not target.is_dir() or any(target.iterdir())):
        raise ValueError("下载目录必须为空")
    return dirs


def release(root, gallery, destination):
    """只读校验 M4 及对比目录，向独立空目录写入三个 ZIP。内容不全、校验失败或路径越界时抛错。"""
    root, gallery, destination = _directories(root, gallery, destination)
    project, textures = _project(root)
    comparisons = _comparison(root, gallery)
    jobs = {
        MODEL_ZIP: _entries(root, project + textures, "M4/")
        + _entries(gallery, comparisons, "对比/"),
        MAP_ZIP: _entries(root, textures),
        UE_ZIP: _entries(root, _ue_files(root)),
    }
    destination.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=destination.parent) as work:
        for name, entries in jobs.items():
            _archive(Path(work) / name, entries)
        destination.mkdir(exist_ok=True)
        if any(destination.iterdir()):
            raise ValueError("下载目录已被占用")
        for name, entries in jobs.items():
            target = destination / name
            (Path(work) / name).rename(target)
            print(name, target.stat().st_size, len(entries))


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("root", type=Path)
    cli.add_argument("gallery", type=Path)
    cli.add_argument("destination", type=Path)
    args = cli.parse_args()
    release(args.root, args.gallery, args.destination)
