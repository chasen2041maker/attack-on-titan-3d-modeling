"""按仓库清单准备可独立离线打包的 M1 外部贴图。"""

import argparse
import hashlib
import json
import os
import tempfile
import time
from functools import lru_cache
from pathlib import Path
from urllib.error import URLError
from urllib.parse import urlsplit
from urllib.request import Request, urlopen

from .weather_bake import MASK_FILE, bake_mask

MANIFEST_DIR = Path(__file__).resolve().parents[3] / "assets" / "textures"
SOURCES = "download_manifest.json"
STREET = "street_manifest.json"
BAKES = "bake_index.json"
TIMEOUT_S = 45
ATTEMPTS = 3
HOST = "dl.polyhaven.org"


@lru_cache
def records(manifest):
    """只读取两份已登记清单并返回记录元组，拒绝未知版本、空表与路径穿越。"""
    if manifest not in {SOURCES, BAKES, STREET}:
        raise ValueError(manifest)
    entries = json.loads((MANIFEST_DIR / manifest).read_text(encoding="utf-8"))
    if entries["schema_version"] != 1 or not entries["textures"]:
        raise ValueError(f"Invalid texture manifest: {manifest}")
    result = tuple(entries["textures"])
    for row in result:
        if Path(row["file"]).name != row["file"] or Path(row["file"]).stem != row["id"]:
            raise ValueError(f"Invalid texture path: {row['file']}")
    if len({row["id"] for row in result}) != len(result):
        raise ValueError(f"Duplicate texture in {manifest}")
    return result


def _check(entry, data):
    measured = hashlib.sha256(data).hexdigest()
    if len(data) != entry["bytes"] or measured != entry["sha256"]:
        raise ValueError(
            f"{entry['file']} SHA-256 {measured}, expected {entry['sha256']}"
        )


def _download(entry):
    target = urlsplit(entry["url"])
    if (
        target.scheme != "https"
        or target.hostname != HOST
        or not target.path.startswith(
            ("/file/ph-assets/Textures/", "/file/ph-assets/HDRIs/")
        )
    ):
        raise ValueError(f"Invalid download URL for {entry['id']}")
    request = Request(
        entry["url"], headers={"User-Agent": "AOT-V13-Blender-Personal/1.0"}
    )
    for attempt in range(1, ATTEMPTS + 1):
        try:
            with urlopen(request, timeout=TIMEOUT_S) as stream:
                return stream.read(entry["bytes"] + 1)
        except (URLError, TimeoutError, ConnectionError):
            if attempt == ATTEMPTS:
                raise
            time.sleep(attempt * 2)
    raise RuntimeError("No download attempts")


def _write_verified(path, entry, data):
    _check(entry, data)
    with tempfile.NamedTemporaryFile(dir=path.parent, delete=False) as tmp:
        scratch = Path(tmp.name)
        try:
            tmp.write(data)
        except OSError:
            tmp.close()
            scratch.unlink(missing_ok=True)
            raise
    try:
        os.replace(scratch, path)
    finally:
        scratch.unlink(missing_ok=True)


def prepare(folder, offline=False, street=False):
    """校验并补齐 folder 下的贴图，返回文件数。离线缺原图、损坏或网络异常均中止。"""
    folder = Path(folder)
    folder.mkdir(exist_ok=True, parents=True)
    seen = 0
    tables = (SOURCES, BAKES, STREET) if street else (SOURCES, BAKES)
    for name in tables:
        for entry in records(name):
            seen += 1
            path = folder / entry["file"]
            if path.exists():
                _check(entry, path.read_bytes())
            elif name == BAKES and path.name == MASK_FILE:
                _write_verified(path, entry, bake_mask())
            elif name in {SOURCES, STREET} and not offline:
                _write_verified(path, entry, _download(entry))
            else:
                raise FileNotFoundError(path)
    for name in tables:
        target = folder / name
        if target.resolve() != (MANIFEST_DIR / name).resolve():
            target.write_bytes((MANIFEST_DIR / name).read_bytes())
    return seen


def main():
    """命令行入口。传入 --out 目标目录，可用 --offline 禁止下载。"""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--offline", action="store_true")
    parser.add_argument("--street", action="store_true")
    args = parser.parse_args()
    print("Verified textures:", prepare(args.out, args.offline, args.street))


if __name__ == "__main__":
    main()
