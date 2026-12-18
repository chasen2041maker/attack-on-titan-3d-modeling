"""按功能区摆放道具，采用同一组地面标高和通行边界。"""

from collections import Counter
from math import atan2, cos, sin, pi, hypot, floor
import random

from ..walk.route import route, check_starts
from ..core.sectors import label
from .street_height import floor_height
from .waterfront_height import WHARF_Z, WATER_Z, wharf

WOODWORK = (
    "saw_horse",
    "saw_horse",
    "chopping_block",
    "rake",
    "shovel",
    "tools",
    "firewood",
    "logs",
    "wheel",
    "ladder",
)
TRADE = (
    "cask",
    "wheelbarrow",
    "barrel_stack",
    "crates",
    "basket",
    "sacks",
    "cask",
    "stool",
    "handcart",
    "trough",
)
FOOD = (
    "bread",
    "apples",
    "pears",
    "cheese",
    "carrots",
    "cabbages",
    "fish",
    "herbs",
    "bottles",
    "pots",
    "scale",
    "pumpkins",
)
HOME = (
    "laundry",
    "bucket",
    "basket",
    "firewood",
    "washboard",
    "broom",
    "stool",
    "planter",
    "water_tub",
    "brush",
)
GOODS = (
    "crate",
    "chest",
    "rope",
    "sack",
    "bale",
    "cask",
    "basket",
    "bucket",
    "trunk",
    "fish_box",
    "barrel",
    "sacks",
)
TREE_LANE = (-24.1, -33.24)
MARGIN = 0.032


def rectangle(x, y, a, w, h):
    c, s = cos(a), sin(a)
    return [
        (x + c * u - s * v, y + s * u + c * v)
        for u, v in ((-w, -h), (w, -h), (w, h), (-w, h))
    ]


def _bounds(poly):
    x, y = zip(*poly)
    return min(x), min(y), max(x), max(y)


def _overlap(a, b):
    ax, ay, bx, by = _bounds(a)
    x, y, u, v = _bounds(b)
    if bx <= x or by <= y or ax >= u or ay >= v:
        return False
    for p in (a, b):
        for (x, y), (u, v) in zip(p, p[1:] + p[:1]):
            d = [i * (v - y) - j * (u - x) for i, j in a]
            e = [i * (v - y) - j * (u - x) for i, j in b]
            if max(d) < min(e) or max(e) < min(d):
                return False
    return True


def _frame(lot):
    x, y, _ = lot["front_center_m"]
    nx, ny = lot["street_normal_xy"]
    angle = atan2(-nx, ny)

    def pt(u, v):
        return x + ny * u + nx * v, y - nx * u + ny * v

    return pt, angle


def _tiles(points):
    a, b, c, d = _bounds(points)
    return [
        (i, j)
        for i in range(floor(a / 5), floor(c / 5) + 1)
        for j in range(floor(b / 5), floor(d / 5) + 1)
    ]


