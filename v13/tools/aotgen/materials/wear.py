"""将局部可见度和曲率烘焙成部件网格属性，不依赖外部世界坐标。"""

RADIUS_M = 0.34
OFFSET_M = 0.001
DRIP_HEIGHT_M = 0.58
DIRECTIONS = ((0, 0), (0.95, 0), (-0.95, 0), (0, 0.95), (0, -0.95))


def bake(mesh):
    """在局部米制网格上投射半球样本，返回三通道网格属性。退化网格拒绝烘焙。"""
    import numpy as np
    from mathutils import Vector
    from mathutils.bvhtree import BVHTree

    count = len(mesh.vertices)
    if not count or not len(mesh.polygons):
        raise ValueError(f"Invalid mesh {mesh.name}")
    mesh.update()
    mesh.calc_loop_triangles()
    vertices = np.empty(count * 3, dtype=np.float32)
    indices = np.empty(len(mesh.loop_triangles) * 3, dtype=np.int32)
    mesh.vertices.foreach_get("co", vertices)
    mesh.loop_triangles.foreach_get("vertices", indices)
    faces = indices.reshape((-1, 3))
    vertices = vertices.reshape((-1, 3))
    tree = BVHTree.FromPolygons(vertices.tolist(), faces.tolist(), all_triangles=True)
    samples = np.zeros((count, 3), dtype=np.float32)
    up = Vector((0, 0, 1))
    for i, vertex in enumerate(mesh.vertices):
        n = vertex.normal.copy()
        if n.length_squared < 0.1:
            continue
        p = vertex.co + n * OFFSET_M
        tangent = n.orthogonal().normalized()
        side = n.cross(tangent)
        occlusion = 0
        for x, y in DIRECTIONS:
            ray = (n + tangent * x + side * y).normalized()
            hit = tree.ray_cast(p, ray, RADIUS_M)
            if hit[3] is not None:
                occlusion += 1 - hit[3] / RADIUS_M
        samples[i, 0] = occlusion / len(DIRECTIONS)
        # 在墙前留出少量间距，识别挡在雨水路径上的檐梁和外凸窗台。
        if abs(n.z) < 0.86:
            probe = vertex.co + n * 0.027 - up * 0.07
            gap = tree.ray_cast(probe, up, DRIP_HEIGHT_M)[3]
            if gap is not None:
                samples[i, 2] = 1 - gap / DRIP_HEIGHT_M
    a, b, c = (vertices[faces[:, i]] for i in range(3))
    norms = np.cross(b - a, c - a)
    norms /= np.maximum(np.linalg.norm(norms, axis=1, keepdims=True), 1e-12)
    # 角点邻面法线的离散程度估计弯曲，重复采样的平整面不产生亮边。
    sums = np.zeros_like(vertices)
    for axis in range(3):
        np.add.at(sums, faces[:, axis], norms)
    degree = np.bincount(indices, minlength=count)
    smooth = np.linalg.norm(sums, axis=1) / np.maximum(degree, 1)
    samples[:, 1] = np.clip((1 - smooth) * 2.3, 0, 1) * (1 - samples[:, 0])
    attr = mesh.attributes.get("aot_wear")
    if attr is None:
        attr = mesh.attributes.new("aot_wear", "FLOAT_VECTOR", "POINT")
    attr.data.foreach_set("vector", samples.ravel())
    return attr
