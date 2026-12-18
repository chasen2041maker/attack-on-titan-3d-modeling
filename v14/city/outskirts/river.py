"""仅限北闸以外的河湾接口。保留既有水面、堤岸、林木和南面的所有用地。"""

from math import sin, cos
from aotgen.core.geometry import Mesh, seeded
from aotgen.layout.waterfront_height import WATER_Z
from quay.river.channel import Channel, TAIL_DEPTH, level, SAMPLES
from quay.river.outflow import _point, _section, _blend

MARGIN = 70
END = TAIL_DEPTH + 432
JOIN_STEPS = 138
STRIDE = 6
BANK = (0, 0.17, 1.3, 2.4, 3.76, 5.8, 8.92, 13, 19, 28, 38, 51, MARGIN)
ROWS = [TAIL_DEPTH * i / JOIN_STEPS for i in range(0, JOIN_STEPS + 1, STRIDE)] + [
    TAIL_DEPTH + 8 * i for i in range(1, 55)
]


def trim(key, model, spec):
    """只在 08 精模生成时替换北底板和旧远岸。输入为刚创建的独立模型，结构变化会报错。"""
    channel = Channel.load(spec)
    if model.lod != 0 or key not in {"SM_Site", "SM_Tailbanks"}:
        raise ValueError("只支持离线北岸远景接缝")
    cutoff = channel.north + TAIL_DEPTH

    def outer(p):
        x, y, _ = p
        _, lo, hi = _section(channel, y - channel.north)
        return x <= lo - MARGIN + 1e-6 or x >= hi + MARGIN - 1e-6

    drops = set()
    for i, face in enumerate(model.faces):
        pts = [model.verts[j] for j in face]
        if min(p[1] for p in pts) >= cutoff - 1e-6:
            drops.add(i)
        elif key == "SM_Tailbanks" and all(map(outer, pts)):
            drops.add(i)
    expected = 1 if key == "SM_Site" else 1 + JOIN_STEPS * 2 * 2 * 3
    if len(drops) != expected:
        raise ValueError(("原河岸排布有变", key, len(drops), expected))
    for attr in (model.faces, model.uv, model.keys):
        attr[:] = [row for i, row in enumerate(attr) if i not in drops]
    kept = sorted({k for face in model.faces for k in face})
    remap = {key: i for i, key in enumerate(kept)}
    model.verts = [model.verts[j] for j in kept]
    model.faces = [tuple(remap[k] for k in face) for face in model.faces]


def bend(c, t):
    y, left, right = _section(c, min(t, TAIL_DEPTH))
    h = t - TAIL_DEPTH
    drift = (
        59 * _blend(0, 106, h) - 113 * _blend(91, 227, h) + 142 * _blend(213, 359, h)
    )
    flow = _blend(0, 78, h) * (2.85 * sin(0.037 * h) + 1.38 * cos(0.097 * h))
    return c.north + t, left + drift - flow, right + drift + flow


def shore(c, t, s, d=MARGIN):
    if t <= TAIL_DEPTH:
        return _point(c, s, t, d)
    _, left, right = bend(c, t)
    x = (left if s < 0 else right) + s * d
    u = t - TAIL_DEPTH
    ripple = sin(0.035 * x + 0.054 * t) + 0.66 * cos(0.061 * x - 0.014 * t)
    wet = WATER_Z - 0.68 + _blend(0, 0.17, d) * 0.831
    z = (
        wet
        + _blend(0.86, 9, d) * (1.677 + 0.446 * ripple)
        + _blend(5.8, 30, d) * (5.21 + 2.57 * ripple)
    )
    previous = _point(c, s, TAIL_DEPTH, d)[2]
    return x, c.north + t, previous + (z - previous) * _blend(0, 52, u)


def continuation(c, seed):
    """按北端原排的全部 49 个水面点、13 对地貌点接续。"""
    m = Mesh(seeded(seed, "BD_Reach"), 2)
    rows = [t for t in ROWS if t >= TAIL_DEPTH]
    n = SAMPLES[0]
    old, banks = [], []
    for t in rows:
        y, left, right = bend(c, t)
        edge = []
        for j in range(n + 1):
            x = right if j == n else left + (right - left) * j / n
            edge.append((x, y, level(x, y)))
        slopes = [[shore(c, t, s, d) for d in BANK] for s in (-1, 1)]
        if t > TAIL_DEPTH:
            for i in range(n):
                m.poly(
                    "water",
                    [old[i], old[i + 1], edge[i + 1], edge[i]],
                    [(0, 1, 2), (0, 2, 3)],
                )
            for side, (a, b) in enumerate(zip(banks, slopes, strict=True)):
                for j in range(len(BANK) - 1):
                    pts = [a[j], a[j + 1], b[j + 1], b[j]]
                    key = "damp" if j < 2 else "hollow" if j < 6 else "lea"
                    m.poly(key, pts if side else pts[::-1], [(0, 1, 2), (0, 2, 3)])
            m.poly(
                "damp",
                [banks[0][0], banks[1][0], slopes[1][0], slopes[0][0]],
                [(0, 1, 2), (0, 2, 3)],
            )
        old = edge
        banks = slopes
    return m
