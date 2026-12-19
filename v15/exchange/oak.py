"""把摄影片场的同一棵老栎做成自含单树文件，保留两个 UV 和原有贴图。"""

from pathlib import Path
from math import radians
import json
import sys
import bpy
from mathutils import Vector

KEY = "AS_ancient_0_L0"
NAME = "hill-oak-v15.blend"


def inspect(folder):
    objects = [obj for obj in bpy.context.scene.objects if obj.type == "MESH"]
    if len(objects) != 1 or objects[0].name != KEY or bpy.data.libraries:
        raise ValueError("老栎必须是唯一的网格且完全自含")
    obj = objects[0]
    metadata = json.loads((folder / "assets.json").read_bytes())["items"][KEY]
    count = sum(len(p.vertices) - 2 for p in obj.data.polygons)
    if count != metadata["triangles"] or len(obj.data.uv_layers) != metadata["uv"]:
        raise ValueError("与精模的拓扑或 UV 不同")
    images = [im for im in bpy.data.images if im.source == "FILE" and im.users]
    if not images or any(not im.packed_file for im in images):
        raise ValueError("未打包全部材质图像")
    if any(abs(n - 1) > 1e-5 for n in obj.scale) or obj.location.length > 1e-6:
        raise ValueError("中心或缩放有误")
    if obj.asset_data is None or not all(m.use_nodes for m in obj.data.materials):
        raise ValueError("缺少资产标签或节点材质")
    result = dict(
        asset=KEY,
        triangles=count,
        vertices=len(obj.data.vertices),
        uv=len(obj.data.uv_layers),
        dimensions_m=list(obj.dimensions),
        materials=[m.name for m in obj.data.materials],
        packed_images=sorted(im.name for im in images),
        libraries=len(bpy.data.libraries),
    )
    print("OAK_OK", count, len(images), result["dimensions_m"])
    return result


def studio(scene, tree):
    direction = Vector((0.26, 1, 0.12)).normalized()
    focus = Vector((0, 0, tree.dimensions.z * 0.49))
    diameter = max(tree.dimensions)
    scene.render.engine = "CYCLES"
    scene.cycles.samples = 128
    scene.cycles.use_denoising = True
    scene.render.film_transparent = True
    scene.render.resolution_x = 1920
    scene.render.resolution_y = 1350
    scene.render.resolution_percentage = 100
    world = bpy.data.worlds.new("Sky")
    scene.world = world
    world.use_nodes = True
    ambient = world.node_tree.nodes["Background"]
    ambient.inputs[0].default_value = (0.71, 0.8, 1, 1)
    ambient.inputs[1].default_value = 0.56
    sun = bpy.data.lights.new("Morning", "SUN")
    sun.energy = 3.8
    sun.color = (1, 0.85, 0.65)
    sun.angle = radians(3)
    source = bpy.data.objects.new("Morning", sun)
    scene.collection.objects.link(source)
    source.location = (-28, -35, 40)
    source.rotation_euler = (
        (focus - source.location).to_track_quat("-Z", "Y").to_euler()
    )
    data = bpy.data.cameras.new("Portrait")
    data.lens = 55
    cam = bpy.data.objects.new("Portrait", data)
    scene.collection.objects.link(cam)
    scene.camera = cam
    cam.location = focus - direction * (diameter * 2.18)
    cam.rotation_euler = direction.to_track_quat("-Z", "Y").to_euler()
    scene.unit_settings.system = "METRIC"
    tree.select_set(True)
    bpy.context.view_layer.objects.active = tree
    for screen in bpy.data.screens:
        for area in screen.areas:
            if area.type != "VIEW_3D":
                continue
            space = area.spaces.active
            space.overlay.show_overlays = False
            space.shading.color_type = "MATERIAL"
            space.shading.show_object_outline = False
            space.shading.show_shadows = False
            space.region_3d.view_rotation = direction.to_track_quat("-Z", "Y")
            space.region_3d.view_perspective = "PERSP"
            space.region_3d.view_distance = diameter * 1.40
            space.region_3d.view_location = focus


def create(folder):
    target = folder / NAME
    if target.exists():
        raise FileExistsError(target)
    bpy.ops.wm.read_factory_settings(use_empty=True)
    with bpy.data.libraries.load(str(folder / "scenery.blend"), link=False) as (
        source,
        dest,
    ):
        if KEY not in source.objects:
            raise ValueError("库内没有指定老栎")
        dest.objects = [KEY]
    tree = dest.objects[0]
    scene = bpy.context.scene
    scene.collection.objects.link(tree)
    tree.location = (0, 0, 0)
    if not tree.asset_data:
        tree.asset_mark()
    tree.asset_data.description = "希干希纳北坡老栎 · 地面原点 · 米制 · 精模"
    bpy.context.view_layer.update()
    studio(scene, tree)
    scene["stage"] = "V15-oak"
    scene["basis"] = "场景推定"
    bpy.context.preferences.filepaths.save_version = 0
    if bpy.ops.wm.save_as_mainfile(filepath=str(target), compress=True) != {"FINISHED"}:
        raise IOError(target)


if __name__ == "__main__":
    args = sys.argv[sys.argv.index("--") + 1 :]
    root = Path(args[0]).resolve(strict=True)
    if "--verify-only" in args:
        if Path(bpy.data.filepath).resolve(strict=True) != root / NAME:
            raise ValueError("请只读重开独立树文件后复核")
        report = inspect(root)
        if len(args) > 2:
            Path(args[2]).write_text(
                json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf8"
            )
    else:
        create(root)