class Dresser:
    """保持通路、分格和道具选择稳定。坐标为街区空间中的米。"""

    def __init__(self, spec, library, nav, seed):
        self.spec = spec
        self.nav = nav
        self.rng = random.Random(seed + 8457)
        self.entries = {(r["key"], r["variant"]): r for r in library}
        self.used = Counter()
        self.rows = []
        self.extra = []
        self.bins = {}
        for shape in nav["blockers"]:
            self._reserve(shape)
        for (x, y), (u, v) in zip(route(nav), route(nav)[1:]):
            self._reserve(
                rectangle(
                    (x + u) / 2,
                    (y + v) / 2,
                    atan2(v - y, u - x),
                    hypot(v - y, u - x) / 2 + 0.4,
                    0.74,
                )
            )
        for k in ("G1", "G2", "G3", "G4"):
            x, y, _ = nav["shots"][k]["position_m"]
            self._reserve(rectangle(x, y, 0, 0.95, 0.95))
        for x, y in [(-9.4, -31.78), (111.9, -26.72)]:
            self._reserve(rectangle(x, y, 0, 1.35, 1.35))

    def _reserve(self, poly):
        for key in _tiles(poly):
            self.bins.setdefault(key, []).append(poly)

    def _blocked(self, poly):
        return any(
            _overlap(poly, q) for key in _tiles(poly) for q in self.bins.get(key, ())
        )

    def _cell(self, x, y, a, entry):
        cfg = self.spec["sample_block"]
        origin = cfg["bounds_m"][0]
        step = cfg["cell_size_m"]
        n, m = entry["extent"]

        def tile(u, v):
            return floor((u - origin[0]) / step), floor((v - origin[1]) / step)

        cells = {tile(u, v) for u, v in rectangle(x, y, a, n + 0.001, m + 0.001)}
        if len(cells) != 1:
            return None
        pair = cells.pop()
        if not (0 <= pair[0] < 4 and 0 <= pair[1] < 4):
            return None
        return label(pair)

    def put(
        self,
        key,
        x,
        y,
        angle=0,
        *,
        z=None,
        zone="street",
        variant=None,
        fixed=False,
        host="",
    ):
        variant = variant or (
            "B" if self.used[key] % 2 and (key, "B") in self.entries else "A"
        )
        info = self.entries[key, variant]
        cell = self._cell(x, y, angle, info)
        if not cell:
            return False
        physical = info["collision"] and not fixed
        if physical:
            w, h, _ = info["size"]
            if key == "elm":
                w = h = 1.04
            reserve = rectangle(x, y, angle, w / 2 + MARGIN, h / 2 + MARGIN)
            if self._blocked(reserve):
                return False
            self._reserve(reserve)
            self.extra.append(rectangle(x, y, angle, w * 0.5, h * 0.5))
        if z is None:
            z = floor_height(x, y, self.nav["roads"], self.nav["sample_block"]) - 0.007
        self.used[key] += 1
        self.rows.append(
            dict(
                key=key,
                asset=info["asset"],
                zone=zone,
                host=host,
                cell=cell,
                xyz=[round(float(t), 6) for t in (x, y, z)],
                yaw=round(angle, 7),
                blocker=physical,
            )
        )
        return True

    def table(self, x, y, angle, kind="table", zone="trade", foods=FOOD):
        z = floor_height(x, y, self.nav["roads"], self.nav["sample_block"]) - 0.006
        if not self.put(kind, x, y, angle, z=z, zone=zone):
            return
        for side, food in zip((-0.38, 0.38), self.rng.sample(foods, 2)):
            self.put(
                food,
                x + side * cos(angle),
                y + side * sin(angle),
                angle,
                z=z + 0.851,
                zone=zone,
                fixed=True,
            )


def _shop(d, lot, p, a):
    cfg = lot["design"]
    w = lot["frontage_m"] - 0.014
    n = cfg["bays"]
    side = -1 if cfg["entry"] >= n / 2 else 1
    local = d.rng
    entry = (cfg["entry"] + 0.5) * w / n - w / 2
    side_bay = side * w * (0.5 - 0.5 / n)
    if lot["archetype"] in ("workshop", "shop_house"):
        d.put("seal", *p(w * 0.5 - 0.305, 0.65), a, z=2.114, zone="front", fixed=True)
    d.put(
        "lantern", *p(entry + side * 0.84, 0.235), a, z=2.23, zone="front", fixed=True
    )
    if lot["grade"] == "main":
        if not cfg["awning"] and n >= 3:
            d.put(
                "canopy",
                *p(side_bay - side * 0.41, 0.876),
                a,
                z=2.12,
                zone="front",
                fixed=True,
            )
        if local.random() < 0.67 or lot["building_id"] in {"H012", "H006"}:
            d.table(
                *p(side_bay, 0.77),
                a,
                kind=local.choice(("counter", "table")),
                foods=FOOD,
            )
        else:
            d.put(
                local.choice(("cask", "bench", "barrel_stack", "board", "sacks")),
                *p(side_bay, 0.77),
                a,
            )
        if local.random() < 0.56:
            d.put(
                "flag",
                *p(-w / 2 + 0.36, cfg["extension"] + 0.53),
                a + pi / 2,
                z=4.54,
                zone="front",
                fixed=True,
            )
    elif lot["grade"] == "alley":
        d.put(
            local.choice(HOME),
            *p(side_bay, 0.45),
            a + local.uniform(-0.15, 0.15),
            zone="lane",
        )
    else:
        items = (
            GOODS
            if lot["archetype"] == "warehouse"
            else TRADE
            if lot["archetype"] == "workshop"
            else HOME
        )
        d.put(local.choice(items), *p(side_bay, 0.61), a, zone="front")
    d.put("planter", *p(entry - side * 0.99, 0.43), a, zone="front")
    if local.random() < 0.56:
        d.put("vine", *p(-w * 0.5 + 0.55, 0.138), a, z=0.05, zone="front", fixed=True)
    if local.random() < 0.63:
        d.put("litter", *p(-side_bay, 1.26), a, z=0.044, zone="lane", fixed=True)
    for i in range(local.randint(1, 3)):
        d.put(
            "weeds",
            *p(local.uniform(-w * 0.46, w * 0.46), 0.208),
            a,
            z=0.0,
            zone="lane",
            fixed=True,
        )


