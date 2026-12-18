"""使用 Blender 冷启动重读结果。校验自包含性并生成稳定的几何、材质绑定及 UV 指纹。"""

from collections import Counter
from hashlib import sha256
import json
from pathlib import Path
import sys

import bpy
import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "v13/tools"))

from aotgen.qa import compare
from avenue import artillery, cameras


def require(ok, label):
    if not ok:
        raise ValueError(label)


def record(digest, data):
    digest.update(
        json.dumps(data, sort_keys=True, separators=(",", ":")).encode("utf8")
    )
    digest.update(b"\x00")


def field(digest, rows, key, dim=1, integer=False):
    data = np.empty(len(rows) * dim, dtype=np.int32 if integer else np.float32)
    rows.foreach_get(key, data)
    require(integer or np.isfinite(data).all(), key)
    digest.update(data.tobytes())


def mesh_record(digest, mesh):
    require(
        len(mesh.polygons) > 0 and mesh.materials and all(mesh.materials), mesh.name
    )
    expected = {"UV0"} if mesh.name == "CloudFlag" else {"UV0", "UV1"}
    require(
        expected.issubset(mesh.uv_layers.keys()), (mesh.name, mesh.uv_layers.keys())
    )
    record(
        digest,
        (
            mesh.name,
            len(mesh.vertices),
            len(mesh.polygons),
            [mat.name for mat in mesh.materials],
        ),
    )
    field(digest, mesh.vertices, "co", 3)
    field(digest, mesh.loops, "vertex_index", integer=True)
    field(digest, mesh.polygons, "loop_total", integer=True)
    field(digest, mesh.polygons, "material_index", integer=True)
    for layer in mesh.uv_layers:
        record(digest, layer.name)
        field(digest, layer.data, "uv", 2)
    return len(mesh.loops) - 2 * len(mesh.polygons)


def geometry(scene):
    digest = sha256()
    unique = {}
    assets = {}
    transforms = sha256()
    faces = 0
    total = 0
    levels = Counter()
    counts = Counter()
    for obj in sorted(scene.objects, key=lambda o: o.name):
        placement = (obj.name, [list(row) for row in obj.matrix_world])
        record(digest, placement)
        record(transforms, placement)
        if obj.type != "MESH":
            continue
        require(tuple(obj.scale) == (1, 1, 1), obj.name)
        mesh = obj.data
        counts[obj.users_collection[0].name] += 1
        if obj.get("building_id"):
            levels[obj["aot_lod"]] += 1
        record(digest, mesh.name)
        if mesh.name not in unique:
            unique[mesh.name] = mesh_record(digest, mesh)
        total += unique[mesh.name]
        faces += len(mesh.polygons)
        if mesh.name not in assets:
            assets[mesh.name] = dict(
                version="M4" if obj.get("aot_item") else "V14-03",
                polygons=len(mesh.polygons),
                uses=0,
            )
        assets[mesh.name]["uses"] += 1
    for mat in sorted(bpy.data.materials, key=lambda m: m.name):
        record(digest, (mat.name, list(mat.diffuse_color)))
    require(sum(levels.values()) == scene["building_count"], levels)
    return dict(
        objects=len(scene.objects),
        unique_meshes=len(unique),
        mesh_objects=sum(counts.values()),
        collections=counts,
        triangles=total,
        unique_triangles=sum(unique.values()),
        homes=sum(levels.values()),
        lod=levels,
        materials=len(bpy.data.materials),
        geometry_sha256=digest.hexdigest(),
        material_names=sorted(m.name for m in bpy.data.materials),
        assets=assets,
        polygons=faces,
        unique_polygons=sum(a["polygons"] for a in assets.values()),
        transforms_sha256=transforms.hexdigest(),
        seed=scene["aot_seed"],
    )


def textures(folder, mode):
    info = json.loads((folder / f"textures-{mode}.json").read_bytes())
    found = set()
    for image in bpy.data.images:
        if image.source != "FILE" or not image.users:
            continue
        require(image.packed_file and image.name in info, image.name)
        data = image.packed_file.data
        require(sha256(data).hexdigest() == info[image.name]["sha256"], image.name)
        found.add(image.name)
    require(set(info) == found, sorted(set(info) - found))
    return len(found)


def wall_top(scene):
    parent = bpy.data.collections[artillery.ROOT]
    require(
        len(parent.children) == 2
        and not parent.hide_render
        and not parent.hide_viewport,
        "墙顶分组",
    )
    stats = {}
    for group in parent.children:
        objects = [o for o in group.objects if o.name.startswith("Cannon_")]
        require(
            len(objects) == 2
            and all(not o.hide_render and o.visible_get() for o in objects),
            group.name,
        )
        for obj in objects:
            require(
                abs(obj.location.z - 50) < 1e-4
                and min(v[2] for v in obj.bound_box) >= -1e-4,
                obj.name,
            )
        stats[group.name] = [
            list(o.location) for o in sorted(objects, key=lambda o: o.name)
        ]
    return stats


def audit(folder, mode):
    scene = bpy.context.scene
    require(scene["stage"] == "V14-03" and scene["walk_only"] == (mode == "walk"), mode)
    require(scene.unit_settings.scale_length == 1, "单位")
    require(not bpy.data.libraries, [lib.name for lib in bpy.data.libraries])
    for i in range(1, 7):
        require(scene.objects[f"G{i}"].type == "CAMERA", i)
    for key in compare.IDS:
        compare.verify(scene.objects[key])
    for key, (loc, _, lens, _) in cameras.SHOTS.items():
        obj = scene.objects[key]
        require(
            obj.data.lens == lens and np.allclose(obj.location, loc, atol=1e-5), key
        )
    result = geometry(scene)
    result.update(
        packed=textures(folder, mode),
        external_libraries=0,
        mode=mode,
        cameras=sum(o.type == "CAMERA" for o in scene.objects),
        artillery=wall_top(scene),
        reference_cameras=list(compare.IDS),
    )
    require(result["homes"] == 966 or mode == "walk", result["homes"])
    (folder / f"audit-{mode}.json").write_text(
        json.dumps(result, indent=2, sort_keys=True) + "\n", encoding="utf8"
    )
    print("AUDIT", mode, result["geometry_sha256"], result["lod"], flush=True)


if __name__ == "__main__":
    directory, kind = sys.argv[sys.argv.index("--") + 1 :]
    audit(Path(directory), kind)
