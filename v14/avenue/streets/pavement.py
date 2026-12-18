"""门到门的连续石路、车辙、路缘、篦沟和铺装。长度单位为米。"""

from bisect import bisect_right
from math import ceil, cos, sin, hypot
from aotgen.core.geometry import Mesh, seeded
from aotgen.layout.street_height import BASE, PAVE_Z, KERB_Z, crown, _near

ROADS = ("gate_south", "gate_road", "gate_north")
ROAD_MIN_Y = -207.0
ROAD_MAX_Y = 201.0
SIDEWALK_INSET = 0.75
EXTENSION_INSET = 1.56
TRACKS = (0.98, 2.42)
REQUIRED_HALF = 4.6


class Axis:
    """沿原米制中心线按水平里程裁切，接头两侧共享同一排点。"""

    def __init__(self, spec, plan):
        rows = {v["id"]: v for v in plan["roads"]}
        roads = [rows[k] for k in ROADS]
        self.side_roads = [
            v
            for k, v in rows.items()
            if k not in ROADS and any(abs(p[0]) < 10 for p in v["points_m"])
        ]
        self.width = roads[0]["width_m"]
        if self.width != 10 or any(v["width_m"] != self.width for v in roads):
            raise ValueError("本版双辙断面和门洞按十米路面衔接")
        self.profile = crown(self.width)
        self.south = spec["district"]["outer_gate_m"][1]
        self.north = spec["district"]["inner_gate_m"][1]
        self.half_gate = spec["district"]["wall_thickness_parameter_m"] * 0.5
        first, last = spec["sample_block"]["bounds_m"]
        self.old = (first[1], last[1])
        raw = [
            list(reversed(roads[0]["points_m"])),
            roads[1]["points_m"],
            roads[2]["points_m"],
        ]
        if any(a[-1] != b[0] for a, b in zip(raw, raw[1:])):
            raise ValueError("主街中心线断开")
        pts = [(0, ROAD_MIN_Y), *raw[0], *raw[1][1:], *raw[2][1:], (0, ROAD_MAX_Y)]
        self.points = pts
        self.y = [pt[1] for pt in pts]
        if self.y != sorted(set(self.y)):
            raise ValueError("主街里程重复或逆行")
        self.slopes = [(u - x) / (v - y) for (x, y), (u, v) in zip(pts, pts[1:])]
        scale = [hypot(1, m) for m in self.slopes]
        # 切面平行于 X 轴。轻弯处采用相邻中线最大斜率，实际宽度不减。
        self.width_coeff = [max(scale[max(0, i - 1) : i + 1]) for i in range(len(pts))]

    def point(self, d, y, z):
        i = min(len(self.slopes) - 1, max(0, bisect_right(self.y, y) - 1))
        x0, y0 = self.points[i]
        s = (y - y0) / (self.y[i + 1] - y0)
        k = self.width_coeff[i] + s * (self.width_coeff[i + 1] - self.width_coeff[i])
        return x0 + self.slopes[i] * (y - y0) + d * k, y, z

    def road_z(self, d, y):
        dist = abs(d)
        for (a, za), (b, zb) in zip(self.profile, self.profile[1:]):
            if dist <= b:
                h = za + (zb - za) * (dist - a) / (b - a)
                break
        else:
            raise ValueError("超出路面")
        # 两队马车轮距均为 1.44 米，沿路车辙有细微晃动及磨损深浅变化。
        s = 1 if d >= 0 else -1
        radius = min(
            abs(
                d
                - s * target
                - 0.043 * sin(0.35 * y + s * target)
                - 0.015 * sin(1.7 * y)
            )
            for target in TRACKS
        )
        cut = max(0, 1 - (radius / 0.16) ** 2) ** 2
        return h - cut * (0.008 + 0.003 * cos(y * 0.37) + 0.002 * sin(y * 0.78 + s))

    def crossing(self, y, side):
        x = self.point(side * 5.35, y, 0)[0]
        clear = min(
            _near(x, y, r["points_m"]) - r["width_m"] / 2 for r in self.side_roads
        )
        return clear < 0.89

    def inset(self, y):
        if y <= self.south + self.half_gate + 3 or y >= self.north - self.half_gate - 3:
            return 0
        if self.old[0] <= y <= self.old[1]:
            return SIDEWALK_INSET
        return EXTENSION_INSET


def _rows(axis, step):
    for a, b in zip(axis.y, axis.y[1:]):
        count = ceil((b - a) / step)
        for i in range(count):
            yield a + (b - a) * i / count
    yield axis.y[-1]


