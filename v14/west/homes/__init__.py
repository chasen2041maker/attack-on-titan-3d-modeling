"""05 批街坊立面与后院。公共山墙仍按前批地块顺序由相同住户生成。"""

from aotgen.building import finished, terrace
from . import front, yard
from .schedule import prepare

__all__ = ["prepare", "house"]


def house(lot, lod, nxt=None):
    """由 prepare 返回的地块和邻户生成世界坐标网格、原碰撞及屋脊米数；顺序错误时中止。"""
    design = lot["design"]
    skin = finished.StreetMesh(lot, lod)
    skin.design = design
    m, top = terrace._shell(lot, design, lod, skin)
    solids = yard.build(m, lot)
    terrace._partition(m, lot, design, nxt)
    terrace._woodpile(m, lot, design, solids)
    front.add(m, lot, top)
    x, y, _ = lot["front_center_m"]
    nx, ny = lot["street_normal_xy"]

    def xy(u, v):
        return x + ny * u + nx * v, y - nx * u + ny * v

    m.verts = [(*xy(u, v), z) for u, v, z in m.verts]
    return m, [[xy(*p) for p in poly] for poly in solids], top
