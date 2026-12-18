"""街道、桥与码头落脚面。交互和自动路测共用同一份导航输入。"""

import json
import math
from pathlib import Path

from .navigation import Navigation


STREET_VIEWS = ("G1", "G2", "G3", "G4")
VIEWS = (*STREET_VIEWS, "G5", "G6")
MAX_INTERVAL_M = 0.2
END_INSET_M = 5


def load_data(folder):
    """从 M2 所在目录读取导航。缺少文件、阻挡数据或规格不完整均拒绝漫游。"""
    data = json.loads((Path(folder) / "navigation.json").read_text(encoding="utf8"))
    if not data["blockers"] or not data["roads"]:
        raise ValueError("导航缺少碰撞或道路")
    for key in ("bounds_m", "cell_size_m"):
        if data[key] != data["sample_block"][key]:
            raise ValueError(f"导航与样板的 {key} 不一致")
    for name in VIEWS:
        pose(data, name)
    return data


def viewer(data):
    """返回使用桥坡、台阶和街面高度的步行控制器。打包后不依赖仓库。"""
    if __package__ == "walk":
        from .street_height import floor_height
        from .waterfront_height import walk_height
    else:
        from ..layout.street_height import floor_height
        from ..layout.waterfront_height import walk_height

    def surface(x, y):
        level = walk_height(x, y, data)
        if level is not None:
            return level
        return floor_height(x, y, data["roads"], data["sample_block"])

    return Navigation(data, surface)


def pose(data, name):
    """返回相机位置和单位朝向向量。镜头参数缺失或无效时停止。"""
    shot = data["shots"][name]
    eye = tuple(shot["eye_m"] if "eye_m" in shot else shot["position_m"])
    aim = shot["target_m"]
    length = math.dist(eye, aim)
    if len(eye) != 3 or not math.isfinite(length) or length <= 0:
        raise ValueError(f"机位无效 {name}")
    return eye, tuple((b - a) / length for a, b in zip(eye, aim))


def _inset(points):
    a, b = points[-2:]
    fraction = END_INSET_M / math.dist(a, b)
    if not 0 < fraction < 1:
        raise ValueError("测速折线末段过短")
    return points[:-1] + [tuple(i + (j - i) * fraction for i, j in zip(b, a))]


def route(data):
    """从 G1 沿主街抵达北端，再折回路口往返石桥，回到 G1。路口必须共享顶点。"""
    roads = {road["id"]: list(map(tuple, road["points_m"])) for road in data["roads"]}
    gate = next(road["id"] for road in data["roads"] if road["grade"] == "main")
    bridge = data["sample_block"]["bridge"]["road_id"]
    start = pose(data, "G1")[0][:2]
    main = roads[gate][roads[gate].index(start) :]
    crossing = next(p for p in main if p in roads[bridge])
    main = _inset(main)
    branch = _inset(roads[bridge][roads[bridge].index(crossing) :])
    junction = main.index(crossing)
    return (
        main
        + main[junction:-1][::-1]
        + branch[1:]
        + branch[-2::-1]
        + main[:junction][::-1]
    )


def steps(nodes, interval=MAX_INTERVAL_M):
    """按指定空间间距走完折线，每段端点必经。返回目标点、水平朝向和步长。"""
    for a, b in zip(nodes, nodes[1:]):
        length = math.dist(a, b)
        if length <= 0 or interval <= 0:
            raise ValueError("采样间距和线段长度必须为正")
        n = math.ceil(length / interval)
        x, y = ((j - i) / length for i, j in zip(a, b))
        for i in range(1, n + 1):
            target = (a[0] + x * length * i / n, a[1] + y * length * i / n)
            yield target, (x, y, 0.0), length / n


def check_starts(data):
    """验证主街、石桥、小巷、广场可作为步行起点。返回各点落地后的眼高坐标。"""
    walk = viewer(data)
    starts = {}
    for key in STREET_VIEWS:
        eye = pose(data, key)[0]
        starts[key] = walk.place(*eye[:2])
        if not starts[key]:
            raise ValueError(f"{key} 被碰撞体阻挡")
    return starts
