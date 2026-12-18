"""独立装配主街建筑与城门，已交付的白模不作为修改起点。"""

from collections import Counter
from pathlib import Path
import json
import time
import bpy

from aotgen.core.block_assets import _geo
from aotgen.core.shelter import bake
from aotgen.layout.garrison import smooth_relief, unfold
from clay.build import read, specification
from . import cameras, surfaces, environment, artillery
from .streets import avenue


def output(folder, name, data):
    (folder / name).write_text(
        json.dumps(data, ensure_ascii=False, sort_keys=True, indent=2) + "\n",
        encoding="utf8",
    )


class District:
    def __init__(self, source, folder, walk):
        self.source = Path(source)
        self.folder = Path(folder)
        self.walk = walk
        self.tag = "walk" if walk else "avenue"
        self.lod = int(walk)
        self.spec = specification()
        self.plan = read(self.folder / "plan.json")
        self.budget = self.spec["budgets"]["quality"]["texel_px_per_m"]
        self.layers = Counter()
        if self.plan["mode"] != "compact" or self.plan["lots"][:120] != read(
            self.source / "lots.json"
        ):
            raise ValueError("未使用保留样板的紧凑布局")
        self.scene = cameras.setup(self.spec, self.source, walk)
        self.palette = surfaces.load(self.source, self.folder, self.walk)
        self.groups = {}

    def group(self, key):
        if key not in self.groups:
            sub = bpy.data.collections.new(key)
            self.groups[key] = sub
            self.scene.collection.children.link(sub)
        return self.groups[key]

    def mesh(self, group, key, model, point=(0, 0, 0)):
        surfaces.mapping(model, key, self.palette, self.budget)
        geo = _geo(key, model, point, self.palette, None)
        if "Garrison" in key:
            unfold(geo, model.lod, self.budget)
            smooth_relief(geo)
        if not self.walk and not model.lod and ("Garrison" not in key):
            bake(geo)
        obj = bpy.data.objects.new(key, geo)
        self.group(group).objects.link(obj)
        obj.location = point
        obj["aot_lod"] = f"LOD{model.lod}"
        obj["aot_part"] = key
        obj["aot_kind"] = group
        obj["evidence"] = "推断"
        self.layers[group, obj["aot_lod"]] += 1
        return obj

    def residents(self):
        count = 0
        for lot, model in environment.houses(self.plan, self.walk):
            point = lot["front_center_m"]
            key = environment.cell(point, self.spec["sample_block"])
            obj = self.mesh(key, lot["building_id"], model, point)
            obj["aot_cell"] = key
            for field in (
                "building_id",
                "lot_id",
                "facade_signature",
                "road_id",
                "floors",
                "ridge_m",
            ):
                obj[field] = lot[field]
            count += 1
        self.scene["building_count"] = count

    def street(self):
        for key, model in avenue(self.spec, self.plan, self.lod):
            self.mesh("Avenue", key, model)
        for key, model in environment.neighbourhood(self.spec, self.plan, self.walk):
            self.mesh("Surroundings", key, model)
        self.scene["m4_props"] = environment.furnish(
            self.source, self.walk, self.palette, self.group("OriginalMarket")
        )
        print("STREET", self.scene["m4_props"], flush=True)

    def gates(self):
        from .portals import walls, check_walls

        parts = dict(walls(self.spec, lod=self.lod))
        record = check_walls(self.spec, parts)
        output(self.folder, "gates-" + self.tag + ".json", record)
        for key, model in parts.items():
            self.mesh("Maria", key, model)
        print("GATES", len(parts), flush=True)

    def artillery(self):
        parent = self.group(artillery.ROOT)
        parent["evidence"] = "按动画与漫画方向分别推断，位置、外观尺寸与数量为布景。"
        for sub in (artillery.INNER, artillery.SOUTH):
            self.groups[sub] = bpy.data.collections.new(sub)
            parent.children.link(self.groups[sub])
        for group, key, model, point in artillery.models(self.spec, self.lod):
            obj = self.mesh(group, key, model, point)
            obj["source"] = (
                "漫画第一卷·内门纵轨"
                if group == artillery.INNER
                else "动画第1话·外门横轨"
            )
            obj["display_name_zh"] = (
                "墙顶固定炮" if key.startswith("Cannon") else "墙顶短轨"
            )

    def save(self):
        images = surfaces.embed(self.walk)
        output(self.folder, "textures-" + self.tag + ".json", images)
        self.scene["texture_count"] = len(images)
        self.scene["building_lods"] = json.dumps(
            dict(
                Counter(
                    obj["aot_lod"]
                    for obj in self.scene.objects
                    if obj.get("building_id")
                )
            )
        )
        bpy.context.view_layer.update()
        bpy.context.preferences.filepaths.save_version = 0
        path = self.folder / f"shiganshina-{self.tag}.blend"
        if bpy.ops.wm.save_as_mainfile(filepath=str(path), compress=True) != {
            "FINISHED"
        }:
            raise IOError(path)
        print("SAVED", path.name, path.stat().st_size, len(images), flush=True)


def create(source, folder, walk):
    start = time.monotonic()
    bpy.ops.wm.read_factory_settings(use_empty=True)
    district = District(source, folder, walk)
    district.street()
    district.gates()
    district.artillery()
    district.residents()
    district.save()
    print("FINISHED", time.monotonic() - start, flush=True)
