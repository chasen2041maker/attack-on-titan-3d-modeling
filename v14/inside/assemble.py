"""米制室内和实际门洞。街景由同一地块规格重新生成。"""

import sys
import time
from pathlib import Path

import bpy

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "v13/tools"))
from clay.build import read
from avenue.scene import output
from west.assemble import West
from west import residents, wear
from inside import rooms, wares, optics


class Interior(West):
    """十个首层和室外共用一套坐标与灯光。"""

    def __init__(self, source, folder, walk):
        super().__init__(source, folder, walk)
        self.tag = "walk" if walk else "inside"
        self.rooms = read(folder / "rooms.json")
        optics.install(self.scene, self.rooms)
        self.scene["interiors"] = len(self.rooms)

    def select(self, lot, path, walk):
        if lot["building_id"] in self.rooms:
            return int(walk)
        x, y, _ = lot["front_center_m"]
        if walk:
            if x > 28 or y < 0:
                return None
            return 1 if lot["road_id"] == "market_west" else 2
        if lot["road_id"] == "market_west":
            return 0
        if lot["building_id"][:1] == "H" and y < 10 and x < 0:
            return 1 if y > -50 else 2
        return residents.home_level(lot, path, walk)

    def building(self, lot, lod, nxt):
        return rooms.house(lot, lod, nxt, self.rooms)

    def furnish(self):
        catalog = wares.catalog()
        for key, room in self.rooms.items():
            for item in room["items"]:
                name = item["key"]
                if name in self.scene.objects:
                    raise ValueError(name)
                obj = self.mesh("Indoor_" + key, name, wares.model(name, self.lod))
                obj.location = item["xyz"]
                obj.rotation_euler.z = item["yaw"]
                obj["host"] = key
                obj["label"] = catalog[name]["label"]
                obj["aot_item"] = catalog[name]["type"]
                obj["variant"] = catalog[name]["variant"]
                if not self.walk:
                    obj.asset_mark()
                    obj.asset_data.description = room["title"] + " · " + obj["label"]
        self.scene["new_props"] = len(catalog)

    def save(self):
        super().save()
        if not self.walk:
            name = "textures-" + self.tag + ".json"
            images = read(self.folder / name)
            for item in images.values():
                if item["file"] == wear.NAME + ".png":
                    item["source"] = "V14"
            output(self.folder, name, images)


def create(source, folder, walk, kind=Interior):
    start = time.monotonic()
    bpy.ops.wm.read_factory_settings(use_empty=True)
    district = kind(source, folder, walk)
    district.waterway()
    district.street()
    district.gates()
    district.artillery()
    district.furnish()
    residents.houses(district, district.building, district.select)
    district.save()
    print("ROOMS_SAVED", district.tag, time.monotonic() - start, flush=True)


if __name__ == "__main__":
    root, dest, mode = sys.argv[sys.argv.index("--") + 1 :]
    if mode not in {"walk", "inside"}:
        raise ValueError(mode)
    create(Path(root), Path(dest), mode == "walk")
