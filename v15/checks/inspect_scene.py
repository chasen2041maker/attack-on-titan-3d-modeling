"""独立核对已保存的 V15 工程。仅读取数据块，不修改、执行或保存工程内部的脚本。"""

from collections import Counter, defaultdict
from pathlib import Path
import hashlib
import json
import sys

import bpy
import numpy as np

for folder_name in ("v15", "v14", "v13/tools"):
    sys.path.insert(0, str(Path(__file__).resolve().parents[2] / folder_name))


TREE_TYPES = {
    "oak",
    "beech",
    "linden",
    "ash",
    "birch",
    "poplar",
    "willow",
    "spruce",
    "fir",
    "pine",
}
CORE = {
    "Tree",
    "Mill",
    "Farm",
    "Oaks",
    "Vale",
    "G1",
    "G2",
    "G3",
    "G4",
    "G5",
    "G6",
    "Gateway",
    "Reverse",
    "Cannon",
    "Rose",
    "SouthBattery",
}
SETTINGS = (
    "operation",
    "blend_type",
    "data_type",
    "interpolation",
    "projection",
    "distribution",
    "mapping",
    "extension",
    "vector_type",
    "space",
    "noise_dimensions",
    "normalize",
    "attribute_name",
    "mute",
)
COUNT = 966
HEIGHT = 50
SEED = 845
EPSILON = 0.00012


def require(flag, reason):
    if not flag:
        raise ValueError(reason)


def load(path):
    return json.loads(path.read_bytes())


def digest(record):
    raw = json.dumps(
        record,
        sort_keys=True,
        ensure_ascii=False,
        allow_nan=False,
        separators=(",", ":"),
    )
    return hashlib.sha256(raw.encode()).hexdigest()


def owner(item):
    return Path(item.library.filepath).name if item.library else "local"


def key(item):
    return owner(item) + "/" + item.name


def rounded(values):
    return np.asarray(values, dtype=np.float64).round(6).tolist()


def read(records, attr, n=1, dtype=np.float32):
    data = np.empty(len(records) * n, dtype=dtype)
    records.foreach_get(attr, data)
    return data.reshape(-1, n) if n > 1 else data


def libraries(folder, mode):
    wanted = {f"fields-{mode}.blend"}
    if mode == "city":
        wanted.add("scenery.blend")
    found = {}
    for lib in bpy.data.libraries:
        name = Path(lib.filepath).name
        require(
            lib.filepath == "//" + name and not lib.is_missing, (lib.name, lib.filepath)
        )
        require(name not in found and (folder / name).is_file(), ("库重复或缺失", name))
        source = Path(lib.parent.filepath).name if lib.parent else None
        require(
            source == (f"fields-{mode}.blend" if name == "scenery.blend" else None),
            ("引用链", name, source),
        )
        found[name] = source
    require(set(found) == wanted, ("外链集合", found, wanted))
    for data in (
        bpy.data.collections,
        bpy.data.objects,
        bpy.data.meshes,
        bpy.data.materials,
        bpy.data.node_groups,
    ):
        for item in data:
            require(not item.is_missing, ("缺失数据块", key(item)))
    return found


def images(mode):
    result = {}
    for image in bpy.data.images:
        if image.source not in {"FILE", "SEQUENCE", "TILED", "MOVIE"}:
            continue
        require(not image.is_missing and image.packed_file, ("图像未内嵌", key(image)))
        require(
            not image.filepath or image.filepath.startswith("//"),
            ("图像路径", image.filepath),
        )
        require(image.packed_file.size > 0, ("空图像", key(image)))
        result[key(image)] = [
            image.colorspace_settings.name,
            hashlib.sha256(image.packed_file.data).hexdigest(),
        ]
    require(mode == "walk" or result, "精模未加载纹理")
    return dict(count=len(result), packed=True, sha256=digest(result))


