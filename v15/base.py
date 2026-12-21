"""从布局生成城区作为本轮中间产物。只在标准接缝处替换地面。"""

import sys
from pathlib import Path
import bpy

sys.path.insert(0, str(Path(__file__).resolve().parent))
sys.path.insert(1, str(Path(__file__).resolve().parents[1] / "v14"))
sys.path.insert(2, str(Path(__file__).resolve().parents[1] / "v13/tools"))
from city.assemble import City
from city import levels, fixtures
from inside.assemble import Interior
from west import residents
from quay.river.channel import Channel, TAIL_DEPTH
from quay.river.outflow import _section
from city.outskirts.river import MARGIN
from quay.river.shutter import configure
from reach.patina import weather


def clip(c, key, model):
    """保留城市原有水面，把河滩让给地形。按实际顶点筛选，不依赖顺序。"""

    def beyond(idx):
        x, y, _ = model.verts[idx]
        _, a, b = _section(c, y - c.north)
        return x <= a - MARGIN + 1e-5 or x >= b + MARGIN - 1e-5

    keep = []
    for i, f in enumerate(model.faces):
        if min(model.verts[j][1] for j in f) >= c.north + TAIL_DEPTH - 1e-6:
            continue
        if key == "SM_Tailbanks" and all(beyond(j) for j in f):
            continue
        keep.append(i)
    if len(keep) == len(model.faces) or not keep:
        raise ValueError("河岸裁切失败")
    for attr in ("faces", "keys", "uv"):
        items = getattr(model, attr)
        setattr(model, attr, [items[i] for i in keep])
    vertices = sorted({v for face in model.faces for v in face})
    remap = {v: i for i, v in enumerate(vertices)}
    model.verts = [model.verts[v] for v in vertices]
    model.faces = [tuple(remap[j] for j in face) for face in model.faces]


class District(City):
    def waterway(self):
        self.landscape = False
        Interior.waterway(self)
        self.landscape = not self.walk

    def mesh(self, group, key, model, point=(0, 0, 0)):
        if key in {"SM_Tailbanks", "SM_Site"}:
            clip(Channel.load(self.spec), key, model)
        return Interior.mesh(self, group, key, model, point)


def build(m4, folder, mode):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    d = District(m4, folder, mode == "walk", 8)
    if not d.walk:
        weather(d.palette)
    d.tag = "base-" + mode

    d.waterway()
    configure(d)
    d.street()
    d.gates()
    d.artillery()
    d.furnish()
    if d.walk:
        fixtures.merge(d)
        levels.assemble(d)
    else:
        residents.houses(d, d.building, d.select)
    d.scene["stage"] = "V15-BASE"
    d.save()


if __name__ == "__main__":
    m4, folder, mode = sys.argv[sys.argv.index("--") + 1 :]
    build(Path(m4), Path(folder), mode)
