"""西集街十户的首层平面。局部 +Y 朝街，Z 为竖直高度，单位为米。"""

from dataclasses import dataclass
from math import atan2, cos, sin, pi, isclose
from inside import wares
from aotgen.layout.street_height import PAVE_Z, KERB_Z, ROAD_EDGE, DRAIN_Z
from aotgen.walk.navigation import EYE_M

# 顺序对齐器物目录。货仓沿用街上的作坊门面，不迁移东岸既有仓库。
SITES = (
    ("H174", "bakery", "麦香面包铺", "L3 R3 L2", "R1 L1 R2"),
    ("H180", "draper", "染布商行", "L1 L3 R2", "R1 L2 R3"),
    ("H198", "pottery", "陶器行", "R3 L2 R1", "L1 R2 L3"),
    ("H206", "books", "书纸铺", "L2 R3 R2", "L3 R1 L1"),
    ("H177", "family", "街坊人家", "R3 L3 R2", "L2 R1 L1"),
    ("H186", "manor", "商人宅邸", "R1 L2 L3", "R2 L1 R3"),
    ("H172", "fish", "渔家小院", "R2 R3 L1", "L3 R1 L2"),
    ("H169", "joiner", "木工作坊", "L1 R2 L3", "L2 R3 R1"),
    ("H191", "smith", "铜匠工房", "L3 R3 R2", "R1 L1 L2"),
    ("H220", "depot", "西街货仓", "L2 R1 R3", "L1 R2 L3"),
)
WALL = 0.32
FLOOR = 0.16
STEP = 0.087
LANDING = 0.29
TREAD = 0.57
STREET_OFFSET = 3.85
LAMP_Z = 2.34
CLEARANCE = 0.16
DEPTHS = (0.31, 0.56, 0.81)


@dataclass(frozen=True)
class Shell:
    """一栋临街楼的内外轮廓。所有坐标先在本地生成，最后整体旋转。"""

    lot: dict

    @property
    def width(self):
        return self.lot["frontage_m"] - 0.014

    @property
    def depth(self):
        return self.lot["body_depth_m"]

    @property
    def levels(self):
        return self.lot["design"]["levels"]

    @property
    def bays(self):
        return self.lot["design"]["bays"]

    @property
    def span(self):
        return self.lot["frontage_m"] / self.bays

    def bay(self, i):
        return (i - (self.bays - 1) * 0.5) * self.span

    @property
    def door(self):
        return self.bay(self.lot["design"]["entry"])

    @property
    def yaw(self):
        nx, ny = self.lot["street_normal_xy"]
        return atan2(-nx, ny)

    @property
    def door_width(self):
        return 1.60 if self.lot["building_id"] == "H220" else 1.28

    def point(self, x, y, z=None):
        a, b, _ = self.lot["front_center_m"]
        nx, ny = self.lot["street_normal_xy"]
        p = [a + ny * x + nx * y, b - nx * x + ny * y]
        return p if z is None else [*p, z]

    def rectangle(self, left, rear, right, front):
        if left >= right or rear >= front:
            raise ValueError((left, rear, right, front))
        return [
            self.point(x, y)
            for x, y in ((left, rear), (right, rear), (right, front), (left, front))
        ]


def _walls(s):
    w, d, x, half = s.width / 2, s.depth, s.door, s.door_width / 2
    # 预留与内侧护墙板、立柱及内开门页一致的碰撞厚度。
    side = w - WALL - 0.10
    throat = half - 0.085
    return [
        s.rectangle(-w, -d, -side, 0),
        s.rectangle(side, -d, w, 0),
        s.rectangle(-side, -d, side, -d + WALL + 0.13),
        s.rectangle(-side, -WALL - 0.13, x - throat, 0.20),
        s.rectangle(x + throat, -WALL - 0.13, side, 0.20),
        s.rectangle(x - half - 0.06, -WALL - half, x - throat, -WALL),
        s.rectangle(x + throat, -WALL - half, x + half + 0.06, -WALL),
    ]


