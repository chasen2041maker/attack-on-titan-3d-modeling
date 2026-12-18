"""M3 材质双模式离线集成测试。只将已校验贴图复制到临时目录，不改变传入的工程。"""

import json
from pathlib import Path
import shutil
import sys
from tempfile import TemporaryDirectory

import bpy


def _upstream(socket):
    """收集从插槽实际可达的贴图，避免将孤立在输出之外的贴图算入。"""
    pending = [socket]
    seen = set()
    maps = set()
    while pending:
        for link in pending.pop().links:
            node = link.from_node
            if node in seen:
                continue
            seen.add(node)
            if node.type == "TEX_IMAGE":
                maps.add(node.image.name)
            pending.extend(node.inputs)
    return maps


def _verify(mat, enhanced, root, sizes):
    name = mat["texture_set"]
    assert mat.library and not mat.is_missing
    assert all(edge.is_valid for edge in mat.node_tree.links)
    nodes = mat.node_tree.nodes
    glass = mat["master_slot"] == "M_Glass"
    kind = "ShaderNodeBsdfAnisotropic" if glass else "ShaderNodeBsdfPrincipled"
    shader = next(n for n in nodes if n.bl_idname == kind)
    for socket, suffix in [
        ("Color" if glass else "Base Color", "BaseColor"),
        ("Roughness", "ARM"),
        ("Normal", "NormalGL"),
    ]:
        assert f"T_{name}_{suffix}" in _upstream(shader.inputs[socket])
    output = mat.node_tree.get_output_node("CYCLES")
    active = _upstream(output.inputs["Surface"])
    assert ("T_WeatherMask" in active) == enhanced
    if glass:
        preview = mat.node_tree.get_output_node("EEVEE")
        assert preview.target == "EEVEE" and output.target == "CYCLES"
        assert output.inputs["Surface"].links[0].from_node.type == "MIX_SHADER"
        pane = preview.inputs["Surface"].links[0].from_node
        assert pane.type == "BSDF_PRINCIPLED"
        assert pane.inputs["Alpha"].default_value == 1
        assert pane.inputs["Transmission Weight"].default_value == 0
        assert _upstream(preview.inputs["Surface"]) == active
    for n in nodes:
        if n.type != "TEX_IMAGE":
            continue
        img = n.image
        assert img.library and not img.packed_file
        small = {"Cobble_L1": 400, "Cobble_L2": 168}
        expected = (
            small.get(name, 2048)
            if img.name in {f"T_{name}_{c}" for c in ("BaseColor", "ARM", "NormalGL")}
            else 2048
        )
        assert (
            list(img.size) == sizes[img.name]
            and min(img.size) >= expected
            and img.name in active
        ), (
            mat.name,
            img.name,
            list(img.size),
            active,
        )
        path = Path(bpy.path.abspath(img.filepath, library=img.library)).resolve(
            strict=True
        )
        assert path.parent == root / "textures"
    if enhanced and mat["master_slot"] == "M_Water":
        assert "T_Ripple" in active
    if mat["master_slot"] == "M_Cobble":
        assert mat["uv_repeat"] == 1.0
        assert any(n.type == "NORMAL_MAP" and n.space == "WORLD" for n in nodes)


def _roundtrip(street, root, enhanced):
    base = root / "v13/assets"
    bpy.ops.wm.read_factory_settings(use_empty=True)
    made = street.finishes(base, enhanced=enhanced)
    assert set(made) == set(street.SCANS)
    expected = {
        "NG_Weathering",
        "NG_RainStreaks",
        "NG_Moss",
        "NG_MacroVariation",
        "NG_InteriorParallax",
    }
    assert set(bpy.data.node_groups.keys()) == (expected if enhanced else set())
    sizes = {
        r["id"]: r["dimensions_px"]
        for file in (
            "download_manifest.json",
            "street_manifest.json",
            "paving_mips.json",
            "bake_index.json",
            "street_bakes.json",
        )
        for r in json.loads((root / "textures" / file).read_text("utf8"))["textures"]
    }
    for mat in made.values():
        _verify(mat, enhanced, root, sizes)
        entry = base / "materials" / (mat.name + ".json")
        assert json.loads(entry.read_text("utf8"))["blender_enhancement"] == enhanced
    print("STREET_MATERIAL_OK", enhanced, len(made), len(bpy.data.images), flush=True)
    for level, side in [(1, 400), (2, 168)]:
        for key in ("paving", "cobble"):
            assert made[f"{key}_L{level}"]["texture_set"] == f"Cobble_L{level}"
        for suffix in street.MAP_CHANNELS:
            assert sizes[f"T_Cobble_L{level}_{suffix}"] == [side, side]
    return [
        (root / "textures" / path).read_bytes()
        for path in ("street_bakes.json", "paving_mips.json")
    ]


def verify():
    if bpy.app.version != (4, 5, 17) or not bpy.app.background or bpy.data.filepath:
        raise RuntimeError("使用空白 Blender 4.5.17 后台验证")
    sys.path.insert(0, str(Path(__file__).resolve().parents[3]))
    from aotgen.materials import street, prepare

    source = Path(sys.argv[sys.argv.index("--") + 1]).resolve(strict=True)
    with TemporaryDirectory() as work:
        root = Path(work).resolve(strict=True)
        shutil.copytree(source, root / "textures")
        prepare.prepare(root / "textures", offline=True, street=True)
        first = _roundtrip(street, root, True)
        second = _roundtrip(street, root, False)
        assert first == second
        bpy.ops.wm.read_factory_settings(use_empty=True)


if __name__ == "__main__":
    verify()
