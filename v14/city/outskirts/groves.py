"""鸟瞰级的田埂、阔叶林和缓坡果林。全部落点取自产生地形的同一批三角面。"""

from math import atan2, cos, sin, tau, dist
from aotgen.core.geometry import Mesh, seeded
from .rampart import reserved
from .fields import _avenue


def _tuft(m, key, base, w, d, h, angle):
    rng = m.rng
    x, y, z = base
    n = 5
    u, v = cos(angle), sin(angle)
    verts = []
    for j in range(n):
        a = tau * (j + rng.uniform(-0.18, 0.18)) / n
        r = rng.uniform(0.715, 1.236)
        dx, dy = w * r * cos(a), d * r * sin(a)
        verts.append(
            (x + u * dx - v * dy, y + v * dx + u * dy, z + h * rng.uniform(0.24, 0.64))
        )
    verts.extend(
        [
            (x, y, z - 0.23 * h),
            (x + w * rng.uniform(-0.37, 0.37), y + d * rng.uniform(-0.32, 0.32), z + h),
        ]
    )
    faces = [(j, (j + 1) % n, n + 1) for j in range(n)]
    faces.extend(((j + 1) % n, j, n) for j in range(n))
    m.poly(key, verts, faces)


def _open(c, x, y):
    if reserved(c.shape, x, y):
        return False
    if y > c.north:
        if y < c.north + 13 or abs(x - _avenue(c, y - c.north)) < 9:
            return False
        return True
    if y > -312 and abs(x) < 18:
        return False
    return x * x + (y - c.shape.center) ** 2 > (c.shape.far + 15) ** 2


def _point(a, b, f):
    return tuple(left + (right - left) * f for left, right in zip(a, b, strict=True))


def _hedge(c, m, edges):
    rng = m.rng
    rng.shuffle(edges)
    made = 0
    for a, b in edges:
        x, y, z = _point(a, b, 0.5)
        if not _open(c, x, y) or y > 607 or y < -366 or abs(x) > 697:
            continue
        count = max(1, round(dist(a, b) / 3.25))
        angle = atan2(b[1] - a[1], b[0] - a[0])
        for j in range(count):
            if made >= 2140:
                return
            center = _point(a, b, (j + rng.uniform(0.28, 0.72)) / count)
            if reserved(c.shape, *center[:2]):
                continue
            tone = rng.choice(("orchard", "crown", "copse"))
            _tuft(
                m,
                tone,
                center,
                rng.uniform(2.13, 3.799),
                rng.uniform(1.352, 2.39),
                rng.uniform(1.369, 3.555),
                angle,
            )
            made += 1


TREE_COUNT = 810
HEIGHT_FACTORS = (0.64, 0.767, 0.855, 0.95, 1.074, 1.16)


def locations(c, seed, parts):
    """返回每个独立林木的原型序号、地表锚点和绕竖轴的朝向，落点不足时报错。"""
    ground = [parts[k] for k in ("BD_Upland", "BD_Downland", "BD_Reach")]
    rng = Mesh(seeded(seed, "BD_Groves"), 2).rng
    sites = []
    for terrain in ground:
        for mat, face in zip(terrain.keys, terrain.faces, strict=True):
            if mat not in {"orchard", "hollow", "lea", "sward"}:
                continue
            a, b, d = [terrain.verts[j] for j in face]
            x, y, z = a
            if y > 615 or y < -359 or abs(x) > 696 or not _open(c, x, y):
                continue
            if (
                mat == "orchard"
                or sin(x * 0.084 + y * 0.019) + cos(y * 0.092 + x * 0.027) > 1.2
                or rng.random() < 0.013
            ):
                sites.append((a, b, d))
    rng.shuffle(sites)
    used = set()
    for a, b, d in sites:
        for _ in range(rng.choice((1, 1, 2, 3))):
            p = _point(
                _point(a, b, rng.uniform(0.04, 0.96)), d, rng.uniform(0.07, 0.93)
            )
            cell = round(p[0] / 6), round(p[1] / 6)
            if cell in used or not _open(c, *p[:2]):
                continue
            yield rng.randrange(len(HEIGHT_FACTORS)), p, rng.random() * tau
            used.add(cell)
            if len(used) == TREE_COUNT:
                return

    raise ValueError(f"行道树可用落点不足 {len(used)}")


def growth(c, seed, edges):
    """返回田界上的灌木。边线会按种子原地打乱。"""
    shrubs = Mesh(seeded(seed, "BD_Hedges"), 2)
    _hedge(c, shrubs, edges)
    return shrubs


def prototype(seed, variant):
    """复用 M4 榆树的分枝和双面叶片。将尺寸烘入网格，贴图维持米制密度。"""
    from aotgen.layout.elmtree import elm

    factor = HEIGHT_FACTORS[variant]
    model = elm(seeded(seed, f"BD_Elm_{variant}"), 2)
    model.verts = [tuple(factor * v for v in point) for point in model.verts]
    model.uv = [[(u * factor, v * factor) for u, v in ring] for ring in model.uv]
    return model


def plant(district, channel, parts):
    """给摄影工程的郊外树木共享六套网格，不使用逐树修改器。"""
    originals = {}
    seed = district.plan["seed"]
    group = "Backdrop"
    for index, (variant, point, heading) in enumerate(locations(channel, seed, parts)):
        name = f"BD_Elm_{variant}_{index:04d}"
        if variant not in originals:
            obj = district.mesh(group, name, prototype(seed, variant))
            originals[variant] = obj
        else:
            obj = originals[variant].copy()
            obj.name = name
            obj["aot_part"] = name
            district.group(group).objects.link(obj)
            district.layers[group, obj["aot_lod"]] += 1
        obj.rotation_euler.z = heading
        obj.location = point
