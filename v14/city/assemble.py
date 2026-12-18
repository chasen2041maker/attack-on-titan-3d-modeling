"""将城门、旧市、西街、室内、河道与按格交换的步行楼体装入同一坐标系。"""

from pathlib import Path
import sys
import time
import bpy

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "v13/tools"))
from inside.assemble import Interior
from west import residents
from quay import lanes
from city import optics, levels


class City(Interior):
    """步行保留东西两岸、桥面及楼内实洞。精模和步行拥有相同的道路原点。"""

    whole_city = True

    def __init__(self, source, folder, walk, edition):
        super().__init__(source, folder, walk)
        self.tag = "walk" if walk else "city"
        self.landscape = edition == 8 and not walk
        if self.landscape:
            from city import outskirts

            outskirts.install(self.palette)
        optics.install(self.scene, edition)

    def mesh(self, group, key, model, point=(0, 0, 0)):
        if self.landscape and key in {"SM_Site", "SM_Tailbanks"}:
            from city import outskirts

            outskirts.trim(key, model, self.spec)
        return super().mesh(group, key, model, point)

    def waterway(self):
        super().waterway()
        if self.landscape:
            from city import outskirts

            outskirts.populate(self)

    def street(self):
        super().street()
        if self.walk:
            for name, create in (
                ("RH_BridgeLink", lanes.join_bridge),
                ("RH_UpperLink", lanes.bank_end),
            ):
                self.mesh("Streets", name, create(self.spec, self.plan, 1))
            self.mesh("Streets", "RH_EastCourt", lanes.east_square(self.spec, 1))

    def select(self, lot, path, walk):
        if walk:
            raise ValueError("步行请采用分格装配")
        x, y, _ = lot["front_center_m"]
        if (
            lot["building_id"] in self.rooms
            or (100 < x < 172 and -6 < y < 114)
            or (abs(x) < 12 and -175 < y < 174)
        ):
            return 0
        if -37 < x < 105 and -30 < y < 155:
            return (
                0
                if lot["grade"] == "main"
                or abs(y - 90) < 17
                or self.landscape
                and abs(x - 37) < 12
                and abs(y - 51) < 20
                else 1
            )
        return residents.home_level(lot, path, False)


def create(source, folder, walk, edition):
    start = time.monotonic()
    bpy.ops.wm.read_factory_settings(use_empty=True)
    district = City(source, folder, walk, edition)
    district.waterway()
    district.street()
    district.gates()
    district.artillery()
    district.furnish()
    if walk:
        if edition == 8:
            from city import fixtures

            fixtures.merge(district)
        levels.assemble(district)
    else:
        residents.houses(district, district.building, district.select)
    district.save()
    print("CITY_SAVED", district.tag, time.monotonic() - start, flush=True)


if __name__ == "__main__":
    root, dest, mode, edition = sys.argv[sys.argv.index("--") + 1 :]
    if mode not in {"walk", "city"} or edition not in ("7", "8"):
        raise ValueError((mode, edition))
    create(Path(root), Path(dest), mode == "walk", int(edition))
