"""使用宿主 Python 转换已核验的素材。在导出层翻转一次绿通道。"""

from hashlib import sha256
import json
from pathlib import Path
import sys

import numpy as np
from PIL import Image

if __name__ == "__main__":
    sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from aotgen.materials.library import _linear
from aotgen.materials.palette import MID
from aotgen.materials.prepare import SOURCES, records
from aotgen.materials.street import SCANS
from aotgen.export.atlas import BASE_SIDE

PIXEL_MAX = 255
TRANSFER_LIMIT = 0.0031308
DECODE_LIMIT = 0.04045
MAPS = ("BaseColor", "ARM", "NormalGL")


def _byte(linear):
    return np.rint(np.clip(linear, 0, 1) * PIXEL_MAX).astype(np.uint8)


def _tone(source, finish):
    # 色稿、对比度与街区基础图层保持一致。顶点遮蔽另存为 FBX 顶点色。
    base = source / np.float32(PIXEL_MAX)
    value = np.where(
        base <= DECODE_LIMIT, base / 12.92, ((base + 0.055) / 1.055) ** 2.4
    )
    grey = value @ np.asarray([0.2126, 0.7152, 0.0722], dtype="f")
    mid = MID[finish.scan][0]
    grain = np.maximum(0.10, 1 + (grey / mid - 1) * finish.contrast)
    tint = np.asarray(_linear(finish.tone)[:3], dtype="f")
    rgb = grain[..., None] * tint
    return _byte(
        np.where(rgb <= TRANSFER_LIMIT, 12.92 * rgb, 1.055 * rgb ** (1 / 2.4) - 0.055)
    )


def direct_x(normal):
    """将无伽马 RGB8 切线法线从 OpenGL 转成 DirectX，输入数组保持不变。"""
    if normal.dtype != np.uint8 or normal.ndim != 3 or normal.shape[-1] != 3:
        raise ValueError("预期 RGB8 切线法线")
    out = normal.copy()
    out[:, :, 1] = PIXEL_MAX - normal[:, :, 1]
    return out


def pack(arm, finish):
    """按基础材质色稿重算粗糙度与金属度。输入为线性 RGB8，输出为 ORM 顺序。"""
    if arm.dtype != np.uint8 or arm.ndim != 3 or arm.shape[-1] != 3:
        raise ValueError("预期 RGB8 ARM 图")
    out = arm.copy()
    gain = 0.10 if finish.master == "M_Glass" else 0.81
    mid = MID[finish.scan][1]
    out[:, :, 1] = _byte(
        finish.roughness + gain * (arm[:, :, 1] / np.float32(PIXEL_MAX) - mid)
    )
    out[:, :, 2] = _byte(finish.metal)
    return out


def _save(target, key, pixels, space):
    path = target / "textures" / (key + ".png")
    Image.fromarray(pixels).save(path, format="PNG", compress_level=4)
    with Image.open(path) as image:
        if image.mode != "RGB" or not np.array_equal(np.asarray(image), pixels):
            raise ValueError(f"{key} PNG 回读失败")
    return dict(
        file=path.relative_to(target).as_posix(),
        sha256=sha256(path.read_bytes()).hexdigest(),
        space=space,
        dimensions_px=list(pixels.shape[1::-1]),
    )


def _read(folder, entry):
    path = folder / entry["file"]
    if (
        path.resolve().parent != folder
        or not entry["license"]
        or sha256(path.read_bytes()).hexdigest() != entry["sha256"]
    ):
        raise ValueError(f"贴图许可或摘要不匹配 {entry['id']}")
    with Image.open(path) as image:
        if min(image.size) < BASE_SIDE or list(image.size) != entry["dimensions_px"]:
            raise ValueError("源贴图分辨率不符")
        return np.array(image.convert("RGB"))


def _surface(target, key, mapping, diffuse, arm, saved):
    f = SCANS[key]
    stem = "T_Street_" + key
    color = _tone(diffuse, f)
    packed = pack(arm, f)
    if not np.array_equal(arm[:, :, 0], packed[:, :, 0]):
        raise ValueError("遮蔽通道不符")
    # 同源同粗糙度的木材变体共享一份 ORM 文件。
    spec = (f.scan, f.master, f.roughness, f.metal)
    if spec not in saved:
        saved[spec] = _save(target, stem + "_ORM", packed, "Non-Color")
    return dict(
        master_slot=f.master,
        scan=f.scan,
        source_tone_srgb=f.tone,
        normal_strength=f.normal,
        weather_strength=f.weather,
        textures={
            "BaseColor": _save(target, stem + "_BaseColor", color, "sRGB"),
            "Normal": mapping,
            "ORM": saved[spec],
        },
    )


def bake(folder, target, keys):
    """从已登记的 2K 素材生成本次试跑使用的贴图，逐张回读校验并返回相对路径索引。"""
    (target / "textures").mkdir(exist_ok=True)
    materials, sources, saved = {}, {}, {}
    index = {(row["surface"], row["channel"]): row for row in records(SOURCES)}
    for scan in sorted({SCANS[k].scan for k in keys}):
        sources[scan] = [index[(scan, channel)] for channel in MAPS]
        diffuse, arm, normal = [_read(folder, row) for row in sources[scan]]
        dx = direct_x(normal)
        if not np.array_equal(
            normal[:, :, 1].astype("i") + dx[:, :, 1], np.full(dx.shape[:2], PIXEL_MAX)
        ):
            raise ValueError("DirectX 绿通道转换错误")
        mapping = _save(target, "T_Street_" + scan + "_NormalDX", dx, "Non-Color")
        for key in sorted(k for k in keys if SCANS[k].scan == scan):
            materials["MI_Street_" + key] = _surface(
                target, key, mapping, diffuse, arm, saved
            )
    return dict(materials=materials, texture_sources=sources)


if __name__ == "__main__":
    directory = Path(sys.argv[2]).resolve(strict=True)
    result = bake(Path(sys.argv[1]).resolve(strict=True), directory, sys.argv[3:])
    (directory / "maps.json").write_text(
        json.dumps(result, ensure_ascii=False, sort_keys=True), encoding="utf8"
    )
