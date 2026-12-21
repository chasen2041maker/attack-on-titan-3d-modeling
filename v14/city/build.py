"""仅从地块、M4 资产和规格装配十间全城，保留过去各批输出。"""

import argparse
import hashlib
import json
from pathlib import Path
import shutil
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "v13/tools"))
from quay.build import FROZEN, read, run
from avenue import tracks
from west import wear, homes
from city.walk.package import assemble
from inside import rooms, stock

HERE = Path(__file__).resolve().parent
MODES = ("walk", "city")


def digest(file):
    return hashlib.sha256(file.read_bytes()).hexdigest()


def prepare(m4, compact, folder, *, restrained=False):
    folder.mkdir(exist_ok=True, parents=True)
    if any(folder.iterdir()):
        raise FileExistsError("请指定新目录")
    for name, checksum in FROZEN.items():
        if digest(compact / name) != checksum:
            raise ValueError("紧凑地块不符 " + name)
        shutil.copyfile(compact / name, folder / name)
    plan = read(folder / "plan.json")
    if plan["lots"][:120] != read(m4 / "lots.json"):
        raise ValueError("样板已变更")
    nav = read(m4 / "navigation.json")
    props = nav["blockers"][nav["base_colliders"] :]
    (folder / "street_blockers.json").write_text(
        json.dumps(props, separators=(",", ":")), encoding="utf8"
    )
    lots, report = homes.prepare(plan)
    if restrained:
        from west.homes.storefronts import revise
        from inside.rooms.layout import SITES

        report = revise(lots, {entry[0] for entry in SITES}, report)
    if len(lots) != 966 or report["unique_ratio"] < 0.9:
        raise ValueError("立面不足")
    for key, record in (("facades", report), ("west_lots", lots)):
        (folder / (key + ".json")).write_text(
            json.dumps(record, indent=2, sort_keys=True, ensure_ascii=False) + "\n",
            encoding="utf8",
        )
    layout = rooms.plan(lots)
    for name, table in (("rooms", layout), ("inventory", stock.catalog(m4, layout))):
        (folder / (name + ".json")).write_text(
            json.dumps(table, indent=2, ensure_ascii=False) + "\n", encoding="utf8"
        )
    assemble(folder, m4)
    tracks.bake(folder, plan)
    wear.bake(folder, plan)
    print("FACADE", report["unique"], "of", len(lots), flush=True)


def manifest(folder, compare, edition):
    files = [
        *FROZEN,
        "rooms.json",
        "seams-walk.json",
        "levels.json",
        "inventory.json",
        "west_lots.json",
        "facades.json",
        "walk/city.json",
        "T_AvenueTracks.png",
        wear.NAME + ".png",
        "joins-city.json",
        "joins-walk.json",
        "textures-city.json",
        "textures-walk.json",
        "seams-city.json",
        "gates-city.json",
        "gates-walk.json",
        "street_blockers.json",
    ]
    data = dict(
        stage=f"V14-0{edition}",
        scenes={kind: read(folder / f"audit-{kind}.json") for kind in MODES},
        sources={name: digest(folder / name) for name in files},
    )
    dest = folder / "build_manifest.json"
    dest.write_text(json.dumps(data, sort_keys=True, indent=2) + "\n", encoding="utf8")
    if compare:
        if folder.resolve() == compare.resolve() or data != read(compare / dest.name):
            raise ValueError("两份工程的可重复构建清单不同")
        print("MATCH", digest(dest))


def verify(blender, folder):
    for mode in MODES:
        model = folder / f"shiganshina-{mode}.blend"
        run(blender, HERE / "audit.py", folder, mode, scene=model)
        run(
            blender,
            HERE / "walk/probe.py",
            folder,
            folder / f"walk_probe_{mode}.json",
            scene=model,
        )
    run(blender, HERE / "gates.py", folder)
    run(
        blender,
        "density.py",
        folder / "density.json",
        scene=folder / "shiganshina-city.blend",
    )


def main():
    parser = argparse.ArgumentParser()
    for name in ("blender", "output", "compact", "m4", "compare"):
        parser.add_argument(
            "--" + name, type=Path, required=name in {"blender", "output"}
        )
    options = parser.add_mutually_exclusive_group()
    for flag in ("build-only", "prepare-only", "verify-only"):
        options.add_argument("--" + flag, action="store_true")
    parser.add_argument("--edition", type=int, choices=(7, 8), required=True)
    args = parser.parse_args()
    folder = args.output.resolve()
    blender = args.blender.resolve(strict=True)
    if not args.verify_only:
        if not args.m4 or not args.compact:
            parser.error("需要 M4 资产和紧凑版规格")
        source = args.m4.resolve(strict=True)
        prepare(source, args.compact.resolve(strict=True), folder)
        if args.prepare_only:
            return
        for kind in MODES:
            run(blender, HERE / "assemble.py", source, folder, kind, str(args.edition))
    if not args.build_only:
        verify(blender, folder)
        manifest(folder, args.compare, args.edition)


if __name__ == "__main__":
    main()