def _entrance(s, index):
    x, d = s.door, s.depth
    half = s.door_width / 2
    a = s.width / 2 - WALL
    # 室内回望街口。转弯安排在门叶末端和第一排家具之间。
    offset = (1 if index % 2 else -1) * 0.67
    end = (offset, -d + 1.18, FLOOR)
    center = [
        (x, STREET_OFFSET, 0),
        (x, 1.20, DRAIN_Z),
        (x, 1.10, ROAD_EDGE),
        (x, 1.01, KERB_Z),
        (x, 0.76, PAVE_Z),
        (x, 0.60, PAVE_Z),
        (x, 0.48, STEP),
        (x, 0.19, FLOOR),
        (x, -0.51, FLOOR),
        (x, -1.54, FLOOR),
        (0, -1.77, FLOOR),
        (0, -d * 0.56, FLOOR),
        end,
    ]
    return dict(
        route=[s.point(*p) for p in center],
        floor=s.rectangle(-a, -d + WALL, a, -WALL),
        threshold=s.rectangle(x - half, -WALL, x + half, LANDING),
        step=s.rectangle(x - half - 0.15, LANDING, x + half + 0.15, TREAD),
        step_z=STEP,
        floor_z=FLOOR,
        door_width=s.door_width - 0.17,
        door_height=2.23,
        walls=_walls(s),
        camera=s.point(end[0], end[1], FLOOR + EYE_M),
        target=s.point(-offset * 0.54, -d * 0.29, 1.36),
        light=s.point(0, -d * 0.49, LAMP_Z),
        fill=s.point(0, -d * 0.21, 2.55),
    )


def _station(s, spec, index, record):
    # 展案有靠墙与横向两种。落地炉架始终朝屋心，离立柱留出检修缝。
    side = -1 if spec[0] == "L" else 1
    row = int(spec[1]) - 1
    y = -s.depth * DEPTHS[row]
    horizontal = record["mount"] == "counter" and (row + index + side) % 3 != 1
    if horizontal:
        w, d = record["width"], record["depth"]
        yaw = pi if row == 2 else 0.0
    else:
        w, d = record["depth"], record["width"]
        yaw = -side * pi / 2
    offset = 0.09 * ((index + side + row) % 4) if record["mount"] == "counter" else 0
    x = side * (s.width / 2 - WALL - CLEARANCE - w / 2 - offset)
    return x, y, yaw, s.rectangle(x - w / 2, y - d / 2, x + w / 2, y + d / 2)


def _place(s, index, rows):
    positions = {}
    furniture = []
    items = []
    group = SITES[index]
    tops = {variant: [] for variant in wares.VARIANTS}
    for key, r in rows.items():
        variant = r["variant"]
        if r["mount"] == "top":
            tops[variant].append((key, r))
            continue
        slot = group[3 if r["mount"] == "floor" else 4].split()[
            wares.VARIANTS.index(variant)
        ]
        x, y, yaw, outline = _station(s, slot, index, r)
        items.append(dict(key=key, xyz=s.point(x, y, FLOOR), yaw=s.yaw + yaw))
        furniture.append(outline)
        if r["mount"] == "counter":
            positions[variant] = (key, x, y, yaw, r["support"][0])
    if len(furniture) != 6 or len(positions) != 3:
        raise ValueError("室内主件缺失")
    for i, variant in enumerate(wares.VARIANTS):
        base, x, y, yaw, z = positions[variant]
        samples = tops[variant]
        if len(samples) != 4:
            raise ValueError("台面器物目录不全")
        for j, (key, r) in enumerate(samples):
            u = (((j + i + index) % 4) - 1.5) * 0.37
            v = 0.048 * sin(index + i * 2 + j * 4)
            if abs(u) + r["width"] / 2 > 0.75 or abs(v) + r["depth"] / 2 > 0.30:
                raise ValueError("器物超出台面 " + key)
            p = s.point(
                x + u * cos(yaw) - v * sin(yaw),
                y + u * sin(yaw) + v * cos(yaw),
                FLOOR + z,
            )
            items.append(dict(key=key, xyz=p, yaw=s.yaw + yaw, support=base))
    return items, furniture


def plan(lots):
    """从 05 批已装配的地块生成室内清单。门与通路为世界米制，转角为弧度，缺失或失配时中止。"""
    by_id = {lot["building_id"]: lot for lot in lots}
    records = wares.catalog()
    if len(by_id) != len(lots):
        raise ValueError("地块楼号重复")
    result = {}
    for index, (key, kind, title, *_) in enumerate(SITES):
        s = Shell(by_id[key])
        lot = s.lot
        nx, ny = lot["street_normal_xy"]
        if lot["road_id"] != "market_west" or not isclose(
            nx * nx + ny * ny, 1, abs_tol=1e-7
        ):
            raise ValueError("西集街门面数据异常 " + key)
        if s.width < 6.6 or s.depth < 9.5 or s.span < 2 or len(s.levels) < 2:
            raise ValueError("房屋尺度不足 " + key)
        rows = {k: r for k, r in records.items() if r["room"] == index}
        items, furniture = _place(s, index, rows)
        result[key] = dict(
            id=key,
            title=title,
            index=index,
            kind=kind,
            road=lot["road_id"],
            items=items,
            furniture=furniture,
            **_entrance(s, index),
        )
    return result
