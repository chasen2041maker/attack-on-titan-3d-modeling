"""生成可移动的 Blender 主街步行包，复用 V13 的足迹求交与限步算法。"""

import json
from pathlib import Path
import sys
from shutil import copyfile

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[2]
SHARED = REPO / "v13/tools/aotgen"
FILES = ("__init__.py", "route.py", "controls.py", "start.py")


def _load(file):
    return json.loads(file.read_text(encoding="utf8"))


def _route():
    sys.path.insert(0, str(REPO / "v14"))
    sys.path.insert(0, str(REPO / "v13/tools"))
    try:
        from avenue.walk import route

        return route
    finally:
        del sys.path[:2]


def _branches(outlines):
    """保留 M4 西侧幼树的包围方向，补入中档树冠在肩高向外伸出的部分。"""
    for polygon in outlines:
        x = sum(a for a, b in polygon) / len(polygon)
        y = sum(b for a, b in polygon) / len(polygon)
        if abs(x + 4.22) < 0.01 and abs(y - 76.30) < 0.01:
            yield [[x + (a - x) * 1.20, y + (b - y) * 1.20] for a, b in polygon]
        else:
            yield polygon


def assemble(folder):
    """将固定原点、通行折线和道路附近楼房与陈设写入独立数据文件。"""
    route = _route()
    folder = Path(folder)
    plan = _load(folder / "plan.json")
    blockers = _load(folder / "house_colliders.json")
    shared = _load(SHARED.parents[1] / "spec/districts/shiganshina/sample_block.json")
    details = folder / "street_blockers.json"
    if set(blockers) != {lot["building_id"] for lot in plan["lots"]}:
        raise ValueError("建筑与碰撞索引不一致")
    extra = _load(details)
    if not extra:
        raise ValueError("主街陈设轮廓为空")
    margin = 20
    outlines = [poly for group in blockers.values() for poly in group] + list(
        _branches(extra)
    )
    local = [
        p
        for p in outlines
        if min(x for x, y in p) < margin and max(x for x, y in p) > -margin
    ]
    size = shared["cell_size_m"]
    ox, oy = shared["bounds_m"][0]
    data = dict(
        path=route.paths(plan),
        width_m=10.0,
        blockers=local,
        cell_size_m=size,
        bounds_m=[[ox, oy - size * 4], [ox + size * 2, oy + size * 5]],
        index_offset=[0, -4],
        input_street_polygons=len(extra),
        input_buildings=len(blockers),
    )
    directory = folder / "walk"
    directory.mkdir(exist_ok=True)
    (directory / "avenue.json").write_text(
        json.dumps(data, ensure_ascii=False, allow_nan=False, separators=(",", ":"))
        + "\n",
        encoding="utf8",
    )
    route.load(directory)
    for file in FILES:
        copyfile(HERE / file, directory / file)
    copyfile(HERE / "Start-Walk.cmd", folder / "Start-Walk.cmd")
    copyfile(SHARED / "walk/navigation.py", directory / "navigation.py")
    copyfile(SHARED / "layout/street_height.py", directory / "street_height.py")
    print("WALK_DATA", len(local), len(extra), len(data["path"]), flush=True)


if __name__ == "__main__":
    assemble(Path(sys.argv[1]))
