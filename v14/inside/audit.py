"""复核独立道具、实际坐标、镜头与两档室内。"""

import sys
from pathlib import Path
import json
import hashlib
from collections import Counter
from math import dist
import bpy
import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "v13/tools"))
from avenue.audit import require, geometry, textures, wall_top
from aotgen.qa import compare
from avenue import cameras
from west import optics as exterior
from west.audit import layout
from clay.build import read
from quay.audit import joints, retained
from inside import optics
from inside.walk.route import VIEWS


def inventory(scene, folder, assets, walk):
    new = set()
    fingerprints = set()
    families = Counter()
    library = read(folder / "inventory.json")
    locations = {}
    for key, row in library.items():
        if row["source"] == "M4":
            continue
        new.add(key)
        obj = scene.objects[key]
        require(
            obj.get("host") in scene.objects and obj["variant"] == row["variant"], key
        )
        (placement,) = row["positions"]
        require(
            obj["host"] == placement["host"]
            and dist(obj.location, placement["xyz"]) < 0.00005,
            key,
        )
        require(abs(obj.rotation_euler.z - placement["yaw"]) < 0.00005, key)
        require(walk or obj.asset_data is not None, key)
        assets[obj.data.name]["version"] = row["source"]
        families[row["type"]] += 1
        coords = np.empty(len(obj.data.vertices) * 3, dtype=np.float32)
        obj.data.vertices.foreach_get("co", coords)
        fingerprints.add(hashlib.sha256(coords.tobytes()).hexdigest())
        locations[key] = placement
    require(set(families.values()) == {3} and len(library) >= 300, len(library))
    require(len(fingerprints) == len(new) == 180, (len(fingerprints), len(new)))
    return dict(
        source=len(library) - len(new),
        families=len(families),
        new=len(new),
        unique=len(fingerprints),
        placements=locations,
    )


def audit(folder, mode):
    scene = bpy.context.scene
    walk = mode == "walk"
    require(scene["stage"] == optics.STAGE and scene["walk_only"] == walk, mode)
    require(
        scene.unit_settings.scale_length == 1 and not bpy.data.libraries, "单位或依赖"
    )
    for k in compare.IDS:
        compare.verify(scene.objects[k])
    for k, (p, _, lens, _) in (cameras.SHOTS | exterior.SHOTS).items():
        obj = scene.objects[k]
        require(
            obj.type == "CAMERA"
            and obj.data.lens == lens
            and np.allclose(obj.location, p),
            k,
        )
    data = geometry(scene)
    for obj in scene.objects:
        if obj.type == "MESH" and obj.get("building_id"):
            data["assets"][obj.data.name]["version"] = "V14-05"
    rooms = read(folder / "rooms.json")
    for name, key in VIEWS.items():
        require(
            np.allclose(scene.objects[name].location, optics.compose(rooms[key])[0]),
            name,
        )
        require(scene.objects[key]["aot_lod"] == ("LOD1" if walk else "LOD0"), key)
        data["assets"][scene.objects[key].data.name]["version"] = "V14-06"
    if not walk:
        data.update(
            water=joints(scene, read(folder / f"seams-{mode}.json")),
            retained=retained(scene, mode),
        )
    data.update(
        mode=mode,
        external_libraries=0,
        cameras=sum(o.type == "CAMERA" for o in scene.objects),
        reference_cameras=list(compare.IDS),
        packed=textures(folder, mode),
        artillery=wall_top(scene),
        layout=layout(scene, folder),
        inventory=inventory(scene, folder, data["assets"], walk),
    )
    require(walk or data["homes"] == 966, data["homes"])
    (folder / f"audit-{mode}.json").write_text(
        json.dumps(data, indent=2, sort_keys=True) + "\n", encoding="utf8"
    )
    print("AUDIT", mode, data["geometry_sha256"], data["lod"], flush=True)


if __name__ == "__main__":
    directory, kind = sys.argv[sys.argv.index("--") + 1 :]
    audit(Path(directory), kind)
