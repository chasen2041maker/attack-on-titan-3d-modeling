"""沿枝心线传递横截面。三角面使用切平面 UV，避免树皮扭转处塌缩。"""

from math import exp, cos, sin, hypot, tau
from random import Random

from aotgen.core.geometry import add, cross, dot, mul, sub, unit


def ray(theta, d, z=0):
    return d * cos(theta), d * sin(theta), z


def along(p, q, t):
    return tuple(a + (b - a) * t for a, b in zip(p, q, strict=True))


def triangle(mesh, mat, a, b, c):
    """给已写入的三点建立独立 UV 岛，保持真实面积。共线的三点不可用。"""
    ax, ay, az = mesh.verts[a]
    bx, by, bz = mesh.verts[b]
    cx, cy, cz = mesh.verts[c]
    dx, dy, dz = bx - ax, by - ay, bz - az
    ex, ey, ez = cx - ax, cy - ay, cz - az
    w = hypot(dx, dy, dz)
    x = (ex * dx + ey * dy + ez * dz) / w
    y = hypot(dy * ez - dz * ey, dz * ex - dx * ez, dx * ey - dy * ex) / w
    scale = (1.99, 8, 16.02)[mesh.lod]
    u, v = mesh.rng_uv.random(), mesh.rng_uv.random()
    mesh.uv.append(((u, v), (u + w / scale, v), (u + x / scale, v + y / scale)))
    mesh.faces.append((a, b, c))
    mesh.keys.append(mat)


def _spline(points, radii, steps):
    if steps == 1:
        return list(zip(points, radii, strict=True))
    curves = []
    for i, (a, b) in enumerate(zip(points, points[1:])):
        ab = mul(sub(b, points[max(i - 1, 0)]), 0.5)
        bc = mul(sub(points[min(i + 2, len(points) - 1)], a), 0.5)
        for j in range(steps):
            t = j / steps
            v = t * t * (3 - 2 * t)
            slope = add(mul(ab, t * (t - 1) ** 2), mul(bc, t * t * (t - 1)))
            curves.append(
                (add(along(a, b, v), slope), radii[i] + (radii[i + 1] - radii[i]) * t)
            )
    curves.append((points[-1], radii[-1]))
    return curves


def _rib(a, turn, age):
    return 1 + age * (
        0.053 * sin(5 * a + turn)
        + 0.048 * cos(9 * a - turn)
        + 0.045 * sin(14 * a + turn * 0.7)
        + 0.02 * cos(26 * a + turn * 2)
    )


def _collar(mesh, origin, radius, u, v, n, age, turn):
    k = len(mesh.verts)
    for j in range(n):
        a = tau * j / n
        scale = radius * _rib(a, turn, age) if age else radius
        shift = add(mul(u, cos(a) * scale), mul(v, sin(a) * scale))
        mesh.verts.append(add(origin, shift))
    return k


def stem(mesh, points, radii, sides, steps=1, age=0, mat="wood", horizontal=False):
    """给连续的非零长度中心线放样，返回网格中的封闭枝干，末端半径必须大于零。"""
    curve = _spline(points, radii, steps)
    x = None
    for i, (point, radius) in enumerate(curve):
        tangent = unit(
            sub(curve[min(i + 1, len(curve) - 1)][0], curve[max(0, i - 1)][0])
        )
        if horizontal:
            tangent = (0, 0, 1)
        if x is None or abs(dot(x, tangent)) > 0.957:
            x = (1, 0, 0) if abs(tangent[0]) < 0.88 else (0, 1, 0)
        y = unit(cross(tangent, x))
        x = cross(y, tangent)
        start = _collar(mesh, point, radius, x, y, sides, age, point[2] * 0.76)
        if not i:
            for j in range(1, sides - 1):
                triangle(mesh, mat, start, start + j + 1, start + j)
            continue
        for j in range(sides):
            a = start + j
            b = start + (j + 1) % sides
            shade = mat
            triangle(mesh, shade, a - sides, b - sides, b)
            triangle(mesh, shade, a - sides, b, a)
    for j in range(1, sides - 1):
        triangle(mesh, mat, start, start + j, start + j + 1)


def axis(h, t):
    """对各级共用的树干取中心点，t 为离地高度比。"""
    if h.ancient:
        return (
            0.116 * sin(t * 23) + 1.09 * sin(t * 5.74) + t * 1.16,
            0.201 * sin(t * 18) + 0.553 * t,
            h.height * t,
        )
    a = h.seed % 109 * 0.1
    drift = h.drift
    w = drift * (sin(t * 9) * 0.149 + 0.8 * t + 0.33 * t * t)
    return add(ray(a, w, t * h.height), ray(a + 2.17, drift * 0.19 * sin(8 * t)))