def socket_value(socket):
    value = getattr(socket, "default_value", None)
    if value is None or isinstance(value, (int, bool, str, float)):
        return value
    if isinstance(value, bpy.types.ID):
        return key(value)
    return rounded(value)


def nodes(graph, seen):
    if not graph:
        return None
    parts = {}
    for n in graph.nodes:
        settings = {
            p: getattr(n, p)
            for p in SETTINGS
            if isinstance(getattr(n, p, None), (float, int, str, bool))
        }
        image = getattr(n, "image", None)
        if image:
            settings["image"] = key(image)
        group = getattr(n, "node_tree", None)
        if group:
            tag = key(group)
            if tag not in seen:
                seen[tag] = nodes(group, seen)
            settings["group"] = [tag, seen[tag]]
        ramp = getattr(n, "color_ramp", None)
        if ramp:
            settings["ramp"] = [
                ramp.interpolation,
                [(e.position, rounded(e.color)) for e in ramp.elements],
            ]
        inputs = [(s.identifier, socket_value(s)) for s in n.inputs]
        outputs = [(s.identifier, socket_value(s)) for s in n.outputs]
        parts[n.name] = [n.bl_idname, inputs, outputs, settings]
    links = sorted(
        (
            link.from_node.name,
            link.from_socket.identifier,
            link.to_node.name,
            link.to_socket.identifier,
        )
        for link in graph.links
    )
    return digest([parts, links])


def materials(scene):
    seen = {}
    records = {}
    for mat in bpy.data.materials:
        records[key(mat)] = [
            rounded(mat.diffuse_color),
            mat.use_nodes,
            nodes(mat.node_tree, seen),
        ]
    if scene.world:
        records["world"] = [
            rounded(scene.world.color),
            nodes(scene.world.node_tree, seen),
        ]
    records["composite"] = nodes(scene.node_tree, seen)
    return digest(records)


def tagged_sha(data, tag, values):
    data.update(tag.encode())
    data.update(np.asarray(values.shape, dtype="<i8").tobytes())
    data.update(values.tobytes(order="C"))


def uv_areas(mesh):
    """针对新增的面网格，按三角化角索引核对各 UV 环。散布载体不参与。"""
    corners = read(mesh.loop_triangles, "loops", 3, np.int32)
    for name in ("UV0", "UV1"):
        coords = read(mesh.uv_layers[name].data, "uv", 2)
        for i in range(0, len(corners), 65536):
            tris = coords[corners[i : i + 65536]].astype(np.float64)
            a, b = tris[:, 1] - tris[:, 0], tris[:, 2] - tris[:, 0]
            mask = a[:, 0] * b[:, 1] != a[:, 1] * b[:, 0]
            if not mask.all():
                raise ValueError(
                    ("郊野退化 UV", key(mesh), name, i + int(np.argmin(mask)))
                )


