"""打包全城室内工程并验证贴图及逐文件校验值。"""

import argparse
import json
from pathlib import Path
import sys
import tempfile

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from avenue import pack
from avenue.pack import CACHE, SKIP, SUMS, _sha, _verify, _write, _sums
from city.metrics import HERO, INSPECTION, collect


MANIFEST = "textures-city.json"
REQUIRED = {
    "index.html",
    "facades.json",
    "rooms.json",
    "inventory.json",
    "props.csv",
    "levels.json",
    "medium/walk_bench.json",
    "west_lots.json",
    "T_WestRuts.png",
    "report.md",
    "shiganshina-city.blend",
    "shiganshina-walk.blend",
    "Start-Walk.cmd",
    "Start-Detail.cmd",
    "walk/detail.py",
    "viewport-fast.json",
    "walk/start.py",
    "walk/city.json",
    "bench.json",
    "build_manifest.json",
    MANIFEST,
}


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
    required = REQUIRED.copy()
    if json.loads((folder / "build_manifest.json").read_bytes())["stage"] == "V14-08":
        required.update(f"shots/{key}.png" for key in HERO + INSPECTION)
    missing = required.difference(files)
    if missing:
        raise FileNotFoundError(f"缺少西街文件 {sorted(missing)}")
    return files


def _textures(output, m4, manifest):
    name = "T_WestRuts.png"
    data = json.loads(manifest)
    selected = {k: v for k, v in data.items() if v["file"] != name}
    if len(data) - len(selected) != 1:
        raise ValueError("西街辙印遮罩缺失或重复")
    files = pack._textures(output, m4, json.dumps(selected).encode())
    del files[pack.MANIFEST]
    files[MANIFEST] = manifest
    files["textures/" + name] = output / name
    credits = json.loads(files["sources.json"])["textures"]
    credits.append(
        dict(
            file=name,
            license="Project original",
            source="V14",
            reference="v14/west/wear.py",
            bytes=(output / name).stat().st_size,
            sha256=_sha(output / name),
        )
    )
    files["sources.json"] = json.dumps(
        {"textures": credits}, indent=2, sort_keys=True, ensure_ascii=False
    ).encode()
    files["README.md"] = (
        pack._readme({v["file"]: v for v in credits})
        .decode()
        .replace("第三批", "全城")
        .replace(pack.MANIFEST, MANIFEST)
        .encode()
    )
    return files


def _archive(path, files):
    digests = {name: _sha(src) for name, src in files.items()}
    # 在压缩前复核一次，避免清单检查后源图片被替换。
    for item in json.loads(files[MANIFEST]).values():
        name = item["file"]
        if path.stem.endswith("-textures"):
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
    if json.loads((output / "bench.json").read_bytes()) != collect(output):
        raise ValueError("性能记录与当前文件不一致")
    stage = json.loads((output / "build_manifest.json").read_bytes())["stage"]
    if stage not in ("V14-07", "V14-08"):
        raise ValueError("全城版本有误")
    base = "shiganshina-" + stage.lower()
    texture_name = base + "-textures"
    scene = _files(output)
    scene[MANIFEST] = scene[MANIFEST].read_bytes()
    textures = _textures(output, m4, scene[MANIFEST])
    target.mkdir(parents=True, exist_ok=True)
    hashes = {}
    with tempfile.TemporaryDirectory(dir=target) as stage:
        staging = Path(stage)
        for root, files in ((base, scene), (texture_name, textures)):
            path = staging / f"{root}.zip"
            hashes[path.name] = _archive(path, files)
        sums = staging / f"{base}-{SUMS}"
        sums.write_bytes(_sums(hashes))
        for filename in (*hashes, sums.name):
            (staging / filename).replace(target / filename)
    return hashes


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    for option in ("--output", "--m4", "--target"):
        parser.add_argument(option, type=Path, required=True)
    print(_sums(package(**vars(parser.parse_args()))).decode(), end="")
