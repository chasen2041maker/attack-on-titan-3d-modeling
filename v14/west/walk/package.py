"""保留西侧街区所需的足迹数据，输出完整可搬移的启动器及步行包。"""

import json
from pathlib import Path
from shutil import copyfile
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
sys.path.insert(0, str(Path(__file__).resolve().parents[3] / "v13/tools"))
from west.walk import route
from avenue.walk.package import _branches

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
SPEC = ROOT / "v13/spec/districts/shiganshina"
SHARED = ROOT / "v13/tools/aotgen"
FILES = ("__init__.py", "route.py", "controls.py", "detail.py", "guide.py", "start.py")
OFFSET = (-6, -4)
COUNTS = (8, 9)
FAIR_BOUNDS = ((-181, 119, -165, 125), (-198, 119, -190, 124))


def _load(file):
    return json.loads(file.read_bytes())


def compose(plan, houses, details, stalls):
    """沿用样板格网原点与所有真实足迹，过滤不可能触及的街区。"""
    if set(houses) != {item["building_id"] for item in plan["lots"]}:
        raise ValueError("房屋与碰撞编号不一致")
    if not details or not stalls:
        raise ValueError("陈设碰撞数据为空")
    block = _load(SPEC / "sample_block.json")
    size = block["cell_size_m"]
    low = [a + b * size for a, b in zip(block["bounds_m"][0], OFFSET)]
    high = [a + b * size for a, b in zip(low, COUNTS)]
    polygons = [p for group in houses.values() for p in group]
    polygons.extend(_branches(details))
    polygons.extend(stalls)
    for x0, y0, x1, y1 in FAIR_BOUNDS:
        polygons.append([(x0, y0), (x1, y0), (x1, y1), (x0, y1)])
    # 保留所有与开放道路有交集的街段碰撞，多余足迹不进入步行索引。
    local = [
        p for p in polygons if min(x for x, y in p) < 8 and max(x for x, y in p) > -310
    ]
    return dict(
        sample_block=block,
        road_grid=route.index(plan, block),
        path=route.paths(plan),
        cell_size_m=size,
        bounds_m=[low, high],
        blockers=local,
        index_offset=OFFSET,
        input_street_polygons=len(details),
        input_buildings=len(houses),
        input_trade_polygons=len(stalls),
    )


def assemble(folder):
    """读入三份冻结数据及本批商铺足迹，输出导航包。任何预设落脚点受阻都报错。"""
    from west import trade

    folder = Path(folder)
    data = compose(
        *[
            _load(folder / name)
            for name in ("plan.json", "house_colliders.json", "street_blockers.json")
        ],
        list(trade.footprints()),
    )
    directory = folder / "walk"
    directory.mkdir(exist_ok=True)
    (directory / "west.json").write_text(
        json.dumps(data, ensure_ascii=False, allow_nan=False, separators=(",", ":"))
        + "\n",
        encoding="utf8",
    )
    route.load(directory)
    for file in FILES:
        copyfile(HERE / file, directory / file)
    for launcher in ("Start-Walk.cmd", "Start-Detail.cmd"):
        copyfile(HERE / launcher, folder / launcher)
    for module in ("walk/navigation.py", "layout/street_height.py"):
        copyfile(SHARED / module, directory / Path(module).name)
    print("WEST_WALK_DATA", len(data["blockers"]), len(data["path"]), flush=True)


if __name__ == "__main__":
    assemble(Path(sys.argv[1]))
