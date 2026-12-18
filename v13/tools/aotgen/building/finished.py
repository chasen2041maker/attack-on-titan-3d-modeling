"""M3 沿街外壳。保留 M2 地块、开间和碰撞，增加窗口空腔、檐线及材料分工。"""

from math import sin, cos, pi
import random

from aotgen.building import terrace, clay_tiles
from aotgen.building.fronts import StudyMesh
from aotgen.core.geometry import ZERO, seeded

WOOD = {"wood", "trim", "dark", "shutter_green", "shutter_blue", "sign"}


def profile(lot):
    design = terrace.profile(lot)
    color = random.Random(seeded(lot["seed"], "finish"))
    if color.random() < 0.24:
        design["shade"] = "plaster_ochre"
    design["shutter"] = color.choice(("wood", "shutter_green", "shutter_blue", "trim"))
    return design


def house(lot, lod, neighbor=None):
    """返回当前层的米制网格、障碍多边形和屋脊高度，缺少相邻地块时由白模生成器报错。"""
    return terrace.house(lot, lod, neighbor, skin=StreetMesh(lot, lod))


class StreetMesh(StudyMesh):
    """每栋窗饰独享子种子，灰泥变体和窗扇配色在三档保持一致。"""

    def __init__(self, lot, lod):
        super().__init__(lot["seed"], lod)
        self.lot = lot
        self.front = False
        self.design = profile(lot)
        self.accents = random.Random(seeded(lot["seed"], "beams"))
        self.drop = self.accents.uniform(0.037, 0.084)
        self.phase = self.accents.random() * pi
        self.voids = []
        x, y, _ = lot["front_center_m"]
        self.close_roof = abs(x - 30) < 25 and -17 < y < 42

    def _grain(self, key, start):
        # 直角木料六面按长轴排纹，避免立柱和横楣使用同一木纹片段。
        u, v = self.rng_uv.random(), self.rng_uv.random()
        for i in range(start, len(self.uv)):
            uv = self.uv[i]
            if key in WOOD and uv[2][1] > uv[2][0]:
                self.uv[i] = [(u + b, v - a) for a, b in uv]
            else:
                self.uv[i] = [(u + a, v + b) for a, b in uv]

    def box(self, mat, center, size, bevel=0, rot=ZERO):
        x, y, z = center
        w, d, h = size
        if mat == "glass" and self.front and not self.lod:
            self.voids.append((x, z, w, h))
            pane = [
                (x - w / 2, y, z - h / 2),
                (x - w / 2, y, z + h / 2),
                (x + w / 2, y, z + h / 2),
                (x + w / 2, y, z - h / 2),
            ]
            self.face("glass", pane)
            return
        if mat in ("roof", "tile", "slate") and rot[1]:
            clay_tiles.slope(self, mat, center, size, rot[1])
            return
        if mat == "wood" and rot[2]:
            mat = self.design["shutter"]
        if mat == "wood" and self.front and y == 0.65:
            mat = "sign"
        if not self.lod and rot == ZERO and mat in WOOD:
            if max(w, d) > 3 and min(w, d) < 0.31 and h < 0.3:
                clay_tiles.long_board(self, mat, center, size)
                return
            if self.front and h > 1 and w <= 0.16:
                bevel = 0.006
            elif self.front and h > 0.055 and w > 0.10:
                bevel = 0.004
        start = len(self.uv)
        super().box(mat, center, size, bevel, rot)
        if rot == ZERO and not bevel:
            self._grain(mat, start)

    def cyl(self, mat, a, b, r, n=10, r2=None):
        if mat == "wood" and self.front and r == 0.317:
            mat = "sign"
        super().cyl(mat, a, b, r, n, r2)

    def beam(self, mat, a, b, width, depth=None, bevel=0.004):
        if not self.lod and mat in WOOD:
            width *= self.accents.uniform(0.947, 1.061)
            bevel = min(width * 0.062, 0.007)
        super().beam(mat, a, b, width, depth, bevel)

    def facade(self, key, w, depth, y, low, top):
        self.front = False
        if not self.voids:
            self.box(
                key, (0, (y - depth) / 2, (low + top) / 2), (w, depth + y, top - low)
            )
            return
        back = y - 0.54
        self.box(
            key, (0, (back - depth) / 2, (low + top) / 2), (w, depth + back, top - low)
        )

        def pier(a, b, z1, z2):
            self.box(
                key,
                ((a + b) / 2, (y + back) / 2, (z1 + z2) / 2),
                (b - a, y - back, z2 - z1),
            )

        left = -w / 2
        for x, z, width, height in sorted(self.voids):
            a, b = x - width / 2 + 0.019, x + width / 2 - 0.019
            bottom = z - height / 2
            pier(left, a, low, top)
            pier(a, b, low, bottom + 0.012)
            pier(a, b, z + height / 2 - 0.016, top)
            self.box(
                "dark", (x, back + 0.012, z), (width - 0.042, 0.019, height - 0.039)
            )
            if width > 1.5:
                self._shop(x, y, bottom, width)
            else:
                self._linen(x, y, bottom, width, height)
            left = b
        pier(left, w / 2, low, top)
        self.voids.clear()

    def _linen(self, x, y, bottom, w, h):
        # 两幅不同开度的褶帘，褶线向帘脚外张。
        for s in (-1, 1):
            edge = x + s * (w / 2 - 0.02)
            span = w * self.accents.uniform(0.105, 0.425)
            c = e = None
            for k in range(8):
                step = k / 8
                d = y - 0.109 + 0.029 * cos(k * 2.65)
                a = (edge - s * span * step, d, bottom + h - 0.017)
                b = (
                    edge - s * span * step * 1.06,
                    d - 0.012,
                    bottom + 0.03 + 0.017 * sin(k * 2),
                )
                if k:
                    self.face("curtain", [c, e, b, a] if s < 0 else [a, b, e, c])
                c, e = a, b

    def _shop(self, x, y, bottom, w):
        for row in (0, 0.58):
            z = bottom + row + 0.04
            self.box("trim", (x, y - 0.26, z), (w - 0.032, 0.33, 0.06))
            for i in range(5):
                u = x + (i - 2) * w * 0.171
                depth = y - self.accents.uniform(0.18, 0.36)
                h = self.accents.uniform(0.119, 0.255)
                r = self.accents.uniform(0.051, 0.084)
                key = self.accents.choice(
                    ("linen", "cream", "plaster_ochre", "shutter_green", "wood")
                )
                self.cyl(
                    key, (u, depth, z + 0.03), (u, depth, z + 0.03 + h), r, 7, r * 0.66
                )
                self.cyl(
                    "trim",
                    (u, depth, z + 0.03 + h),
                    (u, depth, z + 0.088 + h),
                    r * 0.42,
                    6,
                )
        self._linen(x, y, bottom, w, 1.69)
