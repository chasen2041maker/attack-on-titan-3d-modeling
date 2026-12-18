"""将白模公共设施的构造类别映射至实际材料，并在切格前统一地面投影。"""

from math import dist

from aotgen.layout.street_height import BASE
from aotgen.core.geometry import cross, sub
from aotgen.materials.paving_mips import MIPS, PAVEMENT, PERIOD_M

WALL_KEYS = {"KW_Maria", "KW_InnerGate", "KW_Watergate"}
RIVER_KEYS = {"SM_Canal", "SM_Quay", "SM_StoneBridge"}
PERIOD = (1.5, 8.0, 16.0)


def _horizontal(points):
    # 独立于绕序，保留桥面与道路微坡，竖面、侧边和倒角使用局部切平面。
    for j in range(2, len(points)):
        normal = cross(sub(points[1], points[0]), sub(points[j], points[0]))
        if abs(normal[2]) > 1e-9:
            return abs(normal[2]) > 2 * max(abs(normal[0]), abs(normal[1]))
    return False


def balance(mesh, materials, budget):
    """按单元内各面的真实长度调整中远景基础图密度。瓦缝使用调用方保留的独立坐标。"""
    if mesh.lod == 0:
        return
    # 预留少量斜坡、非平面四边形分三角及单精度误差余量。
    target = budget["mid"] * 1.055 if mesh.lod == 1 else budget["far"][1] * 0.90
    factors = {
        k: target / (2048 * materials[k]["uv_repeat"])
        for k in set(mesh.keys)
        if k not in MIPS
    }
    for i, (key, face, uv) in enumerate(
        zip(mesh.keys, mesh.faces, mesh.uv, strict=True)
    ):
        if key in MIPS:
            # 原图与降采样图共用同一坐标，切格后不可改变石块尺寸。
            continue
        if key in {"water", "dirt"}:
            ratio = PERIOD[mesh.lod]
        else:
            farthest = max(range(1, len(face)), key=lambda j: dist(uv[0], uv[j]))
            ratio = dist(mesh.verts[face[0]], mesh.verts[face[farthest]]) / dist(
                uv[0], uv[farthest]
            )
        s = ratio * factors[key]
        mesh.uv[i] = [(u * s, v * s) for u, v in uv]


def _street(key, points):
    if key == "paving":
        return "dirt" if all(z == BASE for _, _, z in points) else "cobble"
    return "curb" if key in ("trim", "dark") else key


def _masonry(name, key, points):
    if key == "trim":
        return "curb"
    if name == "KW_InnerGate" and abs(points[0][0]) < 4 and 15 < points[0][2] < 25:
        if key == "stone" and points[0][1] < 174.97:
            return "shingle"
    return key


def assign(name, mesh):
    """按部件标识与真实材料区分湿岸、石块、土路和木构。保留整格裁剪前的连续 UV。"""
    step = PERIOD[mesh.lod]
    for i, (key, face) in enumerate(zip(mesh.keys, mesh.faces, strict=True)):
        points = [mesh.verts[j] for j in face]
        if name == "SM_Streets":
            key = _street(key, points)
        elif name in WALL_KEYS:
            key = _masonry(name, key, points)
        elif name in RIVER_KEYS:
            if key in ("stone", "dark", "wall"):
                key = "quay"
            elif key == "trim":
                key = "curb"
            elif key == "paving":
                key = "cobble"
        if key in PAVEMENT or key in {"water", "dirt"}:
            if _horizontal(points):
                period = PERIOD_M if key in PAVEMENT else step
                mesh.uv[i] = [(x / period, y / period) for x, y, _ in points]
                if key in PAVEMENT and mesh.lod:
                    key = f"{key}_L{mesh.lod}"
            else:
                key = "curb"
        mesh.keys[i] = key
