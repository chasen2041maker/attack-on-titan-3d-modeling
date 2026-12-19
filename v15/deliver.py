"""组装可搬移的本地版本，逐个文件核对来源、压缩内容和解压副本。"""

from pathlib import Path
from hashlib import file_digest
from zipfile import ZipFile, ZIP_STORED, ZIP_DEFLATED
import json
import argparse

HERE = Path(__file__).resolve().parent
STAGE = "第十五版"
CITY = "第十四版-08"
CHECKSUM = "SHA256SUMS.txt"
REQUIRED = {
    "hill-oak-v15.blend",
    "oak.json",
    "Start-Walk.cmd",
    "Start-Preview.cmd",
    "walk/material.py",
    "Start-Detail.cmd",
    "shiganshina-walk.blend",
    "shiganshina-city.blend",
    "fields-walk.blend",
    "fields-city.blend",
    "scenery.blend",
    "walk/city.json",
    "walk/ground.py",
    "walk/route.py",
    "walk/start.py",
    "walk/detail.py",
    "walk/relief.bin",
    "walk/exterior.json",
    "atlas.html",
    "anchors.json",
    "index.html",
    "report.md",
    "assets.json",
    "comparison.json",
    "probe.json",
    "exchange/manifest.json",
    "check-city.json",
    "check-walk.json",
    "walk_bench.json",
    "walk_input.json",
    "viewport.json",
    "review.md",
    "visits.json",
    "README.md",
}


def read(path):
    return json.loads(path.read_bytes())


def digest(path):
    with path.open("rb") as file:
        return file_digest(file, "sha256").hexdigest()


def named(root, prefix, files):
    base = root.resolve(strict=True)
    result = {}
    for p in files:
        rel = p.relative_to(root)
        if any(part.startswith(".") or part == "__pycache__" for part in rel.parts):
            continue
        if p.is_symlink() or not p.resolve(strict=True).is_relative_to(base):
            raise ValueError(f"拒绝打包符号链接或目录外文件 {rel}")
        if p.is_file():
            result[prefix + "/" + rel.as_posix()] = p
    return result


def textures(folder, m4):
    records = [
        read(folder / "textures-base-city.json"),
        read(folder / "assets.json")["images"],
        read(folder / "land-city.json")["maps"],
    ]
    files = {}
    for group in records:
        for row in group.values():
            name = row["file"]
            if Path(name).name != name or row["source"] not in {"M4", "V14"}:
                raise ValueError(("未知来源", name))
            path = (m4 / "textures" if row["source"] == "M4" else folder) / name
            if digest(path) != row["sha256"]:
                raise ValueError(("贴图不符", name))
            files["贴图/" + name] = path
    files.update(named(m4 / "textures", "贴图", (m4 / "textures").glob("*.json")))
    return files


def entries(folder, old, m4):
    keep = {"frames", "walk", "walk-frames", "exchange", "atlas", "checks"}
    top = {".blend", ".json", ".png", ".md", ".html", ".cmd", ".csv", ".txt"}
    files = named(
        folder,
        STAGE,
        (
            p
            for p in folder.iterdir()
            if p.suffix in top
            and p.name
            not in {
                "shiganshina-base-city.blend",
                "shiganshina-base-walk.blend",
                CHECKSUM,
            }
        ),
    )
    for sub in keep:
        files.update(named(folder, STAGE, (folder / sub).rglob("*")))
    missing = REQUIRED - {k.split("/", 1)[1] for k in files}
    if missing:
        raise FileNotFoundError(sorted(missing))
    if read(folder / "comparison.json")["status"] != "MATCH":
        raise ValueError("两份工程尚未通过复核")
    for name in ("walk_input", "walk_bench", "viewport"):
        if read(folder / (name + ".json"))["status"] != "complete":
            raise ValueError(f"{name} 测试未完成")
    files.update(
        named(
            old,
            CITY,
            [
                old / name
                for name in ("index.html", "props.csv", "report.md", "bench.json")
            ],
        )
    )
    for sub in ("shots", "walk-frames"):
        files.update(named(old, CITY, (old / sub).glob("*.png")))
    files.update(textures(folder, m4))
    for doc in (
        "v13/docs/pre_world_review.md",
        "docs/aot_845_modeling_reference.md",
        "v13/spec/world.json",
        "v13/spec/districts/shiganshina/district.json",
        "v13/spec/districts/shiganshina/streets.json",
        "v13/spec/districts/shiganshina/sample_block.json",
        "v14/spec/extension.json",
        "v13/docs/shiganshina_rollout.md",
        "v13/docs/decisions.md",
    ):
        files["依据/" + doc] = HERE.parent / doc
    return files


def write(archive, files):
    lines = []
    with ZipFile(archive, "x", allowZip64=True) as output:
        for key, path in sorted(files.items()):
            compressed = path.suffix.lower() in {
                ".png",
                ".jpg",
                ".blend",
                ".glb",
                ".fbx",
            }
            lines.append(digest(path) + "  " + key + "\n")
            output.write(
                path, key, compress_type=ZIP_STORED if compressed else ZIP_DEFLATED
            )
        output.writestr(CHECKSUM, "".join(lines).encode("utf8"))
    print("ARCHIVE", archive.name, len(lines), archive.stat().st_size, digest(archive))
    sums = archive.with_name(archive.stem + "-SHA256SUMS.txt")
    with sums.open("x", encoding="utf8", newline="\n") as file:
        file.write(digest(archive) + "  " + archive.name + "\n")


def verify(archive, dest):
    dest = dest.resolve()
    dest.mkdir(parents=True, exist_ok=False)
    with ZipFile(archive, "r") as handle:
        records = handle.read(CHECKSUM).decode("utf8").splitlines()
        table = {name: sha for sha, name in (row.split("  ", 1) for row in records)}
        names = handle.namelist()
        if (
            len(names) != len(table) + 1
            or len(table) != len(records)
            or set(names) != set(table) | {CHECKSUM}
        ):
            raise ValueError("文件目录与校验清单不符")
        for name in names:
            if (
                not (dest / name).resolve().is_relative_to(dest)
                or ":" in name
                or "\\" in name
            ):
                raise ValueError(("无效路径", name))
            handle.extract(name, dest)
        for name, sha in table.items():
            if digest(dest / name) != sha:
                raise ValueError(("解压校验失败", name))
    print("EXTRACTED", len(table), dest.name)


def main():
    cli = argparse.ArgumentParser()
    cli.add_argument("archive", type=Path)
    cli.add_argument("--folder", type=Path)
    cli.add_argument("--previous", type=Path)
    cli.add_argument("--m4", type=Path)
    cli.add_argument("--extract", type=Path, required=True)
    cli.add_argument("--verify-only", action="store_true")
    args = cli.parse_args()
    if not args.verify_only:
        if not all((args.folder, args.previous, args.m4)):
            cli.error("请提供本次目录、旧版图册目录和 M4 源目录")
        write(args.archive, entries(args.folder, args.previous, args.m4))
    verify(args.archive, args.extract)


if __name__ == "__main__":
    main()
