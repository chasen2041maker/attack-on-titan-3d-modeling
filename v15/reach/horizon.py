"""环状采样域内的连续高程曲面，交错的山脊与山谷按视距逐渐退入雾中。"""

from math import cos, sin, tau, exp
from aotgen.core.geometry import Mesh, seeded

RIDGES = ((1780, 364, 189), (2860, 503, 330), (4230, 680, 512))
ARC_CELLS = 780
BANDS = 73


def mountain(a, r):
    z = -46
    for i, (at, sigma, height) in enumerate(RIDGES):
        u = 8.35 * i + a
        center = at + sigma * (
            0.35 * cos(6 * u) + 0.24 * sin(19 * u) + 0.13 * sin(37 * u)
        )
        t = (r - center) / sigma
        line = (
            0.76
            + 0.17 * sin(5 * u - 0.24 * t)
            + 0.21 * cos(13 * u - 0.17 * t)
            + 0.06 * cos(26 * u + 0.4 * t)
        )
        line -= 0.079 * abs(sin(35 * u + 0.41 * t) + 0.41 * cos(84 * u - 0.67 * t))
        line += 0.013 * sin(a * 143 + i * 0.52 + t * 0.61) + 0.009 * sin(
            a * 203 + i - 0.31 * t
        )
        z += height * line * exp(-t * t * 1.62)
    return z


def hills(seed, walk):
    rings = BANDS if not walk else 36
    count = ARC_CELLS if not walk else 295
    m = Mesh(seeded(seed, "Montane"), 2)
    last = []
    for k in range(rings + 1):
        row = []
        for j in range(count):
            a = (j + 0.15 * sin(j * 1.167 + k * 0.63)) * tau / count
            r = 1290 + 3870 * (k / rings) ** 1.22
            x, y = r * cos(a), r * sin(a)
            z = mountain(a, r)
            row.append((x, y, z if k else -80))
        if last:
            for j in range(count):
                # 逆时针，确保上坡与背坡都由实际日照形成投影。
                m.poly(
                    "distant",
                    [last[j - 1], row[j - 1], row[j], last[j]],
                    [(0, 1, 2), (0, 2, 3)],
                )
        last = row
    return m


def skywash(material):
    from .patina import node, noise, ramp, mix

    tree = material.node_tree
    shader = next(n for n in tree.nodes if n.type == "BSDF_PRINCIPLED")
    p = node(tree, "NewGeometry", -1530, -360).outputs["Position"]
    r = node(tree, "VectorMath", -1310, 200)
    r.operation = "LENGTH"
    tree.links.new(p, r.inputs[0])
    depth = node(tree, "MapRange", -1080, 280)
    depth.inputs[1].default_value = 1390
    depth.inputs[2].default_value = 4670
    tree.links.new(r.outputs["Value"], depth.inputs[0])
    near = ramp(
        tree,
        depth.outputs[0],
        [
            (0, (0.038, 0.077, 0.051)),
            (1, (0.109, 0.153, 0.211)),
            (0.41, (0.047, 0.098, 0.123)),
        ],
        -795,
        250,
    )
    ridge = noise(tree, p, (0.026, 0.026, 0.031), (-1320, -120))
    variation = ramp(
        tree,
        ridge,
        [(0.24, (0.48, 0.56, 0.67)), (0.771, (1.48, 1.38, 1.32))],
        -808,
        -152,
    )
    mottled = mix(tree, 0.68, near, variation, (-511, 150), "MULTIPLY")
    sky = mix(tree, depth.outputs[0], mottled, (0.154, 0.207, 0.256, 1), (-250, 250))
    tree.links.new(sky, shader.inputs["Base Color"])
    shader.inputs["Roughness"].default_value = 0.978


def soften(mesh):
    """按相同空间点平均三角面法线，保持分裂的 UV 和碰撞用几何坐标原状。"""
    import numpy as np

    points = np.empty((len(mesh.vertices), 3), np.float32)
    mesh.vertices.foreach_get("co", points.ravel())
    count = len(mesh.polygons)
    normals = np.empty((count, 3), np.float32)
    mesh.polygons.foreach_get("normal", normals.ravel())
    corners = np.empty(len(mesh.loops), np.int32)
    mesh.loops.foreach_get("vertex_index", corners)
    lengths = np.empty(count, np.int32)
    mesh.polygons.foreach_get("loop_total", lengths)
    _, index = np.unique(points, axis=0, return_inverse=True)
    index = index.ravel()
    avg = np.zeros((index.max() + 1, 3))
    np.add.at(avg, index[corners], normals.repeat(lengths, axis=0))
    avg /= np.maximum(1e-8, np.linalg.norm(avg, axis=1, keepdims=True))
    mesh.polygons.foreach_set("use_smooth", np.ones(count, dtype=bool))
    mesh.normals_split_custom_set_from_vertices(avg[index].tolist())
    mesh.update()
