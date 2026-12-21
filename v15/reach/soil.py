"""与地形网格无关的田界、裸土、双辙数据。按块取样，北方小块田边逐渐过渡到草地。"""

from struct import pack
from zlib import crc32, compressobj
import numpy as np
from . import relief

DENSITY = 2
WIDTH = 1024
HEIGHT = 3072
TILE_ROWS = 64
FILE = "T_ReedAndRut.png"


def fade(distance, edge, feather):
    a = np.clip((edge + feather - distance) / (2 * feather), 0, 1)
    return a * a * (3 - 2 * a)


def furrow(c, x, y):
    # 同步远征道中心，按实际径向距离取样而非在斜坡上投影道路条带。
    axis = np.arange(-HEIGHT // 2, HEIGHT // 2 + 1, dtype=float)
    outer = np.array([relief.south_x(i) for i in axis])
    distance = np.hypot(x, y - c.shape.center) - c.shape.far
    south = np.interp(distance, axis, outer)
    north = np.array([relief.north_x(c, max(c.north, yy)) for yy in y[:, 0]])[:, None]
    lane = x - np.where(y >= c.north, north, south)
    breaking = np.sin(y * 1.371 + x * 1.17) * 0.073 + np.sin(y * 0.31 - x * 0.66) * 0.15
    run = np.abs(lane + breaking)
    dry = np.sin(x * 0.57 + y * 0.26) * np.sin(y * 0.069) + 0.45 * np.sin(
        x * 1.9 + 0.86 * y
    )
    old = fade(run, 2.38 + 0.51 * dry, 1.82) * (0.41 + dry * 0.1)
    kept = fade(run, 4.17 + 0.22 * dry, 0.85) * 0.92
    return np.where(y >= c.north, kept, old), fade(
        np.abs(run - 1.18), 0.27 + 0.048 * dry, 0.18
    )


def tilled(x, y):
    u = x - relief.FARM[0]
    v = y - relief.FARM[1]
    shift = np.sin(u * 0.31 + v * 0.17) * 0.67 + np.sin(v * 0.65 - u * 1.91) * 0.21
    yard = fade(np.maximum(abs(u) - 28, abs(v) - 24) + shift, 0, 5)
    crop = fade(np.maximum(abs(u + 15) - 16, abs(v - 43) - 16) + shift, 0, 1.4)
    x1 = u + np.sin(v * 0.044) * 3.8
    y1 = v + np.sin(u * 0.043) * 2.1
    for px, py, w, h in [
        (-75, 19, 28, 55),
        (-108, 111, 57, 21),
        (-37, 105, 11, 27),
        (40, 94, 45, 16),
        (46, 150, 33, 25),
    ]:
        row = fade(
            np.maximum(abs(x1 - px) - w, abs(y1 - py) - h) + 0.57 * shift, 0, 2.85
        )
        crop = np.maximum(crop, row * 0.76)
    return yard, crop


def mask(c, x, y):
    path, wheels = furrow(c, x, y)
    yard, crop = tilled(x, y)
    if np.any((y < c.north) & ((yard > 0) | (crop > 0))):
        raise ValueError("耕种遮罩越过主墙")
    return np.stack((np.maximum(path, yard * 0.87), crop, wheels), axis=-1)


def chunk(key, data):
    return pack(">I", len(data)) + key + data + pack(">I", crc32(key + data))


def bake(folder, c):
    w, h = WIDTH * DENSITY, HEIGHT * DENSITY
    x = ((np.arange(w) + 0.5) / DENSITY - WIDTH * 0.5)[None, :]
    compressor = compressobj(4)
    target = folder / FILE
    with target.open("wb") as fp:
        fp.write(b"\x89PNG\r\n\x1a\n")
        fp.write(chunk(b"IHDR", pack(">IIBBBBB", w, h, 8, 2, 0, 0, 0)))
        for j in range(0, h, TILE_ROWS):
            y = (HEIGHT * 0.5 - (np.arange(j, j + TILE_ROWS) + 0.5) / DENSITY)[:, None]
            data = (mask(c, x, y) * 255 + 0.5).astype("uint8").reshape((TILE_ROWS, -1))
            rows = np.pad(data, ((0, 0), (1, 0)), constant_values=0)
            packed = compressor.compress(rows.tobytes())
            if packed:
                fp.write(chunk(b"IDAT", packed))
        fp.write(chunk(b"IDAT", compressor.flush()))
        fp.write(chunk(b"IEND", b""))
    return target


def tint(palette, folder, c):
    import bpy
    from .patina import node, noise, ramp, mix

    material = palette["sward"]
    tree = material.node_tree
    shader = next(n for n in tree.nodes if n.type == "BSDF_PRINCIPLED")
    point = node(tree, "NewGeometry", -1700, -1600).outputs["Position"]
    mapping = node(tree, "Mapping", -1450, -1600)
    mapping.inputs["Scale"].default_value = (1 / WIDTH, 1 / HEIGHT, 1)
    mapping.inputs["Location"].default_value = (0.5, 0.5, 0)
    tree.links.new(point, mapping.inputs["Vector"])
    sample = node(tree, "TexImage", -1170, -1650)
    sample.image = bpy.data.images.load(str(bake(folder, c)))
    sample.image.colorspace_settings.name = "Non-Color"
    sample.extension = "CLIP"
    tree.links.new(mapping.outputs[0], sample.inputs[0])
    fields = node(tree, "SeparateXYZ", -860, -1700)
    tree.links.new(sample.outputs[0], fields.inputs[0])
    broad = noise(tree, point, (0.012, 0.016, 0.052), (-1510, -930), 6)
    meadow = ramp(
        tree,
        broad,
        [
            (0.246, (0.034, 0.068, 0.021)),
            (0.72, (0.344, 0.312, 0.09)),
            (0.503, (0.114, 0.185, 0.042)),
        ],
        -985,
        -930,
    )
    mid = noise(tree, point, (0.19, 0.21, 0.27), (-1510, -1240), 5)
    var = ramp(
        tree,
        mid,
        [(0.279, (0.46, 0.56, 0.28)), (0.737, (1.51, 1.31, 1.09))],
        -975,
        -1220,
    )
    base = mix(tree, fields.outputs[1], meadow, (0.413, 0.308, 0.077, 1), (-612, -920))
    lane = mix(tree, fields.outputs[0], base, (0.325, 0.222, 0.114, 1), (-392, -990))
    marks = mix(tree, fields.outputs[2], lane, (0.118, 0.076, 0.033, 1), (-175, -994))
    matte = mix(tree, 0.69, marks, var, (20, -1140), "MULTIPLY")
    grit = noise(tree, point, (2.3, 2.3, 3.9), (-405, -1540), 3)
    pebbles = ramp(
        tree, grit, [(0.33, (0.33, 0.34, 0.228)), (0.65, (1.8, 1.72, 1.36))], 25, -1550
    )
    tree.links.new(
        mix(tree, 0.43, matte, pebbles, (330, -1235), "MULTIPLY"),
        shader.inputs["Base Color"],
    )
    for key in ("ridge", "ride", "track"):
        palette[key] = material
