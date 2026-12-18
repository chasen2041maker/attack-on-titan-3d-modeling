"""以同一参数表管理区内水泊、主墙闸口、单元切线和连续水面。"""

from dataclasses import dataclass
from math import ceil, floor, sin, cos, sqrt

from aotgen.core.geometry import Mesh, seeded
from aotgen.layout import finish
from aotgen.layout.street_height import BASE
from aotgen.layout.waterfront_height import WATER_Z
from avenue.portals.shell import Shape

EXTENT = 1060
END_MARGIN = 6.0
SAMPLES = (48, 24)
ROW_PITCH = (0.68, 1.54)
PITCH_CLEARANCE = 2.91
WATER_PREFIX = "SM_Water_"
TAIL_DEPTH = 186.0
TAIL_MARGIN = 204.0


@dataclass(frozen=True)
class Channel:
    """全部坐标为城区局部米制。南端收在弧墙以内，北端通到主墙内侧。"""

    shape: Shape
    tail: float
    north: float
    west: float
    east: float
    origin: float
    pitch: float

    @classmethod
    def load(cls, spec):
        wall = Shape.load(spec)
        grid = spec["sample_block"]
        west, east = wall.water - wall.whalf, wall.water + wall.whalf
        tail = wall.center - sqrt((wall.near - END_MARGIN) ** 2 - east**2)
        north = wall.front(east) + wall.thickness
        return cls(
            wall, tail, north, west, east, grid["bounds_m"][0][1], grid["cell_size_m"]
        )

    def spans(self):
        first = floor((self.tail - self.origin) / self.pitch)
        last = ceil((self.north - self.origin) / self.pitch)
        for i in range(first, last):
            lo = max(self.tail, self.origin + i * self.pitch)
            hi = min(self.north, self.origin + (i + 1) * self.pitch)
            yield f"{WATER_PREFIX}{i:+04d}", lo, hi


def level(x, y):
    """波面仅按物理位置求值；分格种子、裁切顺序与 LOD 不改变相同位置的点高。"""
    swell = 0.014 * sin(2.4 * x + 0.92 * y) + 0.009 * cos(0.5 * x - 1.81 * y)
    wave = 0.004 * sin(1.07 * x - 2.66 * y) + 0.003 * cos(3.58 * x + 1.36 * y)
    return WATER_Z + swell + wave


def ribbon(seed, lod, key, rows):
    """每一横截面含纵坐标和左右岸。河弯仅改变横向位置，波相仍按城区坐标取值。"""
    nx = SAMPLES[lod]
    m = Mesh(seeded(seed, key), lod)
    points = []
    faces = []
    for j, (y, left, right) in enumerate(rows):
        for i in range(nx + 1):
            x = right if i == nx else left + (right - left) * i / nx
            points.append((x, y, level(x, y)))
            if i == 0 or j == 0:
                continue
            k = len(points) - 1
            faces.extend([(k - nx - 2, k - nx - 1, k), (k - nx - 2, k, k - 1)])
    m.poly("water", points, faces)
    finish.assign("SM_Canal", m)
    return m


def water(channel, seed, lod):
    """单元边界严格复用整排顶点及纹理坐标，消除旧南段平水与样板波面的断差。"""
    for key, lo, hi in channel.spans():
        ny = ceil((hi - lo) / ROW_PITCH[lod])
        rows = []
        for j in range(ny + 1):
            y = hi if j == ny else lo + (hi - lo) * j / ny
            rows.append((y, channel.west, channel.east))
        yield key, ribbon(seed, lod, key, rows)


def plane(m, mat, x0, y0, x1, y1, h0, h1=None):
    z = h0 if h1 is None else h1
    m.face(mat, [(x0, y0, h0), (x1, y0, h0), (x1, y1, z), (x0, y1, z)])


