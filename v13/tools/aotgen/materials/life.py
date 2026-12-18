"""街面使用痕迹与灶烟的可重复烘焙。RGB 分别存车辙、积水和泥渍。"""

from hashlib import sha256
import math
import random
import struct
import zlib

import numpy as np

from .groups import Graph
from .palette import Finish
from ..core.assembly import dump

SIZE = 4096
SMOKE = 768
TRACKS = "T_LaneTracks"
PLUME = "T_Cookhouse"
PALETTE = {
    "bread": Finish(
        "M_Food", "麦面包", "Plaster", "d4984c", 0.72, 0.65, 0.38, 0.17, 2.5
    ),
    "ceramic": Finish(
        "M_Ceramic", "蓟蓝陶器", "Stone", "56818a", 0.29, 0.41, 0.12, 0.18, 1.9
    ),
    "flower": Finish(
        "M_Leaf", "天竺葵", "Plaster", "bd4540", 0.73, 0.45, 0.19, 0.1, 2.2
    ),
    "brass": Finish(
        "M_Metal", "旧黄铜", "Stone", "b88645", 0.36, 0.57, 0.22, 0.43, 1.7, 0.68
    ),
    "leaf2": Finish("M_Leaf", "嫩叶", "Plaster", "9caa44", 0.78, 0.67, 0.3, 0.21, 2.6),
    "apple": Finish("M_Food", "秋果", "Stone", "ad4025", 0.42, 0.45, 0.23, 0.18, 2.35),
    "amber": Finish(
        "M_Ceramic", "琥珀釉", "Stone", "df9231", 0.34, 0.48, 0.21, 0.16, 2.1
    ),
    "sky": Finish(
        "M_Fabric", "靛蓝布", "Linen", "3e617e", 0.82, 0.56, 0.52, 0.35, 1.35
    ),
    "linen2": Finish(
        "M_Fabric", "青绿布", "Linen", "43746a", 0.75, 0.57, 0.67, 0.32, 1.3
    ),
    "chalk2": Finish(
        "M_Fabric", "羊皮纸", "Linen", "e0c48e", 0.81, 0.61, 0.39, 0.22, 1.6
    ),
    "smoke": Finish(
        "M_Fabric", "木柴炊烟", "Plaster", "e4d9ca", 0.91, 0.26, 0.05, 0.14, 1.1
    ),
    "oakleaf": Finish(
        "M_Leaf", "深橄榄叶", "Plaster", "38531b", 0.74, 0.85, 0.36, 0.14, 2.2
    ),
    "oaklight": Finish(
        "M_Leaf", "向阳叶", "Plaster", "648623", 0.7, 0.85, 0.37, 0.14, 2.1
    ),
    "oakshade": Finish(
        "M_Leaf", "林下叶", "Plaster", "213e1f", 0.77, 0.65, 0.42, 0.12, 2.1
    ),
}


def _chunk(kind, data):
    return (
        struct.pack(">I", len(data))
        + kind
        + data
        + struct.pack(">I", zlib.crc32(kind + data))
    )


def _save(folder, name, values):
    # 世界坐标与 UV 均向上。PNG 顶行先写，遮罩无色彩变换。
    h, w, _ = values.shape
    stream = b"".join(b"\0" + r.tobytes() for r in values[::-1])
    file = name + ".png"
    blob = (
        b"\x89PNG\r\n\x1a\n"
        + _chunk(b"IHDR", struct.pack(">IIBBBBB", w, h, 8, 2, 0, 0, 0))
        + _chunk(b"IDAT", zlib.compress(stream, 6))
        + _chunk(b"IEND", b"")
    )
    (folder / file).write_bytes(blob)
    return dict(
        id=name,
        file=file,
        space="Non-Color",
        dimensions_px=[w, h],
        reference="v13/tools/aotgen/materials/life.py",
        license="Project original",
        sha256=sha256(blob).hexdigest(),
    )