def _windows(d, lot, p, a):
    cfg = lot["design"]
    w = lot["frontage_m"] - 0.014
    n = cfg["bays"]
    r = d.rng
    host = lot["building_id"]
    count = 0
    for floor_i in range(1, lot["floors"]):
        y = cfg["extension"] * floor_i
        z = sum(cfg["levels"][:floor_i])
        bays = list(range(n))
        r.shuffle(bays)
        for i in bays:
            if floor_i == 1 and cfg["blind"] and i == 1:
                continue
            if count and r.random() > 0.25:
                continue
            x = w * ((i + 0.5) / n - 0.5)
            style = (cfg["style"] + floor_i + i) % 4
            item = "quilt" if style in (0, 3) and r.random() < 0.17 else "flower_box"
            h = z + (0.574 if item == "flower_box" else 0.091)
            if d.put(
                item,
                *p(x, y + (0.235 if item == "flower_box" else 0.19)),
                a,
                z=h,
                zone="sill",
                host=host,
                fixed=True,
            ):
                count += 1
    if not count:
        for i in range(n):
            x = w * ((i + 0.5) / n - 0.5)
            if d.put(
                "flower_box",
                *p(-x, -lot["body_depth_m"] - 0.225),
                a + pi,
                z=cfg["levels"][0] + 0.53,
                zone="sill",
                host=host,
                fixed=True,
            ):
                break


def _roof(d, lot, p, a):
    cfg = lot["design"]
    w = lot["frontage_m"] - 0.014
    y = (lot["floors"] - 1) * cfg["extension"]
    depth = lot["body_depth_m"]
    if lot["archetype"] == "guild_hall":
        return
    if not (
        d.rng.random() < 0.24
        or lot["building_id"] in {"H007", "H006", "H012", "H051", "H052", "H072"}
    ):
        return
    side = 0.84 * cfg["chimney"]
    xy = (
        (side, y - 0.7 * (depth + y) - 0.2)
        if cfg["gable"]
        else ((w - 0.42) * 0.2 + 0.20, side + 0.5 * (y - depth))
    )
    yaw = d.rng.uniform(-0.31, 0.26)
    cx, cy, _ = d.nav["shots"]["G5"]["position_m"]
    x, y = p(*xy)
    if hypot(x - cx, y - cy) < 6:
        return
    d.put(
        "smoke",
        x,
        y,
        yaw,
        z=lot["ridge_m"] + 1.815,
        zone="roofs",
        host=lot["building_id"],
        fixed=True,
    )


