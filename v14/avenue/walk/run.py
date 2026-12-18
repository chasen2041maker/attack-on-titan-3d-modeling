"""独立启动前台 Blender 测量步行版，可选记录 NVIDIA 整卡每秒显存用量。"""

import argparse
from pathlib import Path
import json
from shutil import which
import subprocess
import time
import tempfile
import os

HERE = Path(__file__).resolve().parent
TIMEOUT = 480
SAMPLE_PERIOD = 1


def _window():
    if os.name != "nt":
        return {}
    flags = subprocess.STARTUPINFO()
    flags.dwFlags |= subprocess.STARTF_USESHOWWINDOW
    flags.wShowWindow = subprocess.SW_HIDE
    return {"startupinfo": flags}


def _gpu():
    cli = which("nvidia-smi")
    if not cli:
        return None
    row = subprocess.run(
        [cli, "--query-gpu=memory.used", "--format=csv,noheader,nounits", "-i", "0"],
        capture_output=True,
        text=True,
        check=True,
        timeout=5,
        **_window(),
    )
    return int(row.stdout.strip())


def _execute(args, start, log, before):
    samples = []
    with subprocess.Popen(
        args,
        stdin=subprocess.DEVNULL,
        stdout=log,
        stderr=subprocess.STDOUT,
        **_window(),
    ) as proc:
        try:
            while proc.poll() is None:
                elapsed = time.time() - start
                if elapsed > TIMEOUT:
                    raise TimeoutError("测量超时")
                if before is not None:
                    samples.append([round(elapsed, 3), _gpu()])
                try:
                    proc.wait(SAMPLE_PERIOD)
                except subprocess.TimeoutExpired:
                    continue
            if proc.returncode != 0:
                raise RuntimeError(f"Blender 退出码 {proc.returncode}")
        finally:
            if proc.poll() is None:
                proc.kill()
                proc.wait(10)
    return samples


def run_input(blender, folder, output):
    """仅向专用 Blender 测试窗口内投递事件，结果验证同一次启动。"""
    model = (folder / "shiganshina-walk.blend").resolve(strict=True)
    starter = (folder / "walk/start.py").resolve(strict=True)
    output.mkdir(parents=True, exist_ok=True)
    target = (output / "walk_input.json").resolve()
    start = time.time()
    args = [
        str(blender),
        "--factory-startup",
        "--disable-autoexec",
        "--enable-event-simulate",
        str(model),
        "--python-exit-code",
        "2",
        "-P",
        str(starter),
        "-P",
        str(HERE / "test_input_blender.py"),
        "--",
        str(target),
        str(start),
    ]
    with tempfile.TemporaryFile() as log:
        try:
            subprocess.run(
                args,
                check=True,
                timeout=60,
                stdin=subprocess.DEVNULL,
                stdout=log,
                stderr=subprocess.STDOUT,
                **_window(),
            )
            report = json.loads(target.read_text(encoding="utf8"))
            if report["status"] != "complete" or report["start_utc"] != start:
                raise RuntimeError("按键测试未完成")
        except Exception:
            log.seek(0)
            print(log.read().decode("utf8", errors="replace")[-1500:])
            raise
    print("AVENUE_INPUT", list(report["events"]), flush=True)


def run(blender, folder, output):
    """对给定步行包在独立进程实绘，报错时保留部分数据并打印最后一段日志。"""
    target = output / "walk_bench.json"
    output.mkdir(parents=True, exist_ok=True)
    model = folder / "shiganshina-walk.blend"
    starter = folder / "walk/start.py"
    before = _gpu()
    with tempfile.TemporaryFile() as log:
        start = time.time()
        args = [
            str(blender),
            "--factory-startup",
            "--disable-autoexec",
            str(model.resolve(strict=True)),
            "--python-exit-code",
            "2",
            "-P",
            str(starter.resolve(strict=True)),
            "-P",
            str(HERE / "bench.py"),
            "--",
            str(target.resolve()),
            str(start),
        ]
        try:
            samples = _execute(args, start, log, before)
            report = json.loads(target.read_text(encoding="utf8"))
            if report["status"] != "complete" or report["start_utc"] != start:
                raise RuntimeError("本轮步行测试没有完整数据")
        except Exception:
            log.seek(0)
            print(log.read().decode("utf8", errors="replace")[-1500:])
            raise
    report.update(
        model_bytes=model.stat().st_size,
        gpu0_before_mib=before,
        gpu0_elapsed_s_used_mib=samples,
        gpu0_peak_mib=max((v for _, v in samples), default=None),
    )
    target.write_text(
        json.dumps(report, ensure_ascii=False, allow_nan=False, indent=2) + "\n",
        encoding="utf8",
    )
    print(
        "AVENUE_COMPLETE",
        report["open_s"],
        report["max_static_ms"],
        report["gpu0_peak_mib"],
        {key: r["fps"] for key, r in report["walk"].items()},
        flush=True,
    )


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("blender", type=Path)
    parser.add_argument("folder", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument("--input-only", action="store_true")
    parsed = parser.parse_args()
    task = run_input if parsed.input_only else run
    task(parsed.blender, parsed.folder, parsed.output)
