"""由 Python 规格 + 地块清单直接生成可独立打开的 Blender 文件。"""

import hashlib
import json
import math
from pathlib import Path
import sys
import time
import bpy
import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "v13/tools"))

from aotgen.core.sectors import label, split, origin
from aotgen.core.block_assets import _geo
from aotgen.building import finished
from aotgen.qa import compare
from clay.geometry import fixed, roads, LOD, SEED
from clay.study import studio, Clay

V13 = Path(__file__).resolve().parents[2] / "v13"


def read(path):
    return json.loads(path.read_text(encoding="utf8"))


def specification():
    folder = V13 / "spec"
    zone = folder / "districts/shiganshina"
    return {
        **{
            key: read(zone / (key + ".json"))
            for key in ("district", "sample_block", "streets")
        },
        "golden": read(folder / "cameras/golden.json"),
        "world": read(folder / "world.json"),
        "budgets": read(folder / "budgets.json"),
    }


class WhiteCity:
    """每一栋独立可选，街道和城墙按固定网格切分。"""

    def __init__(self, plan):
        self.plan = plan
        self.spec = specification()
        self.grid = self.spec["sample_block"]
        self.materials = Clay()
        self.cells = {}
        self.scene = studio(self.spec, plan["mode"])
        self.bodies = bpy.data.collections.new("District")
        self.scene.collection.children.link(self.bodies)
        self.env = bpy.data.collections.new("Landmarks")
        self.scene.collection.children.link(self.env)
        self.blockers = {}

    def cell(self, pair):
        if pair not in self.cells:
            group = bpy.data.collections.new(label(pair))
            group["origin_m"] = origin(pair, self.grid)
            self.bodies.children.link(group)
            self.cells[pair] = group
        return self.cells[pair]

    def place(self, name, model, point, pair=None):
        # 仅切分连续地面与墙体。跨界住宅的归属格是入口所在格，碰撞面另按覆盖格登记。
        slots = {k: self.materials[k] for k in sorted(set(model.keys))}
        mesh = _geo(name, model, point, slots, None)
        obj = bpy.data.objects.new(name, mesh)
        obj.location = point
        obj["aot_cell"] = label(pair) if pair else "GLOBAL"
        (self.cell(pair) if pair else self.env).objects.link(obj)
        return obj

    def partition(self, name, model):
        for pair, part in split(model, self.grid).items():
            self.place(name + "_" + label(pair), part, origin(pair, self.grid), pair)

    def build(self):
        for name, model in fixed(self.spec):
            if name in ("KW_Maria", "KW_Arc_West", "KW_Arc_East", "SM_Canal"):
                self.partition(name, model)
            else:
                self.place(name, model, (0, 0, 0))
        for name, model in roads(self.spec, self.plan):
            self.partition(name, model)
        lots = self.plan["lots"]
        for lot, neighbor in zip(lots, lots[1:] + [None]):
            key = lot["building_id"]
            x, y, _ = lot["front_center_m"]
            # 预览沿新增主街及桥东的形体时保留近处窗洞。两套方案使用同一范围。
            near = (abs(x) < 13 and -145 <= y <= 18) or (
                144 <= x < 220 and 13 <= y <= 43
            )
            level = 0 if near else LOD
            model, polys, top = finished.house(lot, level, neighbor)
            if abs(top - lot["ridge_m"]) > 0.0001:
                raise ValueError((key, top, lot["ridge_m"]))
            loc = lot["front_center_m"]
            pair = tuple(
                math.floor((n - a) / self.grid["cell_size_m"])
                for n, a in zip(loc, self.grid["bounds_m"][0])
            )
            obj = self.place(key, model, loc, pair)
            obj["lot_id"] = lot["lot_id"]
            obj["study_lod"] = level
            obj["street_id"] = lot["road_id"]
            obj["floors"] = lot["floors"]
            obj["ridge_m"] = float(top)
            obj["is_original"] = int(key[1:]) <= 120
            obj["facade_signature"] = lot["facade_signature"]
            self.blockers[key] = polys
        self.scene["stage"] = "V14-02"
        self.scene["seed"] = SEED
        self.scene["building_count"] = len(lots)
        self.scene["district_mode"] = self.plan["mode"]
        bpy.context.view_layer.update()


