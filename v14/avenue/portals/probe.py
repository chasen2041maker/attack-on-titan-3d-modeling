"""用 Blender 4.5.17 后台重开第 03 批成品，按实际顶点做射线和拓扑复核。"""

import json
import math
from pathlib import Path
import sys
from types import SimpleNamespace

import bpy
from mathutils.bvhtree import BVHTree

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
sys.path.insert(0, str(Path(__file__).resolve().parents[3] / "v13/tools"))
from avenue.portals.shell import Shape
from avenue.portals.verify import SHELL, _topology, CLEAR_HALF, CLEAR_HEIGHT
from clay.build import specification

# 最靠边的一对采样落在拼缝横向两端内侧各 0.1 毫米。
STATIONS = (0.0001, 0.001, 0.01, 0.1, 0.5, 1, 2, 5, 7.5, 12, 14, 15.41, 15.519, 15.5199)
SHIFTS = (-0.01, -0.0001, 0, 0.0001, 0.01)
FLOAT_TOLERANCE = 5e-5
X_STEPS = 40
Z_STEPS = 45
THROW = 14.0


def _load(path):
    bpy.ops.wm.open_mainfile(filepath=str(path), load_ui=False, use_scripts=False)
    meshes = {}
    for obj in bpy.context.scene.objects:
        if not obj.name.startswith("KW_"):
            continue
        if obj.type != "MESH" or obj.hide_render or obj.hide_get() or obj.hide_viewport:
            raise ValueError(f"城墙构件不可见 {obj.name}")
        mesh = obj.data
        if not {"UV0", "UV1"}.issubset(mesh.uv_layers.keys()):
            raise ValueError("至少需要两套 UV")
        meshes[obj.name] = SimpleNamespace(
            verts=[tuple(obj.matrix_world @ v.co) for v in mesh.vertices],
            faces=[tuple(p.vertices) for p in mesh.polygons],
        )
    return meshes


def _bvh(meshes, keys):
    vertices = []
    faces = []
    for name in keys:
        geo = meshes[name]
        n = len(vertices)
        vertices.extend(geo.verts)
        faces.extend(tuple(n + i for i in face) for face in geo.faces)
    return BVHTree.FromPolygons(vertices, faces)


def _joint(s, meshes, tree, side):
    east = side > 0
    arc = meshes["KW_Arc_East" if east else "KW_Arc_West"]
    maria = meshes["KW_Maria"]
    matches = set(maria.verts) & set(arc.verts)
    if len(matches) != 6:
        raise ValueError(f"缺少接点 {matches}")
    ideal = [
        (u * side, s.front(u), z) for u in (s.near, s.far) for z in (-3, 9.5, s.top)
    ]
    deviation = max(min(math.dist(p, q) for q in matches) for p in ideal)
    if deviation > FLOAT_TOLERANCE:
        raise ValueError("接点偏离主墙曲面")

    # 主墙翼缘与弧墙终端使用同一条弦。检查弧墙顶点没有越过该断面。
    def chord(d):
        return s.front(s.near) + (s.front(s.far) - s.front(s.near)) * d / s.thickness

    overshoot = max(y - chord(x * side - s.near) for x, y, z in arc.verts)
    if overshoot > FLOAT_TOLERANCE:
        raise ValueError(f"弧墙超出主墙翼缘 {overshoot}")
    rays = 0
    for d in STATIONS:
        for shift in SHIFTS:
            point = (side * (s.near + d), chord(d) + shift, s.top + 10)
            hit = tree.ray_cast(point, (0, 0, -1), 20)[0]
            if hit is None or abs(hit.z - s.top) > FLOAT_TOLERANCE:
                raise ValueError(("未命中压顶", point, hit))
            rays += 1
    return dict(
        shared_vertices=len(matches),
        ray_hits=rays,
        max_spec_error_m=deviation,
        max_center_plane_roundoff_m=max(0, overshoot),
        vertex_gap_m=0.0,
    )


def _opening(tree, y):
    count = 0
    for i in range(-X_STEPS, X_STEPS + 1):
        for j in range(1, Z_STEPS + 1):
            x = i * CLEAR_HALF / X_STEPS
            z = j * CLEAR_HEIGHT / Z_STEPS
            hit = tree.ray_cast((x, y - THROW, z), (0, 1, 0), 2 * THROW)[0]
            if hit is not None:
                raise ValueError(("通行净空遮挡", x, y, z, hit))
            count += 1
    return dict(
        center_y_m=y,
        free_rays=count,
        width_m=2 * CLEAR_HALF,
        z_m=[CLEAR_HEIGHT / Z_STEPS, CLEAR_HEIGHT],
        span_m=2 * THROW,
    )


def probe(path):
    """读成品的世界空间网格，不重跑生成器；任何缺件或检查失败均抛出错误。"""
    s = Shape.load(specification())
    meshes = _load(path)
    if len([key for key in meshes if "Garrison" in key]) != 4:
        raise ValueError("四面盾徽不齐")
    if len(meshes) != 17:
        raise ValueError(("城墙组件不齐", tuple(meshes)))
    shell = _bvh(meshes, SHELL)
    gate = _bvh(meshes, meshes)
    report = _topology(meshes)
    report.update(
        file=path.name,
        mesh_count=len(meshes),
        faces=sum(len(m.faces) for m in meshes.values()),
        west=_joint(s, meshes, shell, -1),
        east=_joint(s, meshes, shell, 1),
        north_gate=_opening(gate, s.center),
        south_gate=_opening(gate, s.center - s.radius),
    )
    return report


def main(folder, destination):
    files = [folder / f"shiganshina-{version}.blend" for version in ("walk", "avenue")]
    if destination.suffix.lower() != ".json":
        raise ValueError("输出必须是独立的 JSON 文件")
    reports = [probe(path) for path in files]
    record = {
        "blender": bpy.app.version_string,
        "scope": "KW_*",
        "roundoff_tolerance_m": FLOAT_TOLERANCE,
        "scenes": reports,
    }
    destination.write_text(json.dumps(record, indent=2) + "\n", encoding="utf8")
    print("GATE_PROBE_OK", record)


if __name__ == "__main__":
    main(*(Path(p).resolve() for p in sys.argv[sys.argv.index("--") + 1 :]))
