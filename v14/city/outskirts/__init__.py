"""城墙外短距离接景。只供第 08 批精模使用，不属于可进入的地图或原作定位。"""

from quay.river.channel import Channel
from .river import continuation, trim
from .fields import north, south
from .groves import growth, plant
from .palette import install
from .rampart import extension

__all__ = ["features", "install", "trim", "populate"]


def features(spec, plan):
    """返回可交给 District.mesh 的 LOD2 郊野。规格缺少城区或种子时抛错。"""
    c = Channel.load(spec)
    seed = plan["seed"]
    up, a = north(c, seed)
    down, b = south(c, seed)
    river = continuation(c, seed)
    hedges = growth(c, seed, a + b)
    yield "BD_Upland", up
    yield "BD_Downland", down
    yield "BD_Reach", river
    yield "BD_Hedges", hedges
    yield "BD_Maria", extension(c.shape, seed)


def populate(district):
    """按相同种子添加摄影用地表和共享树木，生成失败直接上报。"""
    parts = dict(features(district.spec, district.plan))
    plant(district, Channel.load(district.spec), parts)
    for key, model in parts.items():
        district.mesh("Backdrop", key, model)
