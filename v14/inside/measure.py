"""启动独立窗口进程，只测精模，要求显卡空闲。"""

import argparse
from hashlib import sha256
from pathlib import Path
import json
import tempfile
import sys
import time

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from inside.walk.run import _execute, _gpu


def measure(blender, folder, fast=False, fast_only=False):
    scene = (folder / "shiganshina-inside.blend").resolve(strict=True)
    target = scene.with_name("viewport-fast.json" if fast_only else "viewport.json")
    before = _gpu()
    start = time.time()
    cmd = [
        blender,
        "--factory-startup",
        "--disable-autoexec",
        scene,
        "--python-exit-code",
        "3",
        "-P",
        Path(__file__).with_name("viewport.py").resolve(),
        "--",
        target,
        str(start),
    ]
    if fast_only:
        cmd.append("--fast-only")
    elif fast:
        cmd.append("--fast")
    with tempfile.TemporaryFile() as log:
        try:
            samples = _execute(cmd, start, log, before)
            data = json.loads(target.read_bytes())
            if (
                data["status"] != "complete"
                or data["start_utc"] != start
                or data["model_sha256"] != sha256(scene.read_bytes()).hexdigest()
            ):
                raise ValueError("精模前台复核未完成")
        except Exception:
            log.seek(0)
            print(log.read().decode("utf8", errors="replace")[-1200:])
            raise
    data.update(
        gpu0_before_mib=before,
        gpu0_peak_mib=max((v for _, v in samples), default=None),
        gpu0_elapsed_s_used_mib=samples,
    )
    target.write_text(json.dumps(data, indent=2) + "\n", encoding="utf8")
    print(
        "VIEWPORT",
        data["gpu0_peak_mib"],
        [
            data[k]["max_static_ms"]
            for k in ("solid", "material", "repeat")
            if k in data
        ],
    )


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("blender", type=Path)
    parser.add_argument("folder", type=Path)
    group = parser.add_mutually_exclusive_group()
    group.add_argument("--fast", action="store_true")
    group.add_argument("--fast-only", action="store_true")
    args = parser.parse_args()
    measure(args.blender.resolve(strict=True), args.folder, args.fast, args.fast_only)
