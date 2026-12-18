"""按紧凑版地块创建两份沿河工程，并在新进程中复核。"""

import argparse
import hashlib
import json
from pathlib import Path
import shutil
import subprocess
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "v13/tools"))
from avenue import tracks
from quay.walk.package import assemble

HERE = Path(__file__).resolve().parent
FROZEN = {
    "plan.json": "4a2d919e5d7f13350016e52bac7b4a6099e028510d57321911b7cea92cb9d61a",
    "house_colliders.json": "ae2990277ee1cd0b9bd8723ad49a5a551a17da2ae707835bfa4d0137f0b2f4bb",
}
MODES = ("walk", "quay")
TIMEOUT = 2400


def read(path):
    return json.loads(path.read_text(encoding="utf8"))


def prepare(m4, compact, folder):
    for name, digest in FROZEN.items():
        if hashlib.sha256((compact / name).read_bytes()).hexdigest() != digest:
            raise ValueError("请使用 02 批交付的 compact 原始数据 " + name)
    plan = read(compact / "plan.json")
    nav = read(m4 / "navigation.json")
    if (
        plan["mode"] != "compact"
        or len(plan["lots"]) != 966
        or plan["lots"][:120] != read(m4 / "lots.json")
    ):
        raise ValueError("紧凑版或 M4 原地块不匹配")
    folder.mkdir(exist_ok=True, parents=True)
    if any(folder.iterdir()):
        raise FileExistsError("请指定空目录")
    reference = folder / "reference"
    reference.mkdir()
    for ext in (".json", ".png"):
        shutil.copyfile(m4 / ("morning_G2" + ext), reference / ("G2" + ext))
    expected = read(reference / "G2.json")["png_sha256"]
    if hashlib.sha256((reference / "G2.png").read_bytes()).hexdigest() != expected:
        raise ValueError("M4 G2 文件与校验值不符")
    for name in FROZEN:
        shutil.copyfile(compact / name, folder / name)
    props = nav["blockers"][nav["base_colliders"] :]
    (folder / "street_blockers.json").write_text(
        json.dumps(props, separators=(",", ":")), encoding="utf8"
    )
    tracks.bake(folder, plan)
    assemble(folder)


def run(blender, script, *args, scene=None):
    cmd = [blender, "-b", "--factory-startup", "--disable-autoexec"]
    if scene:
        cmd.append(scene)
    cmd.extend(["--python-exit-code", "3", "-P", HERE / script, "--", *args])
    subprocess.run(cmd, check=True, timeout=TIMEOUT)


def manifest(folder, compare=None):
    scenes = {mode: read(folder / f"audit-{mode}.json") for mode in MODES}
    files = [
        *FROZEN,
        "walk/quay.json",
        "T_AvenueTracks.png",
        "textures-quay.json",
        "textures-walk.json",
        "seams-quay.json",
        "seams-walk.json",
        "reference/G2.png",
        "gates-quay.json",
        "gates-walk.json",
        "street_blockers.json",
    ]
    data = dict(
        stage="V14-04",
        scenes=scenes,
        sources={
            name: hashlib.sha256((folder / name).read_bytes()).hexdigest()
            for name in files
        },
    )
    name = "build_manifest.json"
    (folder / name).write_text(
        json.dumps(data, sort_keys=True, indent=2) + "\n", encoding="utf8"
    )
    if compare is not None:
        if compare.resolve() == folder.resolve() or data != read(compare / name):
            raise ValueError("须比较不同输出目录，且两次重建的场景清单应完全相同")
        print("MATCH", name, flush=True)


def verify(blender, folder):
    for mode in MODES:
        scene = folder / f"shiganshina-{mode}.blend"
        run(blender, "audit.py", folder, mode, scene=scene)
        run(
            blender,
            "walk/probe.py",
            folder,
            folder / f"walk_probe_{mode}.json",
            scene=scene,
        )
    run(blender, "gates.py", folder)
    run(
        blender,
        "density.py",
        folder / "density.json",
        scene=folder / "shiganshina-quay.blend",
    )


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--blender", type=Path, required=True)
    parser.add_argument("--m4", type=Path)
    parser.add_argument("--compact", type=Path)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--verify-only", action="store_true")
    parser.add_argument("--build-only", action="store_true")
    parser.add_argument("--compare", type=Path)
    args = parser.parse_args()
    blender = args.blender.resolve(strict=True)
    folder = args.output.resolve()
    if not args.verify_only:
        if not args.m4 or not args.compact:
            parser.error("重建需要 --m4 和 --compact")
        source = args.m4.resolve(strict=True)
        prepare(source, args.compact.resolve(strict=True), folder)
        for mode in MODES:
            run(blender, "assemble.py", source, folder, mode)
    if args.build_only:
        return
    verify(blender, folder)
    manifest(folder, args.compare)


if __name__ == "__main__":
    main()
