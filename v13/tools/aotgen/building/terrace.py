"""店住楼、作坊、仓库和会馆。按地块刚体摆放，后院也用同一原点。"""

import math
import hashlib
import json
import random

from aotgen.building.fronts import StudyMesh, trim_floor, ground, upper, window


def profile(lot):
    rng = random.Random(lot["seed"])
    w = lot["frontage_m"]
    public = lot["archetype"] == "guild_hall"
    store = lot["archetype"] == "warehouse"
    n = max(2, round(w / (2.76 if store else 2.34)))
    gable = public or rng.random() < (0.62 if lot["grade"] == "main" else 0.45)
    height = rng.choice((3.25, 3.5))
    levels = [height] + [
        rng.choice((2.825, 3.0, 3.125)) for _ in range(lot["floors"] - 1)
    ]
    return dict(
        bays=n,
        pitch=rng.choice([50, 51, 53, 54, 55]),
        gable=gable,
        hip=rng.random() < 0.38,
        entry=rng.randrange(n),
        style=rng.randrange(4),
        pattern=rng.randrange(4),
        blind=rng.random() < 0.21 and n > 2,
        round=rng.random() < 0.65,
        awning=lot["grade"] != "alley" and rng.random() < 0.53,
        levels=levels,
        extension=0.30 if lot["grade"] == "alley" else rng.choice([0.30, 0.34, 0.375]),
        shade=rng.choice(["plaster", "chalk", "cream"]),
        tiles=rng.choice(["roof", "slate", "tile"]),
        chimney=rng.choice([-1, 1]),
        dormer=rng.randrange(3),
    )


def signature(design):
    raw = json.dumps(design, sort_keys=True, separators=(",", ":"))
    return hashlib.sha256(raw.encode("ascii")).hexdigest()


def _roof(m, w, d, y, z, design):
    # 在山墙坐标中做两片坡板。换山墙朝向用整体旋转。
    angle = math.radians(design["pitch"])
    height = w * 0.5 * math.tan(angle)
    top = z + height
    key = design["tiles"]
    peak = 0.73 if design["hip"] else 1
    for offset in (y - d, y - 0.09):
        m.panel(
            design["shade"], [(-w / 2, z), (w / 2, z), (0, top)], offset, offset + 0.09
        )
    for side in (-1, 1):
        m.box(
            key,
            (side * w / 4, y - d / 2, z + height / 2),
            (w * 0.5 / math.cos(angle) + 0.12, d + 0.32, 0.134),
            rot=(0, side * angle, 0),
        )
        if m.lod != 2:
            m.beam(
                "trim", (0, y + 0.18, top), (side * w / 2, y + 0.18, z), 0.152, 0.16, 0
            )
            m.box(
                "trim",
                (side * (w / 2 - 0.072), y - d / 2, z - 0.04),
                (0.125, d + 0.285, 0.17),
            )
        if m.lod == 0:
            m.beam(
                "wood",
                (0, y + 0.072, z + height * peak),
                (side * w * 0.365, y + 0.072, z + 0.105),
                0.129,
                0.085,
                0,
            )
    m.box("trim", (0, y - d / 2, top + 0.037), (0.21, d + 0.36, 0.179))
    if not m.lod:
        m.box("wood", (0, y + 0.085, z + 0.067), (w - 0.093, 0.14, 0.176))
        for x in (-w * 0.22, w * 0.22):
            m.box(
                "wood",
                (x, y + 0.048, z + height * 0.265),
                (0.116, 0.128, height * 0.51),
            )
        m.box("wood", (0, y + 0.05, z + height * 0.535), (w * 0.46, 0.137, 0.138))
        window(m, 0, y, z + 0.23, 0.97, min(1.34, height * 0.39), design["style"])
        if design["dormer"] and w > 5.8 and d > 5.3:
            _dormer(m, w, d, y, z, angle, key)
    a = design["chimney"] * 0.84
    b = y - d * 0.70
    m.box("stone", (a, b, top - 0.11), (0.612, 0.749, 3.05))
    if m.lod != 2:
        m.box("trim", (a, b, top + 1.37), (0.753, 0.893, 0.19))
        for shift in (-0.20, 0.20):
            m.cyl(
                "stone",
                (a, b + shift, top + 1.433),
                (a, b + shift, top + 1.83),
                0.144,
                8,
            )
    return top


