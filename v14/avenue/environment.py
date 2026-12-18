"""从固定规格装配房屋、横街和保留区。双门由独立模块生成，旧封闭门不进入成品。"""

from collections import defaultdict
import math
import bpy
from aotgen.building import finished
from aotgen.core.dressing import displayed
from aotgen.layout import waterfront, market, finish
from aotgen.core.sectors import label
from clay.build import read
from clay.geometry import roads, _banks, SEED
from .surfaces import PREFIX


def neighbourhood(spec, plan, walk):
    """避开旧主路的埋地肩石与北端旧门槛。偏街继续按冻结路网定位。"""
    for name, m in roads(spec, plan):
        if name in {"ST_gate_road", "ST_gate_south", "ST_gate_north"}:
            continue
        if walk and min(abs(p[0]) for p in m.verts) > 65:
            continue
        finish.assign("SM_Streets", m)
        yield name, m
    site = _banks(spec)
    site.keys = ["dirt" if k == "soil" else k for k in site.keys]
    finish.assign("SM_Canal", site)
    yield "SM_Site", site
    if walk:
        return
    for key, mesh, _ in waterfront.features(spec, SEED, 1, relief=True):
        if key.startswith("KW_"):
            continue
        if key == "SM_Canal":
            _clear_north(mesh, spec)
        finish.assign(key, mesh)
        yield key, mesh
    for key, mesh, _ in market.market(spec, SEED, 1):
        finish.assign(key, mesh)
        yield key, mesh


def _clear_north(mesh, spec):
    # 旧码头库包含北门正前方四片地面、旧门槛和路缘。去除西岸部分，由本版单独铺设。
    north = spec["sample_block"]["bounds_m"][1][1]
    left = (
        spec["district"]["canal"]["center_x_m"]
        - spec["district"]["canal"]["width_m"] * 0.5
    )
    keep = []
    for i, f in enumerate(mesh.faces):
        points = [mesh.verts[j] for j in f]
        if min(p[1] for p in points) >= north and min(p[0] for p in points) < left - 1:
            continue
        keep.append(i)
    for key in ("faces", "keys", "uv"):
        data = getattr(mesh, key)
        setattr(mesh, key, [data[i] for i in keep])


def houses(plan, walk):
    lots = plan["lots"]
    for lot, next_lot in zip(lots, lots[1:] + [None]):
        x, y, _ = lot["front_center_m"]
        if walk and abs(x) > 65:
            continue
        if walk:
            level = 1 if abs(x) < 16 else 2
        else:
            level = (
                0
                if abs(x) < 18
                else 1
                if abs(x) < 68 or lot["archetype"] == "guild_hall"
                else 2
            )
        model, _, top = finished.house(lot, level, next_lot)
        if abs(top - lot["ridge_m"]) > 0.0001:
            raise ValueError(lot["building_id"])
        yield lot, model


def _prop_sets(source, walk):
    items = read(source / "dressing.json")["items"]
    rows = defaultdict(list)
    for i, item in enumerate(items):
        x, y, z = item["xyz"]
        if walk and (abs(x) > 16 or not displayed(item, 1)):
            continue
        if not walk and abs(x) > 34 and not displayed(item, 1):
            continue
        lod = 1 if walk or abs(x) > 34 else 0
        rows[item["asset"], lod].append((i, item))
    return rows


def _import_prop(base, entry, lod, palette, walk):
    path = base / entry["group"] / (entry["asset"] + ".blend")
    with bpy.data.libraries.load(str(path), link=True) as (_, dest):
        dest.meshes = [entry["levels"][lod]["name"]]
    mesh = dest.meshes[0]
    if not mesh or mesh.is_missing:
        raise ValueError(path.name)
    if walk:
        mesh = mesh.copy()
        for i, material in enumerate(mesh.materials):
            mesh.materials[i] = palette[material.name.removeprefix(PREFIX)]
    return mesh


def furnish(source, walk, palette, group):
    base = source / "v13/assets"
    index = {r["asset"]: r for r in read(base / "street_library.json")["assets"]}
    rows = _prop_sets(source, walk)
    for (key, level), positions in sorted(rows.items()):
        mesh = _import_prop(base, index[key], level, palette, walk)
        for i, r in positions:
            obj = bpy.data.objects.new(f"PR_{i:04}_{key}", mesh)
            obj.location = r["xyz"]
            obj.rotation_euler.z = r["yaw"]
            obj["aot_cell"] = r["cell"]
            obj["aot_item"] = r["key"]
            obj["host"] = r["host"]
            if r["key"] == "smoke":
                obj.visible_shadow = False
                obj.visible_diffuse = False
                obj.visible_glossy = False
            group.objects.link(obj)
    return sum(len(v) for v in rows.values())


def cell(point, grid):
    return label(
        tuple(
            math.floor((a - b) / grid["cell_size_m"])
            for a, b in zip(point, grid["bounds_m"][0])
        )
    )
