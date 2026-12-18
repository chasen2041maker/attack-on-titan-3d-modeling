"""将五条原始走测路线、两处折返段和十间室内装进同一格网。"""

from pathlib import Path
from shutil import copyfile
import json
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
sys.path.insert(0, str(Path(__file__).resolve().parents[3] / "v13/tools"))
from aotgen.walk import route as sample
from aotgen.layout import waterfront_height
from avenue.walk import route as avenue
from avenue.walk.package import _branches
from quay.walk import package as quay
from west import trade
from west.walk.package import FAIR_BOUNDS, SHARED
from inside.walk import package as indoor
from city.walk import route

HERE = Path(__file__).resolve().parent
BASE = HERE.parents[1]
OFFSET = (-7, -4)
COUNTS = (16, 9)
OLD_EDGES = {286, 287, 288, 289, 293, 294, 503}


def _read(path):
    return json.loads(path.read_bytes())


def _obstacles(plan, houses, details, rooms, water):
    for house, rows in houses.items():
        if house not in rooms:
            yield from rows
    for room in rooms.values():
        yield from room["walls"]
        yield from room["furniture"]
    for i, row in enumerate(_branches(details)):
        if i not in OLD_EDGES and max(x for x, y in row) < route.quayside.EAST_EDGE:
            yield row
    yield from waterfront_height.bridge_blockers(water)
    yield from waterfront_height.wharf_blockers(water)
    yield from quay._rails(water, waterfront_height)
    yield from trade.footprints()
    for x, y, u, v in FAIR_BOUNDS:
        yield [(x, y), (u, y), (u, v), (x, v)]


def compose(plan, houses, details, rooms, m4):
    """以完整拓扑和门房数据替换历史断面，保留 M4 原始走线与六台参考相机。"""
    if m4["roads"] != plan["roads"][: len(m4["roads"])]:
        raise ValueError("样板道路与当前街段不匹配")
    water = quay.compose(plan, houses, details)
    inside = indoor.compose(plan, houses, details, rooms)
    for part in (water, inside):
        part.pop("blockers")
    west = route.western
    bank = route.quayside
    routes = dict(
        m4=sample.route(m4),
        gates=avenue.paths(plan),
        quay=water["path"],
        west=west.paths(plan),
        inside=inside["path"],
        turns=west.turn_path(),
        bridge_turns=bank.turn_path(),
    )
    shots = {
        key: dict(
            eye_m=item["position_m"], target_m=item["target_m"], lens=item["lens_mm"]
        )
        for key, item in m4["shots"].items()
    }
    for key in route.OUTDOOR[4:]:
        _, xy, target = (west.VIEWS if key in west.VIEWS else bank.VIEWS)[key]
        eye = bank.pose(water, key)[0] if key in bank.VIEWS else (*xy, route.EYE_M)
        shots[key] = dict(eye_m=eye, target_m=target, lens=route.LENS)
    block = m4["sample_block"]
    size = block["cell_size_m"]
    minimum = [a + size * i for a, i in zip(block["bounds_m"][0], OFFSET)]
    maximum = [a + size * i for a, i in zip(minimum, COUNTS)]
    roads = [*plan["roads"], dict(width_m=west.ARC_WIDTH, points_m=west.ARC_LINK)]
    roads.append(dict(width_m=10.0, points_m=routes["gates"]))
    return dict(
        routes=routes,
        path=routes["m4"],
        shots=shots,
        inside=inside,
        quay=water,
        blockers=list(_obstacles(plan, houses, details, rooms, water)),
        sample_block=block,
        road_grid=route.index(roads, block),
        index_offset=OFFSET,
        bounds_m=[minimum, maximum],
        cell_size_m=size,
        input_buildings=len(houses),
    )


def assemble(folder, m4=None):
    """从 06 批相同输入和 M4 导航原件重建完整独立包，脚本均在包内。"""
    folder = Path(folder)
    source = Path(m4) if m4 else folder
    data = compose(
        *[_read(folder / name) for name in indoor.DATA],
        _read(source / "navigation.json"),
    )
    directory = folder / "walk"
    directory.mkdir(exist_ok=True)
    (directory / "city.json").write_text(
        json.dumps(data, ensure_ascii=False, allow_nan=False, separators=(",", ":"))
        + "\n",
        encoding="utf8",
    )
    route.load(directory)
    for name in ("__init__.py", "route.py", "controls.py", "detail.py", "start.py"):
        copyfile(HERE / name, directory / name)
    for path, name in (
        ("inside/walk/guide", "guide"),
        ("west/walk/guide", "tour"),
        ("inside/walk/route", "interior"),
        ("west/walk/route", "western"),
        ("quay/walk/route", "quayside"),
        ("city/levels/switch", "switch"),
    ):
        copyfile(BASE / (path + ".py"), directory / (name + ".py"))
    for name in (
        "walk/navigation.py",
        "layout/street_height.py",
        "layout/waterfront_height.py",
    ):
        copyfile(SHARED / name, directory / Path(name).name)
    copyfile(HERE / "Start-Walk.cmd", folder / "Start-Walk.cmd")
    copyfile(BASE / "west/walk/Start-Detail.cmd", folder / "Start-Detail.cmd")
    print("CITY_WALK_DATA", len(data["blockers"]), len(data["routes"]), flush=True)


if __name__ == "__main__":
    assemble(*sys.argv[1:])
