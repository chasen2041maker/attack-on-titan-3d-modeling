"""通过 Blender 的原生图像缩放保留 1.5 米整幅铺装的中远景采样周期。"""

from hashlib import sha256
import json

from .prepare import STREET, records

SIZES = {1: 400, 2: 168}
PERIOD_M = 1.5
PAVEMENT = {"cobble", "paving"}
MIPS = {
    f"{key}_L{level}": (key, f"Cobble_L{level}")
    for key in sorted(PAVEMENT)
    for level in SIZES
}


def _downsample(folder, source, level, side):
    import bpy

    original = folder / source["file"]
    data = original.read_bytes()
    if len(data) != source["bytes"] or sha256(data).hexdigest() != source["sha256"]:
        raise ValueError("铺石原图校验失败 " + source["id"])
    surface = f"Cobble_L{level}"
    key = f"T_{surface}_{source['channel']}"
    path = folder / (key + ".png")
    # 两个级别直接读同一张无修改的 2K 原图，避免经由上一级再次采样。
    image = bpy.data.images.load(str(original), check_existing=False)
    try:
        image.colorspace_settings.name = source["space"]
        if list(image.size) != source["dimensions_px"] or min(image.size) <= side:
            raise ValueError("铺石原图分辨率不符 " + source["id"])
        image.scale(side, side)
        image.file_format = "PNG"
        image.filepath_raw = str(path)
        image.save()
    finally:
        bpy.data.images.remove(image)
    buf = path.read_bytes()
    return dict(
        source,
        id=key,
        file=path.name,
        surface=surface,
        dimensions_px=[side, side],
        bytes=len(buf),
        sha256=sha256(buf).hexdigest(),
        source_sha256=source["sha256"],
        reference="v13/tools/aotgen/materials/paving_mips.py",
    )


def bake_levels(folder):
    """在独立纹理目录从校验通过的原图生成两个级别，返回含来源与哈希的图像索引。"""
    source = records(STREET)
    if len(source) != 3 or {i["channel"] for i in source} != {
        "BaseColor",
        "ARM",
        "NormalGL",
    }:
        raise ValueError("铺石基础图像不齐")
    if any(i["surface"] != "Cobble" or i["source_width_m"] != PERIOD_M for i in source):
        raise ValueError("铺石原图周期与模型不一致")
    textures = [
        _downsample(folder, row, lod, side)
        for lod, side in SIZES.items()
        for row in source
    ]
    (folder / "paving_mips.json").write_text(
        json.dumps(dict(schema_version=1, textures=textures), indent=2) + "\n",
        encoding="utf8",
        newline="\n",
    )
    return textures