def check_mesh(mesh):
    """核对所有三角面和 UV，包括库中只被几何节点引用的源网格。"""
    data = hashlib.sha256()
    verts = read(mesh.vertices, "co", 3)
    require(np.isfinite(verts).all(), ("非法顶点", key(mesh)))
    tagged_sha(data, "positions", verts)
    require(
        mesh.uv_layers.get("UV0")
        and mesh.uv_layers.get("UV1")
        or mesh.name == "CloudFlag",
        ("缺 UV 层", key(mesh)),
    )
    for layer in sorted(mesh.uv_layers, key=lambda uv: uv.name):
        coords = read(layer.data, "uv", 2)
        require(
            len(coords) == len(mesh.loops) and np.isfinite(coords).all(),
            ("UV 错误", key(mesh), layer.name),
        )
        tagged_sha(data, layer.name, coords)
    if mesh.library:
        uv_areas(mesh)
    starts = read(mesh.polygons, "loop_start", dtype=np.int32)
    indices = read(mesh.loops, "vertex_index", dtype=np.int32)
    tags = read(mesh.polygons, "material_index", dtype=np.int32)
    require(
        len(tags) and tags.min() >= 0 and tags.max() < len(mesh.materials),
        ("材质槽越界", key(mesh)),
    )
    for label, array in (("starts", starts), ("indices", indices), ("materials", tags)):
        tagged_sha(data, label, array)
    for mat in mesh.materials:
        require(mat is not None, ("缺材质", key(mesh)))
        data.update(key(mat).encode() + b"\0")
    tris = read(mesh.loop_triangles, "vertices", 3, np.int32)
    require(len(tris) == len(indices) - 2 * len(starts), ("三角化失败", key(mesh)))
    for i in range(0, len(tris), 65536):
        xyz = verts[tris[i : i + 65536]].astype(np.float64)
        n = np.cross(xyz[:, 1] - xyz[:, 0], xyz[:, 2] - xyz[:, 0])
        mask = np.any(n != 0, axis=1)
        if not mask.all():
            raise ValueError(("退化三角面", key(mesh), i + int(np.argmin(mask))))
    return data.hexdigest(), len(tris), float(verts[:, 2].max())


def geometry(sites, assets):
    snapshots = {}
    counts = Counter()
    stats = {}
    for mesh in bpy.data.meshes:
        if not len(mesh.polygons):
            require(
                key(mesh) in sites and len(mesh.vertices) > 0 and not len(mesh.edges),
                ("非散布空网格", key(mesh)),
            )
            continue
        sha, n, top = check_mesh(mesh)
        snapshots[key(mesh)] = sha
        counts["meshes"] += 1
        counts["dual_uv_meshes"] += int(len(mesh.uv_layers) >= 2)
        counts["triangles"] += n
        if mesh.library:
            counts["countryside_meshes"] += 1
            counts["countryside_triangles"] += n
        if mesh.name.startswith("AS_"):
            spec = assets[mesh.name]
            require(
                (len(mesh.vertices), n, len(mesh.uv_layers))
                == (spec["vertices"], spec["triangles"], spec["uv"]),
                ("资产规格", mesh.name),
            )
            require(abs(top - spec["height"]) < EPSILON, ("原型高度", mesh.name))
            stats[mesh.name] = n
    return dict(**counts, sha256=digest(snapshots), degenerate=0), stats


def transforms(scene):
    items = {}
    for obj in scene.objects:
        record = [
            obj.type,
            key(obj.data) if obj.data else None,
            rounded(obj.matrix_world),
            obj.hide_render,
            obj.hide_viewport,
            obj.get("prototype"),
            obj.get("building_id"),
            obj.get("city_ids"),
        ]
        if obj.type == "LIGHT":
            record.extend([obj.data.energy, rounded(obj.data.color)])
        items[key(obj)] = record
    return digest(items)


def houses(scene, walk):
    visible = Counter()
    rendered = Counter()
    for obj in scene.objects:
        ids = (
            obj.get("city_ids", "").split()
            if walk
            else [obj["building_id"]]
            if obj.get("building_id")
            else []
        )
        if not ids:
            continue
        require(
            obj.type == "MESH" and len(obj.data.polygons) > 0, ("楼栋无几何", obj.name)
        )
        if obj.visible_get():
            visible.update(ids)
        if not obj.hide_render:
            rendered.update(ids)
    expected = Counter(f"H{i:03d}" for i in range(1, COUNT + 1))
    require(
        visible == expected
        and rendered == expected
        and scene.get("building_count") == COUNT,
        (
            "楼号覆盖",
            len(visible),
            sum(visible.values()),
            len(rendered),
            sum(rendered.values()),
        ),
    )
    return len(visible)


