"""从样板保留的第一排断面出发，补齐七处新旧街道接头和南弧墙根支路。"""

from math import dist
from aotgen.core.geometry import Mesh, seeded
from aotgen.layout import streets, finish
from aotgen.layout.street_height import BASE, crown
from quay import lanes
from .walk.route import ARC_LINK, ARC_WIDTH

# 新街向外行走，原街向样板内部行走。相接两端的同一条边在两条中线的左右方向相反。
EXTENSIONS = {
    "bridge_west": "bridge_road",
    "market_west": "market_road",
    "tree_west": "tree_lane",
    "orchard": "back_lane",
    "flour": "mill_road",
    "barge": "quay_lane",
    "lumber": "east_bank",
}
HERO_STREETS = {
    "bridge_road",
    "market_road",
    "market_west",
    "bridge_west",
    "commons",
    "drapers",
    "wheat",
    "willow",
    "tree_west",
    "tree_lane",
    "dyers",
    "foundry",
    "fletchers",
    "coop",
    "mercer",
    "brewers",
    "ramp",
    "bakery",
    "rampart_walk",
    "garden",
    "orchard",
}
GLOBAL_BOUNDS = ((-2000, -2000), (2000, 2000))
FAIR_FLOOR = BASE + 0.003


def layout(plan):
    return [
        *plan["roads"],
        dict(
            id="rampart_walk", grade="alley", points_m=list(ARC_LINK), width_m=ARC_WIDTH
        ),
    ]


def _start(old, block):
    points = old["points_m"]
    offsets = list(streets._offsets(points))
    sample = streets._station(
        points[0], points[1], offsets[0], offsets[1], block["bounds_m"]
    )
    return [(sample(0, -d, z), sample(0, d, z)) for d, z in crown(old["width_m"])]


def _joint(mesh, sample, road, legacy, block):
    if road["points_m"][0] != legacy["points_m"][0]:
        raise ValueError("旧路与扩建路不同心 " + road["id"])
    first = _start(legacy, block)
    profile = crown(road["width_m"])
    length = dist(*road["points_m"][:2])
    t = min(0.5, 3 / length)
    for index, side in enumerate((1, -1)):
        start = [ring[index] for ring in first]
        for step in (t, 1):
            end = [sample(step, d * side, z) for d, z in profile]
            for i in range(len(profile) - 1):
                streets._face(
                    mesh,
                    "paving" if i < 2 else "dark",
                    start[i],
                    end[i],
                    end[i + 1],
                    start[i + 1],
                    side,
                )
            lo, hi = start[-1], end[-1]
            streets._face(mesh, "stone", lo, hi, (*hi[:2], BASE), (*lo[:2], BASE), side)
            start = end


def _run(mesh, road, roads, block, lookup):
    pts = road["points_m"]
    offsets = list(streets._offsets(pts))
    profile = crown(road["width_m"])
    original = EXTENSIONS.get(road["id"])
    for i, (a, b, u, v) in enumerate(zip(pts, pts[1:], offsets, offsets[1:])):
        sample = streets._station(a, b, u, v, GLOBAL_BOUNDS)
        if i == 0 and original:
            _joint(mesh, sample, road, lookup[original], block)
        else:
            for side in (-1, 1):
                streets._crown(mesh, sample, profile, side)
        for side in (-1, 1):
            streets._sidewalk(mesh, sample, road, roads, block, dist(a, b), side)


def street_meshes(spec, plan, walk):
    roads = layout(plan)
    lookup = {r["id"]: r for r in roads}
    block = spec["sample_block"]
    for road in roads:
        key = road["id"]
        if key in lanes.GATES:
            continue
        level = int(walk or key not in HERO_STREETS)
        mesh = Mesh(seeded(plan["seed"], key), level)
        if road in spec["streets"]["roads"]:
            streets._run(mesh, road, roads, block)
        else:
            _run(mesh, road, roads, block, lookup)
        finish.assign("SM_Streets", mesh)
        if not level:
            # 路沿和沟槽沿用石质，遮罩只作用于路面。
            mesh.keys = ["west_cobble" if k == "cobble" else k for k in mesh.keys]
        yield "ST_" + key, mesh
    floor = Mesh(plan["seed"], 1)
    streets._square(floor, block["market"])
    finish.assign("SM_Streets", floor)
    yield "SM_MarketFloor", floor
    if not walk:
        yield "RH_BridgeLink", lanes.join_bridge(spec, plan, 1)
        yield "RH_EastCourt", lanes.east_square(spec, 1)
        yield "RH_UpperLink", lanes.bank_end(spec, plan, 1)


def plain(model, spec):
    """取消旧西岸样板地板的 6 毫米高差，统一到整块土地，保持水道槽口。"""
    (x0, y0), _ = spec["sample_block"]["bounds_m"]
    west = (
        spec["district"]["canal"]["center_x_m"]
        - spec["district"]["canal"]["width_m"] / 2
    )
    drop = []
    raised = 0
    for i, face in enumerate(model.faces):
        x, y, z = model.verts[face[0]]
        if abs(max(model.verts[j][0] for j in face) - west) > 1e-5:
            continue
        if (x, y) == (x0, y0):
            drop.append(i)
        elif x < x0 and y < y0 and z < BASE:
            for j in face:
                model.verts[j] = (*model.verts[j][:2], BASE)
            raised += 1
    if len(drop) != 1 or raised != 1:
        raise ValueError("样板西侧土地边界已改变")
    for field in (model.faces, model.uv, model.keys):
        field.pop(drop[0])
    used = sorted({idx for face in model.faces for idx in face})
    lookup = {old: i for i, old in enumerate(used)}
    model.verts = [model.verts[j] for j in used]
    model.faces = [tuple(lookup[j] for j in face) for face in model.faces]


def join_report(meshes, spec, plan):
    """在生成和回装时比较接缝排的三维坐标。"""
    table = {r["id"]: r for r in plan["roads"]}
    results = []
    for new, old in EXTENSIONS.items():
        points = set(
            pt for pair in _start(table[old], spec["sample_block"]) for pt in pair
        )
        gaps = []
        for key in (new, old):
            vertices = meshes["ST_" + key]
            gaps.append(max(min(dist(p, q) for q in vertices) for p in points))
        if max(gaps) > 2e-5:
            raise ValueError((new, old, gaps))
        results.append(dict(old=old, new=new, checks=len(points), distance_m=max(gaps)))
    return results


def clear_north(model):
    """门外道路穿过岸坡西缘。最宽三角面跨越车道，把整排控制点压到道路以下，再缓升回原高度。"""
    for i, (x, y, z) in enumerate(model.verts):
        if abs(x) < 28 and y < 216:
            t = max(0, (y - 207) / 9)
            model.verts[i] = (
                x,
                y,
                min(z, -0.16) + (z - min(z, -0.16)) * t * t * (3 - 2 * t),
            )
