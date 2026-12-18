"""分别启动四个只读进程，记录精模和步行工程的后台与前台打开时间、内存。"""

import argparse
import json
from pathlib import Path
import subprocess
import sys
from time import perf_counter_ns

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from inside.walk.run import _window

PROBE = Path(__file__).resolve().parents[2] / "v13/tools/aotgen/qa/walk_load.py"
TIMEOUT_S = 160


def measure(blender, folder):
    """在同一目录输出各档位的记录。一项未完成即报错。"""
    for kind in ("inside", "walk"):
        model = (folder / f"shiganshina-{kind}.blend").resolve(strict=True)
        for mode in ("background", "foreground"):
            output = folder / f"load-{kind}-{mode}.json"
            cmd = [blender, "--factory-startup", "--disable-autoexec"]
            if mode == "background":
                cmd.append("-b")
            cmd.extend(
                [
                    model,
                    "--python-exit-code",
                    "3",
                    "-P",
                    PROBE,
                    "--",
                    output,
                    str(perf_counter_ns()),
                ]
            )
            subprocess.run(cmd, timeout=TIMEOUT_S, check=True, **_window())
            result = json.loads(output.read_bytes())
            if result["mode"] != mode or result["blend_bytes"] != model.stat().st_size:
                raise ValueError("打开记录与文件不符 " + model.name)
            print(kind, mode, result["ready_s"], result["peak_rss_bytes"], flush=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("blender", type=Path)
    parser.add_argument("folder", type=Path)
    args = parser.parse_args()
    measure(args.blender.resolve(strict=True), args.folder.resolve(strict=True))
