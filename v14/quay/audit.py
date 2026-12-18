"""重新打开两份交付物，读取真实水面接缝、相机和工程指纹。"""

from pathlib import Path
from math import dist, radians, sin
import json
import sys

import bpy
import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "v13/tools"))
from aotgen.qa import compare
from avenue.audit import require, geometry, textures, wall_top
from avenue import cameras
from clay.build import specification
from quay import optics
from quay.river.shore import landmarks

# Blender 落盘后用分裂法线重算各角点。单位向量差按夹角上限 0.05° 换算，位置和 UV 仍须完全相同。
NORMAL_TOLERANCE = 2 * sin(radians(0.05) / 2)


def edge(obj, north):
    mesh = obj.data
    require(mesh.has_custom_normals, obj.name)
    y = (max if north else min)(v.co.y for v in mesh.vertices)
    uv = mesh.uv_layers["UV0"].data
    normals = mesh.corner_normals
    row = {}
    for loop in mesh.loops:
        v = mesh.vertices[loop.vertex_index]
        if v.co.y == y:
            p = tuple(obj.matrix_world @ v.co)
            i = loop.index
            data = (tuple(uv[i].uv), tuple(normals[i].vector))
            if p in row:
                old = row[p]
                require(
                    old[0] == data[0] and dist(old[1], data[1]) < NORMAL_TOLERANCE,
                    (obj.name, p, old, data),
                )
            row[p] = data
    return row


def joints(scene, record):
    objects = [scene.objects[c["key"]] for c in record["cells"]]
    count = len(objects)
    require(count == 8 and record["joints"] == 7, "河道未完整分格")
    objects.append(scene.objects["SM_Tailwater"])
    results = []
    mat = objects[0].active_material
    if not scene["walk_only"]:
        require(mat.name == "MI_Quay_Water", mat.name)
    for a, b in zip(objects, objects[1:]):
        require(a.active_material == b.active_material == mat, "材质不连续")
        top, bottom = edge(a, True), edge(b, False)
        require(
            top.keys() == bottom.keys() and len(top) > 1,
            (a.name, b.name, len(top), len(bottom)),
        )
        uv = max(dist(val[0], bottom[p][0]) for p, val in top.items())
        normal = max(dist(val[1], bottom[p][1]) for p, val in top.items())
        require(uv == 0 and normal < NORMAL_TOLERANCE, (a.name, b.name, uv, normal))
        results.append(
            dict(
                keys=[a.name, b.name],
                pairs=len(top),
                position_m=0,
                uv=uv,
                normal=normal,
            )
        )
    return dict(
        material=mat.name, cells=count, to_outflow=results.pop(), internal=results
    )


def retained(scene, mode):
    checks = {}
    for key, model in landmarks(
        specification(), scene["aot_seed"], int(mode == "walk")
    ):
        if key not in {"SM_StoneBridge", "SM_Quay"}:
            break
        obj = scene.objects[key]
        points = np.array(model.verts, dtype=np.float32)
        actual = np.array(
            [obj.matrix_world @ v.co for v in obj.data.vertices], dtype=np.float32
        )
        require(np.array_equal(points, actual), key)
        require(
            [tuple(p.vertices) for p in obj.data.polygons]
            == list(map(tuple, model.faces)),
            key,
        )
        checks[key] = len(points)
    require(len(checks) == 2, "原桥或原码头缺失")
    return checks


def audit(folder, mode):
    scene = bpy.context.scene
    require(
        scene["stage"] == optics.STAGE and scene["walk_only"] == (mode == "walk"), mode
    )
    require(
        scene.unit_settings.scale_length == 1 and not bpy.data.libraries,
        "单位或外部依赖",
    )
    for key in compare.IDS:
        compare.verify(scene.objects[key])
    for key, (pos, _, lens, _) in (cameras.SHOTS | optics.SHOTS).items():
        obj = scene.objects[key]
        require(
            obj.type == "CAMERA"
            and obj.data.lens == lens
            and np.allclose(obj.location, pos),
            key,
        )
    result = geometry(scene)
    for name, asset in result["assets"].items():
        if name.startswith(("SM_", "RH_", "PR_Lighter", "Cargo_")):
            asset["version"] = optics.STAGE
    channel = json.loads((folder / f"seams-{mode}.json").read_bytes())
    result.update(
        packed=textures(folder, mode),
        external_libraries=0,
        mode=mode,
        cameras=sum(o.type == "CAMERA" for o in scene.objects),
        artillery=wall_top(scene),
        reference_cameras=list(compare.IDS),
        water=joints(scene, channel),
        retained=retained(scene, mode),
    )
    require(result["homes"] == 966 or mode == "walk", result["homes"])
    (folder / f"audit-{mode}.json").write_text(
        json.dumps(result, indent=2, sort_keys=True) + "\n", encoding="utf8"
    )
    print("AUDIT", mode, result["geometry_sha256"], result["lod"], flush=True)


if __name__ == "__main__":
    directory, kind = sys.argv[sys.argv.index("--") + 1 :]
    audit(Path(directory), kind)
