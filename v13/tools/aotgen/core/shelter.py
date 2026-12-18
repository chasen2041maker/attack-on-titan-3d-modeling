"""沿街构件在本格内预烘焙局部遮蔽、邻面曲率与檐下滴水。"""

import numpy as np
from mathutils import Vector
from mathutils.bvhtree import BVHTree

from aotgen.materials.wear import RADIUS_M, OFFSET_M, DRIP_HEIGHT_M


def _array(items, attr, dtype="f"):
    data = np.empty(len(items) * 3, dtype=dtype)
    items.foreach_get(attr, data)
    return data.reshape((-1, 3))


def _normals(vertices, triangles):
    # 切格后每面拥有独立角点。焊接仅在求邻面法线时使用，保持原硬边与材质缝。
    quant = np.rint(vertices * 100000).astype(np.int32)
    _, first, indices = np.unique(quant, axis=0, return_index=True, return_inverse=True)
    indices = indices.reshape(-1)
    sums = np.zeros((len(first), 3), dtype=np.float32)
    p, q, r = (vertices[triangles[:, i]] for i in range(3))
    n = np.cross(q - p, r - p)
    n /= np.maximum(np.linalg.norm(n, axis=1, keepdims=True), 1e-12)
    joined = indices[triangles]
    for k in range(3):
        np.add.at(sums, joined[:, k], n)
    lengths = np.linalg.norm(sums, axis=1)
    avg = lengths / np.maximum(1, np.bincount(joined.ravel(), minlength=len(first)))
    curvature = np.clip((1 - avg) * 2.3, 0, 1)
    return (
        vertices[first],
        sums / np.maximum(lengths[:, None], 1e-8),
        curvature,
        indices,
    )


def bake(mesh):
    """将三通道写入可见高模，保留同一顶点各 UV 岛独立索引。"""
    verts = _array(mesh.vertices, "co")
    tris = _array(mesh.loop_triangles, "vertices", "i")
    pts, normals, bend, ids = _normals(verts, tris)
    tree = BVHTree.FromPolygons(verts.tolist(), tris.tolist(), all_triangles=True)
    up = Vector((0, 0, 1))
    values = np.zeros_like(pts)
    for i, (point, normal) in enumerate(zip(pts.tolist(), normals.tolist())):
        n = Vector(normal)
        if n.length_squared < 0.1:
            continue
        p = Vector(point) + n * OFFSET_M
        t = n.orthogonal().normalized() * 0.9
        ao = 0
        for ray in (n, n + t, n - t):
            hit = tree.ray_cast(p, ray, RADIUS_M)[3]
            if hit is not None:
                ao += max(0, 1 - hit / RADIUS_M)
        values[i, 0] = ao / 3
        if abs(n.z) < 0.86:
            gap = tree.ray_cast(p + n * 0.027 - up * 0.07, up, DRIP_HEIGHT_M)[3]
            if gap is not None:
                values[i, 2] = max(0, 1 - gap / DRIP_HEIGHT_M)
    values[:, 1] = bend * (1 - values[:, 0])
    attr = mesh.attributes.new("aot_wear", "FLOAT_VECTOR", "POINT")
    attr.data.foreach_set("vector", values[ids].ravel())
    return attr
