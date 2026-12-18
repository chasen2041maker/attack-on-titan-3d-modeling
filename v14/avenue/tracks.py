"""在主街局部米制空间烘焙带外沿的分格遮罩。R/G/B 各为轮辙、石间积水、泥渍。"""

import random
import numpy as np

from aotgen.materials.life import _save

NAME = "T_AvenueTracks"
LEFT = -10
BOTTOM = -240
WIDTH = 20
CELL = 50
COUNT = 9
DENSITY = 24
PAD = 2
OFFSETS = (-2.42, -0.98, 0.98, 2.42)


def _events(seed):
    rng = random.Random(seed)
    records = []
    for _ in range(235):
        y = rng.uniform(-207, 201)
        side = rng.choice([-1, 1])
        if rng.random() < 0.38:
            x = side * rng.uniform(3.8, 4.87)
            size = rng.uniform(0.06, 0.4)
            extent = size * rng.uniform(1.3, 4.0)
        else:
            x = side * rng.uniform(0.25, 4.5)
            size = rng.uniform(0.06, 0.38)
            extent = size * rng.uniform(0.9, 2.1)
        wet = rng.random() < 0.49
        records.append(
            (
                x,
                y,
                size,
                extent,
                wet,
                rng.uniform(0.68, 1) if wet else rng.uniform(0.19, 0.63),
            )
        )
    return records


def _marks(block, x, y, mid, events):
    for dx, dy, w, h, wet, alpha in events:
        cx = dx + float(np.interp(dy, mid[:, 1], mid[:, 0]))
        if dy + 2 * h < y[0] or dy - 2 * h > y[-1]:
            continue
        i, j = np.searchsorted(x, [cx - 2 * w, cx + 2 * w])
        a, b = np.searchsorted(y, [dy - 2 * h, dy + 2 * h])
        u = (x[None, i:j] - cx) / w
        v = (y[a:b, None] - dy) / h
        edge = (
            u * u
            + v * v
            + 0.31 * np.sin(6 * u + 3 * v)
            + 0.15 * np.cos(12 * v - 11 * u)
            + 0.12 * np.sin(21 * v + 18 * u)
        )
        mask = np.clip((1 - edge) * (4.3 if wet else 1.6), 0, 1)
        values = block[a:b, i:j, 1 if wet else 2]
        np.maximum(values, alpha * mask, out=values)


def strip(index, mid, events):
    """格子两端额外计算两米，邻接格在相同世界坐标上应产生相同的结果。"""
    x = LEFT + (np.arange(WIDTH * DENSITY) + 0.5) / DENSITY
    y = (
        BOTTOM
        + index * CELL
        - PAD
        + (np.arange((CELL + 2 * PAD) * DENSITY) + 0.5) / DENSITY
    )
    along = y[:, None]
    across = x[None, :] - np.interp(y, mid[:, 1], mid[:, 0])[:, None]
    grain = (
        0.85
        + 0.07 * np.sin(41 * across - 23 * along)
        + 0.08 * np.cos(19 * across + 11 * along)
    )
    edges = np.exp(-(((abs(across) - 4.73) / 0.30) ** 2))
    data = np.zeros((len(y), len(x), 3))
    ruts = data[:, :, 0]
    ruts[:] = edges * (0.31 + 0.15 * np.sin(along * 1.1)) * grain
    for offset in OFFSETS:
        center = (
            offset + 0.043 * np.sin(0.35 * along + offset) + 0.015 * np.sin(1.7 * along)
        )
        strength = (
            0.35 + 0.19 * np.sin(0.49 * along + offset) + 0.072 * np.cos(3 * along)
        )
        mark = np.exp(-(((across - center) / 0.092) ** 2)) + 0.4 * np.exp(
            -(((across - center) / 0.24) ** 2)
        )
        np.maximum(ruts, mark * strength * grain, out=ruts)
    _marks(data, x, y, mid, events)
    return (255 * np.clip(data, 0, 1)).astype("uint8")


def bake(folder, plan):
    """拼合无重叠中心区，读取时坐标使用全局米制，保持铺石和轮迹各自的真实尺寸。"""
    mid = np.array(next(r["points_m"] for r in plan["roads"] if r["id"] == "gate_road"))
    events = _events(plan["seed"])
    edge = PAD * DENSITY
    previous = None
    parts = []
    for i in range(COUNT):
        block = strip(i, mid, events)
        if previous is not None and not np.array_equal(previous, block[: 2 * edge]):
            raise ValueError(f"车辙跨格差异 {i}")
        previous = block[-2 * edge :]
        parts.append(block[edge:-edge])
    return _save(folder, NAME, np.concatenate(parts))
