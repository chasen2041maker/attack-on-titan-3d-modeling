"""按打包图像清单装配第三批场景和可选原图，回读两个压缩包后再分发。"""

import argparse
import hashlib
import json
from pathlib import Path
import re
import shutil
import tempfile
from zipfile import ZIP_DEFLATED, ZIP_STORED, ZipFile, ZipInfo

SCENE = "shiganshina-v14-03"
TEXTURES = SCENE + "-textures"
MANIFEST = "textures-avenue.json"
SUMS = "SHA256SUMS.txt"
REQUIRED = {
    "shiganshina-avenue.blend",
    "shiganshina-walk.blend",
    "Start-Walk.cmd",
    "walk/start.py",
    "walk/avenue.json",
    MANIFEST,
}
TRACKS = "T_AvenueTracks.png"
CACHE = {"__pycache__", "cache", "thumbs.db", "desktop.ini"}
SKIP = re.compile(r"(?:\.blend\d+|\.py[co]|\.tmp|\.bak|\.log|\.zip|~)$", re.I)
STORED = {".jpg", ".png", ".webp", ".blend"}
BUFFER = 1024 * 1024


def _digest(stream):
    sha = hashlib.sha256()
    for chunk in iter(lambda: stream.read(BUFFER), b""):
        sha.update(chunk)
    return sha.hexdigest()


def _sha(source):
    if isinstance(source, bytes):
        return hashlib.sha256(source).hexdigest()
    with source.open("rb") as stream:
        return _digest(stream)


def _sums(digests):
    return "".join(f"{digests[key]}  {key}\n" for key in sorted(digests)).encode()


def _files(folder):
    files = {}
    for path in sorted(folder.rglob("*")):
        rel = path.relative_to(folder)
        if any(p.startswith(".") or p.lower() in CACHE for p in rel.parts):
            continue
        if rel.as_posix() == SUMS or SKIP.search(path.name):
            continue
        if path.is_symlink() or not path.resolve().is_relative_to(folder):
            raise ValueError(f"不打包外链 {rel}")
        if path.is_file():
            files[rel.as_posix()] = path
    missing = REQUIRED.difference(files)
    if missing:
        raise FileNotFoundError(f"缺少主街文件 {sorted(missing)}")
    return files


def _sources(folder):
    records = {}
    for path in sorted(folder.glob("*.json")):
        if path.is_symlink():
            raise ValueError(f"来源清单不可为外链 {path.name}")
        document = json.loads(path.read_text(encoding="utf-8-sig"))
        for item in document.get("textures", []):
            records[item["file"], item["sha256"]] = dict(item, manifest=path.name)
    return records


def _attribution(record, sources):
    name = record["file"]
    if record["source"] == "V14" and name == TRACKS:
        return dict(
            file=name,
            sha256=record["sha256"],
            author="attack-on-titan-3d-modeling",
            license="Project original",
            reference="v14/avenue/tracks.py",
        )
    entry = sources.get((name, record["sha256"]))
    if record["source"] != "M4" or not entry or not entry.get("license"):
        raise ValueError(f"缺少匹配的贴图来源或许可 {name}")
    if not entry.get("author") and not entry.get("reference"):
        raise ValueError(f"未注明作者或生成脚本 {name}")
    return entry


def _textures(output, m4, manifest):
    records = json.loads(manifest)
    if not records:
        raise ValueError("精模图像清单为空")
    base = m4 / "textures"
    if not base.resolve().is_relative_to(m4):
        raise ValueError("M4 贴图目录为外链")
    sources = _sources(base)
    files = {MANIFEST: manifest}
    credits = {}
    for item in records.values():
        name = item["file"]
        if not re.fullmatch(r"[\w.-]+\.(?:png|jpg|hdr|exr|jpeg|tiff?)", name, re.I):
            raise ValueError(f"无效图像文件名 {name!r}")
        info = _attribution(item, sources)
        folder = base if item["source"] == "M4" else output
        path = folder / name
        if path.is_symlink() or not path.is_file():
            raise FileNotFoundError(f"缺少本地原图 {name}")
        if path.stat().st_size != item["bytes"] or _sha(path) != item["sha256"]:
            raise ValueError(f"贴图与精模清单不符 {name}")
        files["textures/" + name] = path
        credits[name] = dict(info, source=item["source"], bytes=item["bytes"])
    files["sources.json"] = json.dumps(
        {"textures": [credits[name] for name in sorted(credits)]},
        indent=2,
        sort_keys=True,
        ensure_ascii=False,
    ).encode()
    files["README.md"] = _readme(credits)
    return files


