"""重开资产校验材质链路、图像许可摘要、街区尺寸与风化烘焙。"""

from pathlib import Path
from hashlib import sha256

import bpy
import numpy as np

from aotgen.core.district import _read
from aotgen.qa.block import inspect


def _inputs(socket):
    todo = [link.from_node for link in socket.links]
    seen = set()
    while todo:
        node = todo.pop()
        if node in seen:
            continue
        seen.add(node)
        todo.extend(link.from_node for inp in node.inputs for link in inp.links)
    return seen


def _linked_maps(mat, engine):
    output = mat.node_tree.get_output_node(engine)
    if output is None:
        raise ValueError(f"{mat.name} 缺少 {engine} 着色输出")
    nodes = _inputs(output.inputs["Surface"])
    bsdf = next(
        n
        for n in nodes
        if n.type in ("BSDF_PRINCIPLED", "BSDF_ANISOTROPIC", "BSDF_GLOSSY")
    )
    maps = {}
    for port in ("Base Color", "Roughness", "Normal"):
        socket = (
            bsdf.inputs["Color"]
            if port == "Base Color" and bsdf.type != "BSDF_PRINCIPLED"
            else bsdf.inputs[port]
        )
        images = sorted(
            {n.image.name for n in _inputs(socket) if n.type == "TEX_IMAGE"}
        )
        if not images:
            raise ValueError(f"{mat.name} 的 {port} 未连接图像")
        maps[port] = images
    return maps


def _surface(mat):
    maps = _linked_maps(mat, "CYCLES")
    if mat["master_slot"] == "M_Glass" and _linked_maps(mat, "EEVEE") != maps:
        raise ValueError(f"{mat.name} 预览与离线玻璃的纹理不一致")
    return maps


def _textures(out):
    folder = out / "textures"
    records = {}
    catalogs = [
        "download_manifest",
        "bake_index",
        "street_manifest",
        "street_bakes",
        "paving_mips",
    ]
    if (folder / "life_maps.json").is_file():
        catalogs.append("life_maps")
    for name in catalogs:
        for rec in _read(folder / (name + ".json"))["textures"]:
            records[rec["file"]] = rec
    used = {}
    for image in bpy.data.images:
        if image.source != "FILE" or not image.users:
            continue
        path = Path(bpy.path.abspath(image.filepath, library=image.library)).resolve(
            strict=True
        )
        if image.packed_file or path.parent != folder or not all(image.size):
            raise ValueError("不可迁移的图像 " + str(path))
        ref = records[path.name]
        code = sha256(path.read_bytes()).hexdigest()
        if not ref["license"] or ref["sha256"] != code:
            raise ValueError(path.name)
        used[path.name] = code
    return used


def audit(out):
    catalog = _read(out / "v13/assets/cells.json")
    result = inspect(
        _read(out / "spec.json"),
        catalog["assets"],
        _read(out / "navigation.json"),
        _read(out / "lots.json"),
        catalog["seed"],
    )
    result["milestone"] = "M3"
    result["enhanced"] = catalog["enhanced"]
    result["textures"] = _textures(out)
    result["maps"] = {
        m.name: _surface(m) for m in bpy.data.materials if m.library and m.users
    }
    checksum = sha256()
    for ref in sorted(bpy.context.scene.objects, key=lambda o: o.name):
        if ref.get("aot_kind") != "cell" or ref.get("aot_lod") != "LOD0":
            continue
        for obj in sorted(ref.instance_collection.objects, key=lambda o: o.name):
            mesh = obj.data
            if "UV_Tile" in mesh.uv_layers:
                tile = np.empty(len(mesh.loops) * 2, dtype="f")
                mesh.uv_layers["UV_Tile"].data.foreach_get("uv", tile)
                if not np.isfinite(tile).all():
                    raise ValueError(obj.name)
                checksum.update(tile.tobytes())
            vals = np.empty(len(mesh.vertices) * 3, dtype="f")
            mesh.attributes["aot_wear"].data.foreach_get("vector", vals)
            if (
                not np.isfinite(vals).all()
                or vals.min() < -0.0001
                or vals.max() > 1.0001
            ):
                raise ValueError(obj.name)
            checksum.update(vals.tobytes())
    result["wear_sha256"] = checksum.hexdigest()
    return result
