"""米制程序网格。局部基向量保留木纹方向，实例只存放刚体变换。"""

import hashlib
import math
import random
from itertools import product


def add(p, q):
    return tuple(a + b for a, b in zip(p, q, strict=True))


def sub(p, q):
    return tuple(a - b for a, b in zip(p, q, strict=True))


def mul(p, s):
    return tuple(x * s for x in p)


def dot(a, b):
    return sum(v * w for v, w in zip(a, b, strict=True))


def unit(v):
    return mul(v, 1 / math.hypot(*v))


def cross(a, b):
    x, y, z = a
    i, j, k = b
    return y * k - z * j, z * i - x * k, x * j - y * i


def rotate(v, r):
    x, y, z = v
    a, b, c = r
    co, si = math.cos, math.sin
    y, z = y * co(a) - z * si(a), y * si(a) + z * co(a)
    x, z = x * co(b) + z * si(b), z * co(b) - x * si(b)
    return x * co(c) - y * si(c), x * si(c) + y * co(c), z


AXES = ((1, 0, 0), (0, 1, 0), (0, 0, 1))
ZERO = (0, 0, 0)
CORNERS = tuple(product((-1, 1), repeat=3))


def _ring(indices, pts, normal):
    center = tuple(sum(p) / len(indices) for p in zip(*(pts[i] for i in indices)))
    u = unit(sub(pts[indices[0]], center))
    v = cross(normal, u)
    return tuple(
        sorted(
            indices,
            key=lambda i: math.atan2(
                dot(sub(pts[i], center), v), dot(sub(pts[i], center), u)
            ),
        )
    )


def _chamfer(cut):
    entries = [(s, a) for s in CORNERS for a in (range(3) if cut else (-1,))]
    pts = [
        tuple(c * (1 if j == a else 0.8) for j, c in enumerate(s)) for s, a in entries
    ]
    faces = []
    for mask in product((-1, 0, 1), repeat=3):
        if not any(mask) or (not cut and sum(map(abs, mask)) != 1):
            continue
        ids = [
            i
            for i, (s, a) in enumerate(entries)
            if (not cut or mask[a]) and all(not m or c == m for m, c in zip(mask, s))
        ]
        faces.append(_ring(ids, pts, unit(mask)))
    return entries, faces


SHAPES = (_chamfer(False), _chamfer(True))


def seeded(seed, name):
    """子种子只依赖稳定标识和构建种子。"""
    return seed + int.from_bytes(
        hashlib.sha256(name.encode("ascii")).digest()[:8], "big"
    )


