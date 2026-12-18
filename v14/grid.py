"""按 50 米格导出规划覆盖范围、可用地面、楼体索引和石桥东向跨界试算。"""

from collections import Counter
from pathlib import Path
import argparse
import json
import math

from aotgen.core.sectors import label, pieces, origin, split_collision
from aotgen.layout.waterfront_wall import LEFT, RIGHT
from layout.generate import read_inputs

ARC_EDGES = 1440
EPS = 1e-7


def area(ring):
    """水平投影面积，使用米制顶点环，无效或退化的环返回零。"""
    return (
        abs(sum(a[0] * b[1] - a[1] * b[0] for a, b in zip(ring, ring[1:] + ring[:1])))
        * 0.5
    )


def _pieces(points, grid):
    pts = [(*p, 0) for p in points]
    for pair, part in pieces(pts, grid["bounds_m"][0], grid["cell_size_m"]):
        if area(part) > EPS:
            yield pair, [list(p[:2]) for p in part]


def _arcs(spec, inset):
    district = spec["district"]
    cx, cy, _ = district["inner_gate_m"]
    radius = district["district_arc"]["span_m"] / 2 - inset
    angle = math.acos(inset / radius)
    return [
        (cx + radius * math.sin(t), cy - radius * math.cos(t))
        for t in (angle * (i * 2 / ARC_EDGES - 1) for i in range(ARC_EDGES + 1))
    ]


def cell_xy(x, y, grid):
    """点归属按左闭右开，下闭上开。"""
    return tuple(
        math.floor((x - a) / grid["cell_size_m"])
        for x, a in zip((x, y), grid["bounds_m"][0])
    )


def _water(spec):
    zone = spec["district"]
    x = zone["canal"]["center_x_m"]
    dx = zone["canal"]["width_m"] / 2
    cy = zone["inner_gate_m"][1]
    t = zone["wall_thickness_parameter_m"] * 0.5
    r = zone["district_arc"]["span_m"] * 0.5 - t
    y = cy - math.sqrt((r - 6) ** 2 - (x + dx) ** 2)
    return [(x - dx, y), (x + dx, y), (x + dx, cy - t), (x - dx, cy - t)]


def _baselines(spec):
    block = spec["sample_block"]
    (x, y), (x1, y1) = block["bounds_m"]
    core = {pair for pair, _ in _pieces([(x, y), (x1, y), (x1, y1), (x, y1)], block)}
    gate = spec["district"]["inner_gate_m"]
    start, stop = [cell_xy(u, gate[1], block)[0] for u in (LEFT, RIGHT)]
    return core, {(x, cell_xy(0, gate[1], block)[1]) for x in range(start, stop + 1)}


def _cells(spec):
    block = spec["sample_block"]
    t = spec["district"]["wall_thickness_parameter_m"] / 2
    inner = dict(_pieces(_arcs(spec, t), block))
    wet = dict(_pieces(_water(spec), block))
    core, back = _baselines(spec)
    result = {}
    for pair, outer in _pieces(_arcs(spec, 0), block):
        dry = inner.get(pair, [])
        water = wet.get(pair, [])
        tag = "core" if pair in core else "backdrop" if pair in back else "added"
        result[pair] = {
            "id": label(pair),
            "xy": pair,
            "origin_m": origin(pair, block),
            "source": tag,
            "full": abs(area(outer) - block["cell_size_m"] ** 2) < EPS,
            "gross_m2": area(outer),
            "land_before_lots_m2": area(dry) - area(water),
            "inside_m": dry,
            "open_water_m": water,
            "houses": [],
            "roads": [],
            "owners": [],
            "blockers": [],
        }
    return result


def _road_cells(road, grid):
    points = road["points_m"]
    for p, q in zip(points, points[1:]):
        k = road["width_m"] / (2 * math.dist(p, q))
        dx, dy = k * (q[1] - p[1]), -k * (q[0] - p[0])
        quad = [
            (x + side * dx, y + side * dy)
            for (x, y), side in ((p, -1), (p, 1), (q, 1), (q, -1))
        ]
        for cell, _ in _pieces(quad, grid):
            yield cell