def _yards(d, lot, p, a):
    depth = lot["body_depth_m"]
    r = d.rng
    for i in range(3):
        tools = (
            (
                "coop",
                "screen",
                "wheelbarrow",
                "sled",
                "spindle",
                "fence",
                "logs",
                "firewood",
            )
            if not i
            else WOODWORK
        )
        d.put(
            r.choice(tools),
            *p((i - 1) * 1.41, -depth - 0.98),
            a + r.uniform(-0.11, 0.11),
            zone="yard",
        )
    if r.random() < 0.43:
        d.put(
            "clothesline", *p(0, -depth - 0.32), a + pi, z=2.38, zone="yard", fixed=True
        )


def _main(d):
    for key, x, y, a, v in [
        ("wagon", 3.52, -2.91, -0.14, "A"),
        ("handcart", -3.38, -6.35, 0.34, "B"),
        ("stall", -4.1, 3.05, -1.51, "A"),
        ("wagon", -3.05, 34.2, 0.05, "B"),
        ("stall", 4.12, 30.2, 1.61, "B"),
        ("barrel_stack", 3.36, -6.34, 0.06, "A"),
        ("handcart", 4.15, 12.17, -0.47, "A"),
        ("bench", -4.19, -3.35, -1.22, "A"),
        ("board", -4.15, -9.16, 0.73, "A"),
        ("basket", -3.03, -8.23, 0.07, "A"),
        ("sack", 2.91, -6.89, -0.5, "B"),
        ("crate", 3.44, 0.64, 0.81, "B"),
    ]:
        d.put(key, x, y, a, zone="main", variant=v)
    for y in (41, 56, 74, 98, 124, 144):
        s = d.rng.choice((-1, 1))
        d.put(
            d.rng.choice(("wagon", "handcart", "stall", "trough")),
            s * 3.53,
            y,
            s * pi / 2 if y % 2 else 0.1,
            zone="main",
        )
    for i in range(47):
        y = d.rng.uniform(-13, 142)
        d.put(
            d.rng.choice(("litter", "chaff")),
            d.rng.choice((-1, 1)) * d.rng.uniform(2.54, 4.36),
            y,
            0.21,
            zone="main",
            fixed=True,
        )


def _square(d):
    for key, x, y, a in [
        ("handcart", 58.72, 95.82, 2.02),
        ("wagon", 68.35, 106.83, 1.23),
        ("board", 66.66, 98.88, -0.7),
        ("bench", 61.84, 102.4, 0.68),
        ("bucket", 62.65, 99.56, 0),
        ("water_tub", 66.17, 102, -0.15),
        ("cask", 56.42, 96.21, 1.21),
        ("sacks", 58.4, 100.7, 1.41),
        ("sack", 55.1, 95.3, 0.34),
        ("planter", 61.73, 98.88, 1.2),
        ("cabbages", 62.27, 98.34, 0.14),
        ("bottles", 66.92, 104.84, 0.55),
        ("stool", 68.87, 102.3, -0.81),
        ("firewood", 72.52, 96.0, 0.13),
        ("crates", 60.0, 94.92, 0.14),
        ("pumpkins", 60.01, 94.16, 0.02),
    ]:
        d.put(key, x, y, a, zone="market")
    d.table(59.9, 97.22, 2.47, zone="market", foods=("apples", "bread", "cheese"))
    d.table(70.08, 98.43, -2.03, "counter", "market")
    d.table(62.1, 105.15, -2.46, zone="market")
    for x, y, a in [
        (57.71, 98.42, -1.32),
        (56.09, 103.44, -1.98),
        (69.43, 105.43, 2.35),
        (71.86, 100.37, 1.62),
    ]:
        d.put(
            "flag",
            x - 1.35 * cos(a),
            y - 1.35 * sin(a),
            a + pi / 2,
            z=2.19,
            zone="market",
            fixed=True,
        )
    for _ in range(44):
        x, y = d.rng.uniform(54, 74), d.rng.uniform(92, 108)
        d.put(
            d.rng.choice(("chaff", "litter")),
            x,
            y,
            d.rng.random() * 6,
            z=0.017,
            zone="market",
            fixed=True,
        )


