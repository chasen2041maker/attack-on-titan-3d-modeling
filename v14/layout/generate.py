"""python -m layout.generate --output <目标目录>。运行时需将 v14 和 v13/tools 加入 PYTHONPATH。"""

import argparse
from pathlib import Path
import json
import math
import random

from aotgen.core.geometry import seeded
from aotgen.layout import plots
from aotgen.building import finished, terrace

from .frontage import Land, front_for, outline, dot, delta

ROOT = Path(__file__).resolve().parents[1]
MIN_MAIN_WIDTH_M = 8
MIN_BRANCH_WIDTH_M = 4
YARD_MIN_M = 3
GABLE_TRIM_M = 0.088
CHIMNEY_ABOVE_RIDGE_M = 1.83
DEPTH_SCORE_M = 40


def read_inputs():
    district = ROOT.parent / "v13/spec/districts/shiganshina"
    spec = {
        k: json.loads((district / f"{k}.json").read_text("utf8"))
        for k in ["district", "sample_block", "streets"]
    }
    cfg = json.loads((ROOT / "spec/extension.json").read_text("utf8"))
    _validate(spec, cfg)
    return spec, cfg


def _validate(spec, cfg):
    """新街段的端点必须落在同一张路网，且主街延长线须经过两个门心。"""
    names = set()
    graph = {}
    for road in [*spec["streets"]["roads"], *roads_for(cfg)]:
        name = road["id"]
        points = list(map(tuple, road["points_m"]))
        if name in names or len(points) < 2 or road["width_m"] <= 0:
            raise ValueError(f"道路重复或无效 {name}")
        names.add(name)
        for a, b in zip(points, points[1:]):
            if (
                a == b
                or len(a) != 2
                or len(b) != 2
                or not all(map(math.isfinite, (*a, *b)))
            ):
                raise ValueError(f"无效的街段 {name}")
            graph.setdefault(a, set()).add(b)
            graph.setdefault(b, set()).add(a)
    if not set(cfg["priority"]).issubset(names):
        raise ValueError("排布顺序中存在未定义道路")
    gates = [tuple(spec["district"][g][:2]) for g in ("inner_gate_m", "outer_gate_m")]
    if not set(gates).issubset(graph):
        raise ValueError("内门或外门缺少道路接点")
    visited = set()
    pending = [gates[0]]
    while pending:
        current = pending.pop()
        if current not in visited:
            pending.extend(graph[current])
            visited.add(current)
    if len(visited) != len(graph):
        raise ValueError("新路未连入主街路网")
    rules = spec["sample_block"]["plots"]
    for mode in ("compact", "wide"):
        values = cfg[mode]
        for field in ("frontage_m", "main_frontage_m", "depth_m"):
            low, high = rules[field.removeprefix("main_")]
            if not low <= values[field] <= high:
                raise ValueError(f"试排参数越界 {mode}/{field}")


def roads_for(cfg):
    for key in ("vertical", "cross"):
        for name, width, points in cfg[key]:
            grade = (
                "main"
                if width >= MIN_MAIN_WIDTH_M
                else ("branch" if width >= MIN_BRANCH_WIDTH_M else "alley")
            )
            yield dict(id=name, grade=grade, points_m=points, width_m=width)


