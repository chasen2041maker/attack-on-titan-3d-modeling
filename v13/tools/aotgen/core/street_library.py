"""M4 装饰资产库。每件实物保留三档独立网格，布景只引用库。"""

import math

import bpy
import numpy as np

from .assembly import catalog_id, dump
from .block_assets import _geo, record
from .geometry import Mesh
from .library_io import mark, _write
from .shelter import bake
from ..layout.elmtree import elm, orchard, shed, garden_wall
from ..layout.finish import balance
from ..materials import street
from ..props import catalog

DECOR = {
    "smoke",
    "rope",
    "vine",
    "weeds",
    "reeds",
    "rock",
    "rubble",
    "flower_box",
    "clothesline",
    "lantern",
    "canopy",
    "flag",
    "pennants",
    "sign",
    "quilt",
    "seal",
    "litter",
    "chaff",
    "wash",
    "dust",
}
SPECIAL = {
    "elm": ("VG_Elm_A", "巷口榆树"),
    "smoke": ("SM_Cookhouse_A", "烟囱轻烟"),
    "seal": ("PR_BakerMark_A", "行会店徽"),
    "litter": ("PR_Litter_A", "街边碎屑"),
    "chaff": ("PR_Straw_A", "麦秸残屑"),
}
CATEGORIES = ("kits/building", "materials", "props", "vegetation")
SPECIAL.update(orchard=("VG_Hedge_A", "院墙绿篱"), shed=("PR_Shed_A", "木工作棚"))
SPECIAL["garden_wall"] = ("PR_GardenWall_A", "作坊院墙")


def _special(key, seed, lod):
    if key == "elm":
        return elm(seed, lod)
    if key == "orchard":
        return orchard(seed, lod)
    if key == "shed":
        return shed(seed, lod)
    if key == "garden_wall":
        return garden_wall(seed, lod)
    m = Mesh(seed + 17, lod)
    if key == "smoke":
        m.face(
            "smoke", [(-0.84, 0, 0), (2.66, 0, 0), (2.66, 0, 7.34), (-0.84, 0, 7.34)]
        )
    elif key == "seal":
        for s in (-1, 1):
            for i in range(5):
                a = (i - 2) * 0.055
                m.beam(
                    "brass",
                    (s * 0.07, a, 0.052),
                    (s * 0.07, a + 0.023, 0.114 + i % 2 * 0.025),
                    0.015,
                    bevel=0,
                )
            for i in range(9):
                a = i * math.tau / 9
                m.beam(
                    "chalk2",
                    (s * 0.07, 0.187 * math.sin(a), 0.216 + 0.187 * math.cos(a)),
                    (
                        s * 0.07,
                        0.187 * math.sin(a + 0.7),
                        0.216 + 0.187 * math.cos(a + 0.7),
                    ),
                    0.017,
                    bevel=0,
                )
            m.beam(
                "brass", (s * 0.071, 0, 0.107), (s * 0.071, 0, 0.352), 0.014, bevel=0
            )
            for i in range(3):
                for q in (-1, 1):
                    z = 0.157 + i * 0.055
                    m.beam(
                        "brass",
                        (s * 0.071, 0, z),
                        (s * 0.071, q * (0.086 - i * 0.012), z + 0.063),
                        0.021,
                        bevel=0,
                    )
    else:
        r = m.rng
        for i in range((37, 15, 4)[lod]):
            x, y = r.gauss(0, 0.24), r.gauss(0, 0.11)
            if key == "chaff":
                m.box(
                    r.choice(("bread", "chalk2", "trim")),
                    (x, y, 0.006),
                    (0.167, 0.009, 0.006),
                    0,
                    (0, 0.038, r.uniform(-2, 2)),
                )
            else:
                w = r.uniform(0.019, 0.055)
                m.ball(
                    r.choice(("trim", "stone", "curb", "leaf", "wood")),
                    (x, y, w * 0.22),
                    (w * 1.3, w, 0.46 * w),
                    4,
                    2,
                )
    return m


def _items():
    for key in catalog.LABELS:
        for variant in catalog.VARIANTS:
            yield key, variant, catalog.asset_id(key, variant), catalog.LABELS[key]
    for key, (asset, title) in SPECIAL.items():
        yield key, "A", asset, title


def _norm_uv(model, materials, budget):
    # 统一中远景与建筑层的采样密度。
    balance(model, materials, budget)
    if not model.lod:
        return
    if not model.uv:
        raise ValueError("缺少道具 UV")


