"""按开间安放街边陈设。店铺局部 Y 正向为临街面，门的开间始终留空。"""

from functools import lru_cache
from math import cos, sin, pi
from aotgen.core.geometry import Mesh, seeded
from aotgen.props.catalog import make
from aotgen.layout.street_height import PAVE_Z, BASE

DYES = ("teal", "crimson", "ochre")
TRADES = (
    ("apples", "pears"),
    ("bread", "cheese"),
    ("carrots", "pumpkins"),
    ("bottles", "pots"),
    ("herbs", "cheese"),
    ("pears", "apples"),
)


@lru_cache(maxsize=128)
def _asset(key, variant, lod, seed):
    return make(key, variant, lod, seed)


def _drop(m, key, x, y, z, angle=0, variant="A", tint=None):
    a = _asset(key, variant, m.lod, m.seed % 2 + 845)
    c, s = cos(angle), sin(angle)
    start = len(m.verts)
    m.verts.extend((x + u * c - v * s, y + u * s + v * c, z + w) for u, v, w in a.verts)
    m.faces.extend(tuple(start + i for i in face) for face in a.faces)
    m.keys.extend(tint if tint and k in {"sky", "fabric"} else k for k in a.keys)
    m.uv.extend(a.uv)


def _pin(m, a, b, w, material="brass"):
    m.beam(material, a, b, w, bevel=0)


def _badge(m, lot, trade):
    # 明细档招牌基底由建筑生成器创建；仅加补双面的黄铜图章，不重复叠牌。
    x = (lot["frontage_m"] - 0.61) / 2
    rounded = lot["design"]["round"]
    offset = 0.061 if rounded else 0.0565
    h = 2.327 if rounded else 2.321
    if m.lod:
        _pin(m, (x, 0.04, 2.81), (x, 1.07, 2.81), 0.056, "iron")
        _pin(m, (x, 0.08, 3.17), (x, 0.58, 2.81), 0.039, "iron")
        for u in (0.41, 0.88):
            _pin(m, (x, u, 2.81), (x, u, 2.52), 0.032, "iron")
        if rounded:
            m.cyl("sign", (x - offset, 0.65, h), (x + offset, 0.65, h), 0.317, 12)
        else:
            m.box("sign", (x, 0.65, h), (0.113, 0.723, 0.49))
    for side in (-1, 1):
        outer = x + side * (offset + 0.009)

        def glyph(u, v):
            return outer, 0.65 + u, h + v

        if trade % 3 == 0:
            # 麦穗。
            _pin(m, glyph(0, -0.171), glyph(0, 0.164), 0.019)
            for i in range(3):
                for sign in (-1, 1):
                    _pin(
                        m,
                        glyph(0, -0.078 + i * 0.064),
                        glyph(0.081 * sign, -0.004 + i * 0.064),
                        0.028,
                    )
        elif trade % 3 == 1:
            # 钥匙。
            ring = [
                glyph(0.064 * cos(i * pi / 5), 0.107 + 0.064 * sin(i * pi / 5))
                for i in range(11)
            ]
            for a, b in zip(ring, ring[1:]):
                _pin(m, a, b, 0.021)
            _pin(m, glyph(0, 0.045), glyph(0, -0.17), 0.024)
            for v in (-0.144, -0.089):
                _pin(m, glyph(0, v), glyph(0.078, v), 0.029)
        else:
            # 北辰花。
            for i in range(8):
                angle = pi * i / 4
                r = 0.18 if i % 2 == 0 else 0.114
                _pin(m, glyph(0, 0), glyph(r * cos(angle), r * sin(angle)), 0.024)
        if not m.lod and rounded:
            rim = [
                glyph(0.28 * cos(i * pi / 12), 0.28 * sin(i * pi / 12))
                for i in range(25)
            ]
            for a, b in zip(rim, rim[1:]):
                _pin(m, a, b, 0.012)


def _counter(m, x, trade):
    _drop(m, "counter", x, 0.794, PAVE_Z, variant="B")
    for offset, key in zip((-0.356, 0.356), TRADES[trade]):
        _drop(m, key, x + offset, 0.778, PAVE_Z + 0.849, m.rng.uniform(-0.06, 0.06))


def _windows(m, lot, xs, trade):
    style = lot["design"]
    depth = style["extension"]
    h = style["levels"][0]
    options = [i for i in range(len(xs)) if not (style["blind"] and i == 1)]
    m.rng.shuffle(options)
    for index in options[: m.rng.choice((0, 1, 1, 2))]:
        _drop(
            m,
            "flower_box",
            xs[index],
            depth + 0.155,
            h + 0.846,
            variant=m.rng.choice(("A", "B")),
        )
    if trade % 2 == 0 or lot["end_left"]:
        # 旗杆朝街心挑出，紧挨上层边柱，避开一层雨篷。
        mount = xs[0] - (lot["frontage_m"] / len(xs)) * 0.43
        _drop(
            m,
            "flag",
            mount,
            depth + 0.562,
            h + 0.57,
            pi / 2,
            m.rng.choice(("A", "B")),
            DYES[trade % 3],
        )


