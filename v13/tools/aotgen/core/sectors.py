"""在写资产之前按格线剖分多边形。截点沿边插值，两个单元共用相同的几何与 UV。"""

from collections import defaultdict
from math import floor, dist

from aotgen.core.geometry import Mesh


def _half(points, axis, bound, sign):
    output = []
    a = points[-1]
    for b in points:
        if (a[axis] - bound) * (b[axis] - bound) < 0:
            f = (bound - a[axis]) / (b[axis] - a[axis])
            p = [v + f * (w - v) for v, w in zip(a, b)]
            p[axis] = bound
            output.append(tuple(p))
        if (b[axis] - bound) * sign >= 0:
            output.append(b)
        a = b
    return output


def _clean(points):
    unique = []
    for p in points:
        if not unique or dist(unique[-1][:3], p[:3]) > 0.00002:
            unique.append(p)
    if len(unique) > 1 and dist(unique[-1][:3], unique[0][:3]) < 0.00002:
        unique.pop()
    return unique


def pieces(points, base, size):
    indices = []
    for axis in range(2):
        v = [(p[axis] - base[axis]) / size for p in points]
        left = floor(min(v) + 1e-9)
        right = max(left, floor(max(v) - 1e-9))
        indices.append((left, right))
    if all(lo == hi for lo, hi in indices):
        yield (indices[0][0], indices[1][0]), points
        return
    current = [((), points)]
    for axis, (lo, hi) in enumerate(indices):
        staged = []
        for key, ring in current:
            for i in range(lo, hi + 1):
                clipped = ring
                if i != lo:
                    clipped = _half(clipped, axis, base[axis] + size * i, 1)
                if i != hi and clipped:
                    clipped = _half(clipped, axis, base[axis] + size * (i + 1), -1)
                poly = _clean(clipped)
                if len(poly) >= 3:
                    staged.append((key + (i,), poly))
        current = staged
    yield from current


def label(pair):
    return "CELL_" + "_".join(str(i).replace("-", "N") for i in pair)


def origin(pair, block):
    return tuple(
        v + block["cell_size_m"] * i for v, i in zip(block["bounds_m"][0], pair)
    ) + (0,)


def _append(model, points, key):
    n = len(model.verts)
    model.faces.append(tuple(range(n, n + len(points))))
    model.keys.append(key)
    model.verts.extend(p[:3] for p in points)
    model.uv.append([p[3:] for p in points])


def split(model, block):
    if model.placements:
        raise ValueError("单元源网格应仅含当前构件")
    base = block["bounds_m"][0]
    size = block["cell_size_m"]
    groups = defaultdict(lambda: Mesh(model.seed, model.lod))
    for f, uv, key in zip(model.faces, model.uv, model.keys, strict=True):
        points = [tuple(model.verts[i]) + tuple(t) for i, t in zip(f, uv, strict=True)]
        for pair, ring in pieces(points, base, size):
            _append(groups[pair], ring, key)
    return groups


def split_collision(polygons, block):
    result = defaultdict(list)
    for poly in polygons:
        pts = [(*p, 0) for p in poly]
        for key, ring in pieces(pts, block["bounds_m"][0], block["cell_size_m"]):
            result[key].append([p[:2] for p in ring])
    return result
