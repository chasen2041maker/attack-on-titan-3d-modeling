"""从已批准的地块、岸线规格与资产装配全景及西区步行线。"""

from pathlib import Path
import sys
import time
import bpy

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "v13/tools"))
from aotgen.layout import market, finish
from avenue.scene import District, output
from avenue.streets import avenue
from clay.build import read
from quay import tide, river, cargo
from west import roads, residents, trade, fair, wear, optics


def east_stalls(model):
    """南门西侧已改为货场，东侧摊架沿用原陈设，按新地平对齐。"""
    keep = [i for i, f in enumerate(model.faces) if model.verts[f[0]][0] > 0]
    for field in (model.faces, model.uv, model.keys):
        field[:] = [field[i] for i in keep]
    used = sorted({idx for face in model.faces for idx in face})
    lookup = {old: i for i, old in enumerate(used)}
    model.verts = [(x, y, z + 0.006) for j in used for x, y, z in [model.verts[j]]]
    model.faces = [tuple(lookup[j] for j in face) for face in model.faces]


class West(District):
    """沿用两门主街的公共构件。西街的建筑和道具按本次路线独立选档。"""

    whole_city = False

    def __init__(self, source, folder, walk):
        super().__init__(source, folder, walk)
        self.tag = "walk" if walk else "west"
        self.plan["lots"] = read(self.folder / "west_lots.json")
        optics.install(self.scene)
        wear.install(self.palette, self.folder, walk)
        tide.flow(self.palette, self.spec["district"]["canal"], walk)

    def waterway(self):
        if self.walk and not self.whole_city:
            site = next(river.features(self.spec, self.plan, 1))[1]
            roads.plain(site, self.spec)
            self.mesh("Quays", "SM_Site", site)
            return
        parts = dict(river.features(self.spec, self.plan, self.lod))
        report = river.check_water(self.spec, parts)
        output(self.folder, "seams-" + self.tag + ".json", report)
        for key, model in parts.items():
            if key == "SM_Site":
                roads.plain(model, self.spec)
                tide.apron(model, self.lod)
            if key == "SM_Tailbanks":
                roads.clear_north(model)
            water = key.startswith("SM_Water_") or key == "SM_Tailwater"
            group = (
                "Water"
                if water
                else "Sluice"
                if key.startswith("SM_Sluice")
                else "Quays"
            )
            obj = self.mesh(group, key, model)
            if water:
                tide.wave_normals(obj.data)
        for key, model in cargo.features(self.spec, self.plan, 1):
            self.mesh("Cargo", key, model)
        print("QUAY", report, flush=True)

    def street(self):
        for key, model in avenue(self.spec, self.plan, self.lod):
            if key == "AV_Stabling":
                east_stalls(model)
            self.mesh("Avenue", key, model)
        if not self.walk or self.whole_city:
            for key, model, _ in market.market(self.spec, self.plan["seed"], 1):
                finish.assign(key, model)
                self.mesh("OriginalMarketGround", key, model)
        streets = dict(roads.street_meshes(self.spec, self.plan, self.walk))
        joins = roads.join_report(
            {k: m.verts for k, m in streets.items()}, self.spec, self.plan
        )
        output(self.folder, "joins-" + self.tag + ".json", joins)
        for key, model in streets.items():
            self.mesh("Streets", key, model)
        for key, model in trade.features(self.spec, self.plan, self.lod):
            self.mesh("Trade", key, model)
        for key, model in fair.features(self.plan["seed"], self.lod):
            self.mesh("Fair", key, model)
        self.scene["props"] = residents.furnish(self)
        print("FURNITURE", self.scene["props"], flush=True)


def create(source, folder, walk):
    start = time.monotonic()
    bpy.ops.wm.read_factory_settings(use_empty=True)
    district = West(source, folder, walk)
    district.waterway()
    district.street()
    district.gates()
    district.artillery()
    residents.houses(district)
    district.save()
    if not walk:
        images = read(folder / "textures-west.json")
        for record in images.values():
            if record["file"] == wear.NAME + ".png":
                record["source"] = "V14"
        output(folder, "textures-west.json", images)
    print("WEST_SAVED", district.tag, time.monotonic() - start, flush=True)


if __name__ == "__main__":
    directory, output_dir, mode = sys.argv[sys.argv.index("--") + 1 :]
    if mode not in {"west", "walk"}:
        raise ValueError(mode)
    create(Path(directory).resolve(), Path(output_dir).resolve(), mode == "walk")