def _add_lod(root, key, variant, seed, lod, title, materials, quality):
    model = (
        _special(key, seed, lod)
        if key in SPECIAL
        else catalog.make(key, variant, lod, seed)
    )
    _norm_uv(model, materials, quality["texel_px_per_m"])
    name = f"{root.name}_LOD{lod}"
    mesh = _geo(name, model, (0, 0, 0), materials, None)
    if key == "smoke":
        uv = mesh.uv_layers.new(name="UV_Plume", do_init=False)
        uv.data.foreach_set("uv", np.array((0, 0, 1, 0, 1, 1, 0, 1), dtype="f"))
        mesh.uv_layers.active_index = 0
        mesh.uv_layers[0].active_render = True
    if not lod:
        bake(mesh)
    obj = bpy.data.objects.new(name, mesh)
    mark(obj, root.name, "mesh", title, f"LOD{lod}")
    mark(mesh, root.name, "mesh", title, f"LOD{lod}")
    group = bpy.data.collections.new(name)
    mark(group, root.name, "lod_group", title, f"LOD{lod}")
    group.objects.link(obj)
    root.children.link(group)
    xyz = np.asarray(model.verts)
    if not len(mesh.polygons) or not np.isfinite(xyz).all():
        raise ValueError(name)
    return dict(
        name=name,
        faces=len(mesh.polygons),
        triangles=len(mesh.loops) - 2 * len(mesh.polygons),
        min=xyz.min(axis=0).tolist(),
        max=xyz.max(axis=0).tolist(),
        slots=sorted(set(m["master_slot"] for m in mesh.materials)),
    )


def _one(base, key, variant, name, title, materials, quality, seed):
    root = bpy.data.collections.new(name)
    group = (
        "vegetation"
        if key in catalog.VEGETATION or key in ("elm", "orchard")
        else "props"
    )
    kind = "vegetation" if group == "vegetation" else "prop"
    if key == "smoke":
        kind = "static_mesh"
    rows = [
        _add_lod(root, key, variant, seed, lod, title, materials, quality)
        for lod in range(3)
    ]
    dims = [b - a for a, b in zip(rows[0]["min"], rows[0]["max"])]
    if kind == "prop" and rows[0]["faces"] > quality["lod0_faces_max"]["prop"]:
        raise ValueError(f"道具超预算 {name} {rows[0]['faces']}")
    slots = {s: s for row in rows for s in row["slots"]}
    extent = [
        max(
            max(abs(b), abs(a))
            for a, b in ((row["min"][i], row["max"][i]) for row in rows)
        )
        for i in range(2)
    ]
    collision = []
    if key not in DECOR:
        collision = ["blocker"]
        hull = Mesh(seed, 2)
        x, y, z = dims
        if key == "elm":
            x = y = 1.04
        hull.box("stone", (0, 0, z * 0.5), (x, y, z), 0)
        obj = bpy.data.objects.new(
            "COL_" + name, _geo("COL_" + name, hull, (0, 0, 0), {}, None)
        )
        mark(obj, name, "collider", "占地碰撞", "COLLISION")
        obj.hide_render = True
        obj.display_type = "WIRE"
        root.objects.link(obj)
    data = record(
        name,
        title,
        kind,
        group,
        slots,
        dict(
            size_m=[max(0.001, d) for d in dims],
            collision=collision,
            uv_sets=["UV0", "UV1"],
            lods={
                f"LOD{i}": dict(texel_px_per_m=n)
                for i, n in enumerate((1024, 256, 115))
            },
        ),
    )
    data["blender_enhancement"] = materials["wood"]["blender_enhancement"]
    data["evidence"][0].update(
        reference="v13/docs/reports/M4.md",
        claim="街坊生产生活用品及植被按用途推定，非官方坐标。",
    )
    _write(base / group, root, data)
    return dict(
        asset=name,
        kind=kind,
        key=key,
        variant=variant,
        group=group,
        size=dims,
        extent=extent,
        levels=rows,
        collision=bool(collision),
    )


def build(base, spec, seed, enhanced):
    """从已验证的街区规格生成各道具库，材质与建筑共用同一图像索引。"""
    bpy.ops.wm.read_factory_settings(use_empty=True)
    materials = street.finishes(base, enhanced, spec, seed)
    (base / "blender_assets.cats.txt").write_text(
        "VERSION 1\n"
        + "".join(f"{catalog_id(c)}:{c}:{c.split('/')[-1]}\n" for c in CATEGORIES),
        encoding="utf8",
    )
    rows = []
    for key, v, asset, title in _items():
        rows.append(
            _one(
                base, key, v, asset, title, materials, spec["budgets"]["quality"], seed
            )
        )
        if len(rows) % 20 == 0:
            print("M4_PROPS", len(rows), flush=True)
    dump(base / "street_library.json", dict(seed=seed, assets=rows))
    bpy.ops.wm.read_factory_settings(use_empty=True)
    return rows
