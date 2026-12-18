"""东岸货运栈桥、手摇木吊机和沿街转运市集。"""

from aotgen.core.geometry import Mesh, seeded
from avenue.streets.furnish import _shop
from . import deck, hoist, stores, exchange
from aotgen.layout.street_height import BASE, PAVE_Z
from math import atan2


def _shopfront(lot, lod, seed):
    """检测每开间陈设的接地范围，加设木托盘避开石路接缝。"""
    mesh = _shop(lot, lod, seed)
    x, y, _ = lot["front_center_m"]
    nx, ny = lot["street_normal_xy"]
    width = lot["frontage_m"]
    pitch = width / lot["design"]["bays"]
    trays = {}
    for i, (u, v, z) in enumerate(mesh.verts):
        if z > 2.13:
            continue
        along = (u - x) * ny - (v - y) * nx
        out = (u - x) * nx + (v - y) * ny
        bay = int((along + 0.5 * width) / pitch)
        trays.setdefault(bay, []).append((along, out, z))
        mesh.verts[i] = (u, v, z + 0.062)
    top = PAVE_Z + 0.062
    for points in trays.values():
        feet = [p for p in points if p[2] < PAVE_Z + 0.055]
        if not feet:
            continue
        us, vs, _ = zip(*feet)
        a = (min(us) + max(us)) / 2
        b = (min(vs) + max(vs)) / 2
        w = max(us) - min(us) + 0.099
        d = max(vs) - min(vs) + 0.09
        center = x + a * ny + b * nx, y - a * nx + b * ny, (BASE + top) / 2
        mesh.box("trim", center, (w, d, top - BASE), 0.007, (0, 0, atan2(-nx, ny)))
    return mesh


def features(spec, plan, lod):
    """按冻结的岸线创建兼容主街材质库的网格。岸线、种子或细节层无效时中止。"""
    canal = spec["district"]["canal"]
    if abs(canal["center_x_m"] + canal["width_m"] * 0.5 - deck.BANK) > 1e-6:
        raise ValueError("东码头与水位边线未对齐")
    if lod not in (0, 1) or plan["seed"] != 845:
        raise ValueError("请使用本批次的种子与场景精度")
    layers = (
        ("Deck", deck.landing),
        ("Fenders", deck.fenders),
        ("Hoist", hoist.build),
        ("Transit", stores.stores),
        ("Exchange", exchange.exchange),
        ("Roadside", exchange.quay),
    )
    for name, builder in layers:
        key = "Cargo_" + name
        item = Mesh(seeded(plan["seed"], key), lod)
        builder(item)
        yield key, item
    for lot in plan["lots"]:
        if (
            lot["road_id"] in ("east_quay", "bridge_east")
            and 0 <= lot["front_center_m"][1] <= 166
            and lot["front_center_m"][0] < 195
        ):
            yield "Cargo_" + lot["building_id"], _shopfront(lot, lod, plan["seed"])
