"""按原型建立点云，用一次实例节点绘制同档同型的全部落点。"""

import bpy
from collections import defaultdict, Counter
from .design import precision


def distribute(group, name, mesh, sites):
    if len(sites) < 9 or name.startswith(
        ("AS_ancient", "AS_mill", "AS_cottage", "AS_barn")
    ):
        for j, (location, angles) in enumerate(sites):
            obj = bpy.data.objects.new(f"{name}_Site{j:03d}", mesh)
            group.objects.link(obj)
            obj.location = location
            obj.rotation_euler = angles
            obj["prototype"] = name
            obj["instances"] = 1
        return

    holder = bpy.data.meshes.new("Points_" + name)
    holder.from_pydata([p for p, a in sites], [], [])
    q = holder.attributes.new("bearing", "FLOAT_VECTOR", "POINT")
    q.data.foreach_set("vector", [v for p, a in sites for v in a])
    holder.update()
    carrier = bpy.data.objects.new("Grove_" + name, holder)
    group.objects.link(carrier)
    carrier["instances"] = len(sites)
    carrier["prototype"] = name
    item = bpy.data.objects.new("Source_" + name, mesh)
    graph = bpy.data.node_groups.new("Scatter_" + name, "GeometryNodeTree")
    for io in ("INPUT", "OUTPUT"):
        graph.interface.new_socket(
            name="Geometry", in_out=io, socket_type="NodeSocketGeometry"
        )

    def node(kind, x, y):
        n = graph.nodes.new(kind)
        n.location = (x, y)
        return n

    info = node("GeometryNodeObjectInfo", -460, 40)
    info.inputs["Object"].default_value = item
    info.inputs["As Instance"].default_value = True
    angles = node("GeometryNodeInputNamedAttribute", -460, -230)
    angles.data_type = "FLOAT_VECTOR"
    angles.inputs["Name"].default_value = "bearing"
    points = node("GeometryNodeInstanceOnPoints", -110, 150)
    graph.links.new(
        node("NodeGroupInput", -460, 230).outputs[0], points.inputs["Points"]
    )
    graph.links.new(info.outputs["Geometry"], points.inputs["Instance"])
    graph.links.new(angles.outputs["Attribute"], points.inputs["Rotation"])
    graph.links.new(
        points.outputs["Instances"], node("NodeGroupOutput", 180, 150).inputs[0]
    )
    carrier.modifiers.new("Patch", "NODES").node_group = graph


def load(group, folder, items, walk):
    sets = defaultdict(list)
    for kind, v, p, a in items:
        key = f"AS_{kind}_{v}_L{precision(kind, p, walk)}"
        sets[key].append((p, a))
    names = sorted(sets)
    with bpy.data.libraries.load(str(folder / "scenery.blend"), link=not walk) as (
        library,
        selected,
    ):
        absent = set(names) - set(library.meshes)
        if absent:
            raise ValueError(("找不到资产", absent))
        selected.meshes = names[:]
    solids = {}
    for name, mesh in zip(names, selected.meshes, strict=True):
        if mesh.name != name:
            raise ValueError((name, mesh.name))
        if walk:
            for i, mat in enumerate(mesh.materials):
                if mat.name not in solids:
                    color = bpy.data.materials.new("Tour_" + mat.name)
                    color.diffuse_color = mat.diffuse_color
                    solids[mat.name] = color
                mesh.materials[i] = solids[mat.name]
        distribute(group, name, mesh, sets[name])
    if walk:
        bpy.data.orphans_purge(do_local_ids=True, do_linked_ids=True, do_recursive=True)
    else:
        for lib in bpy.data.libraries:
            if lib.filepath.endswith("scenery.blend"):
                lib.filepath = "//scenery.blend"
    return {
        "types": dict(Counter(k for k, v, p, a in items)),
        "instances": {k: len(sets[k]) for k in names},
    }
