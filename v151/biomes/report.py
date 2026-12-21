"""从重新打开的 Blender 场景摘要与逐点表核算两档落点，绘制同尺度散布图。"""

from collections import Counter, defaultdict
import csv
import hashlib
import json
from math import hypot, dist
from pathlib import Path
import sys

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
sys.path.insert(1, str(Path(__file__).resolve().parents[2] / "v15"))
sys.path.insert(2, str(Path(__file__).resolve().parents[2] / "v14"))
sys.path.insert(3, str(Path(__file__).resolve().parents[2] / "v13/tools"))
from v151.biomes.context import river
from v151.biomes.heatmap import draw, histogram
from reach import groves
from reach.design import precision
import woodland
import farmstead

CULTIVATED = {"wheat", "hedge", *farmstead.KINDS}
TREES = frozenset((*woodland.SPECIES, "ancient"))
SUITED = {
    "bank": groves.BANK_TREES,
    "slope": groves.HIGHLAND_TREES,
    "valley": groves.LOWLAND_TREES,
}
INSPECTION_DISTANCE = 50


def read(file):
    return json.loads(file.read_bytes())


def inside(channel, p):
    """在北墙背面或局部半圆城区内部为真，北侧墙上缘随主墙弯曲。"""
    x, y, _ = p
    s = channel.shape
    return y >= s.front(x) or hypot(x, y - s.center) <= s.near


def cameras(base):
    specs = sorted((base / "frames").glob("*.json"))
    if not specs:
        raise ValueError("缺少原版实拍机位")
    return {p.stem: tuple(r[3] for r in read(p)["camera_matrix"][:3]) for p in specs}


def resolve(layout, walk):
    sets = defaultdict(list)
    for kind, v, p, a in layout:
        proto = f"AS_{kind}_{v}_L{precision(kind, p, walk)}"
        sets[proto].append(np.asarray([*p, *a], dtype=np.float32).tolist())
    doc = json.dumps(
        {k: sorted(v) for k, v in sets.items()},
        sort_keys=True,
        ensure_ascii=False,
        allow_nan=False,
        separators=(",", ":"),
    )
    return {k: len(v) for k, v in sets.items()}, hashlib.sha256(
        doc.encode()
    ).hexdigest()


def actual(root, mode, rows):
    instances, checksum = resolve(rows, mode == "walk")
    population = read(root / f"land-{mode}.json")["population"]
    measured = read(root / f"check-{mode}.json")["landscape"]
    if instances != population["instances"] or measured["sites_sha256"] != checksum:
        raise ValueError(("落点、角度或实际原型精度不一致", mode))
    return checksum


def account(channel, rows):
    zones = {name: Counter() for name in SUITED}
    outside = Counter()
    counts = Counter()
    points = []
    for k, _, p, _ in rows:
        counts[k] += 1
        if k in CULTIVATED and not inside(channel, p):
            outside[k] += 1
        if k in TREES:
            points.append((k, p))
        if k in woodland.SPECIES:
            zones[groves.habitat(channel, *p)][k] += 1
    bins = histogram(points)
    clustered = sum(n for n in bins.values() if n >= 10)
    return dict(
        trees=len(points),
        scrub=counts["scrub"],
        fern=counts["fern"],
        zone_species=zones,
        outside_forbidden=outside,
        outside_count=sum(outside.values()),
        dense_cell_pct=round(100 * clustered / len(points), 2),
    ), points


def inspect(channel, rows, eyes, mode, csv_writer):
    view = mode == "walk"
    grouped = defaultdict(Counter)
    for k, v, p, a in rows:
        lod = precision(k, p, view)
        zone = groves.habitat(channel, *p) if k in TREES else ""
        if k in woodland.SPECIES and k not in SUITED[zone]:
            raise ValueError(("生境不符", zone, k, p))
        for key, eye in eyes.items():
            if dist(eye, p) <= INSPECTION_DISTANCE:
                grouped[key]["L" + str(lod)] += 1
                if lod == 3:
                    raise ValueError(("近景机位简模", mode, key, p))
        csv_writer.writerow([mode, k, v, lod, *p, zone, int(inside(channel, p))])
    return {key: dict(grouped[key]) for key in eyes}


def main(base, after, target):
    channel = river()
    eyes = cameras(base)
    old, source = account(channel, read(base / "layout-city.json"))
    current = read(after / "layout-city.json")
    new, points = account(channel, current)
    if new["outside_count"]:
        raise ValueError(("墙外农业物件", new["outside_forbidden"]))
    target.mkdir(parents=True, exist_ok=True)
    result = dict(
        before=old,
        after=new,
        measured={},
        camera_radius_m=INSPECTION_DISTANCE,
        grid_m=50,
    )
    with (target / "sites.csv").open("w", encoding="utf8", newline="") as fp:
        writer = csv.writer(fp)
        writer.writerow(
            ["mode", "kind", "variant", "lod", "x", "y", "z", "zone", "inside"]
        )
        for mode in ("city", "walk"):
            rows = read(after / f"layout-{mode}.json")
            if [(k, v, p[:2]) for k, v, p, a in current] != [
                (k, v, p[:2]) for k, v, p, a in rows
            ]:
                raise ValueError("两档落点平面位置不同")
            result["measured"][mode] = dict(
                sites_sha256=actual(after, mode, rows),
                near=inspect(channel, rows, eyes, mode, writer),
                near_l3=0,
            )
    draw(channel, source, points, old, new, target / "heatmap.svg")
    (target / "counts.json").write_text(
        json.dumps(result, ensure_ascii=False, indent=2) + "\n", encoding="utf8"
    )
    print(
        "BIOMES_OK",
        old["outside_count"],
        new["outside_count"],
        new["trees"],
        new["dense_cell_pct"],
        len(eyes),
    )


if __name__ == "__main__":
    main(*map(Path, sys.argv[1:]))