def _readme(credits):
    rows = [
        "# 希干希纳第三批 · 贴图原文件",
        "",
        "精模已内嵌图像。需要编辑外部文件时，可将本包的 textures 文件夹放在精模 .blend 旁。",
        "textures-avenue.json 保存 Blender 图像名、色彩空间和摘要。sources.json 逐项列出原作者、许可或生成脚本。",
        "Project original 和 Project-authored 标记项目自制图像，CC0 仅适用于标有该许可的素材。",
        "",
        "| 文件 | 作者或生成脚本 | 许可 | 来源 |",
        "| --- | --- | --- | --- |",
    ]
    for name, record in sorted(credits.items()):
        author = record.get("author") or record["reference"]
        license_name = record["license"]
        if "license_url" in record:
            license_name = f"[{license_name}]({record['license_url']})"
        origin = record.get("reference", "")
        if "asset" in record:
            origin = f"[原始素材]({record['asset']}) {origin}"
        rows.append(f"| {name} | {author} | {license_name} | {origin} |")
    return ("\n".join(rows) + "\n").encode()


def _write(path, files, sums):
    # 使用固定时间戳，文件复制和解压后重打包不依赖本地修改时间。
    with ZipFile(path, "w") as archive:
        for name, source in sorted({**files, SUMS: sums}.items()):
            entry = ZipInfo(f"{path.stem}/{name}")
            entry.compress_type = (
                ZIP_STORED if Path(name).suffix.lower() in STORED else ZIP_DEFLATED
            )
            if isinstance(source, bytes):
                archive.writestr(entry, source)
                continue
            entry.file_size = source.stat().st_size
            with source.open("rb") as src, archive.open(entry, "w") as dest:
                shutil.copyfileobj(src, dest, BUFFER)


def _verify(path, digests):
    prefix = path.stem + "/"
    with ZipFile(path) as archive:
        bad = archive.testzip()
        if bad:
            raise ValueError(f"压缩包 CRC 失败 {bad}")
        expected_names = [prefix + name for name in (*digests, SUMS)]
        if sorted(archive.namelist()) != sorted(expected_names):
            raise ValueError(f"压缩包文件列表不符 {path.name}")
        if archive.read(prefix + SUMS) != _sums(digests):
            raise ValueError(f"压缩包摘要清单不符 {path.name}")
        for name, expected in digests.items():
            with archive.open(prefix + name) as stream:
                if _digest(stream) != expected:
                    raise ValueError(f"压缩包 SHA256 失败 {name}")


def _archive(path, files):
    digests = {name: _sha(src) for name, src in files.items()}
    # 在压缩前复核一次，避免清单检查后源图片被替换。
    for item in json.loads(files[MANIFEST]).values():
        name = item["file"]
        if path.stem == TEXTURES:
            name = "textures/" + name
        elif item["source"] != "V14":
            continue
        if digests[name] != item["sha256"]:
            raise ValueError(f"打包期间贴图发生变化 {name}")
    _write(path, files, _sums(digests))
    _verify(path, digests)
    return _sha(path)


def package(output, m4, target):
    """读取成品和 M4 目录，向独立目标写入双包与校验单。返回包名到 SHA256 的映射，缺项或校验失败时抛错。"""
    output, m4, target = (Path(p).resolve() for p in (output, m4, target))
    if any(target.is_relative_to(src) for src in (output, m4)):
        raise ValueError("分发目录须在成品和 M4 目录之外")
    scene = _files(output)
    scene[MANIFEST] = scene[MANIFEST].read_bytes()
    textures = _textures(output, m4, scene[MANIFEST])
    target.mkdir(parents=True, exist_ok=True)
    hashes = {}
    with tempfile.TemporaryDirectory(dir=target) as stage:
        staging = Path(stage)
        for root, files in ((SCENE, scene), (TEXTURES, textures)):
            path = staging / f"{root}.zip"
            hashes[path.name] = _archive(path, files)
        sums = staging / f"{SCENE}-{SUMS}"
        sums.write_bytes(_sums(hashes))
        for filename in (*hashes, sums.name):
            (staging / filename).replace(target / filename)
    return hashes


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    for option in ("--output", "--m4", "--target"):
        parser.add_argument(option, type=Path, required=True)
    print(_sums(package(**vars(parser.parse_args()))).decode(), end="")
