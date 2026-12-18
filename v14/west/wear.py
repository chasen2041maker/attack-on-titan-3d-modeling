"""在城区真实路网下烘焙车辙、积水和路肩泥痕。每段只计算自身包围盒并额外采样两米。"""

import math
import numpy as np
from aotgen.materials.life import _save
from aotgen.core.geometry import seeded
from .roads import HERO_STREETS, layout

NAME = "T_WestRuts"
ORIGIN = (-390, -190)
SPAN = (450, 400)
SCALE = 9
PAD = 2


def _samples(origin, count):
    return origin + (np.arange(count * SCALE) + 0.5) / SCALE


def _segment(tiles, x, y, road, a, b, rng, progress):
    half = road["width_m"] / 2
    radius = half + PAD
    i, j = np.searchsorted(x, (min(a[0], b[0]) - radius, max(a[0], b[0]) + radius))
    k, row_end = np.searchsorted(
        y, (min(a[1], b[1]) - radius, max(a[1], b[1]) + radius)
    )
    if i >= j or k >= row_end:
        return
    u = x[None, i:j] - a[0]
    v = y[k:row_end, None] - a[1]
    length = math.dist(a, b)
    dx, dy = (b[0] - a[0]) / length, (b[1] - a[1]) / length
    t = u * dx + v * dy
    n = v * dx - u * dy
    edge = np.clip((half - abs(n)) * 6, 0, 1) * np.clip(
        1.0 - abs(t - np.clip(t, 0, length)), 0, 1
    )
    s = t + progress
    wav = n - 0.085 * np.sin(s * 0.38) - 0.032 * np.cos(0.91 * s + n)
    dust = 0.28 + 0.075 * np.sin(17 * n + 13 * t) + 0.085 * np.cos(s * 0.73 + n)
    ruts = np.exp(-(((abs(wav) - 0.73) / 0.108) ** 2)) * (
        0.41 + 0.18 * np.sin(s * 0.72) + dust
    )
    mud = dust * (np.maximum(0, abs(n) / half) ** 3 + 0.12)
    puddles = np.zeros_like(n)
    for _ in range(max(1, round(length / 4))):
        sign = rng.choice((-1, 1))
        center = sign * rng.uniform(0.38, 0.9) * half
        width = rng.uniform(0.13, 0.42)
        a1 = (n - center) / width
        a2 = (t - rng.uniform(0, length)) / (width * rng.uniform(1.4, 3.8))
        rim = (
            1
            - a1 * a1
            - a2 * a2
            + 0.24 * np.sin(11 * n + 14 * t)
            + 0.15 * np.sin(27 * n - 9 * t)
        )
        alpha = np.clip(3 * rim, 0, 1)
        if rng.random() < 0.44:
            puddles = np.maximum(puddles, alpha * rng.uniform(0.55, 1))
        else:
            mud = np.maximum(mud, alpha * rng.uniform(0.35, 0.7))
    for slot, layer in enumerate((ruts, puddles, mud)):
        dst = tiles[k:row_end, i:j, slot]
        np.maximum(dst, np.clip(layer * edge * 255, 0, 255).astype(np.uint8), out=dst)


def bake(folder, plan):
    """按每条路自己的固定种子生成遮罩。中心投影不依赖单元局部坐标。"""
    x, y = (_samples(p, size) for p, size in zip(ORIGIN, SPAN))
    data = np.zeros((len(y), len(x), 3), dtype=np.uint8)
    for road in layout(plan):
        if road["id"] not in HERO_STREETS:
            continue
        rng = np.random.default_rng(seeded(plan["seed"], road["id"]))
        points = road["points_m"]
        progress = 0
        for a, b in zip(points, points[1:]):
            _segment(data, x, y, road, a, b, rng, progress)
            progress += math.dist(a, b)
    if not all(data.max(axis=(0, 1)) > 0):
        raise ValueError("道路遮罩通道为空")
    return _save(folder, NAME, data)


def install(palette, folder, walk):
    if walk:
        return
    import bpy

    mat = palette["av_cobble"].copy()
    mat.name = "West_Cobble"
    node = next(
        n
        for n in mat.node_tree.nodes
        if n.type == "TEX_IMAGE" and n.image.name.startswith("T_AvenueTracks")
    )
    node.image = bpy.data.images.load(str(folder / (NAME + ".png")))
    node.image.colorspace_settings.name = "Non-Color"
    mapping = node.inputs[0].links[0].from_node
    mapping.inputs["Scale"].default_value = (1 / SPAN[0], 1 / SPAN[1], 1)
    mapping.inputs["Location"].default_value = (
        -ORIGIN[0] / SPAN[0],
        -ORIGIN[1] / SPAN[1],
        0,
    )
    palette["west_cobble"] = mat