class Mesh:
    """保存顶点、面、材质和局部 UV 坐标。每个部件拥有独立随机数序列。"""

    def __init__(self, seed, lod=0):
        self.seed, self.lod = seed, lod
        self.rng = random.Random(seed)
        self.verts = []
        self.faces = []
        self.keys = []
        self.uv = []
        self.prototypes = {}
        self.placements = []

    def poly(self, mat, verts, faces, grain=None):
        verts = list(verts)
        offset = len(self.verts)
        self.verts.extend(verts)
        # 投影到每个表面的局部切平面，避免世界轴投影在斜撑与端面退化。
        du, dv = (self.rng_uv.random() for _ in range(2))
        period = (1.99, 8.0, 16.02)[self.lod]
        for f in faces:
            f = tuple(f)
            ps = [verts[i] for i in f]
            vs = [sub(p, ps[0]) for p in ps]
            edges = [sub(b, a) for a, b in zip(ps, ps[1:] + ps[:1])]
            n = unit(
                max(
                    (cross(v, w) for v, w in zip(vs[1:], vs[2:])),
                    key=lambda v: dot(v, v),
                )
            )
            t = cross(n, grain) if grain else ZERO
            if dot(t, t) < 1e-10:
                t = cross(n, max(edges, key=lambda v: dot(v, v)))
            y = unit(t)
            x = cross(y, n)
            self.uv.append(
                [(du + dot(p, x) / period, dv + dot(p, y) / period) for p in vs]
            )
            self.faces.append(tuple(offset + i for i in f))
            self.keys.append(mat)

    @property
    def rng_uv(self):
        if not hasattr(self, "_uv_random"):
            self._uv_random = random.Random(seeded(self.seed, "uv"))
        return self._uv_random

    def _block(self, mat, center, size, axes, bevel):
        if min(size) <= 0:
            raise ValueError(f"无效尺寸 {size}")
        cut = min(min(size) * 0.23, bevel) if self.lod == 0 else 0
        entries, faces = SHAPES[cut > 0]
        pts = []
        for signs, major in entries:
            p = center
            for i, basis in enumerate(axes):
                inset = cut if i != major else 0
                p = add(p, mul(basis, signs[i] * (size[i] / 2 - inset)))
            pts.append(p)
        self.poly(mat, pts, faces, axes[max(range(3), key=size.__getitem__)])

    def box(self, mat, center, size, bevel=0.004, rot=ZERO):
        self._block(mat, center, size, [rotate(a, rot) for a in AXES], bevel)

    def beam(self, mat, a, b, width, depth=None, bevel=0.004):
        delta = sub(b, a)
        z = unit(delta)
        x = unit(cross(AXES[1], z)) if abs(z[1]) < 0.999999 else AXES[0]
        y = unit(cross(z, x))
        self._block(
            mat,
            mul(add(a, b), 0.5),
            (width, depth or width, math.hypot(*delta)),
            (cross(y, z), y, z),
            bevel,
        )

    def face(self, mat, points):
        self.poly(mat, points, [list(range(len(points)))])

    def panel(self, mat, points, y_min, y_max):
        pts = list(points)
        n = len(pts)
        if sum(a[0] * b[1] - b[0] * a[1] for a, b in zip(pts, pts[1:] + pts[:1])) < 0:
            pts.reverse()
        self._prism(mat, [(x, y, z) for y in (y_max, y_min) for x, z in pts], n)

    def _prism(self, mat, pts, n, grain=None):
        faces = [tuple(reversed(range(n))), tuple(range(n, 2 * n))]
        faces.extend((i, (i + 1) % n, (i + 1) % n + n, i + n) for i in range(n))
        self.poly(mat, pts, faces, grain)

    def cyl(self, mat, a, b, r, n=10, r2=None):
        axis = unit(sub(b, a))
        u = unit(cross(AXES[2 if abs(axis[2]) < 0.9 else 1], axis))
        v = cross(axis, u)
        dirs = [
            add(mul(u, math.cos(i * math.tau / n)), mul(v, math.sin(i * math.tau / n)))
            for i in range(n)
        ]
        pts = [
            add(base, mul(d, radius))
            for base, radius in ((a, r), (b, r if r2 is None else r2))
            for d in dirs
        ]
        if r2 == 0:
            self.poly(
                mat,
                pts[:n] + [b],
                [list(reversed(range(n)))] + [(i, (i + 1) % n, n) for i in range(n)],
                axis,
            )
        else:
            self._prism(mat, pts, n, axis)

    def ball(self, mat, center, size, n=8, rings=4):
        points = []
        faces = []
        for j in range(1, rings):
            t = math.pi * j / rings
            for i in range(n):
                a = math.tau * i / n
                p = (math.sin(t) * math.cos(a), math.sin(t) * math.sin(a), -math.cos(t))
                points.append(add(center, tuple(d * w / 2 for d, w in zip(p, size))))
                k = (j - 1) * n
                if j > 1:
                    neighbor = k + (i + 1) % n
                    faces.append((k + i - n, neighbor - n, neighbor, k + i))
        hi = len(points)
        for i in range(n):
            neighbor = (i + 1) % n
            faces.extend([(hi, neighbor, i), (hi + 1, hi - n + i, hi - n + neighbor)])
        points.extend(add(center, (0, 0, sign * size[2] / 2)) for sign in (-1, 1))
        self.poly(mat, points, faces)

    def instance(self, key, location, rot, builder):
        if key not in self.prototypes:
            child = Mesh(seeded(self.seed, key), self.lod)
            builder(child)
            self.prototypes[key] = child
        self.placements.append((key, tuple(location), tuple(rot)))