def _street_mask(spec, rng):
    low, high = spec["sample_block"]["bounds_m"]
    scale = SIZE / (high[0] - low[0])
    data = np.zeros((SIZE, SIZE, 3), np.uint8)

    def mark(x, y, a, b, theta, layer, gain, jag):
        radius = math.ceil(scale * max(a, b) * 1.28)
        cx, cy = (x - low[0]) * scale, (y - low[1]) * scale
        i, j = round(cx), round(cy)
        left, bottom = max(0, i - radius), max(0, j - radius)
        dst = data[
            bottom : min(SIZE, j + radius + 1), left : min(SIZE, i + radius + 1), layer
        ]
        if not dst.size:
            return
        xx = (np.arange(dst.shape[1]) + left + 0.5 - cx) / scale
        yy = (np.arange(dst.shape[0])[:, None] + bottom + 0.5 - cy) / scale
        s, c = math.sin(theta), math.cos(theta)
        u = (xx * c + yy * s) / a
        v = (yy * c - xx * s) / b
        dist = u * u + v * v
        if jag:
            dist += jag * (
                0.39 * np.sin(7 * u + 5 * v)
                + 0.28 * np.sin(16 * v - 15 * u)
                + 0.22 * np.cos(29 * v + 13 * u)
                + 0.13 * np.sin(67 * v)
            )
        val = np.clip((1 - dist) * (5.2 if layer == 1 else 1.38), 0, 1) * gain
        np.maximum(dst, val.astype("u1"), out=dst)

    def trail(x, y, angle, t, span, phase):
        s, c = math.sin(angle), math.cos(angle)
        for side in (-1, 1):
            w = span + side * 0.715
            mark(
                x - w * s,
                y + w * c,
                0.61,
                0.075,
                angle,
                0,
                105 + 68 * math.sin(t * 0.5 + phase),
                0,
            )
            mark(x - w * s, y + w * c, 0.66, 0.181, angle, 0, 69, 0.45)
        if rng.random() < 0.06:
            for _ in range(9):
                mark(
                    x + s * span + rng.gauss(0, 0.14),
                    y - c * span + rng.gauss(0, 0.18),
                    rng.uniform(0.06, 0.14),
                    rng.uniform(0.04, 0.09),
                    angle,
                    2,
                    rng.uniform(108, 213),
                    0.66,
                )
        if rng.random() < 0.065:
            offset = rng.choice((-1, 1)) * rng.uniform(0.2, 1.7)
            mark(
                x + offset * s,
                y - offset * c,
                rng.uniform(0.52, 1.5),
                rng.uniform(0.16, 0.52),
                angle,
                1,
                246,
                0.47,
            )

    for road in spec["streets"]["roads"]:
        width = road["width_m"]
        points = road["points_m"]
        for start, end in zip(points, points[1:]):
            angle = math.atan2(end[1] - start[1], end[0] - start[0])
            c, s = math.cos(angle), math.sin(angle)
            for k in range(int(math.dist(start, end) * 2)):
                t = k * 0.5
                x, y = start[0] + c * t, start[1] + s * t
                if width >= 3.9:
                    for q in (-1, 1) if width >= 8 else (0,):
                        trail(
                            x,
                            y,
                            angle,
                            t,
                            q * 1.81
                            + 0.22 * math.sin(t * 0.21 + q)
                            + rng.uniform(-0.027, 0.027),
                            q,
                        )
                off = rng.choice((-1, 1)) * (width * 0.5 - rng.uniform(0.07, 0.53))
                mark(
                    x + s * off,
                    y - c * off,
                    rng.uniform(0.25, 1.9),
                    rng.uniform(0.08, 0.58),
                    angle,
                    0,
                    rng.uniform(52, 144),
                    0.52,
                )
                if rng.random() < 0.14:
                    mark(
                        x + s * off,
                        y - c * off,
                        rng.uniform(0.2, 1.2),
                        rng.uniform(0.11, 0.39),
                        angle,
                        1,
                        rng.uniform(175, 251),
                        0.49,
                    )
    for a, b in [(-2.8, -9.15), (1.37, -4.76), (38.8, 55.3), (59, 97.4)]:
        mark(a, b, 1.34, 0.42, 1.36, 1, 252, 0.66)
    return data


