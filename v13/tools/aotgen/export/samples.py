"""按街区部件生成三类真实尺寸的 UE 样品和各自的凸碰撞体。"""

from dataclasses import dataclass
from pathlib import Path
import json
import math

from aotgen.building import fronts, terrace
from aotgen.building.finished import StreetMesh, profile
from aotgen.core.geometry import Mesh
from aotgen.props import catalog

STREET_HOUSE = "H010"
MODULE_WIDTH = 2.5
MODULE_DEPTH = 0.75
MODULE_HEIGHT = 3.25
MODULE_BAY = 2.4
LEVELS = (0, 1, 2)
SEED = 845
SOURCE_VERSION = 1


@dataclass
class Sample:
    """导出用米制数据。三档外形共用底面中心和同一组刚体碰撞。"""

    asset: str
    kind: str
    label: str
    models: list
    hulls: list
    lightmap: int
    source: dict


def _box(center, size):
    mesh = Mesh(SEED)
    mesh.box("", center, size, 0)
    return mesh


def _storefront(lot, lod):
    # 使用街区与窗帘同一套代码，只截取一个净宽 2.4 米的标准橱窗开间。
    m = StreetMesh(lot, lod)
    w, d, h = MODULE_WIDTH, MODULE_DEPTH, MODULE_HEIGHT
    m.front = True
    fronts.storefront(m, 0, 0, MODULE_BAY, True)
    m.facade("stone", w, d, 0, 0, h)
    fronts.trim_floor(m, 0, 0, h, w, 1, m.design["pattern"], 0)
    m.verts = [(x, y + d / 2, z) for x, y, z in m.verts]
    return m


def _window_bay(lot):
    # 窗口不封死，石砌台座、两边窗柱、窗头各用一件。独立碰撞体留两毫米缝隙。
    w, d, h = MODULE_WIDTH, MODULE_DEPTH, MODULE_HEIGHT
    opening = min(MODULE_BAY - 0.27, 1.95)
    low, high = 0.86, 2.55
    pier = (w - opening) / 2
    hulls = [
        _box((0, 0, low / 2), (w, d, low)),
        _box((0, 0, (h + high) / 2), (w, d, h - high)),
    ]
    for side in (-1, 1):
        center = (side * (w - pier) / 2, 0, (low + high) / 2)
        hulls.append(_box(center, (pier, d, high - low - 0.004)))
    return Sample(
        "KB_ShopWindow_A",
        "building_module",
        "单开间商铺橱窗",
        [_storefront(lot, lod) for lod in LEVELS],
        hulls,
        1024,
        dict(
            generator="building.fronts.storefront",
            bay_m=MODULE_BAY,
            mount_m=[w, d, h],
            design_lot=STREET_HOUSE,
        ),
    )


def _house(lot):
    # 仅抽取完整主体，剔除独立后院、院墙及相邻建筑共用的分隔件。
    width, depth = lot["frontage_m"], lot["body_depth_m"]
    design = profile(lot)
    if terrace.signature(design) != lot["facade_signature"]:
        raise ValueError(f"{STREET_HOUSE} 的立面签名与现有组合器不符")
    shells = []
    for lod in LEVELS:
        shell, ridge = terrace._shell(lot, design, lod, StreetMesh(lot, lod))
        shell.verts = [(x, y + depth / 2, z) for x, y, z in shell.verts]
        shells.append(shell)
    # 建筑入口是封闭木门，墙体内没有可进入房间。屋顶随山墙斜率单设三棱柱。
    eave = sum(design["levels"])
    base = _box((0, 0, (eave - 0.16) / 2), (width - 0.014, depth, eave + 0.16))
    half = (width - 0.088) / 2
    roof = Mesh(SEED)
    roof.panel(
        "",
        [(-half, eave + 0.002), (half, eave + 0.002), (0, ridge)],
        -depth / 2,
        depth / 2,
    )
    return Sample(
        "SM_ShopHouse_" + STREET_HOUSE,
        "static_mesh",
        "主街三层店铺住宅",
        shells,
        [base, roof],
        2048,
        dict(
            generator="building.terrace._shell",
            building_id=STREET_HOUSE,
            facade_signature=lot["facade_signature"],
            seed=lot["seed"],
            pivot_offset_from_front_m=[0, -depth / 2, 0],
        ),
    )


def _barrel():
    models = [catalog.make("barrel", "A", lod, SEED) for lod in LEVELS]
    radius = max(math.hypot(x, y) for x, y, _ in models[0].verts)
    height = max(p[2] for p in models[0].verts)
    hull = Mesh(SEED)
    hull.cyl("", (0, 0, 0), (0, 0, height), radius, 12)
    return Sample(
        catalog.asset_id("barrel", "A"),
        "prop",
        catalog.LABELS["barrel"],
        models,
        [hull],
        512,
        dict(generator="props.catalog.make", variant="A", seed=SEED),
    )


def build_samples(root: Path):
    """按街区输出的真实地块重建三类样品。缺少 H010、版本不匹配或原型变化时报错。"""
    lots = json.loads((root / "lots.json").read_text("utf8"))
    selected = [s for s in lots if s["building_id"] == STREET_HOUSE]
    if len(selected) != 1:
        raise ValueError(f"需要唯一的 {STREET_HOUSE} 地块")
    lot = selected[0]
    if (
        lot["archetype"] != "shop_house"
        or not lot["design"]["gable"]
        or lot["floors"] != 3
    ):
        raise ValueError("住宅造型变化，请复核碰撞体和导出原型")
    return [_window_bay(lot), _house(lot), _barrel()]
