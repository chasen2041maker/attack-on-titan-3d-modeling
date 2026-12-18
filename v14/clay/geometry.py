"""白模的围墙、道路、河面及保留区。从规格重建，不打开旧工程。"""

from math import pi, sqrt, cos, sin, hypot
from aotgen.core.geometry import Mesh, seeded
from aotgen.layout import waterfront, waterfront_wall as wall, streets, market, garrison
from aotgen.layout.waterfront_height import WATER_Z
from aotgen.layout.waterfront_canal import _stonework
from aotgen.layout.street_height import BASE
from aotgen.layout.elmtree import elm
from aotgen.layout.streetside import TREE_LANE

SEED = 845
LOD = 1


def boundary(spec):
    """从同一份城区规格读出区墙半径、北端中心线、墙厚、高度和主墙曲率半径。"""
    zone, world = spec["district"], spec["world"]
    return (
        zone["district_arc"]["span_m"] / 2,
        zone["inner_gate_m"][1],
        zone["wall_thickness_parameter_m"],
        world["wall_height_m"],
        world["wall_radius_real_km"]["maria"] * 1000 * world["distance_scale"],
    )


def _main(spec):
    radius, _, thickness, height, maria = boundary(spec)
    edge = radius + thickness / 2 + 0.5
    canal = spec["district"]["canal"]
    cx, half = canal["center_x_m"], canal["width_m"] / 2
    model = Mesh(seeded(SEED, "KW_Maria"), LOD)
    for a, b in [
        (-edge, -wall.GATE_HALF),
        (wall.GATE_HALF, cx - half),
        (cx + half, edge),
    ]:
        wall._solid_wall(model, a, b, thickness, height)
    for side in (-1, 1):
        x = side * edge
        cap = [(x, 0, 0), (x, thickness, 0), (x, thickness, height), (x, 0, height)]
        model.face("wall", cap[::side])
    wall._bend(model, spec["district"], maria)
    return model


def _arc_point(u, v, z, spec):
    radius, gy, thickness, _, maria = boundary(spec)
    r = radius + v - thickness / 2
    half = pi * radius / 2
    angle = -u / radius
    x, y = r * sin(angle), gy - r * cos(angle)
    # 最后 16 米在北墙真实南表面收口，两端投到同一剖面。
    blend = max(0, min(1, (abs(u) - half + 16) / 16))
    end = x * x / (maria + sqrt(maria * maria - x * x)) - thickness / 2
    join = blend * (end + 0.055)
    return (x, y + join, z)


def _arc(spec):
    radius, _, thickness, height, _ = boundary(spec)
    end = radius * pi / 2
    for part, a, b in [("East", -end, -wall.GATE_HALF), ("West", wall.GATE_HALF, end)]:
        model = Mesh(seeded(SEED, part), LOD)
        wall._solid_wall(model, a, b, thickness, height)
        # 外墙上的三道层缝、压顶和分缝柱也要跟着曲率走。
        count = round((b - a) / 5.9)
        span = (b - a) / count
        for i in range(count):
            x = a + span * (i + 0.5)
            for z in (14.04, 25.89, 37.75):
                model.box(
                    "stone", (x, thickness + 0.04, z), (span - 0.025, 0.15, 0.105)
                )
            if i % 3 == 1:
                model.box(
                    "wall", (x, thickness + 0.075, height / 2), (0.30, 0.28, height - 2)
                )
                model.box(
                    "trim", (x, thickness + 0.22, height - 1.96), (0.95, 0.59, 1.40)
                )
                model.box("stone", (x, thickness + 0.145, 1.4), (0.87, 0.62, 2.8))
        model.verts = [_arc_point(*p, spec) for p in model.verts]
        yield "KW_Arc_" + part, model
    gate = Mesh(seeded(SEED, "KW_SouthGate"), LOD)
    wall._portal(gate, 0, wall.GATE_HALF, thickness, height, False, True)
    garrison.crest(gate, 0)
    gate.verts = [_arc_point(*p, spec) for p in gate.verts]
    yield "KW_SouthGate", gate


