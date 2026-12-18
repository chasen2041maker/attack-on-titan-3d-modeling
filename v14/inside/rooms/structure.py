"""复用前批屋顶、楼上、街饰和后院，只替换可进入十户的首层。"""

from aotgen.building import finished, terrace
from west import homes
from west.homes import front, yard
from .layout import Shell
from . import hall, openings


class UpperStoreys(finished.StreetMesh):
    """在首层生成结束时清除实心体。保留旧序列的随机数状态，楼上、屋瓦和门前雨棚不重排。"""

    @property
    def front(self):
        return self._front

    @front.setter
    def front(self, value):
        self._front = value
        if value:
            self.storey += 1
        if value and self.storey == 2:
            for array in (self.verts, self.faces, self.keys, self.uv, self.openings):
                array.clear()

    def __init__(self, lot, lod):
        self.storey = 0
        super().__init__(lot, lod)
        self.design = lot["design"]


def _append(model, part):
    base = len(model.verts)
    model.verts.extend(part.verts)
    model.faces.extend(tuple(i + base for i in f) for f in part.faces)
    model.uv.extend(part.uv)
    model.keys.extend(part.keys)
    model.openings.extend(part.openings)


def house(lot, lod, nxt, plan):
    """返回世界网格、平面碰撞多边形、屋脊米数。非入户楼沿用前批；层数或院落失配时中止。"""
    key = lot["building_id"]
    if key not in plan:
        return homes.house(lot, lod, nxt)
    spec = plan[key]
    s = Shell(lot)
    design = lot["design"]
    m, top = terrace._shell(lot, design, lod, UpperStoreys(lot, lod))
    if m.storey != len(s.levels) or m.storey < 2:
        raise ValueError("旧街屋逐层接口已改变 " + key)
    solids = yard.build(m, lot)
    terrace._partition(m, lot, design, nxt)
    terrace._woodpile(m, lot, design, solids)
    front.add(m, lot, top)
    ground = openings.OpenMesh(lot["seed"], lod)
    openings.exterior(ground, s, spec["index"])
    hall.fit(ground, s, spec["index"])
    _append(m, ground)
    m.verts = [tuple(s.point(*p)) for p in m.verts]
    outside = [[tuple(s.point(*p)) for p in poly] for poly in solids[1:]]
    return m, [*spec["walls"], *spec["furniture"], *outside], top