def _route(grid, cells):
    # 原桥向东跨出样板再折返。仅检查载入索引、邻接和碰撞数据，不报告帧率。
    keys = []
    route = [(99, 27.282), (165, 27.282), (197.2, 29.7), (222, 29.7)]
    for p, q in zip(route, route[1:]):
        n = math.ceil(math.dist(p, q) * 2)
        for i in range(n + 1):
            cell = cell_xy(*(a + (b - a) * i / n for a, b in zip(p, q)), grid)
            if not keys or keys[-1] != cell:
                keys.append(cell)
    trial = []
    previous = set()
    for x, y in keys + keys[-2::-1]:
        near = {
            (i, j)
            for i in range(x - 1, x + 2)
            for j in range(y - 1, y + 2)
            if (i, j) in cells
        }
        houses = {h for p in near for h in cells[p]["houses"]}
        if not set(cells[(x, y)]["houses"]) <= houses:
            raise ValueError("当前格缺楼")
        trial.append(
            dict(
                cell=label((x, y)),
                load=sorted(map(label, near - previous)),
                release=sorted(map(label, previous - near)),
                resident=sorted(map(label, near)),
                unique_houses=len(houses),
                local_blockers=len(cells[(x, y)]["blockers"]),
            )
        )
        previous = near
    return trial


def inventory(plan, spec, colliders):
    """用实际地块多边形与碰撞轮廓建索引，邻接格引用同一栋楼，避免重复计数。"""
    cells = _cells(spec)
    block = spec["sample_block"]
    if set(plan["outlines"]) != set(colliders):
        raise ValueError("楼体索引与碰撞键不一致")
    for lot in plan["lots"]:
        key = lot["building_id"]
        owner = cell_xy(*lot["front_center_m"][:2], block)
        if owner not in cells:
            raise ValueError(f"入口超出分格 {key} {owner}")
        cells[owner]["owners"].append(key)
        for pair, _ in _pieces(plan["outlines"][key]["lot_m"], block):
            if pair not in cells:
                raise ValueError(f"地块覆盖格越界 {key} {pair}")
            cells[pair]["houses"].append(key)
        for pair, rings in split_collision(colliders[key], block).items():
            if pair not in cells:
                raise ValueError(f"碰撞轮廓越界 {key} {pair}")
            cells[pair]["blockers"].extend(dict(id=key, polygon_m=p) for p in rings)
    for road in plan["roads"]:
        for pair in set(_road_cells(road, block)):
            if pair in cells:
                cells[pair]["roads"].append(road["id"])
    counts = Counter(row["source"] for row in cells.values())
    coverage = Counter(h for row in cells.values() for h in row["houses"])
    if set(coverage) != set(colliders):
        raise ValueError("地块覆盖格缺失")
    summary = dict(
        candidate=len(cells),
        full=sum(row["full"] for row in cells.values()),
        land_cells=sum(row["land_before_lots_m2"] > EPS for row in cells.values()),
        occupied=sum(bool(row["houses"]) for row in cells.values()),
        multi_cell=sum(n > 1 for n in coverage.values()),
        gross_m2=round(sum(row["gross_m2"] for row in cells.values()), 3),
        land_m2=round(sum(row["land_before_lots_m2"] for row in cells.values()), 3),
        sources=dict(counts),
    )
    return dict(
        summary=summary,
        cells=[cells[p] for p in sorted(cells)],
        east_probe=_route(block, cells),
    )


def main(base):
    spec, _ = read_inputs()
    for mode in ("compact", "wide"):
        path = base / mode
        plan, colliders = [
            json.loads((path / name).read_text(encoding="utf8"))
            for name in ("plan.json", "house_colliders.json")
        ]
        record = inventory(plan, spec, colliders)
        (path / "cells.json").write_text(
            json.dumps(record, sort_keys=True, separators=(",", ":")) + "\n",
            encoding="utf8",
        )
        print(mode, record["summary"], [v["cell"] for v in record["east_probe"]])


if __name__ == "__main__":
    cli = argparse.ArgumentParser()
    cli.add_argument("--output", required=True, type=Path)
    main(cli.parse_args().output)
