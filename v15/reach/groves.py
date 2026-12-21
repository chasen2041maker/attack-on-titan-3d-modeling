"""按水岸、坡地和低地建立林核。试点集中在林核附近，越过林缘时逐渐变稀。"""

from math import cos, sin, tau

from . import relief as r
from .ground import ROW, Surface, encode

BANK_TREES = ("willow", "poplar")
HIGHLAND_TREES = ("pine", "fir", "spruce")
LOWLAND_TREES = ("oak", "ash", "beech", "linden", "birch")
SHORE_LIMIT = 52
TREE_DISTANCE = 5.2
NEAR_GROVES = (
    (-308, 455, 68),
    (-320, 543, 52),
    (-276, 601, 60),
    (-130, 629, 48),
    (-55, 557, 37),
    (66, 365, 32),
    (181, 354, 30),
    (236, 429, 60),
    (280, 515, 65),
    (202, 653, 62),
    (-338, 720, 78),
    (-403, 684, 63),
    (-296, 890, 60),
    (-84, 926, 89),
    (-133, -284, 56),
    (-94, -328, 42),
    (109, -291, 48),
    (149, -354, 53),
    (-196, -377, 92),
    (144, -493, 55),
    (-173, -545, 52),
    (75, -608, 53),
    (-263, -361, 52),
    (-421, -192, 43),
    (388, -155, 63),
    (434, -193, 81),
    (-455, 42, 48),
    (478, 25, 77),
    (492, -289, 67),
)


class Roots:
    """仅对植物补足河岸高度，步行系统仍只开放原先的实体可走路面。"""

    def __init__(self, ground, c, seed):
        self.ground = ground
        self.head = c.north + r.TAIL_DEPTH
        channel = r.stream(c, seed, False)
        rows = encode([channel], walk=False)
        self.banks = Surface(ROW.iter_unpack(rows[8:]))

    def height(self, x, y):
        z = self.ground.height(x, y)
        if z is not None or y < self.head:
            return z
        return self.banks.height(x, y)


def bank_distance(c, x, y):
    if y <= c.north:
        return None
    _, left, right = r.bend(c, y - c.north)
    return max(left - x, x - right)


def habitat(c, x, y, z):
    """按实测河距与山体高程分区，无水岸的区域使用局部山脊作为树线。"""
    edge = bank_distance(c, x, y)
    if edge is not None and edge < SHORE_LIMIT:
        return "bank"
    treeline = 28.5 + 4.6 * sin(0.012 * x + 0.009 * y) + 2.2 * cos(0.019 * y)
    return "slope" if z >= treeline else "valley"


def species(c, point, choice):
    x, y, z = point
    biotope = habitat(c, x, y, z)
    if biotope == "bank":
        return BANK_TREES[int(choice > 0.54)]
    pool = HIGHLAND_TREES if biotope == "slope" else LOWLAND_TREES
    # 林核偏好同种优势木，保留少量伴生树。
    wave = 0.5 + 0.25 * sin(0.028 * x + 0.017 * y) + 0.25 * cos(0.019 * x - 0.034 * y)
    index = int(len(pool) * (choice if choice < 0.35 else wave))
    return pool[min(len(pool) - 1, index)]


def stand(plan, cx, cy, size):
    """短轴与坡向变化，主林团边缘设置两簇向外破碎的小林带。"""
    rng = plan.rng
    a = rng.random() * tau
    width = size**0.5
    for i in range(size):
        if i < size * 0.68:
            reach = 0
        else:
            reach = width * (4.1 if i % 2 else -3.7)
        along = rng.gauss(reach, width * 2.65)
        across = rng.gauss(0, width * 1.54)
        y = cy + along * sin(a) + across * cos(a)
        x = cx + along * cos(a) - across * sin(a) + 6 * sin(0.073 * y)
        plan.tree(x, y)


def gallery(plan):
    """河道两侧的林带成片生长，并留出不连续的滩地和开阔水湾。"""
    rng = plan.rng
    for side in (-1, 1):
        for i in range(12):
            cy = 427 + 77 * i + rng.uniform(-27, 27)
            for _ in range(rng.randint(12, 25)):
                y = rng.gauss(cy, 18)
                if not plan.c.north + r.TAIL_DEPTH + 9 < y < r.NORTH_END - 20:
                    continue
                _, left, right = r.bend(plan.c, y - plan.c.north)
                edge = left if side < 0 else right
                plan.tree(edge + side * (5 + 39 * rng.random() ** 1.54), y)


def understory(plan):
    rng = plan.rng
    trees = [
        p
        for k, v, p, a in plan.items
        if k in BANK_TREES + LOWLAND_TREES + HIGHLAND_TREES
    ]
    for x, y, z in trees:
        near = abs(x) < 414 and -675 < y < 805
        if rng.random() > (0.62 if near else 0.073):
            continue
        for i in range(rng.randint(2, 4)):
            angle = rng.random() * tau
            radius = rng.uniform(1.55, 5.72)
            u, v = x + radius * cos(angle), y + radius * sin(angle)
            edge = bank_distance(plan.c, u, v)
            if not plan.allow(u, v) or (edge is not None and edge < 2):
                continue
            kind = rng.choice(("fern", "fern", "scrub", "verge")) if i else "scrub"
            plan.place(kind, rng.randrange(3), u, v, rng.random() * tau, True)


def populate(plan):
    gallery(plan)
    for x, y, size in NEAR_GROVES:
        stand(plan, x, y, size)
    rng = plan.rng
    for _ in range(97):
        x, y = rng.uniform(-1300, 1300), rng.uniform(-1230, 1270)
        if abs(x) < 360 and -550 < y < 740:
            continue
        stand(plan, x, y, rng.randint(33, 97))
    for _ in range(117):
        plan.tree(rng.uniform(-1280, 1280), rng.uniform(-1250, 1220))
    understory(plan)