def _dormer(m, w, d, y, z, angle, key):
    # 屋面局部 +X 为老虎窗朝向，朝街的一面保留深色窗洞。
    x = w * 0.326
    cy = y - d * 0.41
    b = z + (w / 2 - x) * math.tan(angle)
    m.box("cream", (x - 0.52, cy, b + 0.56), (1.223, 1.241, 1.56))
    m.box("glass", (x + 0.104, cy, b + 0.685), (0.035, 0.802, 0.908))
    m.box("trim", (x + 0.138, cy, b + 0.685), (0.06, 0.069, 0.924))
    m.box("trim", (x + 0.142, cy, b + 0.184), (0.19, 1.036, 0.087))
    for side in (-1, 1):
        m.box(
            key,
            (x - 0.594, cy + side * 0.347, b + 1.58),
            (1.819, 0.897, 0.113),
            rot=(-side * 0.591, 0, 0),
        )
    m.face(
        "wood",
        [
            (x + 0.092, cy - 0.621, b + 1.327),
            (x + 0.092, cy + 0.621, b + 1.327),
            (x + 0.092, cy, b + 1.824),
        ],
    )


def _tower(m, z, y):
    for i in range(3):
        w = 2.9 - i * 0.42
        m.box("stone" if i == 0 else "cream", (0, y, z + 1.53), (w, w, 3.07))
        m.box("trim", (0, y, z + 2.985), (w + 0.367, w + 0.367, 0.29))
        if not m.lod:
            for x in (-0.41, 0.41):
                window(m, x, y + w / 2, z + 0.62, 0.53, 1.51, 3)
        z += 3
    m.cyl("slate", (0, y, z), (0, y, z + 3.87), 1.93, 8, 0.108)
    m.cyl("iron", (0, y, z + 3.84), (0, y, z + 5.5), 0.054, 6)
    m.panel("fabric", [(0, z + 4.51), (1.52, z + 4.83), (0, z + 5.37)], y, y + 0.05)


def _shell(lot, design, lod, skin=None):
    m = skin if skin is not None else StudyMesh(lot["seed"], lod)
    w = lot["frontage_m"] - 0.014
    depth = lot["body_depth_m"]
    n = design["bays"]
    z = y = 0.0
    for i, h in enumerate(design["levels"]):
        offset = design["extension"] if i < len(design["levels"]) - 1 else 0.0
        low = z if i else -0.16
        key = design["shade"] if i else "stone"
        if skin is None:
            m.box(
                key,
                (0, (y - depth) / 2, (z + h + low) / 2),
                (w, depth + y, z + h - low),
            )
        else:
            skin.front = True
        if not i:
            ground(m, lot, design)
        else:
            upper(m, lot, design, i, z, h, y)
        if skin is not None:
            skin.facade(key, w, depth, y, low, z + h)
        trim_floor(
            m, y, z, h, w, n, design["pattern"], offset, lot.get("quiet_avenue", False)
        )
        if lod < 2:
            _flank(m, lot, w, depth, y, z, h, n)
        z += h
        y += offset
    if design["gable"]:
        top = _roof(m, w - 0.074, depth + y, y, z, design)
    else:
        start = len(m.verts)
        span = depth + y
        top = _roof(m, span, w - 0.42, w / 2 - 0.21, z, design)
        m.verts[start:] = [
            (-b, a + (y - depth) * 0.5, c) for a, b, c in m.verts[start:]
        ]
    if lot["archetype"] == "guild_hall":
        _tower(m, z + 1.81, y - depth * 0.42)
    return m, top


def _flank(m, lot, w, depth, y, z, h, n):
    for side, open_end in ((-1, lot["end_left"]), (1, lot["end_right"])):
        if not open_end:
            continue
        base = len(m.verts)
        for i in range(3):
            window(m, (i - 1) * depth * 0.307, 0, z + 0.85, 1.11, 1.423, (i + 1) % 4)
        trim_floor(m, 0, z, h, depth + y - 0.12, 4, 1, 0)
        m.verts[base:] = [
            (side * (w / 2 + b), -side * a + (y - depth) / 2, c)
            for a, b, c in m.verts[base:]
        ]
    base = len(m.verts)
    for i in range(n):
        window(m, w * ((i + 0.5) / n - 0.5), 0, z + 0.85, 1.04, 1.423, i % 4)
    trim_floor(m, 0, z, h, w, n, 1, 0)
    m.verts[base:] = [(-a, -depth - b, c) for a, b, c in m.verts[base:]]


def _rectangle(x, y, w, d):
    return [
        (x + u * w / 2, y + v * d / 2) for u, v in ((-1, -1), (1, -1), (1, 1), (-1, 1))
    ]


