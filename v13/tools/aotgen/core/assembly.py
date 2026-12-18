"""药剂铺的层间安装规格。模型生成只用局部米制。"""

from dataclasses import dataclass
from pathlib import Path
import json
import uuid

from aotgen.core.geometry import Mesh, seeded, ZERO
from aotgen.building import timber, surround


@dataclass(frozen=True)
class Part:
    key: str
    label: str
    xyz: tuple
    height: float
    depth: float = 9
    translate: tuple = ZERO
    bays: bool = True

    @property
    def catalog(self):
        return "kits/building" if self.height else "props"

    @property
    def kind(self):
        return "building_module" if self.height else "static_mesh"

    def model(self, seed, lod):
        from aotgen.building import roof, shop

        m = Mesh(seeded(seed, self.key), lod)
        builders = {
            "KB_Apothecary": shop.make,
            "KB_Plinth": lambda x: timber.house_floor(x, 0),
            "KB_ResidenceA": lambda x: timber.house_floor(x, 1),
            "KB_ResidenceB": lambda x: timber.house_floor(x, 2),
            "KB_TiledGable": roof.make,
            "SM_Rainpipe": surround.drain,
            "SM_Forecourt": surround.doorstep,
        }
        builders[self.key](m)
        return m


PARTS = (
    Part("KB_Apothecary", "药剂铺三开间", (0, 3, 0), 3.5, 3, (0, 3, 0)),
    Part("KB_Plinth", "药剂铺首层围护", (0, 0, 0), 3.5, bays=False),
    Part("KB_ResidenceA", "二层外挑住宅", (0, 0.5, 3.5), 3),
    Part("KB_ResidenceB", "三层外挑住宅", (0, 1, 6.5), 3),
    Part("KB_TiledGable", "曲面陶瓦山墙", (0, 1, 9.5), 6.5, 9, (0, 1, 9.5), False),
    Part("SM_Rainpipe", "檐沟落水管", ZERO, 0),
    Part("SM_Forecourt", "拍摄用门前石板与药草", ZERO, 0),
)


def mounts(part):
    if not part.height:
        return {}
    w, d, h = 7.5, part.depth, part.height
    slots = {
        "base": (ZERO, "-Z"),
        "top": ((0, 0, h), "+Z"),
        "left": ((-w / 2, 0, 0), "-X"),
        "right": ((w / 2, 0, 0), "+X"),
        "front": ((0, d / 2, 0), "+Y"),
        "rear": ((0, -d / 2, 0), "-Y"),
    }
    if part.key == "KB_Apothecary":
        slots.update(
            door_00=((0, 1.5, 0.16), "+Y"),
            window_00=((-2.4, 1.5, 0.86), "+Y"),
            window_01=((2.4, 1.5, 0.86), "+Y"),
            sign_00=((1.2, 1.5, 3.04), "+Y"),
        )
    return dict(
        mount=dict(
            width_m=w,
            depth_m=d,
            height_m=h,
            bay_widths_m=[2.4] * 3 if part.bays else [],
            trim_m=[0.15, 0.15] if part.bays else [0, 0],
        ),
        sockets={k: {"position_m": p, "normal": n} for k, (p, n) in slots.items()},
    )


def hulls(part):
    if part.key == "KB_Apothecary":
        return [
            ((x, 1.38, 1.73), (3.1, 0.25, 3.46), "blocker") for x in (-2.2, 2.2)
        ] + [
            ((0, 0, 0.08), (7.5, 3, 0.16), "walkable"),
            ((0, 1.379, 3), (1.3, 0.25, 1), "blocker"),
        ]
    if part.key == "KB_Plinth":
        return [
            ((x, -0.13, 1.75), (0.25, 8.75, 3.5), "blocker") for x in (-3.62, 3.62)
        ] + [
            ((0, -4.38, 1.75), (7, 0.24, 3.5), "blocker"),
            ((0, -1.4, 0.075), (7.1, 6.18, 0.15), "walkable"),
        ]
    if part.key == "SM_Forecourt":
        return [((0, 7.5, -0.12), (32, 34, 0.24), "walkable")]
    if part.key == "SM_Rainpipe":
        return [((x, 4.17, 1.57), (0.14, 0.14, 3.14), "blocker") for x in (-3.89, 3.89)]
    return [((0, 0, part.height / 2), (7.5, part.depth, part.height), "blocker")]


def catalog_id(path):
    return str(uuid.uuid5(uuid.NAMESPACE_URL, "urn:aot:v13:" + path))


def dump(file, value):
    Path(file).write_text(
        json.dumps(value, sort_keys=True, ensure_ascii=False, allow_nan=False, indent=2)
        + "\n",
        encoding="utf8",
        newline="\n",
    )


def metadata(name, label, kind, catalog, slots, sources, extra=None):
    return dict(
        schema_version=1,
        record_type="asset",
        version=1,
        catalog=catalog,
        aot_asset_id=name,
        aot_kind=kind,
        aot_cell="LIBRARY",
        aot_lod="ROOT",
        display_name_zh=label,
        enabled_by_default=True,
        material_slots=slots,
        blender_enhancement=True,
        ue_export=False,
        sources=sources,
        evidence=[
            dict(
                level="推断",
                claim="药剂铺及其构件均为样板设计推断。",
                reference="v13/docs/reports/M1.md",
            )
        ],
        **(extra or {}),
    )