def audit(scene, plan):
    """重新打开后也可独立核验引用、变换、相机和几何指纹。"""
    if len(bpy.data.libraries) or any(
        i.source == "FILE" and i.filepath for i in bpy.data.images
    ):
        raise ValueError("白模不能包含外部库或位图引用")
    for key in compare.IDS:
        compare.verify(scene.objects[key])
    for cam in specification()["golden"]["golden"]:
        obj = scene.objects[cam["id"]]
        if (
            not np.allclose(obj.matrix_world, cam["matrix_world"], rtol=0, atol=2e-5)
            or abs(obj.data.lens - cam["lens_mm"]) > 1e-5
        ):
            raise ValueError(cam["id"])
    for lot in plan["lots"]:
        obj = scene.objects[lot["building_id"]]
        if obj["lot_id"] != lot["lot_id"] or not np.allclose(
            obj.location, lot["front_center_m"], rtol=0, atol=2e-5
        ):
            raise ValueError(obj.name)
    digest = hashlib.sha256()
    faces = tris = meshes = 0
    for obj in sorted(scene.objects, key=lambda x: x.name):
        digest.update(obj.name.encode())
        digest.update(np.asarray(obj.matrix_world, dtype="f").tobytes())
        if obj.type != "MESH":
            continue
        mesh = obj.data
        meshes += 1
        faces += len(mesh.polygons)
        tris += len(mesh.loop_triangles)
        if tuple(obj.scale) != (1, 1, 1) or len(mesh.uv_layers) != 2:
            raise ValueError(obj.name)
        pts = np.empty(3 * len(mesh.vertices), "f")
        mesh.vertices.foreach_get("co", pts)
        if (
            np.max(
                np.linalg.norm(pts.reshape(-1, 3) + np.asarray(obj.location), axis=1)
            )
            > 2000
        ):
            raise ValueError(obj.name)
        digest.update(pts.tobytes())
        index = np.empty(len(mesh.loops), "i")
        mesh.loops.foreach_get("vertex_index", index)
        digest.update(index.tobytes())
        idx = np.empty(len(mesh.polygons), "i")
        mesh.polygons.foreach_get("material_index", idx)
        digest.update(idx.tobytes())
        for uv in mesh.uv_layers:
            data = np.empty(len(mesh.loops) * 2, "f")
            uv.data.foreach_get("uv", data)
            digest.update(data.tobytes())
        for m in mesh.materials:
            digest.update(m.name.encode())
            digest.update(np.asarray(m.diffuse_color, "f").tobytes())
    return dict(
        mode=plan["mode"],
        buildings=len(plan["lots"]),
        meshes=meshes,
        faces=faces,
        triangles=tris,
        camera_checks=6 + len(compare.IDS),
        uv_sets=2,
        scene_sha256=digest.hexdigest(),
    )


def run(folder, check):
    started = time.perf_counter()
    plan = read(folder / "plan.json")
    out = folder / ("shiganshina-" + plan["mode"] + ".blend")
    if check:
        bpy.ops.wm.open_mainfile(filepath=str(out), load_ui=False, use_scripts=False)
    else:
        bpy.ops.wm.read_factory_settings(use_empty=True)
        city = WhiteCity(plan)
        city.build()
        (folder / "house_colliders.json").write_text(
            json.dumps(city.blockers, separators=(",", ":")), encoding="utf8"
        )
        bpy.context.preferences.filepaths.save_version = 0
        bpy.ops.wm.save_as_mainfile(filepath=str(out), compress=True)
    record = audit(bpy.context.scene, plan)
    path = folder / "geometry.json"
    if check:
        if read(path) != record:
            raise ValueError((record, read(path)))
    else:
        path.write_text(json.dumps(record, indent=2) + "\n", encoding="utf8")
    print("AUDIT", record, round(time.perf_counter() - started, 2), flush=True)


if __name__ == "__main__":
    args = sys.argv[sys.argv.index("--") + 1 :]
    run(Path(args[0]).resolve(), "--verify" in args)