def gates(scene):
    for side in ("Inner", "South"):
        for name in ("Portal", "Leaves", "Garrison_City", "Garrison_Outer"):
            piece = scene.objects["KW_" + side + "_" + name]
            require(
                piece.type == "MESH" and piece.visible_get() and not piece.hide_render,
                piece.name,
            )
    tops = {}
    for name in (
        "KW_InnerGate",
        "KW_SouthGate",
        "KW_Watergate",
        "KW_Maria",
        "KW_Arc_East",
        "KW_Arc_West",
    ):
        obj = scene.objects[name]
        z = max((obj.matrix_world @ v.co).z for v in obj.data.vertices)
        require(obj.visible_get() and abs(z - HEIGHT) < EPSILON, ("墙高", name, z))
        tops[name] = round(z, 4)
    return tops


def cameras(scene, shots):
    cams = {obj.name: obj for obj in scene.objects if obj.type == "CAMERA"}
    required = CORE | set(shots) | set(scene["countryside"])
    require(required <= set(cams), ("缺相机", sorted(required - set(cams))))
    require(scene.camera is not None and scene.camera.name in cams, "活动镜头缺失")
    specs = {}
    for name, obj in cams.items():
        d = obj.data
        require(d.lens > 0 and d.clip_end > d.clip_start > 0, name)
        specs[name] = [
            rounded(obj.matrix_world),
            d.lens,
            d.clip_start,
            d.clip_end,
            d.sensor_width,
            d.shift_x,
            d.shift_y,
            d.dof.use_dof,
            d.dof.focus_distance,
            d.dof.aperture_fstop,
        ]
        if name in shots:
            spec = shots[name]
            actual = np.asarray(obj.matrix_world)
            loc = np.asarray(spec["eye_m"])
            target = np.asarray(spec["target_m"]) - loc
            forward = -actual[:3, 2]
            require(
                abs(d.lens - spec["lens"]) < EPSILON
                and max(abs(actual[:3, 3] - loc)) < EPSILON
                and np.dot(target / np.linalg.norm(target), forward) > 0.99999,
                ("机位偏移", name),
            )
    return dict(active=scene.camera.name, names=sorted(cams), sha256=digest(specs))


def connected(node, slot, kind, source):
    links = node.inputs[slot].links
    require(
        len(links) == 1
        and links[0].from_socket.name == source
        and links[0].from_node.bl_idname == kind,
        ("节点连接", node.name, slot),
    )
    return links[0].from_node


def carrier(obj, proto):
    require(
        len(obj.modifiers) == 1 and obj.modifiers[0].type == "NODES",
        ("散布修改器", proto),
    )
    mod = obj.modifiers[0]
    require(mod.show_render and mod.show_viewport, ("散布修改器未启用", proto))
    graph = mod.node_group
    (output,) = [
        node
        for node in graph.nodes
        if node.bl_idname == "NodeGroupOutput" and node.is_active_output
    ]
    points = connected(output, "Geometry", "GeometryNodeInstanceOnPoints", "Instances")
    connected(points, "Points", "NodeGroupInput", "Geometry")
    info = connected(points, "Instance", "GeometryNodeObjectInfo", "Geometry")
    rotation = connected(
        points, "Rotation", "GeometryNodeInputNamedAttribute", "Attribute"
    )
    require(
        rotation.inputs["Name"].default_value == "bearing"
        and rotation.data_type == "FLOAT_VECTOR"
        and info.inputs["As Instance"].default_value,
        ("实例或朝向", proto),
    )
    require(
        not points.inputs["Scale"].is_linked
        and np.allclose(points.inputs["Scale"].default_value, [1, 1, 1]),
        ("散布缩放", proto),
    )
    source = info.inputs["Object"].default_value
    require(
        source
        and source.type == "MESH"
        and source.data.name == proto
        and np.allclose(source.matrix_world, np.eye(4), atol=1e-6),
        ("原型绑定", proto),
    )
    mesh = obj.data
    attr = mesh.attributes["bearing"]
    require(
        attr.domain == "POINT"
        and attr.data_type == "FLOAT_VECTOR"
        and len(attr.data) == len(mesh.vertices),
        ("点属性", proto),
    )
    require(np.allclose(obj.matrix_world, np.eye(4), atol=1e-6), ("点云变换", obj.name))
    pos = read(mesh.vertices, "co", 3)
    euler = read(attr.data, "vector", 3)
    return source.data, np.hstack((pos, euler)), nodes(graph, {})


