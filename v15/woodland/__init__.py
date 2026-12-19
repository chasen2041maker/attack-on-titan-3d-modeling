"""温带树种和丘顶老栎树。模块不依赖 bpy，场景按网格实例化。"""

from aotgen.core.geometry import Mesh
from . import boughs, spires
from .catalog import CONIFERS, ELDER, SPECIES, habit
from .timber import trunk

__all__ = ["SPECIES", "tree", "ancient"]


def _build(h, lod):
    if type(lod) is not int or lod not in range(4):
        raise ValueError("树木精度必须为整数 0 至 3")
    m = Mesh(h.seed, min(2, lod))
    trunk(m, h, lod)
    if h.species in CONIFERS:
        spires.crown(m, h, lod)
    else:
        boughs.spread(m, h, lod)
    return m


def tree(species: str, variant: int, lod: int) -> Mesh:
    """返回树根位于原点的米制网格。树种不在 SPECIES、变体不是 0–2、精度不是 0–3 时抛 ValueError。"""
    return _build(habit(species, variant), lod)


def ancient(lod: int) -> Mesh:
    """返回丘顶老栎树米制网格，精度不在 0–3 时抛 ValueError。"""
    return _build(ELDER, lod)
