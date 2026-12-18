"""通过 Blender 后台验证分格眼睛的持久化与视层实际可见性。仅在单独的空白进程运行。"""

from pathlib import Path
import sys
import tempfile

import bpy

sys.path.insert(0, str(Path(__file__).resolve().parent))
from switch import Controller


def _sample(scene):
    labels = []
    cube = bpy.data.meshes.new("Sample")
    cube.from_pydata([(0, 0, 0), (1, 0, 0), (0, 1, 0)], [], [(0, 1, 2)])
    for i in range(-3, 4):
        ids = [f"Test{i}_{j}" for j in range(3)]
        labels.extend(ids)
        for tag in ("M", "L", "H"):
            ob = bpy.data.objects.new(f"Test{i}_{tag}", cube)
            scene.collection.objects.link(ob)
            ob.location = (50 * i, 0, 0)
            ob["city_ids"] = " ".join(ids)
            ob["city_key"] = f"Group{i}"
            ob["city_xy"] = [i, 0]
            ob["city_lod"] = tag
    scene["building_count"] = len(labels)
    scene["city_houses"] = " ".join(labels)
    scene["city_origin"] = [0, 0]
    scene["city_size"] = 50
    bpy.context.view_layer.update()


def _test(scene, medium):
    view = bpy.context.view_layer
    controller = Controller(scene, view)
    for x in (25, 75, 101, -101, -25, -1, 1, -1, 1):
        status = controller.update((x, 10), (1, 0), moving=False, all_medium=medium)
        view.update()
        assert controller.audit()["visible"] == 21
        actual = list(bpy.context.visible_objects)
        assert len(actual) == 7
        assert len({o["city_key"] for o in actual}) == 7
        assert status["level_counts"]["H"] > 0 or medium
        assert not medium or status["level_counts"]["M"] == 21
    return {obj.name for obj in bpy.context.visible_objects}


def main():
    if not bpy.app.background or bpy.data.filepath:
        raise ValueError("仅允许后台空白 Blender 进程")
    bpy.ops.wm.read_factory_settings(use_empty=True)
    _sample(bpy.context.scene)
    _test(bpy.context.scene, True)
    active = _test(bpy.context.scene, False)
    with tempfile.TemporaryDirectory(dir=Path(__file__).resolve().parent) as folder:
        path = str(Path(folder) / "test.blend")
        if bpy.ops.wm.save_as_mainfile(filepath=path, compress=True) != {"FINISHED"}:
            raise IOError(path)
        if bpy.ops.wm.open_mainfile(filepath=path, load_ui=False) != {"FINISHED"}:
            raise IOError(path)
        bpy.context.view_layer.update()
        assert active == {obj.name for obj in bpy.context.visible_objects}
        _test(bpy.context.scene, False)
    print("CITY_SWITCH_OK")


if __name__ == "__main__":
    main()
