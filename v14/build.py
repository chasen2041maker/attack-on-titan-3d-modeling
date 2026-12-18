"""生成两个可独立打开的白模。可选运行石桥与离线对照，M4 仅用作路测源。"""

import argparse
import hashlib
import os
from pathlib import Path
import subprocess
import sys

HERE = Path(__file__).resolve().parent
TIMEOUT_SECONDS = 1200
MODES = ("compact", "wide")
SHOTS = ("overview", "street", "west")


def run(*args, timeout=TIMEOUT_SECONDS):
    env = os.environ.copy()
    env["PYTHONUTF8"] = "1"
    env["PYTHONPATH"] = os.pathsep.join([str(HERE), str(HERE.parent / "v13/tools")])
    subprocess.run(
        [str(a) for a in args], cwd=HERE, env=env, check=True, timeout=timeout
    )


def check_output(folder):
    if folder.exists() and any(folder.iterdir()):
        raise FileExistsError(f"需要新的输出目录，已有内容 {folder}")
    folder.mkdir(exist_ok=True, parents=True)


def rebuild(blender, base, renders):
    check_output(base)
    run(sys.executable, "-B", "-m", "layout.generate", "--output", base)
    common = [blender, "-b", "--factory-startup", "--disable-autoexec"]
    python_flags = ["--python-exit-code", "2", "-P"]
    for mode in MODES:
        folder = base / mode
        command = [*common, *python_flags, HERE / "clay/build.py", "--", folder]
        run(*command)
        run(*command, "--verify")
    run(sys.executable, "-B", "grid.py", "--output", base)
    if renders:
        for mode in MODES:
            folder = base / mode
            run(
                *common,
                folder / f"shiganshina-{mode}.blend",
                *python_flags,
                HERE / "clay/render.py",
                "--",
                folder,
                *SHOTS,
                timeout=TIMEOUT_SECONDS * len(SHOTS),
            )


def compare(left, right):
    for mode in MODES:
        for name in (
            "plan.json",
            "cells.json",
            "geometry.json",
            "house_colliders.json",
        ):
            hashes = [
                hashlib.sha256((folder / mode / name).read_bytes()).hexdigest()
                for folder in (left, right)
            ]
            if hashes[0] != hashes[1]:
                raise ValueError(f"复现差异 {mode}/{name}")
            print(mode, name, hashes[0])


def review(blender, source, base):
    run(
        sys.executable,
        "-B",
        "bridge/run.py",
        blender,
        source,
        base / "bridge",
        timeout=7200,
    )
    run(sys.executable, "-B", "review/build.py", "--output", base)
    run(sys.executable, "-B", "review/verify.py", "--output", base)


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--blender", required=True, type=Path)
    cli.add_argument("--output", required=True, type=Path)
    cli.add_argument("--repeat", type=Path, help="在另一个新目录从零构建并核对四份清单")
    cli.add_argument(
        "--render", action="store_true", help="用 CUDA 输出两方案各三幅全高清对照"
    )
    cli.add_argument(
        "--m4",
        type=Path,
        help="可选。传入完整 V13 M4 文件夹，追加石桥实测、出图及离线对照页",
    )
    opts = cli.parse_args()
    blender = opts.blender.resolve(strict=True)
    base = opts.output.resolve()
    if opts.m4:
        source = opts.m4.resolve(strict=True)
        if not (source / "shiganshina-m4.blend").is_file() or source in base.parents:
            raise ValueError("M4 源无效或输出目录位于 M4 内")
    rebuild(blender, base, opts.render or bool(opts.m4))
    if opts.repeat:
        second = opts.repeat.resolve()
        rebuild(blender, second, False)
        compare(base, second)
    if opts.m4:
        review(blender, source, base)


if __name__ == "__main__":
    main()