def _banks(d):
    wx, a, b, stairs = wharf(d.spec)
    for i in range(int((b - a) / 1.17)):
        y = a + 1.17 * i + 0.61
        if any(lo - 0.58 < y < hi + 0.58 for lo, hi in stairs):
            continue
        k = d.rng.choice(
            GOODS + ("anchor", "net", "rope", "barrel", "fish_box", "sacks", "crates")
        )
        d.put(k, wx + 0.71, y, d.rng.uniform(-0.51, 0.66), zone="pier", z=WHARF_Z)
        if i % 3:
            d.put(
                d.rng.choice(("rope", "fish_box", "barrel", "basket")),
                wx + 2.79,
                y,
                0.47,
                zone="pier",
                z=WHARF_Z,
            )
    for k, x, y, a0 in [
        ("wagon", 111.85, 44, 0.23),
        ("barrel_stack", 112.43, 47, 0.13),
        ("handcart", 112.3, 50.54, -0.52),
        ("wagon", 112.34, 68.81, 0.11),
        ("cask", 111.9, -20.5, 0.15),
        ("crates", 111.27, -21.93, 0.03),
        ("sacks", 111.2, -23.06, -0.18),
        ("handcart", 108.26, -14.5, 1.23),
        ("barrel_stack", 107.34, -17.45, 0.09),
    ]:
        d.put(k, x, y, a0, zone="quay")
    for i in range(122):
        x = d.rng.choice((wx + 0.34, 260 - wx - 0.35))
        y = d.rng.uniform(-38, 156)
        if a - 1 < y < b + 1 and x < 130:
            continue
        d.put(
            "reeds",
            x,
            y,
            d.rng.random() * 5,
            z=WATER_Z - 0.13,
            zone="water",
            fixed=True,
        )
        if i % 2:
            d.put(
                "litter",
                x + (-1 if x > 130 else 1),
                y + 0.56,
                0.32,
                z=WATER_Z + 0.005,
                zone="water",
                fixed=True,
            )


def _garden(d):
    x, y = TREE_LANE
    d.put("elm", x, y, 0, z=-0.112, zone="lane")
    for x, y, a in [
        (-37.49, -34.83, -1.571),
        (-37.48, -28.06, -1.571),
        (-20.4, -37.6, 0.018),
        (-14.06, -37.71, -0.012),
    ]:
        d.put("shed", x, y, a, z=-0.064, zone="garden")
    for x, y, a in [
        (-31.78, -37.74, 0),
        (-25.87, -37.59, 0.054),
        (-36.91, -20.46, 1.57),
        (-12.03, -35.66, 0),
    ]:
        d.put("orchard", x, y, a, z=-0.066, zone="garden")
    for x, y in [
        (-33.55, -29.15),
        (-32.46, -35.12),
        (-28.33, -29.23),
        (-25.84, -29.86),
        (-23.46, -36.29),
    ]:
        d.put("sapling", x, y, 0.17 * x, z=-0.075, zone="garden")
    for i in range(5):
        d.put("fence", -20.8 - 2.48 * i, -36.17, 0.095, z=-0.08, zone="garden")
    for i in range(95):
        x = d.rng.uniform(-37, -15)
        y = d.rng.choice((-29.15, -35.48)) + d.rng.uniform(-0.87, 0.78)
        k = d.rng.choice(("weeds", "weeds", "rock", "vine", "weeds", "rubble"))
        if k == "vine":
            k = "weeds"
        d.put(k, x, y, d.rng.random() * 6, z=-0.073, zone="garden", fixed=True)
    d.put("handcart", -19.31, -30.02, -1.34, zone="garden")
    d.put("barrel", -20.63, -30.15, 0.4, zone="garden")
    for i in range(116):
        x = d.rng.uniform(-39, 159)
        if abs(x) < 7 or abs(x - 130) < 16:
            continue
        d.put(
            d.rng.choice(("weeds", "rubble", "rock")),
            x,
            d.rng.uniform(157.8, 159.26),
            d.rng.random() * 6,
            zone="wall",
            fixed=True,
        )
    for i in range(8):
        for k in ("sapling", "orchard", "shed"):
            y = 38.3 + i * 14.71 + {"sapling": 3.9, "orchard": 0.12, "shed": -4.55}[k]
            d.put(k, 155.42, y, 1.571, z=-0.064, zone="quay")
    for x in (-27, -18, 12, 21, 32, 48, 61, 86, 92, 106, 151):
        d.put("orchard", x, 157.27, 0.037, z=-0.058, zone="wall")
        d.put("sapling", x - 1.63, 154.1, x * 0.46, z=-0.065, zone="wall")
    for x, count in ((-39.65, 6), (159.54, 39)):
        for i in range(count):
            d.put("garden_wall", x, -37.5 + i * 5, pi / 2, z=-0.075, zone="garden")


