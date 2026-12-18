"""第 04 批河道、石桥、码头及北闸布景。"""

from .channel import Channel, check_water, ground, water
from .lock import lock
from .outflow import outflow
from .shore import banks, landmarks

__all__ = ["features", "check_water"]


def features(spec, plan, lod):
    """从冻结布局生成城区坐标网格。0 是精模，1 是实体浏览，规格不符时中止。"""
    if lod not in (0, 1):
        raise ValueError("河道支持 0 和 1 两档")
    c = Channel.load(spec)
    seed = plan["seed"]
    yield from ground(spec, c, seed, lod)
    yield from water(c, seed, lod)
    yield from landmarks(spec, seed, lod)
    yield from banks(spec, c, seed, lod)
    yield from lock(c, seed, lod)
    yield from outflow(c, seed, lod)
