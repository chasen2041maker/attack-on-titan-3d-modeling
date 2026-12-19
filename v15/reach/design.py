"""自然景观布点。摄影和漫游共用根部坐标、障碍轮廓和镜头。"""

from math import sin, cos, pi, tau, dist, hypot, atan
from random import Random
from collections import defaultdict
import woodland
import farmstead
from . import relief as r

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
    (
        r.CAMP,
        1,
        [
            ("cottage", -12, 10, 0.25),
            ("barn", 14, 6, 0.18),
            ("well", -4, -1, 0),
            ("haystack", 10, -8, -0.2),
            ("cart", 1, -9, 0.9),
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
        self.h = h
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
            if (
                d < 32
                or y > 160
                or abs(x - r.south_x(d)) < 15
                or r.plateau(x, y, r.CAMP, 36, 34) < 6
            ):
                return False
            if abs(x) < 44 and y > -357:
                return False
        return True

    def tree(self, x, y, kind=None):
        if not self.allow(x, y):
            return
        a, b = int(x // 10), int(y // 10)
        for i in range(a - 1, a + 2):
            for j in range(b - 1, b + 2):
                if any(hypot(x - u, y - v) < 7.4 for u, v in self.grid.get((i, j), ())):
                    return
        if kind is None:
            zone = sin(0.011 * x - 0.009 * y) + cos(0.006 * x + 0.015 * y)
            species = woodland.SPECIES
            kind = self.rng.choice(species[7:] if zone < -0.71 else species[:7])
        if self.place(kind, self.rng.randrange(3), x, y, self.rng.random() * tau):
            self.grid[a, b].append((x, y))
            if -488 < x < 377 and -1230 < y < 1210:
                self.blockers.append(ring(x, y, 0.79))

    def woods(self):
        for x, y in [
            (-279, 495),
            (-319, 512),
            (-88, 469),
            (-132, 481),
            (137, -543),
            (-77, -406),
        ]:
            self.tree(x, y)
        for j in range(170):
            x = self.rng.uniform(-1288, 1288)
            y = self.rng.uniform(-1261, 1280)
            kind = self.rng.choice(woodland.SPECIES)
            for _ in range(self.rng.randint(12, 46)):
                self.tree(
                    x + self.rng.gauss(0, 35),
                    y + self.rng.gauss(0, 42),
                    kind if self.rng.random() < 0.63 else None,
                )
        for _ in range(570):
            self.tree(self.rng.uniform(-1010, 1010), self.rng.uniform(-1130, 1210))

    def border(self, ox, oy):
        for j in range(-21, 22):
            for side in (-1, 1):
                self.place("hedge", j % 3, ox + j * 1.56, oy + side * 32, 0, True)
        for j in range(-19, 20):
            if abs(j) < 4:
                continue
            for side in (-1, 1):
                self.place("hedge", j % 3, ox + side * 34, oy + j * 1.56, pi / 2, True)

    def grass(self):
        rng = self.rng
        for i in range(-20, 21):
            for j in range(-30, 18):
                x = Oak[0] + 1.42 * i + rng.uniform(-0.29, 0.29)
                y = Oak[1] + 1.42 * j + rng.uniform(-0.30, 0.30)
                distance = dist((x, y), Oak)
                if (
                    distance < 2.4
                    or distance > 40 + rng.gauss(0, 3)
                    or (abs(i) > 16 or j > 12)
                    and rng.random() < 0.53
                ):
                    continue
                kind = "fern" if distance < 6.3 and rng.random() < 0.45 else "meadow"
                self.place(kind, rng.randrange(3), x, y, rng.random() * tau, True)
                if rng.random() < 0.48:
                    self.place(
                        "flowers",
                        rng.randrange(3),
                        x + 0.21,
                        y - 0.35,
                        rng.random() * tau,
                        True,
                    )
        for center in (r.FARM, r.CAMP):
            for j in range(23):
                for i in range(21):
                    x = center[0] - 30 + i * 1.43
                    y = center[1] + (
                        28 + j * 1.32 if center == r.FARM else -27 - j * 1.32
                    )
                    self.place("wheat", rng.randrange(3), x, y, 0, True)
        for p in self.paths["north_fields"] + self.paths["south_fields"]:
            for s in (-1, 1):
                self.place("verge", rng.randrange(3), p[0] + s * 6.5, p[1], 1.57, True)
        for k in range(88):
            y = -211 - 1.34 * k
            x = r.south_x(self.c.shape.center - y - self.c.shape.far)
            for side in (-1, 1):
                for q in range(3):
                    self.place(
                        "verge" if q != 2 else "flowers",
                        rng.randrange(3),
                        x + side * (5.7 + 1.15 * q),
                        y + rng.uniform(-0.6, 0.6),
                        rng.random() * tau,
                        True,
                    )
        for ox, oy in (r.FARM, r.CAMP):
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
        for coords in (r.FARM, r.CAMP):
            self.border(*coords)

    def create(self):
        self.yard()
        self.woods()
        self.grass()
        return dict(shots=self.shots, routes=self.paths, blockers=self.blockers)


def precision(kind, xyz, walk):
    if kind == "ancient":
        return int(walk)
    if kind in farmstead.KINDS:
        return int(walk)
    if kind in woodland.SPECIES:
        d = min(dist(xyz[:2], p) for p in (r.FARM, r.CAMP, Oak, (0, -246)))
        tier = 0 if d < 73 else 1 if d < 184 else 2 if d < 496 else 3
        return min(3, tier + (2 if walk else 0))
    if walk:
        return 2
    d = min(
        dist(xyz[:2], p)
        for p in (
            Oak,
            (-51, 352),
            (-67, 385.5),
            (-203, 510),
            (68, -567),
            (-217, 551),
            (-201, 469),
            (0, -247),
            (-201, 493),
        )
    )
    return 0 if d < 13 else 1 if d < 36 else 2
