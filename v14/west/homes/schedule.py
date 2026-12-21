"""按会真实生成的正立面构件记账。色相、种子、建筑编号、宽度和角度小数均不入签名。"""

from collections import Counter, defaultdict
from copy import deepcopy
from math import hypot, dist
from random import Random

from aotgen.building import terrace
from aotgen.core.geometry import seeded

CORE = 120
DEEP_YARD = 3.8
SHEDS = ("woodshed", "washhouse", "loft", "kiln", "store")
FEATURES = ("plain", "gallery", "oriel", "hood")
SHOPS = ("workshop", "shop_house")
MIN_BAY = 1.94
MIN_RATIO = 0.9


def _business(lot):
    kind = lot["archetype"]
    if lot.get("street_display") is False:
        return "residence"
    return "display" if kind in SHOPS else kind


def signature(lot):
    """返回实体正立面的形态记录。忽略房屋朝向和位置，只看面向街道的一面。"""
    d = lot["design"]
    kind = _business(lot)
    front = lot.get("front", {})
    gable = d["gable"]
    slope_width = lot["frontage_m"] - (0.088 if gable else 0.434)
    dormer = not gable and slope_width > 5.3 and bool(d["dormer"])
    door = (
        "wide"
        if kind == "warehouse"
        else "arch"
        if d["round"] or kind == "guild_hall"
        else "square"
    )
    return dict(
        floors=lot["floors"],
        bays=d["bays"],
        door=door,
        entry=d["entry"] if kind != "guild_hall" else "all",
        ground=kind,
        awning=kind == "display" and d["awning"],
        blind=d["blind"],
        shutter=d["style"],
        frame=d["pattern"] if d["blind"] or d["pattern"] == 2 else 0,
        roof="gable" if gable else "dormer" if dormer else "eaves",
        upper=front.get("upper", "plain"),
        attic=front.get("attic", "plain"),
        base=front.get("base", "plain"),
    )


def _bays(lot, rng):
    d = lot["design"]
    old = d["bays"]
    if lot["archetype"] == "warehouse" or (
        lot["archetype"] == "workshop" and lot["grade"] == "alley"
    ):
        return
    width = lot["frontage_m"]
    choices = [n for n in range(2, 5) if MIN_BAY <= width / n <= 3.12]
    if len(choices) > 1 and rng.random() < 0.63:
        n = next(count for count in choices if count != old)
        d["entry"] = round(d["entry"] * (n - 1) / (old - 1))
        d["bays"] = n
        if n == 2:
            d["blind"] = False


def _front(lot, near):
    rng = Random(seeded(lot["seed"], "WestFront"))
    _bays(lot, rng)
    d = lot["design"]
    attic = rng.choice(("plain", "truss", "lift")) if d["gable"] else "plain"
    if not d["gable"] and lot["frontage_m"] > 5.734:
        d["dormer"] = rng.choice((0, 1))
    base = ("plain", "pediment", "transom")
    if lot["archetype"] in SHOPS:
        base = ("scallop", "plain") if d["awning"] else ("shelf", "plain")
    if lot["archetype"] == "warehouse":
        base = ("plain", "transom")
    choices = list(FEATURES)
    rng.shuffle(choices)
    upper = next((style for style in choices if style not in near), choices[0])
    lot["front"] = dict(upper=upper, attic=attic, base=rng.choice(base))


def _ends(lot):
    x, y, _ = lot["front_center_m"]
    nx, ny = lot["street_normal_xy"]
    if abs(hypot(nx, ny) - 1) > 1e-5:
        raise ValueError("无效的朝街向量 " + lot["building_id"])
    r = lot["frontage_m"] / 2
    return [(x + s * r * ny, y - s * r * nx) for s in (-1, 1)]


def _shed_point(lot):
    if lot["depth_m"] - lot["body_depth_m"] <= DEEP_YARD:
        return None
    x, y, _ = lot["front_center_m"]
    nx, ny = lot["street_normal_xy"]
    u = (1 if lot["seed"] % 2 else -1) * (lot["frontage_m"] / 2 - 1.48)
    v = 1.59 - lot["depth_m"]
    return (x + ny * u + nx * v, y - nx * u + ny * v)


