"""在重新打开的摄影或步行文件上测量驳船、石桥、水闸及河床，全程不保存模型。"""

import json
from math import ceil
from pathlib import Path
import sys

import bpy
from mathutils.bvhtree import BVHTree

sys.path.insert(0, str(Path(__file__).resolve().parent))
from control import BLADE, set_open

X = 130.0
LEVEL = -1.70
BOTTOM = -3.18
MAX_WAVE = 0.03
WIDTH = 29.08
GATE = (
    BLADE,
    "SM_Sluice_Spandrel",
    "SM_Sluice_Lift",
    "SM_Sluice_Gallery",
    "SM_Sluice_Watch",
    "KW_Watergate",
    "KW_Sluice",
)
BOATS = tuple("PR_Lighter%02d" % i for i in range(1, 4))
CHANNEL = (
    "SM_Canal",
    "SM_StoneBridge",
    "SM_Quay",
    "SM_Bank_West",
    "SM_Bank_East",
    "SM_Tailbanks",
    *GATE,
    *BOATS,
)
TEST_BAND = 8.50
SECTIONS = (
    ("石桥中孔（码头以南）", 23.3, 31.3),
    ("引桥至码头", 31.3, 47.0),
    ("码头沿线", 47.0, 89.0),
    ("码头至北闸", 89.0, 172.5),
    ("北闸通航位", 172.5, 192.3),
    ("闸后接河", 192.3, 204.0),
)


def world(obj):
    matrix = obj.matrix_world
    return [matrix @ v.co for v in obj.data.vertices]


def tree(scene, keys):
    pts = []
    faces = []
    for key in keys:
        obj = scene.objects[key]
        if obj.hide_render or obj.hide_viewport or obj.hide_get():
            raise ValueError(("不应隐藏", key))
        shift = len(pts)
        pts.extend(world(obj))
        faces.extend(tuple(shift + i for i in f.vertices) for f in obj.data.polygons)
    return BVHTree.FromPolygons(pts, faces)


def dimensions(scene, key):
    pts = world(scene.objects[key])
    x, y, z = zip(*pts)
    return dict(
        id=key,
        beam_m=max(x) - min(x),
        length_m=max(y) - min(y),
        draft_m=LEVEL - min(z),
        air_draft_m=max(z) - LEVEL,
    )


def samples(lo, hi, step):
    n = ceil((hi - lo) / step)
    for i in range(n + 1):
        yield lo + (hi - lo) * i / n


def shoot(bvh, x, y, z, direction, length=40):
    return bvh.ray_cast((x, y, z), direction, length)[3]


def opacity(bvh):
    # 自北向南覆盖全宽，从河床至拱顶。另向两侧各偏移约五度，避免只测试轴线。
    checks = []
    for dx, dz in [(0, 0), (0.08, 0), (-0.08, 0), (0, 0.08), (0, -0.08)]:
        count = hits = 0
        for x in samples(-WIDTH / 2 + 0.04, WIDTH / 2 - 0.04, 0.11):
            for z in samples(BOTTOM + 0.04, 10.98, 0.11):
                ray = shoot(bvh, X + x - 20 * dx, 196.8, z - 20 * dz, (dx, -1, dz), 28)
                hits += int(ray is not None)
                count += 1
        checks.append(
            dict(
                direction=[dx, -1, dz], samples=count, hits=hits, hit_rate=hits / count
            )
        )
    return checks


def passage(bvh):
    count = hits = 0
    for x in samples(-TEST_BAND, TEST_BAND, 0.12):
        for z in samples(BOTTOM + 0.04, 3.45, 0.11):
            hits += int(shoot(bvh, X + x, 196.8, z, (0, -1, 0), 28) is not None)
            count += 1
    return dict(samples=count, hits=hits, hit_rate=hits / count)


def station(bvh, name, lo, hi, width, air, draft):
    # 测量最宽驳船的整个横断面，不只测中轴一条射线。上方开敞记 null。
    overhead = []
    bed = []
    corridors = []
    count = 0
    for y in samples(lo, hi, 0.21):
        for x in samples(X - width / 2, X + width / 2, 0.125):
            depth = shoot(bvh, x, y, LEVEL, (0, 0, -1))
            top = shoot(bvh, x, y, LEVEL, (0, 0, 1))
            if depth is None:
                raise ValueError(("河床中断", x, y))
            bed.append(depth)
            if top is not None:
                overhead.append(top)
            count += 1
        for z in samples(LEVEL - draft - MAX_WAVE, LEVEL + air + MAX_WAVE, 0.1):
            for s in (-1, 1):
                d = shoot(bvh, X, y, z, (s, 0, 0))
                if d is not None:
                    corridors.append(2 * d)
    high = min(overhead) if overhead else None
    return dict(
        section=name,
        y_range_m=[lo, hi],
        vertical_samples=count,
        centered_width_m=min(corridors) if corridors else None,
        freeboard_m=high,
        vertical_margin_m=high - air - MAX_WAVE if high is not None else None,
        depth_m=min(bed),
        keel_margin_m=min(bed) - draft - MAX_WAVE,
    )


def inspect(scene):
    blade = scene.objects[BLADE]
    if (
        abs(blade.location.z) > 0.0001
        or blade.users_collection[0].name != "SluiceBlade"
    ):
        raise ValueError("水闸初态或独立集合有误")
    vessels = [dimensions(scene, key) for key in BOATS]
    beam = max(b["beam_m"] for b in vessels)
    air = max(b["air_draft_m"] for b in vessels)
    draft = max(b["draft_m"] for b in vessels)
    z = min(v.z for v in world(blade))
    origin = blade.location.copy()
    try:
        closed = tree(scene, GATE)
        rays = opacity(closed)
        blocked = passage(closed)
        raised = set_open(scene, True)
        opened = passage(tree(scene, GATE))
        bvh = tree(scene, CHANNEL)
        sections = [station(bvh, *row, beam, air, draft) for row in SECTIONS]
    finally:
        blade.location = origin
        bpy.context.view_layer.update()
    ok = all(r["hits"] == r["samples"] for r in rays)
    ok = (
        ok
        and blocked["hits"] == blocked["samples"]
        and opened["hits"] == 0
        and z <= BOTTOM
    )
    for sec in sections:
        room = sec["vertical_margin_m"]
        width = sec["centered_width_m"]
        ok = (
            ok
            and sec["keel_margin_m"] > 0
            and (room is None or room > 0)
            and (width is None or width > beam)
        )
    return dict(
        status="PASS" if ok else "FAIL",
        units="m",
        name=Path(bpy.data.filepath).name,
        level_m=LEVEL,
        allowance_m=MAX_WAVE,
        closed_bottom_m=z,
        raised_bottom_m=z + raised,
        lift_m=raised,
        boats=vessels,
        closed_rays=rays,
        closed_passage=blocked,
        open_passage=opened,
        sections=sections,
    )


def run(scene, path):
    data = inspect(scene)
    path.write_text(
        json.dumps(data, ensure_ascii=False, allow_nan=False, indent=2) + "\n",
        encoding="utf8",
    )
    if data["status"] != "PASS":
        raise ValueError("水道复验未通过，请查结果文件")
    print(
        "WATER_OK",
        data["name"],
        len(data["boats"]),
        sum(v["samples"] for v in data["closed_rays"]),
    )


if __name__ == "__main__":
    run(bpy.context.scene, Path(sys.argv[-1]))