def evaluated(group, points):
    counts = Counter()
    for entry in bpy.context.evaluated_depsgraph_get().object_instances:
        if not entry.is_instance or not entry.parent:
            continue
        proxy = entry.parent.original
        if proxy.library == group.library:
            obj = entry.object.original
            require(
                obj.type == "MESH" and obj.data.name == proxy.get("prototype"),
                ("求值原型", proxy.name),
            )
            counts[obj.data.name] += 1
    require(counts == points, ("节点求值实例数", counts - points, points - counts))


def extract(group, mode):
    sets = defaultdict(list)
    graphs = {}
    gn = Counter()
    holders = set()
    expected = f"fields-{mode}.blend" if mode == "walk" else "scenery.blend"
    for obj in group.objects:
        require(
            obj.visible_get() and not obj.hide_render and obj.type == "MESH",
            ("不可见的郊野对象", obj.name),
        )
        proto = obj.get("prototype")
        if not proto:
            require(obj.name.startswith("SG_"), ("原型标签缺失", obj.name))
            continue
        if len(obj.data.polygons):
            model = obj.data
            rows = np.asarray([[*obj.location, *obj.rotation_euler]], dtype=np.float32)
            require(
                np.allclose(obj.scale, [1, 1, 1], atol=1e-6) and not obj.parent,
                ("原型变换", obj.name),
            )
        else:
            model, rows, sha = carrier(obj, proto)
            graphs[key(obj)] = sha
            gn[proto] += len(rows)
            holders.add(key(obj.data))
        require(
            owner(model) == expected
            and model.name == proto
            and obj.get("instances") == len(rows),
            ("模型或数量", proto),
        )
        sets[proto].extend(map(tuple, rows.tolist()))
    evaluated(group, gn)
    return sets, holders, gn, graphs


def verify_layout(sets, items, report, walk):
    expected = defaultdict(list)
    observed = defaultdict(list)
    types = Counter()
    for kind, v, p, a in items:
        types[kind] += 1
        expected[f"AS_{kind}_{v}"].append(tuple([*p, *a]))
    require(types == report["types"], "落点类型不一致")
    require(
        {k: len(rows) for k, rows in sets.items()} == report["instances"],
        "原型落点计数",
    )
    for proto, rows in sets.items():
        stem, level = proto.rsplit("_L", 1)
        require(
            level in {"0", "1", "2", "3"} and (not walk or level != "0"),
            ("精度", proto),
        )
        observed[stem].extend(rows)
    require(expected.keys() == observed.keys(), "原型列表")
    for label, actual in observed.items():
        wanted = np.asarray(expected[label], dtype=np.float32)
        require(
            len(actual) == len(wanted)
            and np.allclose(
                sorted(actual), sorted(map(tuple, wanted)), atol=EPSILON, rtol=0
            ),
            ("原型位置朝向", label),
        )
    return types


def check_cropland(sets):
    """按实际集合实例的变换复核用地，场景中没有图层清单的漏项也需计入。"""
    from clay.build import specification
    from quay.river.channel import Channel
    from farmstead import KINDS
    from math import hypot

    shape = Channel.load(specification()).shape
    forbidden = {"wheat", "hedge", *KINDS}
    outside = Counter()
    checked = Counter()
    for key, rows in sets.items():
        kind = key.removeprefix("AS_").rsplit("_", 2)[0]
        if kind not in forbidden:
            continue
        checked[kind] += len(rows)
        for x, y, *_ in rows:
            if y < shape.front(x) and hypot(x, y - shape.center) > shape.near:
                outside[kind] += 1
    require(
        not outside and checked["mill"] and checked["wheat"],
        ("农用物件越界或农庄缺失", outside),
    )
    return dict(
        outside_forbidden_count=sum(outside.values()),
        outside_forbidden=dict(outside),
        inside=dict(checked),
    )