def _pairs(lots):
    """同排连续户及跨街段门面端点相距两米内的邻户。后院另查近距离背靠背棚屋。"""
    rows = {}
    ends = []
    sheds = []
    fronts = defaultdict(set)
    barns = defaultdict(set)
    for i, lot in enumerate(lots):
        row = lot["row_id"]
        if row in rows:
            fronts[i].add(rows[row])
        rows[row] = i
        here = _ends(lot)
        for j, (a, b) in enumerate(ends):
            if (
                abs(a[0] - here[0][0]) <= 21
                and min(dist(q, p) for q in (a, b) for p in here) <= 2
            ):
                fronts[i].add(j)
        ends.append(here)
        shed = _shed_point(lot)
        if shed is not None:
            barns[i].update(
                j for j, other in sheds if j in fronts[i] or dist(other, shed) < 5.6
            )
            sheds.append((i, shed))
    return fronts, barns


def _select_shed(lot, near):
    choices = [s for s in SHEDS if s not in near]
    if not choices:
        raise ValueError("缺少相邻院棚变体 " + lot["building_id"])
    lot["shed"] = Random(seeded(lot["seed"], "WestYard")).choice(choices)


def _count_pairs(pairs):
    return sum(map(len, pairs.values()))


def _report(lots, fronts, barns, source):
    records = {}
    hashes = []
    for i, lot in enumerate(lots):
        shape = signature(lot)
        digest = terrace.signature(shape)
        if any(hashes[j] == digest for j in fronts[i]):
            raise ValueError("重复相邻立面 " + lot["building_id"])
        if i in barns and any(lots[j]["shed"] == lot["shed"] for j in barns[i]):
            raise ValueError("重复相邻院棚 " + lot["building_id"])
        hashes.append(digest)
        if i >= CORE:
            lot["facade_signature"] = digest
        records[lot["building_id"]] = dict(
            shape=shape,
            digest=digest,
            roof_ridge_m=lot["ridge_m"],
            normal=lot["street_normal_xy"],
            shed=lot.get("shed"),
            neighbors=[lots[j]["building_id"] for j in sorted(fronts[i])],
            near_sheds=[lots[j]["building_id"] for j in sorted(barns.get(i, ()))],
        )
    count = len(set(hashes))
    if count / len(lots) < MIN_RATIO:
        raise ValueError("可见形态的唯一率不足九成")
    return dict(
        total=len(lots),
        unique=count,
        unique_ratio=count / len(lots),
        singletons=sum(v == 1 for v in Counter(hashes).values()),
        previous_unique=len({terrace.signature(signature(lot)) for lot in source}),
        bay_changes=sum(
            a["design"]["bays"] != b["design"]["bays"] for a, b in zip(source, lots)
        ),
        roof_changes=sum(
            bool(a["design"]["dormer"]) != bool(b["design"]["dormer"])
            for a, b in zip(source, lots)
        ),
        adjacent_pairs=_count_pairs(fronts),
        matching_neighbors=0,
        near_shed_pairs=_count_pairs(barns),
        matching_sheds=0,
        shed_types=dict(Counter(lot["shed"] for lot in lots if "shed" in lot)),
        records=records,
    )


def prepare(plan):
    """读取原版地块表，返回应用建筑细节后的独立副本与正立面报告。布局缺失时中止。"""
    source = plan["lots"]
    lots = deepcopy(source)
    if len(lots) < CORE or len({lot["building_id"] for lot in lots}) != len(lots):
        raise ValueError("样板不完整或楼号重复")
    fronts, barns = _pairs(lots)
    for i, lot in enumerate(lots):
        if i >= CORE:
            _front(
                lot, {lots[j].get("front", {}).get("upper", "plain") for j in fronts[i]}
            )
        if i in barns:
            _select_shed(lot, {lots[j]["shed"] for j in barns[i]})
    return lots, _report(lots, fronts, barns, source)
