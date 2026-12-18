"""V14 第 03 批，主街与扩建段临街陈设。"""

from .pavement import Axis, pavement, REQUIRED_HALF
from .furnish import dressing


def avenue(spec, plan, lod):
    """按样板、扩城地块与层级返回城区米制网格。0 为精模，1 为步行档。"""
    if lod not in (0, 1):
        raise ValueError("主街只提供精模和步行档")
    axis = Axis(spec, plan)
    seed = plan["seed"]
    yield from pavement(axis, lod, seed)
    for name, m in dressing(axis, plan, lod, seed):
        if any(abs(x - axis.point(0, y, 0)[0]) < REQUIRED_HALF for x, y, z in m.verts):
            raise ValueError(f"{name} 侵入主街净通行带")
        yield name, m
