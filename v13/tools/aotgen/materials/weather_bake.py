"""固定种子烘焙可平铺的雨痕、色斑和苔斑遮罩。"""

import binascii
import random
import struct
import zlib

SIZE = 2048
SEED = 845
MASK = "T_WeatherMask"
MASK_FILE = MASK + ".png"


def _chunk(name, data):
    length = struct.pack(">I", len(data))
    checksum = struct.pack(">I", binascii.crc32(name + data))
    return length + name + data + checksum


def _axis(np, resolution):
    # 定点平滑插值避免 NumPy 和 CPU 版本影响清单摘要。
    position = np.arange(SIZE, dtype=np.int32) * resolution
    ix, t = position // SIZE, position % SIZE * 256 // SIZE
    weight = (t * t * (768 - 2 * t)) >> 16
    return ix, (ix + 1) % resolution, weight


def _tile(np, rng, cols, rows):
    grid = np.frombuffer(rng.randbytes(cols * rows), dtype=np.uint8).reshape(rows, cols)
    left, right, wx = _axis(np, cols)
    top, bottom, wy = _axis(np, rows)
    line = (grid[:, left] * (256 - wx) + grid[:, right] * wx) >> 8
    return (line[top] * (256 - wy[:, None]) + line[bottom] * wy[:, None]) >> 8


def _fbm(np, rng, levels):
    accum = np.zeros((SIZE, SIZE), dtype=np.int32)
    weights = 0
    for cols, rows, weight in levels:
        accum += weight * _tile(np, rng, cols, rows)
        weights += weight
    return accum // weights


def bake_mask():
    """返回 M1 固定种子、RGB8 无损 PNG 字节，缺少 NumPy 时传播导入错误。"""
    import numpy as np

    rng = random.Random(SEED + 281)
    flecks = _fbm(
        np,
        rng,
        [(11, 11, 6), (32, 32, 4), (117, 117, 3), (512, 512, 2), (1024, 1024, 1)],
    )
    cloud = _fbm(
        np, rng, [(3, 3, 9), (7, 7, 6), (22, 22, 4), (63, 63, 2), (255, 255, 1)]
    )
    flow = _fbm(
        np, rng, [(29, 4, 3), (97, 6, 6), (239, 9, 5), (615, 28, 3), (903, 112, 1)]
    )
    slope = np.arange(SIZE, dtype=np.int32)[None, :] + (flecks - 128) // 28
    rain = np.take_along_axis(flow, slope % SIZE, axis=1)
    pixels = np.zeros((SIZE, SIZE * 3 + 1), dtype=np.uint8)
    pixels[:, 1::3] = np.clip((rain - 130) * 5 + (cloud - 128), 0, 255)
    pixels[:, 2::3] = np.clip((cloud - 128) * 2 + 128, 0, 255)
    pixels[:, 3::3] = np.clip((flecks - 120) * 4 + (cloud - 112) * 2, 0, 255)
    header = struct.pack(">IIBBBBB", SIZE, SIZE, 8, 2, 0, 0, 0)
    # 数据分块使用固定长度的 DEFLATE 原样块，跨平台保持完全相同的 PNG。
    raw = pixels.tobytes()
    packed = bytearray(b"\x78\x01")
    for begin in range(0, len(raw), 65535):
        block = raw[begin : begin + 65535]
        last = int(begin + len(block) == len(raw))
        packed.extend(struct.pack("<BHH", last, len(block), 65535 - len(block)))
        packed.extend(block)
    packed.extend(struct.pack(">I", zlib.adler32(raw)))
    return (
        b"\x89PNG\r\n\x1a\n"
        + _chunk(b"IHDR", header)
        + _chunk(b"IDAT", bytes(packed))
        + _chunk(b"IEND", b"")
    )
