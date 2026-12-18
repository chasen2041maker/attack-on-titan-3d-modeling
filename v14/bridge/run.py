"""从完整晨景包复现实验，每个模式单独启动 Blender 4.5.17 前台绘制。"""

import argparse
import json
import os
from pathlib import Path
import subprocess
import tempfile

from package import assemble
from results import RUNS, SAMPLES, summarize

HERE = Path(__file__).resolve().parent
LIMIT_SECONDS = 420
MODES = (*SAMPLES, "isolate", "mixed", "one", "cross", "capture")


def _window():
    if os.name != "nt":
        return {}
    info = subprocess.STARTUPINFO()
    info.dwFlags |= subprocess.STARTF_USESHOWWINDOW
    info.wShowWindow = subprocess.SW_HIDE
    return dict(startupinfo=info)


def _run(args, target):
    with tempfile.TemporaryFile() as log:
        try:
            subprocess.run(
                args,
                stdin=subprocess.DEVNULL,
                stdout=log,
                stderr=subprocess.STDOUT,
                timeout=LIMIT_SECONDS,
                check=True,
                **_window(),
            )
            if json.loads(target.read_text(encoding="utf8"))["status"] != "complete":
                raise RuntimeError(f"无完整记录 {target}")
        except (
            subprocess.SubprocessError,
            RuntimeError,
            OSError,
            ValueError,
            KeyError,
        ) as exc:
            log.seek(0)
            print(log.read().decode("utf8", errors="replace")[-1300:])
            raise RuntimeError(f"实验中断 {target.name}") from exc


def measure(blender, source, directory):
    """要求空输出目录和完整 M4 源，禁止把新实验结果写回旧目录。"""
    if directory.exists() and any(directory.iterdir()):
        raise FileExistsError("请指定空输出目录，避免覆盖已有结果")
    assemble(source, directory)
    model = "shiganshina-m4.blend"
    args = [str(blender), "--factory-startup", "--disable-autoexec"]
    portable = directory / "sample" / model
    cli = ["--python-exit-code", "2", "-P"]
    for mode in MODES:
        for i in range(RUNS if mode in SAMPLES else 1):
            target = directory / f"{mode}_{i + 1}.json"
            scene = portable if mode == "capture" else source / model
            _run(
                [
                    *args,
                    str(scene),
                    *cli,
                    str(HERE / "bench.py"),
                    "--",
                    str(target),
                    mode,
                ],
                target,
            )
    for mode in ("optimized", "original"):
        _run(
            [
                *args,
                str(portable),
                *cli,
                str(directory / "start.py"),
                "-P",
                str(HERE / "launch_check.py"),
                "--",
                mode,
            ],
            directory / f"launch_{mode}.json",
        )
    result = summarize(directory)
    (directory / "results.json").write_text(
        json.dumps(result, indent=2, allow_nan=False) + "\n", encoding="utf8"
    )


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("blender", type=Path)
    parser.add_argument("source", type=Path)
    parser.add_argument("destination", type=Path)
    args = parser.parse_args()
    measure(
        args.blender.resolve(strict=True),
        args.source.resolve(strict=True),
        args.destination.resolve(),
    )