def countryside(scene, folder, mode, land):
    walk = mode == "walk"
    group = scene.collection.children["Landscape_" + mode]
    require(owner(group) == f"fields-{mode}.blend", "郊野集合的库引用错误")
    for name, n in land["geometry"].items():
        obj = group.objects["SG_" + name]
        require(len(obj.data.polygons) == n, ("地形面数", name))
    sets, holders, gn, graphs = extract(group, mode)
    items = load(folder / f"layout-{mode}.json")
    types = verify_layout(sets, items, land["population"], walk)
    hero = f"AS_ancient_0_L{int(walk)}"
    require(
        types["ancient"] == 1 and len(sets.get(hero, [])) == 1 and hero not in gn,
        "主树必须为独立实例",
    )
    require(TREE_TYPES <= types.keys(), "未覆盖全部树种")
    geo, stats = geometry(holders, load(folder / "assets.json")["items"])
    require(sets.keys() == stats.keys(), "缺失原型或存在孤立的郊野网格")
    groups = Counter()
    for proto, rows in sets.items():
        groups[proto.rsplit("_", 1)[1]] += len(rows)
    summary = dict(
        objects=len(group.objects),
        land_use=check_cropland(sets),
        types=dict(types),
        levels=dict(groups),
        prototypes=len(sets),
        instances=len(items),
        tree_instances=1 + sum(types[k] for k in TREE_TYPES),
        hero=dict(
            prototype=hero, transform=rounded(sets[hero][0]), triangles=stats[hero]
        ),
        gn_carriers=len(holders),
        gn_points=sum(gn.values()),
        gn_evaluated=True,
        expanded_asset_triangles=sum(len(rows) * stats[k] for k, rows in sets.items()),
        nodes_sha256=digest(graphs),
        sites_sha256=digest({k: sorted(v) for k, v in sets.items()}),
    )
    return geo, summary


def audit(folder):
    scene = bpy.context.scene
    require(
        scene.get("stage") == "V15" and scene.get("aot_seed") == SEED, "阶段或种子不符"
    )
    mode = "walk" if scene["walk_only"] else "city"
    require(
        Path(bpy.data.filepath).resolve() == folder / f"shiganshina-{mode}.blend",
        "输入目录不是当前工程",
    )
    unit = scene.unit_settings
    require(unit.system == "METRIC" and unit.scale_length == 1, "单位必须为米")
    refs = libraries(folder, mode)
    land = load(folder / f"land-{mode}.json")
    data = dict(
        mode=mode,
        stage=scene["stage"],
        seed=SEED,
        meters_per_unit=unit.scale_length,
        libraries=refs,
        images=images(mode),
        buildings=houses(scene, mode == "walk"),
        gates=gates(scene),
        cameras=cameras(scene, land["shots"]),
    )
    data["geometry"], data["landscape"] = countryside(scene, folder, mode, land)
    data["materials_sha256"] = materials(scene)
    data["transforms_sha256"] = transforms(scene)
    data["scene_sha256"] = digest(data)
    return data


def main():
    root, dest = map(Path, sys.argv[sys.argv.index("--") + 1 :])
    require(dest.suffix.lower() == ".json", "输出文件必须为 JSON")
    data = audit(root.resolve(strict=True))
    dest.write_text(
        json.dumps(data, indent=2, ensure_ascii=False, sort_keys=True, allow_nan=False)
        + "\n",
        encoding="utf8",
    )
    print("V15_CHECK", data["mode"], data["scene_sha256"], flush=True)


if __name__ == "__main__":
    main()