def _front(m, lot):
    w = lot["frontage_m"]
    design = lot["design"]
    count = design["bays"]
    entry = design["entry"]
    xs = [w * ((i + 0.5) / count - 0.5) for i in range(count)]
    choices = [x for i, x in enumerate(xs) if i != entry]
    m.rng.shuffle(choices)
    trade = m.rng.randrange(len(TRADES))
    store = lot["archetype"] == "shop_house"
    if store:
        _badge(m, lot, trade)
    if m.rng.random() < 0.88:
        jamb = xs[entry] + (0.81 if entry != count - 1 else -0.81)
        _drop(m, "lantern", jamb, 0.283, 2.16, variant=m.rng.choice(("A", "B")))
    _windows(m, lot, xs, trade)
    if store and m.rng.random() < 0.69:
        _counter(m, choices.pop(), trade)
    else:
        _drop(
            m,
            m.rng.choice(("barrel", "crate", "sacks", "bench")),
            choices.pop(),
            0.834,
            PAVE_Z,
        )
    if choices and m.rng.random() < 0.85:
        obj = m.rng.choice(
            ("planter", "planter", "bucket", "barrel", "wheat", "basket")
        )
        _drop(
            m,
            obj,
            choices.pop(),
            0.692,
            PAVE_Z,
            m.rng.uniform(-0.35, 0.35),
            m.rng.choice(("A", "B")),
        )
    if choices and m.rng.random() < 0.54:
        _drop(m, "planter", choices.pop(), 0.711, PAVE_Z, variant="B")
    if lot["end_left"] and entry != 0 and not m.lod:
        _drop(m, "vine", -w / 2 + 0.68, 0.206, 0.071)


def _shop(lot, lod, seed):
    m = Mesh(seeded(seed, "Front_" + lot.get("stable_id", lot["building_id"])), lod)
    _front(m, lot)
    x, y, _ = lot["front_center_m"]
    nx, ny = lot["street_normal_xy"]
    m.verts = [(x + ny * u + nx * v, y - nx * u + ny * v, z) for u, v, z in m.verts]
    return m


def _stabling(axis, lod, seed):
    # 南门前运货空地，货车、饮水槽和市摊位于支路及后院以外的原预留轮廓中。
    ground = BASE - 0.006
    m = Mesh(seeded(seed, "Gate_Yard"), lod)
    y = axis.south + 34
    _drop(m, "wagon", -8.32, y, ground, -0.169)
    _drop(m, "barrel_stack", -7.59, y + 3.39, ground, 0.11)
    _drop(m, "crate", -8.96, y + 3.81, ground, -0.21)
    _drop(m, "trough", -7.49, y - 4.55, ground, -pi / 2)
    _drop(m, "handcart", 8.68, y + 6.7, ground, 0.33, "B")
    _drop(m, "sacks", 7.76, y + 5.18, ground)
    _drop(m, "stall", 8.36, y + 1.29, ground, pi / 2, "A", "crimson")
    _drop(m, "stall", 9.21, y - 2.73, ground, pi / 2 - 0.13, "B", "teal")
    _drop(m, "barrel", 7.68, y - 0.63, ground)
    _drop(m, "board", 7.71, y + 12.19, ground, pi / 2 + 0.09)
    _drop(m, "bench", -7.82, y + 10.18, ground, -pi / 2 + 0.04)
    _drop(m, "water_tub", -8.28, y + 12.69, ground, -pi / 2)
    return m


def _gate_posts(axis, lod, seed):
    m = Mesh(seeded(seed, "Gate_Lanterns"), lod)
    for pole_y in (axis.north - 14.6, axis.south + 12.33, axis.south + 48.15):
        for s in (-1, 1):
            x = s * 5.511
            z = 3.495
            m.box("curb", (x, pole_y, 0.248), (0.37, 0.37, 0.469), 0.018)
            m.box("stone", (x, pole_y, 0.511), (0.407, 0.401, 0.102), 0.012)
            m.box("wood", (x, pole_y, 2.007), (0.185, 0.185, 3.003), 0.014)
            for level in (0.652, 1.07, z - 0.065, z - 0.369):
                m.box("iron", (x, pole_y, level), (0.207, 0.207, 0.065), 0.002)
            m.box("iron", (x, pole_y, z + 0.035), (0.237, 0.237, 0.096), 0.006)
            m.cyl("brass", (x, pole_y, z + 0.08), (x, pole_y, z + 0.25), 0.118, 8, 0)
            _drop(m, "lantern", x - s * 0.318, pole_y, z - 0.757, s * pi / 2, "B")
    return m


def dressing(axis, plan, lod, seed):
    """沿扩建段加商号、货摊与车具，既有样板范围由 M4 原陈设独立负责。"""
    for lot in plan["lots"]:
        if lot["grade"] == "main" and lot["front_center_m"][1] < axis.old[0]:
            yield "AV_Shop_" + lot["building_id"], _shop(lot, lod, seed)
    yield "AV_Stabling", _stabling(axis, lod, seed)
    yield "AV_GateLight", _gate_posts(axis, lod, seed)
