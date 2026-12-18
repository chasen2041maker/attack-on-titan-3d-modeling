"""V14 第三批米制城墙，模型迭代器和验收入口。"""

from .shell import Shape, skeleton
from .masonry import gate_stone, facing, sluice
from .joinery import carpentry, emblem
from .verify import check_walls

__all__ = ["walls", "check_walls"]


def _project(s, arc, m):
    m.verts = [s.point(arc, *p) for p in m.verts]
    return m


def walls(spec, lod=0):
    """由城区规格生成墙、拱门、水闸和四面徽章。仅支持离线 0 和步行 1 两档。"""
    if lod not in (0, 1):
        raise ValueError("城墙仅有离线 0 和步行 1 两档")
    s = Shape.load(spec)
    for key, m, arc in skeleton(s, lod):
        yield key, _project(s, arc, m)
    yield "KW_Sluice", _project(s, False, sluice(s, lod))
    for prefix, arc in [("KW_Inner", False), ("KW_South", True)]:
        key, m = facing(s, arc, lod)
        yield key, _project(s, arc, m)
        yield prefix + "_Portal", _project(s, arc, gate_stone(s, lod))
        yield prefix + "_Leaves", _project(s, arc, carpentry(s, lod))
        for back, key in ((False, "City"), (True, "Outer")):
            yield prefix + "_Garrison_" + key, emblem(s, lod, arc, back)
