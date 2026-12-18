"""独立量测机位使用的两件同形人体比例尺。只在量测渲染时链接，不参与步行。"""

import math
import bpy

from aotgen.core.geometry import Mesh
from aotgen.core.library_io import mark, uv_layers


def _figure(height, x):
    m = Mesh(845, 0)
    # 中性测量人台，头身比约 7.5，足底到头顶精确取样。
    m.ball("gauge", (0, -0.009, 0.934), (0.091, 0.111, 0.132), 20, 10)
    m.cyl("gauge", (0, 0, 0.825), (0, -0.004, 0.894), 0.041, 16, 0.037)
    rings = [
        (0.463, 0.076, 0.058),
        (0.489, 0.098, 0.074),
        (0.542, 0.096, 0.075),
        (0.61, 0.084, 0.062),
        (0.728, 0.117, 0.088),
        (0.792, 0.131, 0.077),
        (0.817, 0.109, 0.062),
        (0.854, 0.043, 0.053),
    ]
    for low, high in zip(rings, rings[1:]):
        points = [
            (a * math.cos(i * math.pi / 10), b * math.sin(i * math.pi / 10), z)
            for z, a, b in (low, high)
            for i in range(20)
        ]
        m.poly(
            "gauge",
            points,
            [(i, (i + 1) % 20, (i + 1) % 20 + 20, i + 20) for i in range(20)],
        )
    for side in (-1, 1):
        s = side
        nodes = [
            (0.061, 0, 0.50, 0.058),
            (0.071, 0.007, 0.421, 0.054),
            (0.073, -0.014, 0.282, 0.038),
            (0.086, 0.011, 0.206, 0.042),
            (0.090, 0, 0.059, 0.023),
        ]
        arm = [
            (0.121, 0, 0.794, 0.042),
            (0.149, 0.004, 0.721, 0.037),
            (0.165, 0.014, 0.638, 0.029),
            (0.173, 0, 0.575, 0.03),
            (0.176, -0.032, 0.49, 0.018),
        ]
        for path in (nodes, arm):
            for (a, b, c, r), (u, v, w, t) in zip(path, path[1:]):
                m.cyl("gauge", (a * s, b, c), (u * s, v, w), r, 16, t)
            for a, b, c, r in path:
                m.ball("gauge", (a * s, b, c), (2 * r, 2 * r, 2 * r), 14, 6)
        m.ball("gauge", (0.18 * s, -0.041, 0.452), (0.048, 0.065, 0.115), 14, 8)
        m.ball("gauge", (0.09 * s, -0.029, 0.032), (0.068, 0.147, 0.064), 16, 8)
    m.verts = [(x + a * height, 173 + b * height, c * height) for a, b, c in m.verts]
    if (
        not math.isclose(max(v[2] for v in m.verts), height)
        or abs(min(v[2] for v in m.verts)) > 1e-8
    ):
        raise ValueError("量尺高度异常")
    return m


def add_gauge():
    group = bpy.data.collections.new("ScaleStudy")
    mark(group, "ScaleStudy", "gauge", "对照量尺", cell="GLOBAL")
    pad = Mesh(0, 1)
    pad.box("floor", (-123, 95, -0.25), (165, 175, 0.5), 0)
    for key, model, rgb in (
        ("Human", _figure(1.70, -107), (0.07, 0.149, 0.146)),
        ("Tall", _figure(15.0, -96), (0.238, 0.069, 0.028)),
        ("Pad", pad, (0.46, 0.461, 0.432)),
    ):
        mesh = bpy.data.meshes.new("SM_Measure" + key)
        mesh.from_pydata(model.verts, [], model.faces)
        uv_layers(mesh, model)
        if key != "Pad":
            for polygon in mesh.polygons:
                polygon.use_smooth = True
        mat = bpy.data.materials.new("MI_Gauge" + key)
        mat.diffuse_color = (*rgb, 1)
        mesh.materials.append(mat)
        obj = bpy.data.objects.new(mesh.name, mesh)
        mark(obj, mesh.name, "mesh", "尺度参照", lod="LOD0", cell="GLOBAL")
        group.objects.link(obj)
    # 避免临时量尺进入主文件的场景和碰撞索引。
    ref = bpy.data.objects.new("Ruler", None)
    ref.instance_type = "COLLECTION"
    ref.instance_collection = group
    mark(ref, ref.name, "gauge", "仅量测镜头显示", cell="GLOBAL")
    bpy.context.scene.collection.objects.link(ref)