def widths(span, grid, rules, target, rng):
    """按四分之一米的开间整数求解，所有尾数留作两头的退距。"""
    minimum, maximum = [int(size / grid) for size in rules["frontage_m"]]
    slots = math.floor(span / grid)
    count = min(slots // minimum, max(math.ceil(slots / maximum), round(span / target)))
    left = min(slots, count * maximum)
    result = []
    for i in reversed(range(count)):
        size = rng.randint(
            max(minimum, left - i * maximum), min(maximum, left - i * minimum)
        )
        result.append(size * grid)
        left -= size
    rng.shuffle(result)
    return result


def _choose_use(road, rng):
    if road["grade"] == "main":
        return rng.choice(["shop_house"] * 4 + ["residence"]), rng.choice([3, 3, 4])
    if road["id"] in ("barge", "east_quay", "lumber", "flour", "boatyard", "timber"):
        return rng.choice(
            ["workshop", "warehouse", "warehouse", "residence"]
        ), rng.choice([2, 3])
    if road["grade"] == "alley":
        return rng.choice(["residence", "residence", "workshop"]), rng.choice(
            [2, 2, 2, 3]
        )
    return rng.choice(["residence", "residence", "workshop", "shop_house"]), rng.choice(
        [2, 3, 3]
    )


def _design(lot):
    design = finished.profile(lot)
    lot["design"] = design
    lot["facade_signature"] = terrace.signature(design)
    # 与 V13 terrace._shell、_roof 的构造同尺度。此处只登记加盖烟囱后的轮廓上限。
    if design["gable"]:
        span = lot["frontage_m"] - GABLE_TRIM_M
    else:
        span = lot["body_depth_m"] + (lot["floors"] - 1) * design["extension"]
    ridge = sum(design["levels"]) + span * 0.5 * math.tan(math.radians(design["pitch"]))
    lot.update(
        ridge_m=round(ridge, 4), height_m=round(ridge + CHIMNEY_ABOVE_RIDGE_M, 4)
    )


def _row(front, row_id, depth, lo, sizes, cfg, lots):
    road = front.road
    for i, width in enumerate(sizes):
        serial = len(lots) + 1
        stable_id = f"{row_id}_{i:02}"
        seed = seeded(cfg["seed"], stable_id) % 2**31
        rng = random.Random(seed)
        kind, floors = _choose_use(road, rng)
        center = front.world(lo + width / 2)
        lot = dict(
            building_id=f"H{serial:03}",
            lot_id=f"P{serial:03}",
            row_id=row_id,
            stable_id=stable_id,
            road_id=road["id"],
            front_center_m=[*center, 0],
            street_normal_xy=list(front.facing),
            frontage_m=width,
            depth_m=depth,
            body_depth_m=min(depth - YARD_MIN_M, rng.choice([9, 9.5, 10, 10.5, 11])),
            grade=road["grade"],
            floors=floors,
            archetype=kind,
            seed=seed,
            end_left=i == 0,
            end_right=i == len(sizes) - 1,
        )
        _design(lot)
        lots.append(lot)
        lo += width


def _candidate(land, front, mode):
    preferred = land.cfg[mode]["depth_m"]
    floor = land.spec["sample_block"]["plots"]["depth_m"][0]
    minimum = land.spec["sample_block"]["plots"]["frontage_m"][0]
    best = None
    for depth in (preferred, max(floor, preferred - 1), floor):
        free, reasons = land.allowed(front, depth)
        spans = [(lo, hi) for lo, hi in free if hi - lo >= minimum]
        if len(spans) < len(free):
            reasons.add("不足最小面宽")
        value = sum(hi - lo for lo, hi in spans) * (1 + depth / DEPTH_SCORE_M)
        if not best or value > best[0]:
            best = (value, depth, spans, reasons)
    return best[1:]


def _place_side(land, front, mode, segment, side, lots):
    cfg = land.cfg
    rules = land.spec["sample_block"]["plots"]
    depth, spans, reasons = _candidate(land, front, mode)
    target = cfg[mode][
        "main_frontage_m" if front.road["grade"] == "main" else "frontage_m"
    ]
    key = f"{segment['road_id']}_{segment['segment_index']:02}_{side}"
    runs = []
    for i, (lo, hi) in enumerate(spans):
        row_id = f"{key}_{i}"
        rng = random.Random(seeded(cfg["seed"], row_id))
        sizes = widths(hi - lo, cfg["plot_grid_m"], rules, target, rng)
        slack = hi - lo - sum(sizes)
        start = lo + slack / 2
        _row(front, row_id, depth, start, sizes, cfg, lots)
        land.add(front.polygon(start, start + sum(sizes), depth), "相邻地块")
        if slack > 1e-6:
            reasons.add("开间余量")
        segment["buildable_m"] += hi - lo
        segment["built_m"] += sum(sizes)
        segment["lot_count"] += len(sizes)
        runs.append(
            dict(
                row_id=row_id,
                buildable_m=hi - lo,
                built_m=sum(sizes),
                depth_m=depth,
                lot_count=len(sizes),
            )
        )
    segment["reasons"].update(reasons)
    segment["sides"][side] = runs


def _record(road, index, length):
    return dict(
        road_id=road["id"],
        segment_index=index,
        length_m=length,
        buildable_m=0,
        built_m=0,
        lot_count=0,
        reasons=set(),
        sides={},
    )


def _core_segments(road, lots):
    points = road["points_m"]
    edges = list(zip(points, points[1:]))
    items = [_record(road, i, math.dist(a, b)) for i, (a, b) in enumerate(edges)]
    for seg in items:
        seg["reasons"].add("样板冻结")
    for lot in lots:
        if lot["road_id"] != road["id"]:
            continue
        p = lot["front_center_m"][:2]

        def distance(pair):
            a, b = pair
            step = delta(b, a)
            t = min(1, max(0, dot(delta(p, a), step) / dot(step, step)))
            return math.dist(p, [a[0] + step[0] * t, a[1] + step[1] * t])

        index = min(range(len(edges)), key=lambda i: distance(edges[i]))
        items[index]["lot_count"] += 1
        # 户数依门面中心归最近街段，跨折点的面宽沿道路里程分摊，避免在短段重复算整栋。
        a, b = edges[index]
        length = items[index]["length_m"]
        projected = dot(delta(p, a), delta(b, a)) / length
        origin = sum(seg["length_m"] for seg in items[:index])
        center = origin + max(0, min(projected, length))
        width = lot["frontage_m"]
        total = sum(seg["length_m"] for seg in items)
        start = min(total - width, max(0, center - width / 2))
        cursor = 0
        for seg in items:
            end = cursor + seg["length_m"]
            amount = max(0, min(end, start + width) - max(cursor, start))
            seg["built_m"] += amount
            seg["buildable_m"] += amount
            cursor = end
    return items


def build(spec, cfg, core, mode):
    lots = core.copy()
    roads = list(roads_for(cfg))
    all_roads = spec["streets"]["roads"] + roads
    land = Land(spec, cfg, all_roads)
    segments = []
    for road in spec["streets"]["roads"]:
        segments.extend(_core_segments(road, core))
    for area in cfg["commons"].values():
        land.add(area, "公共空间")
    priority = {name: i for i, name in enumerate(cfg["priority"])}
    for road in sorted(roads, key=lambda road: priority.get(road["id"], len(priority))):
        points = road["points_m"]
        for index, (a, b) in enumerate(zip(points, points[1:])):
            segment = _record(road, index, math.dist(a, b))
            _place_side(land, front_for(road, a, b, cfg), mode, segment, "right", lots)
            _place_side(land, front_for(road, b, a, cfg), mode, segment, "left", lots)
            segments.append(segment)
    for seg in segments:
        seg["reasons"] = sorted(seg["reasons"])
    outlines = {lot["building_id"]: outline(lot) for lot in lots}
    return dict(
        mode=mode,
        seed=cfg["seed"],
        roads=all_roads,
        lots=lots,
        segments=segments,
        outlines=outlines,
        commons=cfg["commons"],
    )


def baseline(spec, cfg):
    lots = plots.generate(spec, cfg["seed"])
    for lot, neighbor in zip(lots, lots[1:] + [None]):
        model, _, top = finished.house(lot, 0, neighbor)
        design = finished.profile(lot)
        lot.update(
            ridge_m=round(top, 4),
            height_m=round(max(p[2] for p in model.verts), 4),
            facade_signature=terrace.signature(design),
            design=design,
            faces=len(model.faces),
        )
    return lots


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    spec, cfg = read_inputs()
    core = baseline(spec, cfg)
    for mode in ("compact", "wide"):
        plan = build(spec, cfg, core, mode)
        path = args.output / mode / "plan.json"
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(
            json.dumps(plan, ensure_ascii=False, sort_keys=True, indent=2) + "\n",
            encoding="utf8",
        )
        print(mode, len(plan["lots"]), sum(s["built_m"] for s in plan["segments"]))


if __name__ == "__main__":
    main()
