"""把同次构建的城与田野用相对库连接，目录整体移动后仍可用。"""

import json
import sys
from pathlib import Path
import bpy

sys.path.insert(0, str(Path(__file__).resolve().parent))
sys.path.insert(1, str(Path(__file__).resolve().parents[1] / "v14"))
sys.path.insert(2, str(Path(__file__).resolve().parents[1] / "v13/tools"))
import shots


def assemble(folder, mode):
    scene = bpy.context.scene
    if scene.get("stage") != "V15-BASE" or scene["walk_only"] != (mode == "walk"):
        raise ValueError("基础场景不属于本次构建")
    name = f"fields-{mode}.blend"
    key = "Landscape_" + mode
    with bpy.data.libraries.load(str(folder / name), link=True) as (lib, data):
        if key not in lib.collections:
            raise ValueError("地貌分层缺失")
        data.collections = [key]
    landscape = data.collections[0]
    scene.collection.children.link(landscape)
    landscape.library.filepath = "//" + name
    content = json.loads((folder / f"land-{mode}.json").read_bytes())
    scene["stage"] = "V15"
    scene["evidence_zh"] = (
        "山丘位于北面为推断，树位、河谷与农庄是建模设计。外门正南接续出城道路。"
    )
    scene.name = "Shiganshina_Reach_" + mode
    from reach.ground import Surface

    shots.setup(scene, content["shots"], Surface.read(folder / "walk/relief.bin"))
    shots.aim(scene, "Tree")
    for area in bpy.context.screen.areas:
        if area.type == "VIEW_3D":
            area.spaces.active.camera = scene.camera
            area.spaces.active.region_3d.view_perspective = "CAMERA"
            area.spaces.active.clip_end = 3200
    bpy.context.preferences.filepaths.save_version = 0
    out = folder / ("shiganshina-" + mode + ".blend")
    if bpy.ops.wm.save_as_mainfile(
        filepath=str(out), relative_remap=False, compress=True
    ) != {"FINISHED"}:
        raise IOError(out)
    print("JOINED", mode, len(scene.objects), len(landscape.objects))


if __name__ == "__main__":
    assemble(Path(sys.argv[-2]), sys.argv[-1])
