"""瓦片压边、波纹斜率的解析高模，沿周期边界烘焙为两张 2K 数据贴图。"""

from hashlib import sha256
import json
from math import tau
import random
import struct
import zlib

from .weather_bake import _chunk, SIZE

ROOF = "T_Terracotta"
WATER = "T_Ripple"
COLUMNS = ROWS = 8
WAVE_SEED = 845 + 1081
TILE_SEED = 845 + 1741


def _png(np, channels):
    data = np.stack(channels, axis=-1)
    pixels = np.zeros((SIZE, SIZE * 3 + 1), dtype=np.uint8)
    # 文件行的原点在左上，模型 UV 原点在左下。
    pixels[:, 1:] = np.clip(data[::-1].reshape(SIZE, -1) * 255 + 0.5, 0, 255).astype(
        np.uint8
    )
    header = struct.pack(">IIBBBBB", SIZE, SIZE, 8, 2, 0, 0, 0)
    return (
        b"\x89PNG\r\n\x1a\n"
        + _chunk(b"IHDR", header)
        + _chunk(b"IDAT", zlib.compress(pixels.tobytes(), level=2))
        + _chunk(b"IEND", b"")
    )


def _clay(np, u, v):
    rng = random.Random(TILE_SEED)
    randoms = np.array([[rng.random() for _ in range(COLUMNS)] for _ in range(ROWS)])
    s, t = u * COLUMNS, v * ROWS
    y = t + 0.008 * np.cos(2 * tau * s) + 0.006 * np.cos(tau * u * 3)
    r = np.floor(y).astype(int)
    x = s + 0.5 * (r % 2) + 0.018 * np.sin(tau * y * 0.5)
    variation = randoms[r % ROWS, np.floor(x).astype(int) % COLUMNS]
    dx, dy = np.abs((x % 1) - 0.5), y % 1
    # 脊线向下铺设。每行前端入阴影，末端略上翘。
    edge = np.clip((0.499 - dx) * 26, 0, 1)
    cast = np.clip(dy * 6.2, 0, 1)
    lip = np.clip((1 - dy) * 65, 0, 1)
    crown = 0.5 + 0.5 * np.cos(tau * dx)
    height = (0.19 + 0.50 * dy + 0.17 * crown + 0.09 * variation) * edge * lip
    tone = (
        (0.67 + 0.27 * variation + 0.06 * crown)
        * (0.48 + 0.52 * cast)
        * (0.63 + 0.37 * edge)
        * (0.82 + 0.18 * lip)
    )
    return _png(np, (tone, height, variation))


def _waves(np, u, v):
    rng = random.Random(WAVE_SEED)
    x = np.zeros((SIZE, SIZE), dtype=np.float32)
    y = x.copy()
    # 周期内所有波峰都是整数个，首尾梯度连续。主波近似横跨河面。
    for lo, hi, amp in [
        (3, 10, 0.020),
        (11, 25, 0.019),
        (26, 71, 0.010),
        (72, 120, 0.004),
    ]:
        for _ in range(5):
            b = rng.randint(lo, hi)
            a = rng.randint(-b, b)
            phase = (a * u + b * v + rng.random()) * tau
            slope = np.cos(phase) * amp / (a * a + b * b) ** 0.5
            x += a * slope
            y += b * slope
    scale = 0.5 / np.sqrt(1 + x * x + y * y)
    return _png(np, (0.5 - x * scale, 0.5 - y * scale, 0.5 + scale))


def bake(folder):
    """在独立构建的纹理目录写入数据图和摘要。返回索引，写入失败时抛出文件异常。"""
    import numpy as np

    uv = (np.arange(SIZE, dtype=np.float32) + 0.5) / SIZE
    items = []
    for name, fn in ((ROOF, _clay), (WATER, _waves)):
        data = fn(np, uv[None, :], uv[:, None])
        path = folder / (name + ".png")
        path.write_bytes(data)
        items.append(
            dict(
                id=name,
                file=path.name,
                space="Non-Color",
                dimensions_px=[SIZE, SIZE],
                reference="v13/tools/aotgen/materials/street_bakes.py",
                license="Project original",
                bytes=len(data),
                sha256=sha256(data).hexdigest(),
            )
        )
    index = folder / "street_bakes.json"
    index.write_text(
        json.dumps(dict(schema_version=1, textures=items), indent=2) + "\n",
        encoding="utf8",
    )
    return items
