"""拍摄时向画框外延续主墙，两端与既有墙翼共断面，不重复补端盖。"""

from math import ceil

from aotgen.core.geometry import Mesh, seeded
from .fields import EXTENT

SEGMENT_M = 7.65
BURIAL_M = 2.5
TREE_CLEARANCE_M = 12


def reserved(shape, x, y):
    """依据弧线和墙宽避开主墙外延的种植带。坐标为城区局部米制。"""
    if abs(x) < shape.far - TREE_CLEARANCE_M:
        return False
    center = shape.front(x) + shape.thickness / 2
    return abs(y - center) < shape.thickness / 2 + TREE_CLEARANCE_M


def _section(s, x):
    t, top = s.thickness, s.top
    # 沿用门楼的压顶出挑和勒脚高度，侧面一体放样，避免多层共面。
    profile = (
        (0, -BURIAL_M),
        (0, 2.24),
        (0, top - 1.02),
        (-0.285, top - 1.02),
        (-0.285, top - 0.46),
        (-0.42, top - 0.46),
        (-0.42, top),
        (0, top),
        (t, top),
        (t + 0.42, top),
        (t + 0.42, top - 0.46),
        (t + 0.285, top - 0.46),
        (t + 0.285, top - 1.02),
        (t, top - 1.02),
        (t, 2.24),
        (t, -BURIAL_M),
    )
    return [s.point(False, x, d, z) for d, z in profile]


def extension(shape, seed):
    """按主体曲率延伸到郊野外缘，超出接景边界的输入会报错。"""
    if not shape.far < EXTENT < shape.maria:
        raise ValueError("主墙延伸范围不在城区外缘与曲率半径之间")
    model = Mesh(seeded(seed, "BD_Maria"), 2)
    edge = ("quay", "wall", "curb", "curb", "stone", "stone", "stone")
    materials = (*edge, "wall", *reversed(edge))
    count = ceil((EXTENT - shape.far) / SEGMENT_M)
    for sign in (-1, 1):
        left = _section(shape, sign * shape.far)
        for j in range(1, count + 1):
            x = sign * (shape.far + j * (EXTENT - shape.far) / count)
            right = _section(shape, x)
            for i, mat in enumerate(materials):
                ring = [left[i], right[i], right[i + 1], left[i + 1]]
                model.face(mat, ring[::sign])
            left = right
    return model