def ground(spec, c, seed, lod):
    """保留 02 批地面槽口与 M4 东岸接墙斜面。旧主路门槛由 03 批的连续路面取代。"""
    (x0, y0), (x1, y1) = spec["sample_block"]["bounds_m"]
    base = Mesh(seeded(seed, "SM_Site"), lod)
    for a, b, d, e in [
        (-EXTENT, -EXTENT, c.west, c.north),
        (c.east, -EXTENT, EXTENT, c.north),
        (c.west, -EXTENT, c.east, c.tail),
        (-EXTENT, c.north, c.west - TAIL_MARGIN, c.north + TAIL_DEPTH),
        (c.east + TAIL_MARGIN, c.north, EXTENT, c.north + TAIL_DEPTH),
        (-EXTENT, c.north + TAIL_DEPTH, EXTENT, EXTENT),
    ]:
        plane(base, "dirt", a, b, d, e, BASE - 0.006)
    for a, b in ((x0, c.west), (c.east, x1)):
        plane(base, "dirt", a, y0, b, y1, BASE)
    finish.assign("SM_Canal", base)
    yield "SM_Site", base
    canal = Mesh(seeded(seed, "SM_Canal"), lod)
    toe = c.shape.center - c.shape.thickness / 2 - PITCH_CLEARANCE
    plane(canal, "paving", c.east, y1, x1, toe, BASE, 0)
    plane(canal, "paving", c.east, toe, x1, c.north, 0)
    # 南端水泊的横向封石。北面无挡墙，留出水闸通航槽。
    cx = c.shape.water
    width = c.east - c.west
    canal.box("stone", (cx, c.tail - 0.27, -1.18), (width + 1.10, 0.56, 2.48), 0.025)
    canal.box("trim", (cx, c.tail - 0.29, 0.04), (width + 1.14, 0.64, 0.17), 0.016)
    # 侧壁和河床只在水下，避免低角度透过船边看到场景背景。
    plane(canal, "damp", c.west, c.tail, c.east, c.north, WATER_Z - 1.48)
    finish.assign("SM_Canal", canal)
    yield "SM_Canal", canal


def _edge(mesh, y, pitch):
    row = {}
    for face, key, uv in zip(mesh.faces, mesh.keys, mesh.uv, strict=True):
        if key != "water":
            raise ValueError("水面单元混入非水材质")
        for vertex, coord in zip(face, uv, strict=True):
            x, v, z = mesh.verts[vertex]
            if v != y:
                continue
            record = (z, *coord)
            if row.setdefault(x, record) != record:
                raise ValueError("同一排顶点的 UV 或标高不一致")
            if max(abs(coord[0] - x / pitch), abs(coord[1] - y / pitch)) > 1e-5:
                raise ValueError("水面 UV 未按城区坐标铺设")
    return row


def check_water(spec, parts):
    """检查 features 产物。传入以名称为键的 Mesh 字典，边界、波面或接缝不合则报错。"""
    channel = Channel.load(spec)
    rows = []
    previous = None
    errors = []
    for key, lo, hi in channel.spans():
        m = parts[key]
        pitch = finish.PERIOD[m.lod]
        a, b = _edge(m, lo, pitch), _edge(m, hi, pitch)
        for row in (a, b):
            if (
                len(row) != SAMPLES[m.lod] + 1
                or min(row) != channel.west
                or max(row) != channel.east
            ):
                raise ValueError(f"{key} 水面宽度不足")
        if previous is not None and a != previous:
            raise ValueError(f"{key} 水面拼缝不连续")
        previous = b
        errors.extend(abs(level(x, y) - z) for x, y, z in m.verts)
        rows.append(
            dict(key=key, y_m=[lo, hi], width_vertices=len(a), triangles=len(m.faces))
        )
    if max(errors) > 1e-6:
        raise ValueError("水面点高不符合波形")
    if "SM_Tailwater" in parts:
        tail = parts["SM_Tailwater"]
        if previous != _edge(tail, channel.north, finish.PERIOD[tail.lod]):
            raise ValueError("水闸内外波面未对齐")
    return dict(
        level_m=WATER_Z,
        span_m=[channel.tail, channel.north],
        bank_x_m=[channel.west, channel.east],
        pitch_m=channel.pitch,
        joints=len(rows) - 1,
        world_uv_gap=0,
        height_error_m=max(errors),
        cells=rows,
    )
