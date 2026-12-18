"""组装便携步行包，从 M4 的碰撞数据中去除旧画面边界，保留石桥与西码头。"""

import json
from pathlib import Path
import sys
from shutil import copyfile

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[2]
SHARED = REPO / "v13/tools/aotgen"
SPEC = REPO / "v13/spec/districts/shiganshina"
FILES = ("__init__.py", "route.py", "guide.py", "controls.py", "start.py", "detail.py")
ROADS = {"bridge_east", "quay_lane", "east_quay", "potters_lane", "east_bank"}
WEST = 103
EAST = 186


def _load(file):
    return json.loads(file.read_text(encoding="utf8"))


def _modules():
    sys.path.insert(0, str(REPO / "v14"))
    sys.path.insert(0, str(REPO / "v13/tools"))
    try:
        from quay.walk import route
        from aotgen.layout import waterfront_height

        return route, waterfront_height
    finally:
        del sys.path[:2]


def _within(poly):
    xs, ys = zip(*poly)
    return min(xs) < EAST and max(xs) > WEST and min(ys) < 168 and max(ys) > 23


def _landing_data(spec, plan, route):
    """逐条保留台阶至街心的真实铺路表面，路缘石断口按铺装网格取样。"""
    sys.path.insert(0, str(REPO / "v13/tools"))
    try:
        from aotgen.layout import streets
        from aotgen.core.geometry import Mesh
    finally:
        sys.path.pop(0)
    result = []
    block = spec["sample_block"]
    for name, centers, x0, x1 in (
        ("quay_lane", route.WEST_STAIRS, route.WEST_LANE, route.WEST_EDGE),
        ("east_bank", route.CARGO_Y, route.EAST_EDGE, 152),
    ):
        road = next(row for row in plan["roads"] if row["id"] == name)
        mesh = Mesh(845, 1)
        streets._run(mesh, road, plan["roads"], block)
        for y in centers:
            box = (x0, x1, y - 1, y + 1)
            result.append((box, _clip(mesh, box)))
    return result


def _clip(mesh, box):
    xmin, xmax, ymin, ymax = box
    result = []
    for face in mesh.faces:
        ring = [mesh.verts[i] for i in face]
        xs, ys, _ = zip(*ring)
        if min(xs) > xmax or max(xs) < xmin or min(ys) > ymax or max(ys) < ymin:
            continue
        for a, b in zip(ring[1:], ring[2:]):
            p = ring[0]
            if (
                abs((a[0] - p[0]) * (b[1] - p[1]) - (a[1] - p[1]) * (b[0] - p[0]))
                > 1e-8
            ):
                result.append([p, a, b])
    if not result:
        raise ValueError("未找到台阶出口路面")
    return result


def _rails(spec, waterfront):
    """四根扶手的底部立柱超出 V13 梯口范围，按立柱实体边缘向外扩张。"""
    x, _, _, pairs = waterfront.wharf(spec)
    end = x + waterfront.STAIRS_RUN
    for low, high in pairs:
        for y in (low, high):
            yield [
                (end + dx, y + dy)
                for dx, dy in (
                    (-0.10, -0.09),
                    (0.10, -0.09),
                    (0.10, 0.09),
                    (-0.10, 0.09),
                )
            ]


def compose(plan, houses, details):
    """整合新旧两岸的数据，网格原点沿用样板的负四十米。"""
    route, waterfront = _modules()
    shared = _load(SPEC / "sample_block.json")
    district = _load(SPEC / "district.json")
    if set(houses) != {item["building_id"] for item in plan["lots"]}:
        raise ValueError("碰撞与房屋编号不匹配")
    if not details:
        raise ValueError("码头陈设轮廓为空")
    spec = dict(sample_block=shared, district=district)
    polygons = [p for group in houses.values() for p in group if _within(p)]
    # 原样板东岸用墙、篱笆、树木和小棚作为边界，已撤去；西栈桥的渔具与货箱仍有碰撞。
    polygons.extend(
        p for p in details if _within(p) and max(x for x, y in p) < route.EAST_EDGE
    )
    polygons.extend(waterfront.bridge_blockers(spec))
    polygons.extend(waterfront.wharf_blockers(spec))
    polygons.extend(_rails(spec, waterfront))
    size = shared["cell_size_m"]
    ox, oy = shared["bounds_m"][0]
    roads = [row for row in plan["roads"] if row["id"] in ROADS]
    if len(roads) != len(ROADS):
        raise ValueError("桥头街道缺失")
    return dict(
        **spec,
        path=route.paths(plan),
        roads=roads,
        blockers=polygons,
        landings=_landing_data(spec, plan, route),
        cell_size_m=size,
        bounds_m=[[ox, oy], [ox + 6 * size, oy + 6 * size]],
        index_offset=[0, 0],
        input_street_polygons=len(details),
        input_buildings=len(houses),
        sample_edge_x=shared["bounds_m"][1][0],
    )


def assemble(folder):
    """将新旧格、碰撞与交互入口写入交付目录。只需前批交付的三份冻结输入。"""
    route, _ = _modules()
    folder = Path(folder)
    data = compose(
        *[
            _load(folder / file)
            for file in ("plan.json", "house_colliders.json", "street_blockers.json")
        ]
    )
    directory = folder / "walk"
    directory.mkdir(exist_ok=True)
    (directory / "quay.json").write_text(
        json.dumps(data, ensure_ascii=False, allow_nan=False, separators=(",", ":"))
        + "\n",
        encoding="utf8",
    )
    route.load(directory)
    for file in FILES:
        copyfile(HERE / file, directory / file)
    for launcher in ("Start-Walk.cmd", "Start-Detail.cmd"):
        copyfile(HERE / launcher, folder / launcher)
    for module in (
        "walk/navigation.py",
        "layout/street_height.py",
        "layout/waterfront_height.py",
    ):
        copyfile(SHARED / module, directory / Path(module).name)
    print("QUAY_WALK_DATA", len(data["blockers"]), len(data["path"]), flush=True)


if __name__ == "__main__":
    assemble(Path(sys.argv[1]))
