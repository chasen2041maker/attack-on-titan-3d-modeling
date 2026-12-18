"""从已批准的地块、岸线规格与资产装配全景及沿河步行区。"""

from pathlib import Path
import sys
import time
import bpy

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "v13/tools"))
from aotgen.layout import market, finish
from avenue.scene import District, output
from avenue.streets import avenue
from quay import lanes, places, tide, optics, river, cargo


class Waterfront(District):
    """沿用两门主街的公共构件。沿河的建筑和道具按本次路线独立选档。"""

    def __init__(self, source, folder, walk):
        super().__init__(source, folder, walk)
        self.tag = "walk" if walk else "quay"
        optics.install(self.scene)
        tide.flow(self.palette, self.spec["district"]["canal"], walk)

    def waterway(self):
        parts = dict(river.features(self.spec, self.plan, self.lod))
        report = river.check_water(self.spec, parts)
        output(self.folder, "seams-" + self.tag + ".json", report)
        for key, model in parts.items():
            if key == "SM_Site":
                tide.apron(model, self.lod)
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
        for key, model in cargo.features(self.spec, self.plan, self.lod):
            self.mesh("Cargo", key, model)
        print("QUAY", report, flush=True)

    def street(self):
        if not self.walk:
            for key, model in avenue(self.spec, self.plan, self.lod):
                self.mesh("Avenue", key, model)
            for key, model, _ in market.market(self.spec, self.plan["seed"], 1):
                finish.assign(key, model)
                self.mesh("OriginalMarketGround", key, model)
        for key, model in lanes.district_roads(self.spec, self.plan, self.lod):
            self.mesh("Streets", key, model)
        self.scene["props"] = places.furnish(self)
        print("FURNITURE", self.scene["props"], flush=True)


def create(source, folder, walk):
    start = time.monotonic()
    bpy.ops.wm.read_factory_settings(use_empty=True)
    district = Waterfront(source, folder, walk)
    district.waterway()
    district.street()
    district.gates()
    district.artillery()
    places.houses(district)
    district.save()
    print("QUAY_SAVED", district.tag, time.monotonic() - start, flush=True)


if __name__ == "__main__":
    directory, output_dir, mode = sys.argv[sys.argv.index("--") + 1 :]
    if mode not in {"quay", "walk"}:
        raise ValueError(mode)
    create(Path(directory).resolve(), Path(output_dir).resolve(), mode == "walk")
