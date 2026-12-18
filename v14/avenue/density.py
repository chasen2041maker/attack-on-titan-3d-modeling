"""以原 M4 的三通道面积法，检查直接放置的主街网格与两门布景。"""

from collections import defaultdict
from pathlib import Path
import json
import sys

import bpy
from mathutils import Matrix

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "v13/tools"))
from aotgen.qa import texels
from clay.build import specification


class Placement(dict):
    """网格已在世界中定位，额外的实例变换为恒等。"""

    matrix_world = Matrix.Identity(4)


def measure(scene):
    # Windows 的 Path 会把 Blender 相对路径 //textures/文件名 当成网络卷。
    # 在本次只读检查的进程内展开路径，三张图仍从各自的已打包数据读取。
    for image in bpy.data.images:
        if image.packed_file:
            image.filepath_raw = bpy.path.abspath(image.filepath)
    budget = specification()["budgets"]["quality"]["texel_px_per_m"]
    limits = {
        "LOD0_detail": [budget["door_window_sign_min"]],
        "LOD0_general": [budget["near_min"]],
        "LOD1": [budget["mid"], budget["mid"]],
        "LOD2": budget["far"],
    }
    rows = defaultdict(list)
    counts = defaultdict(list)
    materials = {}
    for obj in sorted(scene.objects, key=lambda o: o.name):
        if obj.type != "MESH" or obj.name == "CloudFlag":
            continue
        if obj.get("aot_item"):
            lod = "LOD0" if abs(obj.location.x) <= 34 else "LOD1"
            category = "market"
        else:
            lod = obj["aot_lod"]
            category = (
                "building" if obj.get("building_id") else obj.users_collection[0].name
            )
        counts[category, lod].append((len(obj.data.polygons), obj.name))
        ref = Placement(aot_lod=lod)
        for group, mat, values in texels._measure(ref, obj, materials):
            rows[group, mat].append(values)
    summary = {
        group: texels._summary(
            [a for (kind, _), v in rows.items() if kind == group for a in v], bound
        )
        for group, bound in limits.items()
    }
    breakdown = [
        dict(group=group, material=name, **texels._summary(items, limits[group]))
        for (group, name), items in sorted(rows.items())
    ]
    geometry = [
        dict(
            kind=category,
            lod=lod,
            objects=len(items),
            max_faces=max(items)[0],
            max_object=max(items)[1],
            total_faces=sum(v for v, _ in items),
        )
        for (category, lod), items in sorted(counts.items())
    ]
    return dict(
        groups=summary, breakdown=breakdown, geometry=geometry, notes=texels.NOTES
    )


if __name__ == "__main__":
    path = Path(sys.argv[sys.argv.index("--") + 1])
    result = measure(bpy.context.scene)
    path.write_text(
        json.dumps(result, ensure_ascii=False, indent=2) + "\n", encoding="utf8"
    )
    for group, s in result["groups"].items():
        print(
            "DENSITY",
            group,
            s["actual"]["weighted_median"],
            s["actual"]["at_least_min_pct"],
        )
