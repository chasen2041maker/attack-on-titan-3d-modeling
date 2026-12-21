"""自然景观布点。摄影和漫游共用根部坐标、障碍轮廓和镜头。"""

from math import sin, cos, pi, tau, dist, hypot, atan
from random import Random
from collections import defaultdict
import woodland
import farmstead
from . import groves, relief as r

Oak = r.OAK
BOOKMARKS = {
    "Tree": ((-51, 352), (*Oak, 43.8), 32, "丘上老栎"),
    "Mill": ((-201, 469), (-215, 513, 23), 32, "磨坊"),
    "Farm": ((-201, 493), (-230, 512, 16.4), 35, "打谷场"),
    "Oaks": ((-67, 385.5), (-41, 250, 25), 30, "树下望城"),
    "Vale": ((0, -247), (0, -190, 14), 32, "回望南门"),
}
YARDS = [
    (
        r.FARM,
        0,
        [
            ("mill", -3, 12, 0),
            ("barn", -22, -1, -pi / 2),
            ("cottage", 19, 15, 0.24),
            ("cart", -12, -5, -1.0),
            ("well", 6, 1, 0),
            ("haystack", 16, -4, 0),
            ("haystack", 19, -8, 0.36),
        ],
    ),
]


def polygon(x, y, a, b, angle):
    c, s = cos(angle), sin(angle)
    return [
        (x + c * u - s * v, y + s * u + c * v)
        for u, v in ((-a, -b), (a, -b), (a, b), (-a, b))
    ]


def ring(x, y, radius):
    return [
        (x + radius * cos(i * pi / 6), y + radius * sin(i * pi / 6)) for i in range(12)
    ]


def paths(c):
    north, south = r.trace(c)
    return {
        "hill": [p for p in north if p[1] <= 288]
        + [
            (-55, 310),
            (-51, 344),
            (-50, 364),
            (-53, 378),
            (-54, 391),
            (-60, 396),
            (-71, 396),
        ],
        "mill": [p for p in north if p[1] <= 459]
        + [(-168, 465), (-193, 473), (-201, 469), (-206, 480), (-201, 493)],
        "north_fields": north,
        "south_fields": south,
    }


def cameras(h):
    output = {}
    for name, ((x, y), target, lens, title) in BOOKMARKS.items():
        z = h.height(x, y)
        output[name] = dict(
            eye_m=(x, y, z + 1.65), target_m=target, lens=lens, title=title
        )
    return output