def _yard(m, lot):
    depth = lot["depth_m"]
    width = lot["frontage_m"]
    body = lot["body_depth_m"]
    space = depth - body
    solids = [_rectangle(0, -body / 2, width, body)]
    if space <= 0.95:
        return solids
    for side in (-1, 1):
        if side == -1 and not lot["end_left"]:
            continue
        a = (width / 2 - 0.06) * side
        cy = -depth + space / 2
        solids.append(_rectangle(a, cy, 0.125, space))
        m.box("stone", (a, cy, 0.50), (0.128, space, 1.24))
        if not m.lod:
            m.box("trim", (a, cy, 1.12), (0.173, space, 0.094))
    s = 1 if lot["seed"] % 2 else -1
    if space > 3.8:
        x = s * (width * 0.5 - 1.48)
        y = 1.59 - depth
        solids.append(_rectangle(x, y, 2.45, 2.57))
        m.box("wood", (x, y, 1.074), (2.44, 2.53, 2.47))
        m.box("roof", (x, y, 2.34), (2.647, 2.89, 0.133), rot=(-0.126, 0, 0))
        if not m.lod:
            m.box("dark", (x, y + 1.28, 0.986), (1.52, 0.08, 2.01))
            m.box("stone", (-x, y, 0.04), (1.95, 2.11, 0.28))
            for k in range(4):
                m.box("leaf", (-x + 0.48 * (k - 1.5), y, 0.246), (0.342, 1.96, 0.23))
    if space > 2.0 and not m.lod:
        x = -s * (width * 0.5 - 0.757)
        for i in range(5):
            for j in range(4 - i // 2):
                a = x + (j - 1.5 + i * 0.086) * 0.219
                m.cyl(
                    "wood",
                    (a, -body - 1.37, 0.14 + i * 0.193),
                    (a, -body - 0.34, 0.14 + i * 0.193),
                    0.106,
                    7,
                )
        solids.append(_rectangle(x, -body - 0.856, 1.12, 1.16))
    return solids


def _partition(m, lot, design, neighbor):
    """由沿局部 X 的前一户建一次共用墙，逐层跟随两户共同的挑出范围。"""
    if lot["end_right"]:
        return
    if neighbor is None or neighbor["row_id"] != lot["row_id"]:
        raise ValueError("缺楼间共用山墙 " + lot["lot_id"])
    x = lot["frontage_m"] / 2
    other = profile(neighbor)
    rear = min(lot["body_depth_m"], neighbor["body_depth_m"])
    z = -0.143
    for i in range(min(lot["floors"], neighbor["floors"])):
        end = min(sum(d["levels"][: i + 1]) for d in (design, other))
        lip = min(d["extension"] for d in (design, other)) * i + 0.017
        m.box(
            "stone", (x, (lip - rear) / 2, (z + end) / 2), (0.171, lip + rear, end - z)
        )
        z = end


def _woodpile(m, lot, design, solids):
    if lot["grade"] != "alley" or lot["archetype"] != "workshop":
        return
    n = design["bays"]
    x = (0.5 - 0.5 / n) * lot["frontage_m"] * (1 if design["entry"] == 0 else -1)
    solids.append(_rectangle(x, 0.404, 1.32, 0.548))
    m.box("wood", (x, 0.401, 0.102), (1.281, 0.488, 0.173))
    for side in (-1, 1):
        m.box("trim", (x + side * 0.605, 0.395, 0.392), (0.066, 0.484, 0.72))
    if m.lod:
        m.box("wood", (x, 0.396, 0.441), (1.14, 0.426, 0.50))
        return
    for i in range(4):
        for j in range(8 - i % 2):
            a = x + (j - 3.5 + (i % 2) / 2) * 0.139
            z = 0.251 + i * 0.122
            m.cyl(
                "wood" if j % 3 else "trim",
                (a, 0.178, z),
                (a, m.rng.uniform(0.53, 0.65), z + 0.01),
                0.067,
                8,
            )


def house(lot, lod, neighbor=None, *, skin=None):
    design = profile(lot) if skin is None else skin.design
    m, top = _shell(lot, design, lod, skin)
    solids = _yard(m, lot)
    _partition(m, lot, design, neighbor)
    _woodpile(m, lot, design, solids)
    x, y, _ = lot["front_center_m"]
    nx, ny = lot["street_normal_xy"]

    def xy(u, v):
        return x + ny * u + nx * v, y - nx * u + ny * v

    m.verts = [(*xy(u, v), z) for u, v, z in m.verts]
    return m, [[xy(*q) for q in p] for p in solids], top