def _trades(d):
    # 码头、杂货店及市集各有功能性物件。挂饰锚点与货柜的占地分开计算。
    for k, x, y, a in [
        ("net", 115.18, 61.83, 1.57),
        ("net", 115.18, 77.74, 1.57),
        ("chest", 116.0, 58.2, 0.13),
        ("bale", 117.73, 71.5, 0.12),
        ("bale", 116.1, 76.1, 0.6),
        ("chest", 117.83, 63.5, 0.34),
    ]:
        d.put(k, x, y, a, zone="pier", z=WHARF_Z)
    for k, x, y, a in [
        ("wheelbarrow", 57.0, 93.17, 0.8),
        ("trough", -3.92, 15.76, -1.47),
        ("wheat", 59.26, 94.84, -0.23),
        ("wheat", 59.68, 94.83, 0.15),
        ("sapling", 74.15, 105.42, 0.42),
        ("sapling", 54.0, 106.6, 0.78),
        ("sapling", 111.93, 57.64, 0.52),
        ("sapling", -33, -36.14, -0.84),
        ("sapling", -4.22, 76.3, 0.33),
        ("trough", -3.9, 54.8, -1.57),
        ("wheelbarrow", 65.2, 96.29, -0.27),
    ]:
        d.put(k, x, y, a, zone="trade")
    for x, y, a in [
        (57.71, 98.42, -1.32),
        (71.86, 100.37, 1.62),
        (56.09, 103.44, -1.98),
    ]:
        d.put(
            "sign",
            x - 0.96 * sin(a),
            y + 0.96 * cos(a),
            a,
            z=1.97,
            zone="market",
            fixed=True,
        )
    for x, y, a in [
        (58.87, 105.0, 0.58),
        (60.58, 102.12, -0.39),
        (68.82, 100.13, 0.05),
    ]:
        d.put("pennants", x, y, a, z=2.74, zone="market", fixed=True)


def plan(spec, nav, lots, assets, seed):
    """输出无缩放布景与新碰撞，保留 M3 路线和全部原有障碍。"""
    d = Dresser(spec, assets, nav, seed)
    _trades(d)
    _main(d)
    _banks(d)
    _garden(d)
    _square(d)
    for y, x in [(56.38, 37.75), (64.61, 38.8), (70.12, 39.58)]:
        d.put(
            "clothesline",
            x,
            y,
            -0.14,
            z=d.rng.uniform(3.53, 4.02),
            zone="lane",
            fixed=True,
        )
    for key, x, y in [
        ("stool", 36.4, 54.1),
        ("laundry", 36.54, 54.71),
        ("broom", 36.57, 55.12),
        ("firewood", 39.94, 59.21),
        ("planter", 36.68, 57.26),
        ("bucket", 39.55, 57.55),
    ]:
        d.put(key, x, y, 0.22, zone="lane")
    for lot in lots:
        p, a = _frame(lot)
        _shop(d, lot, p, a)
        _windows(d, lot, p, a)
        _roof(d, lot, p, a)
        _yards(d, lot, p, a)
    for x, y in [(57.49, 94.22), (58.03, 94.14), (111.4, -18.61), (111.87, -18.47)]:
        d.put("wheat", x, y, 0.23, zone="trade")
    nav = dict(nav, blockers=nav["blockers"] + d.extra)
    check_starts(nav)
    return d.rows, nav
