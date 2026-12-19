"""调用本批精模实测，检查全部视角、取样和场景身份。"""

import json
from pathlib import Path
from hashlib import sha256
import statistics
import sys
import time

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "v14"))
from city.walk.run import _execute, _gpu


def verify(data, scene, start):
    if (
        data["status"] != "complete"
        or data["stage"] != "V15"
        or data["start_utc"] != start
        or data["model_sha256"] != sha256(scene.read_bytes()).hexdigest()
    ):
        raise ValueError("本次精模数据不完整")
    expected = set(
        json.loads((scene.parent / "walk_input.json").read_bytes())["events"]
    )
    for key in ("solid", "material", "repeat"):
        views = data[key]["views"]
        if len(views) != 27 or not set(views) <= expected:
            raise ValueError(("机位不完整", key, set(views) - expected))
        for name, row in views.items():
            if (
                len(row["frames_ms"]) != 13
                or statistics.median(row["frames_ms"]) != row["p50_ms"]
            ):
                raise ValueError(("采样有误", name))


def run(blender, folder, *, limited=False):
    scene = folder.resolve(strict=True) / "shiganshina-city.blend"
    target = scene.with_name("viewport-limited.json" if limited else "viewport.json")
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
        "--fast",
    ]
    if limited:
        cmd.append("--limited")
    with (folder.parent / (target.stem + "-" + folder.name + ".log")).open("wb") as log:
        samples = _execute(cmd, start, log, before)
    data = json.loads(target.read_bytes())
    verify(data, scene, start)
    data.update(
        gpu0_before_mib=before,
        gpu0_peak_mib=max((v for _, v in samples if v is not None), default=None),
        gpu0_elapsed_s_used_mib=samples,
    )
    target.write_text(
        json.dumps(data, indent=2, allow_nan=False) + "\n", encoding="utf8"
    )
    print(
        "VIEWPORT",
        data["gpu0_peak_mib"],
        [data[k]["max_static_ms"] for k in ("solid", "material", "repeat")],
    )


if __name__ == "__main__":
    run(*map(Path, sys.argv[1:3]), limited="--limited" in sys.argv[3:])
