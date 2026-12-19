"""制作北门河谷与南侧旷野单元，精模和步行共用可复现的植物分布。"""

from pathlib import Path
import json
import sys
import bpy

sys.path.insert(0, str(Path(__file__).resolve().parent))
sys.path.insert(1, str(Path(__file__).resolve().parents[1] / "v14"))
sys.path.insert(2, str(Path(__file__).resolve().parents[1] / "v13/tools"))

from math import ceil, cos, sin
from aotgen.core.geometry import Mesh, seeded
from clay.build import specification
from city.outskirts import palette, rampart
from avenue import surfaces
from quay.river.channel import Channel
from catalog import store
from reach import ground, relief, design, instances


def wings(s, seed):
    m = Mesh(seeded(seed, "Wings"), 2)
    edge = ("quay", "wall", "curb", "curb", "stone", "stone", "stone")
    colors = (*edge, "wall", *reversed(edge))
    count = ceil((relief.SPAN - s.far) / rampart.SEGMENT_M)
    for sign in (-1, 1):
        prev = rampart._section(s, sign * s.far)
        for j in range(1, count + 1):
            xx = sign * (s.far + j * (relief.SPAN - s.far) / count)
            pts = rampart._section(s, xx)
            for i, color in enumerate(colors):
                ring = [prev[i], pts[i], pts[i + 1], prev[i + 1]]
                m.face(color, ring[::sign])
            prev = pts
    return m


def hills(seed):
    from math import tau

    m = Mesh(seeded(seed, "Spurs"), 2)
    previous = None
    for k in range(23):
        row = []
        for j in range(390):
            a = j * tau / 390
            t = k / 22
            radius = 1415 + 563 * t
            x = radius * cos(a)
            y = radius * sin(a)
            z = -22 + t**1.19 * (
                109
                + 27 * cos(a * 5 + 0.73)
                + 20 * sin(a * 12)
                + 10 * sin(a * 27 + 0.043 * k)
                + 3 * cos(a * 52 - 0.068 * k)
                + 1.3 * sin(a * 106)
            )
            row.append((x, y, z))
        if previous:
            for i in range(len(row)):
                key = "distant"
                m.poly(
                    key,
                    [previous[i - 1], row[i - 1], row[i], previous[i]],
                    [(0, 1, 2), (0, 2, 3)],
                )
        previous = row
    return m


def materials(m4, folder, walk):
    mats = surfaces.load(m4, folder, walk)
    if walk:
        for key, (a, b) in palette.FIELDS.items():
            mat = bpy.data.materials.new("Field_" + key)
            mat.diffuse_color = (*(0.56 * x + 0.44 * y for x, y in zip(a, b)), 1)
            mat["uv_repeat"] = 1.0
            mats[key] = mat
    else:
        palette.install(mats)
    d = bpy.data.materials.new("Distant blue hills")
    d["uv_repeat"] = 1.0
    d.diffuse_color = (0.184, 0.279, 0.35, 1)
    if not walk:
        d.use_nodes = True
        n = d.node_tree.nodes.get("Principled BSDF")
        n.inputs["Roughness"].default_value = 1
        n.inputs["Base Color"].default_value = d.diffuse_color
    mats["distant"] = d
    return mats


def record(folder, name, data):
    path = folder / (name + ".json")
    path.write_text(
        json.dumps(data, ensure_ascii=False, allow_nan=False, separators=(",", ":"))
        + "\n",
        encoding="utf8",
    )


def assemble(m4, folder, mode):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    walk = mode == "walk"
    cfg = specification()
    c = Channel.load(cfg)
    seed = 845
    north = relief.north(c, seed, walk)
    south = relief.south(c, seed)
    tiles = [north, south]
    data = ground.encode(tiles, walk=False)
    height = ground.Surface(ground.ROW.iter_unpack(data[8:]))
    plant = design.Planting(c, height, seed)
    exterior = plant.create()
    if walk:
        (folder / "walk/relief.bin").write_bytes(ground.encode(tiles, walk=True))
        record(folder / "walk", "exterior", exterior)
    record(folder, "layout-" + mode, plant.items)
    mats = materials(m4, folder, walk)
    collection = bpy.data.collections.new("Landscape_" + mode)
    bpy.context.scene.collection.children.link(collection)
    print("PLANTS", len(plant.items), flush=True)
    summary = {}
    for key, model in (
        ("North", north),
        ("South", south),
        ("Reach", relief.stream(c, seed, walk)),
        ("Wings", wings(c.shape, seed)),
        ("Spurs", hills(seed)),
    ):
        obj = store(
            collection,
            mats,
            cfg["budgets"]["quality"]["texel_px_per_m"],
            "SG_" + key,
            model,
        )
        obj["basis"] = "推断"
        if key == "Spurs":
            obj.data.polygons.foreach_set("use_smooth", [True] * len(obj.data.polygons))
        summary[key] = len(obj.data.polygons)
        print("GEOMETRY", key, len(model.faces), flush=True)
    maps = surfaces.embed(walk)
    spread = instances.load(collection, folder, plant.items, walk)
    record(
        folder,
        "land-" + mode,
        dict(geometry=summary, population=spread, maps=maps, shots=plant.shots),
    )
    bpy.context.view_layer.update()
    bpy.context.preferences.filepaths.save_version = 0
    file = folder / f"fields-{mode}.blend"
    if bpy.ops.wm.save_as_mainfile(
        filepath=str(file), relative_remap=False, compress=True
    ) != {"FINISHED"}:
        raise IOError(file)
    print("FIELDS", mode, file.stat().st_size, flush=True)


if __name__ == "__main__":
    m4, folder, mode = sys.argv[sys.argv.index("--") + 1 :]
    assemble(Path(m4), Path(folder), mode)
