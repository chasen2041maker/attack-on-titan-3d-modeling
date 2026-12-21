"""按主街、渡口和街市的实际位置分配展示窗，保留原有生产用途、门洞和院落。"""

from collections import Counter

from aotgen.building import terrace
from aotgen.core.geometry import seeded
from . import schedule

DISPLAY_RATIO = 0.25
QUAYS = {
    "east_quay",
    "quay_lane",
    "fisher",
    "barge",
    "bridge_west",
    "bridge_east",
    "bridge_road",
}
MARKETS = {"market_road", "market_west", "commons", "east_common", "drapers", "mercer"}
QUAY_WEST = 97
QUAY_EAST = 169
QUAY_SOUTH = -10
QUAY_NORTH = 125


def district(lot):
    x, y, _ = lot["front_center_m"]
    if lot["grade"] == "main":
        return "avenue"
    if lot["road_id"] in QUAYS or (
        QUAY_WEST < x < QUAY_EAST and QUAY_SOUTH < y < QUAY_NORTH
    ):
        return "quay_bridge"
    if lot["road_id"] in MARKETS:
        return "market"
    return "other"


def priority(lot, rooms):
    if lot["building_id"] in rooms:
        return -1, 0
    rank = {"avenue": 0, "quay_bridge": 1, "market": 2, "other": 3}[district(lot)]
    rank += int(lot["grade"] == "alley") + int(
        lot["archetype"] == "workshop" and rank > 1
    )
    return rank, seeded(lot["seed"], "frontage")


def tally(lots):
    merch = [lot for lot in lots if schedule.signature(lot)["ground"] == "display"]
    return dict(
        display=len(merch),
        by_zone=dict(Counter(district(lot) for lot in merch)),
        awnings=sum(lot["design"]["awning"] for lot in merch),
        roof_materials=dict(Counter(lot["design"]["tiles"] for lot in lots)),
    )


def trim_count(lots):
    """统计完整正立面各层装饰斜撑。后墙、山墙、挑梁、盲窗格另计。"""
    return sum(
        lot["floors"]
        * (lot["design"]["bays"] if lot["design"]["pattern"] == 2 else 1)
        * (1 if lot.get("quiet_avenue") else 2)
        for lot in lots
        if lot["grade"] == "main"
    )


def revise(lots, rooms, report):
    """修改完整街区构建副本并返回可见形态报告。若出现相邻同型或错分室内则失败。"""
    before = tally(lots)
    before["avenue_face_braces"] = trim_count(lots)
    merchants = [lot for lot in lots if lot["archetype"] in schedule.SHOPS]
    goal = round(DISPLAY_RATIO * len(lots))
    keys = {
        lot["building_id"]
        for lot in sorted(merchants, key=lambda item: priority(item, rooms))[:goal]
    }
    for lot in lots:
        if lot["grade"] == "main":
            lot["quiet_avenue"] = True
        if lot["archetype"] not in schedule.SHOPS:
            continue
        chosen = lot["building_id"] in keys
        lot["street_display"] = chosen
        if not chosen:
            if lot["building_id"] in rooms:
                raise ValueError("可进入的店面须保留")
            lot["design"]["awning"] = False
            front = lot.get("front")
            if front and front["base"] in ("shelf", "scallop"):
                front["base"] = "plain" if lot["seed"] % 2 else "transom"
    rec = report["records"]
    for lot in lots:
        key = lot["building_id"]
        shape = schedule.signature(lot)
        digest = terrace.signature(shape)
        if any(rec[n]["digest"] == digest for n in rec[key]["neighbors"]):
            raise ValueError("修正后相邻同型 " + key)
        rec[key].update(
            shape=shape, digest=digest, roof_material=lot["design"]["tiles"]
        )
        lot["facade_signature"] = digest
    after = tally(lots)
    after["avenue_face_braces"] = trim_count(lots)
    counts = Counter(r["digest"] for r in rec.values())
    if len(counts) < schedule.MIN_RATIO * len(lots) or after["display"] != goal:
        raise ValueError("展示窗总数或立面多样性不足")
    report.update(
        unique=len(counts),
        unique_ratio=len(counts) / len(lots),
        singletons=sum(c == 1 for c in counts.values()),
        street_review=dict(
            before=before,
            after=after,
            avenue_houses=sum(item["grade"] == "main" for item in lots),
            roof_note="roof、tile、slate 为主坡面瓦材色组，均使用陶瓦贴图。按房屋栋数统计。",
            brace_note="正立面各层装饰斜撑全精度构件数。不含盲窗、山墙、挑梁和侧后墙。",
        ),
    )
    return report
