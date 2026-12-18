"""将十间室内和西集街导航写入独立的 Blender 步行包。"""

from pathlib import Path
import json
import sys
from shutil import copyfile

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
sys.path.insert(0, str(Path(__file__).resolve().parents[3] / "v13/tools"))
from inside.walk import route
from west.walk.package import FAIR_BOUNDS, SHARED, SPEC

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
BASE_WALK = ROOT / "v14/west/walk"
OFFSET = (-6, 2)
COUNTS = (7, 2)
ARCHIVE = ("__init__.py", "controls.py", "route.py", "guide.py", "detail.py")
DATA = ("plan.json", "house_colliders.json", "street_blockers.json", "rooms.json")


def _read(path):
    return json.loads(path.read_bytes())


def _rectangle(x0, y0, x1, y1):
    return [(x0, y0), (x1, y0), (x1, y1), (x0, y1)]


def compose(plan, houses, details, rooms):
    """保留其余房屋的旧足迹，仅对开放的十间屋改用真实墙、门和家具轮廓。"""
    if set(houses) != {lot["building_id"] for lot in plan["lots"]}:
        raise ValueError("碰撞资料与冻结布局不匹配")
    if set(rooms) != set(route.ORDER) or not details or not set(rooms) <= set(houses):
        raise ValueError("室内或街道数据不完整")
    outlines = [p for house, rows in houses.items() if house not in rooms for p in rows]
    outlines.extend(details)
    outlines.extend(_rectangle(*row) for row in FAIR_BOUNDS)
    for room in rooms.values():
        if not room["walls"] or not room["furniture"]:
            raise ValueError("室内缺少墙壁或陈设足迹")
        outlines.extend(room["walls"])
        outlines.extend(room["furniture"])
    block = _read(SPEC / "sample_block.json")
    size = block["cell_size_m"]
    minimum = [a + size * i for a, i in zip(block["bounds_m"][0], OFFSET)]
    maximum = [a + size * i for a, i in zip(minimum, COUNTS)]

    def relevant(poly):
        xs, ys = zip(*poly)
        return (
            min(xs) < route.EAST_X + 3
            and max(xs) > route.WEST_X - 3
            and min(ys) < 135
            and max(ys) > 68
        )

    width, points = route.street(plan)
    path, stops = route.paths(points, rooms)
    return dict(
        blockers=[poly for poly in outlines if relevant(poly)],
        cell_size_m=size,
        index_offset=OFFSET,
        bounds_m=[minimum, maximum],
        street_m=points,
        street_width_m=width,
        path=path,
        stops=stops,
        rooms={
            house: {k: v for k, v in row.items() if k not in {"items", "light", "fill"}}
            for house, row in rooms.items()
        },
        input_buildings=len(houses),
        input_street_polygons=len(details),
    )


def assemble(folder):
    """校验冻结数据、室内布置与首层动线，并写入两个启动入口及相对路径依赖。"""
    folder = Path(folder)
    data = compose(*[_read(folder / name) for name in DATA])
    walk = folder / "walk"
    walk.mkdir(exist_ok=True)
    (walk / "inside.json").write_text(
        json.dumps(data, ensure_ascii=False, allow_nan=False, separators=(",", ":"))
        + "\n",
        encoding="utf8",
    )
    route.load(walk)
    for file in ARCHIVE:
        copyfile(HERE / file, walk / file)
    for module in ("layout/street_height.py", "walk/navigation.py"):
        copyfile(SHARED / module, walk / Path(module).name)
    copyfile(BASE_WALK / "start.py", walk / "start.py")
    copyfile(BASE_WALK / "guide.py", walk / "tour.py")
    copyfile(BASE_WALK / "Start-Detail.cmd", folder / "Start-Detail.cmd")
    copyfile(HERE / "Start-Walk.cmd", folder / "Start-Walk.cmd")
    print("INSIDE_WALK_DATA", len(data["blockers"]), len(data["path"]), flush=True)


if __name__ == "__main__":
    assemble(Path(sys.argv[1]))
