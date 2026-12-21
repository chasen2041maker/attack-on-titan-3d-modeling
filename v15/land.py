"""制作北门河谷与南侧旷野单元，精模和步行共用可复现的植物分布。"""

from pathlib import Path
import json
import sys
import bpy

sys.path.insert(0, str(Path(__file__).resolve().parent))
sys.path.insert(1, str(Path(__file__).resolve().parents[1] / "v14"))
sys.path.insert(2, str(Path(__file__).resolve().parents[1] / "v13/tools"))

from math import ceil
from aotgen.core.geometry import Mesh, seeded
from clay.build import specification
from city.outskirts import palette, rampart
from avenue import surfaces
from quay.river.channel import Channel
from catalog import store
from reach import ground, relief, design, instances, soil, horizon
from reach.patina import weather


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
    if not walk:
        soil.tint(mats, folder, c)
        horizon.skywash(mats["distant"])
        weather(mats)
    collection = bpy.data.collections.new("Landscape_" + mode)
    bpy.context.scene.collection.children.link(collection)
    print("PLANTS", len(plant.items), flush=True)
    summary = {}
    for key, model in (
        ("North", north),
        ("South", south),
        ("Reach", relief.stream(c, seed, walk)),
        ("Wings", wings(c.shape, seed)),
        ("Spurs", horizon.hills(seed, walk)),
    ):
        obj = store(
            collection,
            mats,
            cfg["budgets"]["quality"]["texel_px_per_m"],
            "SG_" + key,
            model,
        )
        obj["basis"] = "推断"
        if key in {"Spurs", "North", "South"}:
            horizon.soften(obj.data)
        summary[key] = len(obj.data.polygons)
        print("GEOMETRY", key, len(model.faces), flush=True)
    maps = surfaces.embed(walk)
    if not walk:
        maps[soil.FILE]["source"] = "V15.1"
    spread = instances.load(collection, folder, plant.items, walk)
    record(
        folder,
        "land-" + mode,
        dict(
            geometry=summary,
            population=spread,
            maps=maps,
            shots=plant.shots,
            mountain_ridges_m=[row[0] for row in horizon.RIDGES],
            mask_px_m=0 if walk else soil.DENSITY,
        ),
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
