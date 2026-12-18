"""无损拼版和原图库的配准检查。仅适用于驱动对照页的本地构建。"""

import numpy as np
from PIL import Image, ImageDraw, ImageFont

from .png import digest, sanitized
from .rig import FRAME


BAR_HEIGHT = 140
GRID = (5, 4)
RADIUS_PX = 2
PATCH = 72
MIN_MATCH = 0.98
MIN_POINTS = 12
MIN_AGREEMENT = 0.85
MIN_TEXTURE = 8.0
FONT = ("consola.ttf", "DejaVuSansMono.ttf", "Arial.ttf")


def _font(size):
    for family in FONT:
        try:
            return ImageFont.truetype(family, size)
        except OSError:
            # 使用机器上第一个可用的等宽字体。未安装时交给 Pillow 的内置字体。
            continue
    return ImageFont.load_default(size=size)


def _caption(draw, frame, x, color, label, tag):
    bar = FRAME[1]
    draw.rectangle((x, bar, x + FRAME[0] - 1, bar + 7), fill=color)
    draw.text((x + 45, bar + 44), label, font=_font(36), fill=color, anchor="lm")
    draw.text(
        (x + 45, bar + 98),
        f"{tag}    /    {frame['camera']}    /    {frame['lens_mm']:.1f} mm",
        font=_font(29),
        fill="#244441",
        anchor="lm",
    )
    draw.text(
        (x + FRAME[0] - 44, bar + 44),
        f"{frame['samples']} SPP MAX    /    {frame['seconds']:.3f} s",
        font=_font(31),
        fill="#244441",
        anchor="rm",
    )
    draw.text(
        (x + FRAME[0] - 44, bar + 98),
        f"CYCLES  {frame['device']}   |   {FRAME[0]} x {FRAME[1]}",
        font=_font(27),
        fill="#536660",
        anchor="rm",
    )


def pair(directory, old, new):
    """以原尺寸左右拼接两张图。核对位于像素区域外的取景说明，不对源图缩放或调色。"""
    width, height = FRAME
    sheet = Image.new("RGB", (width * 2, height + BAR_HEIGHT), "#f8f6ed")
    for i, frame in enumerate((old, new)):
        with Image.open(directory / frame["file"]) as image:
            if image.size != tuple(FRAME) or image.mode != "RGB":
                raise ValueError("对照图必须为相同尺寸的 RGB")
            sheet.paste(image, (width * i, 0))
    draw = ImageDraw.Draw(sheet)
    _caption(draw, old, 0, "#924528", "V12    ORIGINAL LIGHT", "A")
    _caption(draw, new, width, "#145548", "V13    M4    MORNING " + new["clock"], "B")
    draw.line((width, height + 8, width, height + BAR_HEIGHT), fill="#b0b4a4", width=2)
    dest = directory / ("pair_" + old["camera"] + ".png")
    sheet.save(dest, compress_level=5)
    return dest.name


def _offset(a, b, x, y):
    # 候选图按原宽复核，对附近的整数像素做相似性排序。均匀天空无足够定位信息，应跳过。
    patch = a[y : y + PATCH, x : x + PATCH]
    if patch.std() < MIN_TEXTURE:
        return None
    errors = {}
    for dx in range(-RADIUS_PX, RADIUS_PX + 1):
        for dy in range(-RADIUS_PX, RADIUS_PX + 1):
            shifted = b[y + dy : y + dy + PATCH, x + dx : x + dx + PATCH]
            errors[(dx, dy)] = float(np.abs(shifted - patch).mean())
    return min(errors, key=errors.get)


def _alignment(a, b):
    h, w = a.shape
    margin = RADIUS_PX * 2
    xs, ys = (
        np.linspace(margin, side - margin - PATCH, count, dtype=int)
        for side, count in zip((w, h), GRID, strict=True)
    )
    offsets = [_offset(a, b, x, y) for x in xs for y in ys]
    count = len(offsets) - offsets.count(None)
    hits = offsets.count((0, 0))
    if count < MIN_POINTS or hits < count * MIN_AGREEMENT:
        raise ValueError(f"图库定位不符 {hits}/{count}")
    corr = float(np.corrcoef(a.ravel(), b.ravel())[0, 1])
    if not np.isfinite(corr) or corr < MIN_MATCH:
        raise ValueError("图库图像相关性不足")
    return {
        "correlation": round(corr, 6),
        "matches": hits,
        "usable": count,
        "patch_px": PATCH,
        "radius_px": RADIUS_PX,
    }


def attach_archive(original, render, dest, *, check=False):
    """仅附上通过非均匀区域配准的旧图库原图。图片证据不能代替三维矩阵校验。"""
    with Image.open(original) as a, Image.open(render) as b:
        if a.width * b.height != b.width * a.height or a.width > FRAME[0]:
            raise ValueError("图库画幅与原位渲染不一致")
        rgb = a.convert("RGB").tobytes()
        resolution = list(a.size)
        report = _alignment(
            np.array(a.convert("L"), dtype=float),
            np.array(b.convert("L").resize(a.size), dtype=float),
        )
    # 旧图库含本地路径。去除图片元数据后，逐字节确认像素仍与原图相同。
    clean = sanitized(original.read_bytes())
    if check:
        if clean != dest.read_bytes():
            raise ValueError("图库附件内容不同")
    else:
        dest.write_bytes(clean)
    with Image.open(dest) as copy:
        if rgb != copy.convert("RGB").tobytes():
            raise ValueError("图库原图像素有变化")
    return dict(
        file=dest.name,
        resolution=resolution,
        source_sha256=digest(original),
        png_sha256=digest(dest),
        **report,
    )


def check_plate(directory, old, new):
    """检查并排 PNG 像素与原图完全一致，防止缩放、交换左右及换图。"""
    name = "pair_" + old["camera"] + ".png"
    width, height = FRAME
    with Image.open(directory / name) as canvas:
        if canvas.size != (width * 2, height + BAR_HEIGHT) or canvas.mode != "RGB":
            raise ValueError(f"{name} 拼版尺寸不符")
        for index, source in enumerate((old, new)):
            rect = (width * index, 0, width * (index + 1), height)
            with Image.open(directory / source["file"]) as raw:
                if canvas.crop(rect).tobytes() != raw.tobytes():
                    raise ValueError(f"{name} 拼版左右图与原图不一致")
    return name
