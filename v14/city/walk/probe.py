"""每份场景只求值一次 BVH，按原样板、两门、东岸、西翼和十户独立报告。"""

import argparse
from pathlib import Path
from collections import Counter
import json
import sys
import hashlib

import bpy
from mathutils.bvhtree import BVHTree
import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from west.walk import probe as west
from inside.walk import probe as inside
from quay.walk import probe as quay
from west.walk.probe import LOW, HIGH, STEP, SUPPORT_EPS, SIDE_STEP


def geometry():
    """只裁去行人扫掠带的外部三角面，保留穿过路面的长边。"""
    vertices = []
    faces = []
    owners = []
    for instance in bpy.context.evaluated_depsgraph_get().object_instances:
        obj = instance.object
        if obj.type != "MESH" or obj.display_type in ("WIRE", "BOUNDS"):
            continue
        matrix = np.array(instance.matrix_world)

        def world(local):
            return local @ matrix[:3, :3].T + matrix[:3, 3]

        def outside(verts):
            x, y, z = np.moveaxis(verts, -1, 0)
            return (
                (x.max(-1) < -326)
                | (x.min(-1) > 195)
                | (y.max(-1) < -210)
                | (y.min(-1) > 205)
                | (z.max(-1) < LOW)
                | (z.min(-1) > HIGH)
            )

        if outside(world(np.array(obj.bound_box))):
            continue
        mesh = obj.data
        xyz = np.empty((len(mesh.vertices), 3), "f")
        mesh.vertices.foreach_get("co", xyz.ravel())
        tris = np.empty((len(mesh.loop_triangles), 3), "i")
        mesh.loop_triangles.foreach_get("vertices", tris.ravel())
        xyz = world(xyz)
        selected = tris[~outside(xyz[tris])]
        if len(selected):
            ids, index = np.unique(selected, return_inverse=True)
            faces.extend((index.reshape((-1, 3)) + len(vertices)).tolist())
            vertices.extend(xyz[ids].tolist())
            owners.extend([obj.name] * len(selected))
    if not faces:
        raise ValueError("城区缺少可检测实体网格")
    return BVHTree.FromPolygons(vertices, faces, all_triangles=True), owners


def _digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def _scan(bvh, owners, route, data, nav, name):
    row = dict(path=data["routes"][name])
    scanner = quay if name == "quay" else west
    result = scanner._trace(bvh, owners, route, row, nav)
    result.update(horizontal=scanner._through(bvh, owners, row, nav, route.RADIUS_M))
    if name == "inside":
        result["crossings"] = inside._crossings(
            bvh, owners, nav, route.interior, data["inside"]
        )
    elif name == "west":
        result["crossings"] = west._crossings(bvh, owners, nav, route.western, data)
    elif name == "quay":
        result["crossings"] = quay._crossings(bvh, owners, nav, route.quayside)
    else:
        result["crossings"] = dict(issues=[])
    print(
        "CITY_BVH",
        name,
        result["counts"],
        result["problem_types"].most_common(4),
        flush=True,
    )
    return result


def _summary(rows):
    counts = Counter()
    horizontal = Counter()
    problems = []
    through = []
    crossings = []
    for name, row in rows.items():
        counts.update(row["counts"])
        horizontal.update(row["horizontal"]["counts"])
        problems.extend(dict(sample=item, segment=name) for item in row["issues"])
        through.extend(
            dict(sample=item, segment=name) for item in row["horizontal"]["issues"]
        )
        crossings.extend(
            dict(sample=item, segment=name) for item in row["crossings"]["issues"]
        )
    return dict(
        counts=counts,
        horizontal=dict(counts=horizontal, issues=through),
        crossings=dict(issues=crossings),
        issues=problems,
        center_max_delta_m=max(t["center_max_delta_m"] for t in rows.values()),
        within_tolerance_max_delta_m=max(
            t["within_tolerance_max_delta_m"] for t in rows.values()
        ),
    )


def check(model, folder, dest, segments=None):
    """复用本包真实导航层逐段扫测。若选子集则报告明确标注，不能当作全段验证。"""
    sys.path.insert(0, str(folder))
    sys.dont_write_bytecode = True
    from walk import route

    root = folder / "walk"
    data = route.load(root)
    nav = route.viewer(data)
    bvh, owners = geometry()
    selected = segments or route.PASSES
    if not selected or set(selected) - set(route.PASSES):
        raise ValueError("检查路段不存在")
    rows = {name: _scan(bvh, owners, route, data, nav, name) for name in selected}
    result = _summary(rows)
    result.update(
        segments=rows,
        partial=set(selected) != set(route.PASSES),
        route_sha256=_digest(root / "route.py"),
        navigation_sha256=_digest(root / "city.json"),
        model_sha256=_digest(model),
        model=model.name,
        triangles=len(owners),
        objects=len(set(owners)),
        step_m=STEP,
        side_step_m=SIDE_STEP,
        limit_m=SUPPORT_EPS,
        top_m=HIGH,
    )
    dest.write_text(
        json.dumps(result, ensure_ascii=False, indent=2, allow_nan=False) + "\n",
        encoding="utf8",
    )
    if (
        result["issues"]
        or result["crossings"]["issues"]
        or result["horizontal"]["issues"]
    ):
        raise RuntimeError("存在脚下支撑、身体净距或横向遮挡问题，请查看分段记录")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("folder", type=Path)
    parser.add_argument("dest", type=Path)
    parser.add_argument("--segments", nargs="+")
    args = parser.parse_args(sys.argv[sys.argv.index("--") + 1 :])
    check(Path(bpy.data.filepath), args.folder, args.dest, args.segments)
