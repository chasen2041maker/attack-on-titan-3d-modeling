"""只统计独立库条目，保留原版道具可追踪的来源与落点。"""

from collections import Counter, defaultdict
from hashlib import sha256
from quay.build import read
from inside import wares


def catalog(m4, rooms):
    """给定 M4 目录和十间首层，返回可独立调用的器物列表及坐标。忽略植被、烟和单例。"""
    root = m4 / "v13/assets"
    source = read(root / "street_library.json")["assets"]
    pairs = Counter(row["key"] for row in source if row["kind"] == "prop")
    result = {}
    for row in source:
        if row["kind"] != "prop" or pairs[row["key"]] != 2:
            continue
        key = row["asset"]
        path = root / row["group"] / (key + ".blend")
        result[key] = dict(
            type=row["key"],
            variant=row["variant"],
            source="M4",
            file=path.relative_to(m4).as_posix(),
            sha256=sha256(path.read_bytes()).hexdigest(),
            positions=[],
        )
    if len(result) != 138:
        raise ValueError("原道具库不一致")
    for x in read(m4 / "dressing.json")["items"]:
        if x["asset"] in result:
            result[x["asset"]]["positions"].append(
                dict(xyz=x["xyz"], yaw=x["yaw"], host=x.get("host"))
            )
    new = wares.catalog()
    locations = defaultdict(list)
    for house, room in rooms.items():
        for item in room["items"]:
            locations[item["key"]].append(
                dict(xyz=item["xyz"], yaw=item["yaw"], host=house)
            )
    if set(locations) != set(new) or set(result) & set(new):
        raise ValueError("室内清单和摆放不匹配")
    for key, meta in new.items():
        result[key] = dict(meta, source="V14-06", positions=locations[key])
    if len(result) < 300:
        raise ValueError("独立道具不足")
    return result