def _plane(mesh, key, a, b, c, d, z):
    if c <= a or d <= b:
        raise ValueError((a, b, c, d))
    mesh.face(key, [(a, b, z), (c, b, z), (c, d, z), (a, d, z)])


def _banks(spec):
    radius, cy, t, _, _ = boundary(spec)
    canal = spec["district"]["canal"]
    x, w = canal["center_x_m"], canal["width_m"] / 2
    x0, x1 = x - w, x + w
    (_, y0), (_, y1) = spec["sample_block"]["bounds_m"]
    # 保留往南的内水泊。水面不穿外墙，尽端与新地块共用预留岸线。
    tail = cy - sqrt((radius - t / 2 - 6) ** 2 - x1**2)
    north = cy + t / 2
    bed = Mesh(SEED, LOD)
    # 灰色场地为接影的工作底面；水道单独留槽，不让平面盖住水面。
    extent = 1060
    for a, b, c, d in [
        (-extent, -extent, x0, extent),
        (x1, -extent, extent, extent),
        (x0, -extent, x1, tail),
        (x0, north, x1, extent),
    ]:
        _plane(bed, "soil", a, b, c, d, BASE - 0.006)
    for a, b in ((-40, x0), (x1, 160)):
        _plane(bed, "soil", a, y0, b, y1, BASE)
    # 北端连接地面和旧水门由原水道生成器保留。
    _plane(bed, "water", x0, tail, x1, y0, WATER_Z)
    for u, side in [(x0, -1), (x1, 1)]:
        _stonework(bed, u, side, tail, y0)
    bed.box("stone", (x, tail - 0.27, -1.18), (2 * w + 1.10, 0.56, 2.48))
    bed.box("trim", (x, tail - 0.29, 0.04), (2 * w + 1.14, 0.64, 0.17))
    return bed


def _roads(spec, plan):
    block = spec["sample_block"]
    roads = plan["roads"]
    market_ground = Mesh(SEED, LOD)
    streets._square(market_ground, block["market"])
    yield "SM_MarketFloor", market_ground
    for road in roads:
        pts = road["points_m"]
        if min(p[1] for p in pts) >= block["bounds_m"][1][1] and all(
            p[0] == 0 for p in pts
        ):
            continue
        m = Mesh(seeded(SEED, road["id"]), LOD)
        if road in spec["streets"]["roads"]:
            streets._run(m, road, roads, block)
        else:
            # 延长线在新格内按折线斜接，避免把旧方框当成裁切框。
            bounds = [[-999, -999], [999, 999]]
            offsets = list(streets._offsets(pts))
            section = streets.crown(road["width_m"])
            for a, b, u, v in zip(pts, pts[1:], offsets, offsets[1:]):
                sample = streets._station(a, b, u, v, bounds)
                for side in (-1, 1):
                    streets._crown(m, sample, section, side)
                    streets._sidewalk(
                        m,
                        sample,
                        road,
                        roads,
                        block,
                        hypot(b[0] - a[0], b[1] - a[1]),
                        side,
                    )
        yield "ST_" + road["id"], m


def fixed(spec):
    """城墙、桥与码头按原米制生成，两个方案共用同一组固定构件。"""
    yield "KW_Maria", _main(spec)
    yield from _arc(spec)
    for key, model, _ in waterfront.features(spec, SEED, LOD, relief=True):
        if key != "KW_Maria":
            yield key, model
    for key, model, _ in market.market(spec, SEED, LOD):
        yield key, model
    tree = elm(SEED, LOD)
    tree.verts = [
        (x + TREE_LANE[0], y + TREE_LANE[1], z - 0.112) for x, y, z in tree.verts
    ]
    yield "VG_Elm", tree
    yield "SM_Site", _banks(spec)


def roads(spec, plan):
    """返回逐街网格，保留石桥上的真实起伏。"""
    yield from _roads(spec, plan)