def _roots(mesh, h, lod):
    rng = Random(h.seed + 844)
    for j in range(16 if h.ancient else 8):
        a = tau * (j + rng.uniform(-0.21, 0.21)) / (16 if h.ancient else 8)
        length = h.girth * rng.uniform(1.93, 4.43)
        r = h.girth * rng.uniform(0.24, 0.425)
        origin = add(axis(h, h.girth / h.height * 1.39), ray(a, h.girth * 0.76))
        knee = ray(a + 0.106, length * 0.511, h.girth * 0.121)
        wrist = ray(a - 0.055, length * 0.776, h.girth * 0.037)
        end = ray(a + 0.026, length, -0.163 * h.girth)
        if lod == 0:
            stem(
                mesh,
                [origin, knee, wrist, end],
                [r * 0.76, r, 0.36 * r, 0.115 * r],
                12 if h.ancient else 5,
                3 if h.ancient else 1,
                0.8,
            )
            if h.ancient:
                toe = add(
                    wrist, ray(a + rng.uniform(0.62, 1.27), length * 0.285, -0.133)
                )
                stem(mesh, [knee, wrist, toe], [0.179 * r, 0.221 * r, 0.035 * r], 6, 2)
        else:
            stem(mesh, [origin, knee, end], [r * 0.76, r, 0.107 * r], 4)


def _relief(a, z, rng):
    # 沟槽有时断裂、汇合，树皮碎片沿着主干的生长方向排列。
    v = (
        a
        + 0.031 * sin(4 * a + 0.92 * z)
        + 0.005 * cos(15 * a + z * 3.7)
        + rng.uniform(-0.0026, 0.0026)
    )
    ripple = sin(48 * v + 1.56 * sin(10 * v - 1.1 * z) + 0.45 * cos(4 * z + 3 * a))
    groove = (0.5 + 0.5 * ripple) ** 3
    scar = sin(20 * v - 3 * z) + 0.78 * sin(45 * v + 1.7 * z)
    noise = rng.uniform(-0.005, 0.005)
    swell = 0.061 * sin(6 * a + 0.7 * z) + 0.03 * cos(13 * v - 0.88 * z)
    return (
        swell - 0.033 * groove + 0.013 * scar + noise,
        groove > 0.806 and scar < 0.026,
    )


def _old_trunk(mesh, h):
    """根颈、树瘤和干裂沟槽共用一张外皮，避免装饰薄片穿模。"""
    n = 168
    rng = Random(h.seed + 3561)
    levels = (
        [-0.36]
        + [i * 0.064 for i in range(86)]
        + [5.44 + (h.height * h.leader - 5.44) * j / 16 for j in range(1, 17)]
    )
    for i, z in enumerate(levels):
        t = z / h.height
        axis_point = axis(h, t)
        f = 1 - 0.885 * max(0, (t - h.base) / (h.leader - h.base))
        start = len(mesh.verts)
        recesses = []
        for j in range(n):
            a = j * tau / n
            shape, shade = _relief(a, z, rng)
            flare = (0.69 + 0.185 * cos(11 * a) + 0.16 * sin(7 * a)) * exp(
                -2.76 * max(0, z)
            )
            root = (
                0.29 * (0.5 + 0.5 * cos(9 * a + 0.24 * z)) ** 4 * exp(-1.23 * max(0, z))
            )
            collar = 0.098 * exp(-3.22 * (z - 2.57) ** 2)
            r = h.girth * f * (1 + shape + flare + root + collar)
            mesh.verts.append(add(axis_point, ray(a, r)))
            recesses.append(shade)
        if i:
            for j in range(n):
                a = start + j
                b = start + (j + 1) % n
                mat = "dark" if recesses[j] else "wood"
                triangle(mesh, mat, a - n, b - n, b)
                triangle(mesh, mat, a - n, b, a)
        if i == 0 or i == len(levels) - 1:
            center = len(mesh.verts)
            mesh.verts.append(axis_point)
            for j in range(n):
                a = start + j
                b = start + (j + 1) % n
                triangle(mesh, "wood", center, a if i else b, b if i else a)


def trunk(mesh, h, lod):
    """干基埋入坡面，冠下从板根过渡到细腰，冠内主轴逐渐收束。"""
    if h.ancient and not lod:
        _old_trunk(mesh, h)
        _roots(mesh, h, lod)
        return
    if lod == 3:
        steps = [-0.012, h.base, h.leader]
    else:
        steps = [-0.012, 0.014, h.base * 0.43, h.base * 0.81]
        steps += [h.base + (h.leader - h.base) * j / 6 for j in range(7)]
    radii = [
        h.girth
        * (
            1.76
            if i == 0
            else 1.27
            if i == 1 and lod < 3
            else (1.005 - 0.874 * max(0, (v - h.base) / (h.leader - h.base)))
        )
        for i, v in enumerate(steps)
    ]
    sides = (68, 18, 9, 4) if h.ancient else (20, 9, 5, 3)
    stem(
        mesh,
        [axis(h, t) for t in steps],
        radii,
        sides[lod],
        1,
        1 if lod <= 1 else 0,
        horizontal=h.ancient,
    )
    if lod == 0 or h.ancient and lod == 1:
        _roots(mesh, h, lod)
