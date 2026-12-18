"""Blender 后台材质烟测。命令行 -- 后给出已准备好的外链贴图目录。"""

import sys
from pathlib import Path

import bpy


def run():
    """仅在空白后台进程中验证实际的节点、烘焙和开关，不写回文件。"""
    if not bpy.app.background or bpy.data.filepath:
        raise RuntimeError("请以 --background --factory-startup 运行")
    sys.path.insert(0, str(Path(__file__).resolve().parents[3]))
    from aotgen.materials import library

    folder = Path(sys.argv[sys.argv.index("--") + 1]).resolve()
    materials = []
    bpy.ops.wm.read_factory_settings(use_empty=True)
    for key, master in library.MASTER.items():
        mat = library.create(key, folder)
        assert mat["master_slot"] == master
        assert mat.name == "MI_" + key
        assert all(link.is_valid for link in mat.node_tree.links)
        nodes = mat.node_tree.nodes
        kind = (
            "ShaderNodeBsdfAnisotropic"
            if key == "glass"
            else "ShaderNodeBsdfPrincipled"
        )
        shader = next(node for node in nodes if node.bl_idname == kind)
        base = "Color" if key == "glass" else "Base Color"
        assert all(shader.inputs[s].is_linked for s in (base, "Normal", "Roughness"))
        images = [n.image for n in nodes if n.type == "TEX_IMAGE"]
        assert len(images) == 4
        assert all(
            img and not img.packed_file and min(img.size) >= 2048 for img in images
        )
        materials.append(mat)
    for enabled in (False, True):
        assert library.set_enhancement(enabled) == len(materials)
        for mat in materials:
            mix = mat.node_tree.nodes["blender_enhancement"]
            assert bool(mix.inputs[0].default_value) == enabled
    bpy.ops.mesh.primitive_cube_add(size=0.3)
    mesh = bpy.context.object.data
    attr = library.bake_wear(mesh)
    assert len(attr.data) == len(mesh.vertices)
    assert all(0 <= v.vector[0] <= 1 and 0 < v.vector[1] <= 1 for v in attr.data)
    print("M1 material smoke test passed", len(materials), len(bpy.data.images))


if __name__ == "__main__":
    run()