def _bed(axis, lod, seed):
    m = Mesh(seeded(seed, "road_bed"), lod)
    ds = {d for d, _ in axis.profile}
    for track in TRACKS:
        ds.update(track + u for u in (-0.22, -0.10, 0, 0.10, 0.22) if not lod)
    line = sorted(ds | {-v for v in ds})
    vertices = []
    faces = []
    keys = []
    n = len(line)
    for i, y in enumerate(_rows(axis, 4.5 if lod else 0.78)):
        for j, d in enumerate(line):
            vertices.append(axis.point(d, y, axis.road_z(d, y)))
            if j and i:
                k = i * n + j
                faces.append((k - n - 1, k - n, k, k - 1))
                keys.append("cobble" if abs(d + line[j - 1]) < 9.56 else "dirt")
    m.poly("cobble", vertices, faces)
    m.keys[:] = keys
    return m


def _edge(m, axis, side, y0, y1, size):
    half = axis.width / 2
    stone = KERB_Z + m.rng.uniform(-0.003, 0.003)
    joint = m.rng.uniform(0.175, 0.235)
    shoulders = [
        (0, -0.06),
        (0.008, stone - 0.023),
        (0.025, stone),
        (joint - 0.018, stone),
        (joint, PAVE_Z),
        (size, PAVE_Z),
        (size, BASE - 0.02),
    ]
    low, high = [
        [axis.point(side * (half + x), y, z) for x, z in shoulders] for y in (y0, y1)
    ]
    for i, (a, b, c, d) in enumerate(zip(low, low[1:], high[1:], high)):
        m.face("curb" if i <= 3 else "paving", [a, b, c, d][::side])
    for ring, sign in ((low, side), (high, -side)):
        # 背面略低于基底，因此底面不必重复封闭。
        for j in range(1, len(ring) - 1):
            m.face(
                "curb" if j < 4 else "paving", [ring[0], ring[j], ring[j + 1]][::sign]
            )


def _drain(m, axis, s, y):
    x = axis.point(s * 4.89, y, 0)[0]
    m.box("dark", (x, y, -0.026), (0.223, 0.56, 0.016), 0)
    for side in (-1, 1):
        m.box("iron", (x + 0.094 * side, y, -0.011), (0.027, 0.562, 0.024), 0)
        m.box("iron", (x, y + side * 0.269, -0.008), (0.216, 0.027, 0.027), 0)
    for i in range(-4, 5):
        m.box("iron", (x, y + 0.056 * i, -0.009), (0.176, 0.019, 0.023), 0)


def _shoulders(axis, lod, seed):
    m = Mesh(seeded(seed, "road_curb"), lod)
    for side in (-1, 1):
        y = axis.y[0]
        last_drain = y
        for end in axis.y[1:]:
            while y < end - 0.00001:
                advance = m.rng.uniform(0.72, 1.35) if not lod else 2.3
                if axis.crossing(y, side) or axis.crossing(min(end, y + advance), side):
                    advance = 0.25
                stop = min(end, y + advance)
                if end - stop < 0.118:
                    stop = end
                mid = (y + stop) / 2
                width = axis.inset(mid)
                if width and not axis.crossing(mid, side):
                    _edge(m, axis, side, y + 0.004, stop - 0.004, width)
                    if not lod and mid - last_drain > m.rng.uniform(13, 23):
                        _drain(m, axis, side, mid)
                        last_drain = mid
                y = stop
    return m


def _fallen(m, x, y, z):
    a = m.rng.uniform(-3.14, 3.14)
    w = m.rng.uniform(0.009, 0.027)
    c, s = cos(a), sin(a)
    points = [
        (x + u * c - v * s, y + v * c + u * s, z + h)
        for u, v, h in [
            (-2.1 * w, 0, 0.004),
            (0, -w, 0.003),
            (0, 0, 0.008),
            (0, w, 0.001),
            (1.82 * w, 0, 0),
        ]
    ]
    m.poly(
        m.rng.choice(("oakshade", "leaf2", "ochre", "oaklight")),
        points,
        [(0, 1, 2), (0, 2, 3), (2, 1, 4), (3, 2, 4)],
    )


def _scatter(axis, seed):
    m = Mesh(seeded(seed, "road_silt"), 0)
    for _ in range(147):
        side = m.rng.choice((-1, 1))
        mid = m.rng.uniform(axis.south + 12, axis.north - 12)
        for _ in range(m.rng.randint(4, 13)):
            y = mid + m.rng.uniform(-0.96, 0.96)
            d = side * (4.72 - 0.43 * m.rng.random() ** 2)
            _fallen(m, *axis.point(d, y, axis.road_z(d, y) + 0.001))
    return m


def pavement(axis, lod, seed):
    """按全线共用的骨架输出铺石、排水与路缘。轻量档取消碎叶和毫米级刻痕。"""
    yield "AV_Road", _bed(axis, lod, seed)
    yield "AV_Curb", _shoulders(axis, lod, seed)
    if not lod:
        yield "AV_Leaves", _scatter(axis, seed)
