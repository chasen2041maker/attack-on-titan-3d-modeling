"""M3 审阅页。先按场景规格验证原片记录，再生成地图、材质板和晨昏图集。"""

import math
from hashlib import sha256
from pathlib import Path
import sys

from . import block_review, day_review

LIGHT = {"morning": ("08:30", 20), "evening": ("17:30", 12)}
MATRIX_TOLERANCE = 0.0001


def _matrix_agrees(record, camera):
    matrix = record["matrix_world"]
    expected = camera["matrix_world"]
    return len(matrix) == 4 and all(
        len(row) == 4
        and all(
            math.isfinite(a) and abs(a - b) <= MATRIX_TOLERANCE
            for a, b in zip(row, ref, strict=True)
        )
        for row, ref in zip(matrix, expected, strict=True)
    )


def check_shots(out, spec):
    """校验两个时段的所有记录及镜头规格。时间、焦距或矩阵错误时给出机位名称。"""
    cameras = {c["id"]: c for c in spec["golden"]["golden"]}
    if set(cameras) != {row[0] for row in day_review.SHOTS}:
        raise ValueError("黄金机位集合与规格不符")
    budget = spec["budgets"]["offline"]
    for preset, (clock, angle) in LIGHT.items():
        for key, camera in cameras.items():
            name = preset + "_" + key
            shot = block_review._read(out, name)
            expected = dict(
                id=name,
                preset=preset,
                camera=key,
                clock=clock,
                sun_deg=angle,
                lens_mm=camera["lens_mm"],
                samples=budget["samples_max"],
                resolution=budget["resolution_px"],
            )
            if not expected.items() <= shot.items() or not _matrix_agrees(shot, camera):
                raise ValueError("出图设置与规格不符 " + name)


def check_delivery(out, spec):
    """核对工程和 14 张 PNG 的摘要，另要求补充机位晨昏姿态相同。"""
    check_shots(out, spec)
    expected = sha256((out / "build_manifest.json").read_bytes()).hexdigest()
    close = None
    for preset, (clock, angle) in LIGHT.items():
        for key in [*(s[0] for s in day_review.SHOTS), "Garrison"]:
            name = preset + "_" + key
            shot = block_review._read(out, name)
            actual = sha256((out / (name + ".png")).read_bytes()).hexdigest()
            if shot["manifest_sha256"] != expected or shot["png_sha256"] != actual:
                raise ValueError("图片或工程版本不同 " + name)
            if key != "Garrison":
                continue
            settings = dict(
                id=name,
                camera=key,
                clock=clock,
                preset=preset,
                lens_mm=50,
                sun_deg=angle,
                resolution=spec["budgets"]["offline"]["resolution_px"],
                samples=spec["budgets"]["offline"]["samples_max"],
            )
            if not settings.items() <= shot.items() or not _matrix_agrees(
                shot, close or shot
            ):
                raise ValueError("浮雕机位不一致 " + name)
            close = shot


def make(out):
    """只接收 M3 构建目录。任一记录缺失或不一致时停止作图。"""
    if "第十二版" in out.parts or out.is_relative_to(day_review.HERE.parents[3]):
        raise ValueError("请使用独立交付目录")
    if block_review._read(out, "build_manifest")["milestone"] != "M3":
        raise ValueError("需要 M3 构建")
    check_delivery(out, block_review._read(out, "spec"))
    block_review.make_map(out, "M3")
    block_review.dimensions(out)
    day_review.make(out)


if __name__ == "__main__":
    make(Path(sys.argv[1]).resolve(strict=True))
