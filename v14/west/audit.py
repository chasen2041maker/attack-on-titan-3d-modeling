"""重新打开两份交付物，读取接缝、立面、相机和工程指纹。"""

from pathlib import Path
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
from west import optics, roads
from clay.build import read
from quay.audit import joints, retained


def layout(scene, folder):
    report = read(folder / "facades.json")
    lots = read(folder / "west_lots.json")
    seen = {}
    for lot in lots:
        key = lot["building_id"]
        obj = scene.objects.get(key)
        if not obj:
            require(scene["walk_only"], key)
            continue
        record = report["records"][key]
        require(
            record["digest"] == obj["front_digest"]
            and (record["shed"] or "none") == obj["yard_style"],
            key,
        )
        require(abs(obj["ridge_m"] - record["roof_ridge_m"]) < 0.0011, key)
        require(np.allclose(obj.location, lot["front_center_m"], atol=0.001), key)
        seen[key] = obj["front_digest"]
        for n in record["neighbors"]:
            require(seen[key] != report["records"][n]["digest"], (key, n))
        for n in record["near_sheds"]:
            require(record["shed"] != report["records"][n]["shed"], (key, n))
    require(scene["building_count"] == len(seen), len(seen))
    unique = len(set(seen.values()))
    require(unique >= 0.9 * len(seen), unique)
    meshes = {
        o.name: [tuple(o.matrix_world @ v.co) for v in o.data.vertices]
        for o in scene.objects
        if o.name.startswith("ST_")
    }
    return dict(
        unique=unique,
        joins=roads.join_report(meshes, specification(), read(folder / "plan.json")),
    )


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
            asset["version"] = "V14-04"
    for obj in scene.objects:
        if obj.type == "MESH" and (
            obj.get("building_id")
            or obj.name.startswith(("ST_", "Fair_", "AV_Stabling", "SM_Site"))
            or any(c.name == "Trade" for c in obj.users_collection)
        ):
            result["assets"][obj.data.name]["version"] = optics.STAGE
    if mode != "walk":
        result.update(
            water=joints(scene, read(folder / f"seams-{mode}.json")),
            retained=retained(scene, mode),
        )
    result.update(
        packed=textures(folder, mode),
        external_libraries=0,
        mode=mode,
        cameras=sum(o.type == "CAMERA" for o in scene.objects),
        artillery=wall_top(scene),
        reference_cameras=list(compare.IDS),
        layout=layout(scene, folder),
    )
    require(result["homes"] == 966 or mode == "walk", result["homes"])
    (folder / f"audit-{mode}.json").write_text(
        json.dumps(result, indent=2, sort_keys=True) + "\n", encoding="utf8"
    )
    print("AUDIT", mode, result["geometry_sha256"], result["lod"], flush=True)


if __name__ == "__main__":
    directory, kind = sys.argv[sys.argv.index("--") + 1 :]
    audit(Path(directory), kind)
