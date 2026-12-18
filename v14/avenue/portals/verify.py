"""核验承重面闭合、弧墙接缝和两座门洞实际净空。"""

from collections import Counter, defaultdict
from math import dist
from .shell import Shape
from .joinery import emblem

SHELL = (
    "KW_Maria",
    "KW_Watergate",
    "KW_Arc_East",
    "KW_Arc_West",
    "KW_InnerGate",
    "KW_SouthGate",
)
CLEAR_HEIGHT = 4.5
CLEAR_HALF = 5.0


def _topology(parts):
    edges = defaultdict(list)
    faces = set()
    for name in SHELL:
        m = parts[name]
        for f in m.faces:
            ring = [tuple(round(v, 7) for v in m.verts[i]) for i in f]
            key = tuple(sorted(ring))
            if key in faces:
                raise ValueError("发现重复墙芯面 " + name)
            faces.add(key)
            for a, b in zip(ring, ring[1:] + ring[:1]):
                edges[tuple(sorted([a, b]))].append((a, b, name))
    joints = Counter()
    for pair, links in edges.items():
        if len(links) != 2 or links[0][:2] != links[1][:2][::-1] or pair[0] == pair[1]:
            raise ValueError(("开边、重叠或法线反向", pair, links))
        names = sorted(item[2] for item in links)
        if names[-1] == "KW_Maria" and names[0].startswith("KW_Arc"):
            joints[names[0]] += 1
    if joints != {"KW_Arc_East": 6, "KW_Arc_West": 6}:
        raise ValueError(("收口承重边条数异常", joints))
    return dict(
        core_faces=len(faces),
        paired_edges=len(edges),
        unmatched_edges=0,
        duplicate_faces=0,
        joint_pairs=dict(joints),
    )


def _joints(s, parts):
    result = []
    for side, label in [(-1, "West"), (1, "East")]:
        main = set(parts["KW_Maria"].verts)
        arc = set(parts["KW_Arc_" + label].verts)
        keys = [
            (side * u, s.front(side * u), z)
            for u in (s.near, s.far)
            for z in (-3, 9.5, s.top)
        ]
        error = max(
            max(min(dist(p, q) for q in src) for src in [main, arc]) for p in keys
        )
        if error > 1e-6:
            raise ValueError(f"{label} 剖面不齐 {error}")
        result.append({"side": label, "max_deviation_m": error, "section_m": keys})
    return result


def _passage(parts, south):
    prefix = "KW_South" if south else "KW_Inner"
    near = 100
    for name, m in parts.items():
        if not name.startswith(prefix) and name not in (
            "KW_Maria",
            "KW_Arc_East",
            "KW_Arc_West",
            "KW_MariaFacing",
            "KW_ArcFacing",
        ):
            continue
        for f in m.faces:
            pts = [m.verts[i] for i in f]
            if min(p[2] for p in pts) > CLEAR_HEIGHT or max(p[2] for p in pts) < 0:
                continue
            if min(p[1] if south else -p[1] for p in pts) > -90:
                continue
            left = min(p[0] for p in pts)
            right = max(p[0] for p in pts)
            near = min(near, max(0, left, -right))
    if near < CLEAR_HALF or near >= 6:
        raise ValueError(("门洞净空异常", prefix, near))
    return round(near * 2, 6)


def check_walls(spec, parts):
    """由实际网格核对接墙、门洞和浮雕，异常直接报错。"""
    s = Shape.load(spec)
    metrics = _topology(parts)
    metrics["joints"] = _joints(s, parts)
    highest = max(z for m in parts.values() for _, _, z in m.verts)
    if abs(highest - s.top) > 1e-5:
        raise ValueError(("城墙高度错误", highest))
    metrics.update(height_m=highest, verified_clear_height_m=CLEAR_HEIGHT)
    for key, south in [("Inner", False), ("South", True)]:
        metrics[key + "_clear_width_m"] = _passage(parts, south)
        for face, back in [("City", False), ("Outer", True)]:
            m = parts["KW_" + key + "_Garrison_" + face]
            old = emblem(s, m.lod, south, back)
            if m.verts != old.verts or m.faces != old.faces or m.keys != old.keys:
                raise ValueError("驻屯双玫瑰与 M4 几何或材质分组不同")
    metrics["m4_emblems"] = 4
    return metrics