def _smoke(rng):
    n = SMOKE
    y, x = np.mgrid[0:n, 0:n].astype("f") / n
    cloud = np.zeros_like(x)
    for k in range(6):
        f = 4 * 2**k
        for _ in range(6):
            a = rng.uniform(-math.pi, math.pi)
            p = math.pi * f * (x * math.cos(a) + y * math.sin(a))
            cloud += np.sin(p + rng.uniform(0, 6.28)) * (0.12 * 0.68**k)
    cx = 0.24 + 0.49 * y**1.18 + 0.038 * np.sin(y * 14) + 0.16 * y * cloud
    w = 0.012 + 0.18 * y**0.83
    haze = (
        np.exp(-(((x - cx) / w) ** 2))
        * np.clip(0.51 + cloud, 0.11, 0.92)
        * (1 - y) ** 1.78
    )
    alpha = (np.clip(haze * 1.28, 0, 1) * 255).astype("u1")
    return np.stack((alpha, alpha[:, ::-1], np.roll(alpha, 13, axis=0)), axis=2)


def maps(folder, spec, seed):
    """只用规格和局部随机流生成两张贴图，失败时由文件系统抛错。"""
    rows = [
        _save(folder, TRACKS, _street_mask(spec, random.Random(seed + 925))),
        _save(folder, PLUME, _smoke(random.Random(seed + 209))),
    ]
    dump(folder / "life_maps.json", dict(schema_version=1, textures=rows))
    return {r["id"]: r for r in rows}


def _marks(g, shader, load, spec):
    low, high = spec["sample_block"]["bounds_m"]
    pos = g.node("NewGeometry", (-2100, -2100)).outputs["Position"]
    align = g.node("Mapping", (-1860, -2100))
    g.feed(align, 0, pos)
    g.feed(align, "Scale", (*(1 / (b - a) for a, b in zip(low, high)), 1))
    g.feed(align, "Location", (*(-a / (b - a) for a, b in zip(low, high)), 0))
    mask = load(TRACKS)(align.outputs[0], (-1550, -2140))
    mask.node.extension = "CLIP"
    rut, pool, dirt = g.split((-1250, -2150), mask)

    def original(name):
        return shader.inputs[name].links[0].from_socket

    tone = g.mix(
        (1090, -1890),
        "MULTIPLY",
        rut,
        original("Base Color"),
        (0.32, 0.26, 0.20, 1),
        "车辙",
    )
    tone = g.mix((1310, -1890), "MIX", dirt, tone, (0.052, 0.029, 0.014, 1), "泥与粪痕")
    tone = g.mix(
        (1510, -1890), "MULTIPLY", pool, tone, (0.19, 0.25, 0.32, 1), "积水湿边"
    )
    gloss = g.math(
        "MULTIPLY_ADD", (1160, -2200), rut, -0.25, original("Roughness"), clamp=True
    )
    wet = g.math("SUBTRACT", (1370, -2300), 1, pool)
    gloss = g.math("MULTIPLY_ADD", (1540, -2200), wet, gloss, 0.032, clamp=True)
    n = g.mix((1560, -2490), "MIX", pool, original("Normal"), (0, 0, 1, 1), "水洼镜面")
    g.feed(shader, "Base Color", tone)
    g.feed(shader, "Roughness", gloss)
    g.feed(shader, "Normal", n)
    g.feed(shader, "Coat Weight", pool)
    g.feed(shader, "Coat Roughness", 0.058)
    g.feed(shader, "Coat Normal", n)


def decorate(mat, key, folder, index, spec, enhanced):
    """叠加烘焙遮罩，不改变基础贴图通路。烟片在两个引擎都保留轮廓。"""
    from .street import _read

    if key != "smoke" and (not enhanced or key not in {"paving", "cobble", "dirt"}):
        return
    g = Graph(mat.node_tree)
    shader = next(n for n in g.tree.nodes if n.type == "BSDF_PRINCIPLED")
    load = _read(g, folder, index)
    if key == "smoke":
        uv = g.node("UVMap", (-2080, -1970))
        uv.uv_map = "UV_Plume"
        im = load(PLUME)(uv.outputs[0], (-1750, -1970))
        im.node.extension = "CLIP"
        alpha = g.split((-1420, -1970), im)[0]
        g.feed(shader, "Alpha", alpha)
        g.feed(shader, "Emission Color", (0.47, 0.43, 0.35, 1))
        g.feed(shader, "Emission Strength", 0.34)
    else:
        _marks(g, shader, load, spec)