class Planting:
    def __init__(self, c, h, seed):
        self.c = c
        self.h = groves.Roots(h, c, seed)
        self.rng = Random(seed)
        self.items = []
        self.blockers = []
        self.paths = paths(c)
        self.shots = cameras(h)
        self.grid = defaultdict(list)

    def place(self, kind, v, x, y, yaw, tilt=False):
        z = self.h.height(x, y)
        if z is None:
            return False
        u, w = 0, 0
        if tilt:
            dx, dy = cos(yaw) * 0.6, sin(yaw) * 0.6
            a, b = self.h.height(x + dx, y + dy), self.h.height(x - dy, y + dx)
            if a is None or b is None:
                return False
            u, w = atan((b - z) / 0.6), -atan((a - z) / 0.6)
        self.items.append((kind, v, (x, y, z), (u, w, yaw)))
        return True

    def yard(self):
        self.place("ancient", 0, *Oak, -0.43)
        self.blockers.append(ring(*Oak, 2.12))
        for (ox, oy), i, plans in YARDS:
            for k, (kind, x, y, yaw) in enumerate(plans):
                self.place(kind, (i + k) % 3, ox + x, oy + y, yaw)
                self.blockers.append(
                    polygon(ox + x, oy + y, *farmstead.FOOTPRINT[kind], yaw)
                )
            for j in range(-10, 11):
                if -4 <= j <= 5:
                    continue
                x, y = ox + j * 3, oy - 17
                self.place("fence", j % 3, x, y, 0)
                self.blockers.append(polygon(x, y, 1.5, 0.16, 0))

    def allow(self, x, y):
        if y > r.ROAD_MAX_Y:
            if y < 222 or abs(x - r.north_x(self.c, y)) < 15 or dist((x, y), Oak) < 57:
                return False
            if -174 < x < 43 and y < 475:
                return False
            if r.plateau(x, y, r.FARM, 52, 47) < 5:
                return False
            if -238 < x < -130 and 438 < y < 560:
                return False
        else:
            d = hypot(x, y - self.c.shape.center) - self.c.shape.far
            if d < 32 or y > 160 or abs(x - r.south_x(d)) < 15:
                return False
            if abs(x) < 44 and y > -357:
                return False
        return True

    def tree(self, x, y):
        if not self.allow(x, y):
            return
        a, b = int(x // 10), int(y // 10)
        for i in range(a - 1, a + 2):
            for j in range(b - 1, b + 2):
                if any(
                    hypot(x - u, y - v) < groves.TREE_DISTANCE
                    for u, v in self.grid.get((i, j), ())
                ):
                    return
        z = self.h.height(x, y)
        if z is None:
            return
        edge = groves.bank_distance(self.c, x, y)
        if edge is not None and edge < 4:
            return
        kind = groves.species(self.c, (x, y, z), self.rng.random())
        if self.place(kind, self.rng.randrange(3), x, y, self.rng.random() * tau):
            self.grid[a, b].append((x, y))
            if -488 < x < 377 and -1230 < y < 1210:
                self.blockers.append(ring(x, y, 0.79))

    def border(self, ox, oy):
        for j in range(-21, 22):
            for side in (-1, 1):
                self.place("hedge", j % 3, ox + j * 1.56, oy + side * 32, 0, True)
        for j in range(-19, 20):
            if abs(j) < 4:
                continue
            for side in (-1, 1):
                self.place("hedge", j % 3, ox + side * 34, oy + j * 1.56, pi / 2, True)

    def meadow(self):
        rng = self.rng
        # 坡向、风吹草浪和松散花斑决定密度。橡树根部仅避开树干。
        for i in range(-37, 38):
            for j in range(-40, 34):
                x = Oak[0] + 1.39 * i + rng.uniform(-0.49, 0.49)
                y = Oak[1] + 1.39 * j + rng.uniform(-0.49, 0.49)
                d = dist((x, y), Oak)
                if d < 2.19 or abs(x - r.north_x(self.c, y)) < 6.1:
                    continue
                wave = (
                    0.17 * sin(0.075 * x + 0.08 * y)
                    + 0.16 * cos(0.271 * x - 0.134 * y)
                    + 0.1 * sin(0.41 * y)
                )
                edge = max(
                    0.0, min(1.0, (37 - abs(i)) / 13, (j + 40) / 16, (34 - j) / 16)
                )
                density = (0.41 + wave + 0.40 * max(0, 1 - abs(i) / 21)) * edge
                if rng.random() > density:
                    continue
                kind = "fern" if d < 8 and rng.random() < 0.3 else "meadow"
                self.place(kind, rng.randrange(3), x, y, rng.random() * tau, True)
                if rng.random() < 0.36 + wave:
                    self.place(
                        "flowers",
                        rng.randrange(3),
                        x + 0.34,
                        y - 0.29,
                        rng.random() * tau,
                        True,
                    )

    def grass(self):
        rng = self.rng
        self.meadow()
        self.understory()
        ox, oy = r.FARM
        for j in range(23):
            for i in range(21):
                self.place(
                    "wheat",
                    rng.randrange(3),
                    ox - 30 + i * 1.43,
                    oy + 28 + j * 1.32,
                    0,
                    True,
                )
        for x, y in self.paths["north_fields"] + self.paths["south_fields"]:
            for side in (-1, 1):
                if rng.random() < 0.68:
                    self.place(
                        "verge",
                        rng.randrange(3),
                        x + side * rng.uniform(6.1, 10.5),
                        y + rng.uniform(-1.2, 1.2),
                        rng.random() * tau,
                        True,
                    )
        for k in range(123):
            y = -209 - 1.71 * k
            x = r.south_x(self.c.shape.center - y - self.c.shape.far)
            for side in (-1, 1):
                if rng.random() < 0.20:
                    continue
                for q in range(rng.randint(1, 5)):
                    kind = rng.choice(("meadow", "verge", "verge", "flowers"))
                    self.place(
                        kind,
                        rng.randrange(3),
                        x + side * rng.uniform(5.4, 15.4),
                        y + rng.uniform(-1, 1),
                        rng.random() * tau,
                        True,
                    )
        for k in range(44):
            for side in (-1, 1):
                self.place(
                    "verge",
                    k % 3,
                    ox - 30 + 1.38 * k,
                    oy + side * 16,
                    rng.random() * tau,
                    True,
                )
                self.place(
                    "flowers" if k % 3 == 0 else "verge",
                    k % 3,
                    ox + side * 29,
                    oy - 25 + 1.15 * k,
                    rng.random() * tau,
                    True,
                )
        self.border(*r.FARM)

    def understory(self):
        """给丘上透光的草丛缝隙补短草，随坡向不规则稀疏到外围。"""
        sites = defaultdict(list)
        for kind, _, (x, y, _), _angles in self.items:
            if kind in {"meadow", "flowers"}:
                sites[int(x // 2), int(y // 2)].append((x, y))
        rng = Random(1743)
        for _ in range(6700):
            x, y = rng.uniform(-102, -18), rng.uniform(329, 431)
            band = (
                abs(x + 60 + 6 * sin(0.114 * y))
                + 0.52 * abs(y - 380)
                + 6 * sin(x * 0.21 - y * 0.4)
            )
            if (
                band > rng.uniform(28, 58)
                or dist((x, y), Oak) < 2.08
                or abs(x - r.north_x(self.c, y)) < 6.2
            ):
                continue
            i, j = int(x // 2), int(y // 2)
            near = min(
                (
                    hypot(x - u, y - v)
                    for a in (i - 1, i, i + 1)
                    for b in (j - 1, j, j + 1)
                    for u, v in sites[a, b]
                ),
                default=10,
            )
            if near < 1.05:
                continue
            kind = "meadow" if band < 33 and rng.random() < 0.62 else "verge"
            if self.place(kind, rng.randrange(3), x, y, tau * rng.random(), True):
                sites[i, j].append((x, y))

    def create(self):
        self.yard()
        groves.populate(self)
        self.grass()
        return dict(shots=self.shots, routes=self.paths, blockers=self.blockers)


# 控制同一机位周围的摄影与步行网格等级。保留主街、门洞和码头两侧空旷视线。
CLOSE_VIEWS = tuple(eye for eye, *_ in BOOKMARKS.values()) + (
    (-74, 403),
    (-62, 350),
    (-224, 484),
    (-217, 551),
    (24, -462),
    (0, -163),
    (130, 27),
    (0, -16),
    (-118, 103),
)
SHOT_CLEARANCE = 56


def precision(kind, xyz, walk):
    if kind == "ancient" or kind in farmstead.KINDS:
        return int(walk)
    if kind in woodland.SPECIES:
        d = min(dist(xyz[:2], pt) for pt in CLOSE_VIEWS)
        if walk:
            return 2 if d <= SHOT_CLEARANCE else 3
        return 0 if d < 36 else 1 if d < 101 else 2 if d < 300 else 3
    if walk:
        return 2
    d = min(dist(xyz[:2], pt) for pt in CLOSE_VIEWS + (Oak,))
    return 0 if d < 12 else 1 if d < 35 else 2
