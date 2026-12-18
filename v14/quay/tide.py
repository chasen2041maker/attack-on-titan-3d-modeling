"""把水线从格子原点解耦，波光与滩色都从实际河心和世界位置计算。"""

from aotgen.materials.paving_mips import PERIOD_M


def wave_normals(mesh):
    """共边顶点从相同位置差分求导，避免每格独立求平滑时留下反射折线。"""
    from mathutils import Vector
    from .river.channel import level

    step = 0.001
    normals = []
    for vertex in mesh.vertices:
        x, y, _ = vertex.co
        dx = level(x - step, y) - level(x + step, y)
        dy = level(x, y - step) - level(x, y + step)
        normals.append(Vector((dx, dy, 2 * step)).normalized())
    mesh.polygons.foreach_set("use_smooth", [True] * len(mesh.polygons))
    mesh.normals_split_custom_set_from_vertices(normals)
    mesh.update()


def apron(model, lod):
    """修正东侧旧底板，用与新格同相位的石板，保留旧岸标高。"""
    for i, face in enumerate(model.faces):
        points = [model.verts[j] for j in face]
        x = min(p[0] for p in points)
        if not 144 < x < 145 or max(p[0] for p in points) > 160.01:
            continue
        model.keys[i] = "cobble_L1" if lod else "cobble"
        model.uv[i] = [(u / PERIOD_M, v / PERIOD_M) for u, v, _ in points]


def flow(palette, canal, walk):
    """沿用原烘焙的细碎水波，在反光里加入不同尺度的流纹和缓流区。"""
    if walk:
        palette["water"].diffuse_color = (0.046, 0.163, 0.178, 1)
        return
    material = palette["water"].copy()
    material.name = "MI_Quay_Water"
    palette["water"] = material
    tree = material.node_tree
    link = tree.links.new

    def new(kind, title, x, y):
        node = tree.nodes.new("ShaderNode" + kind)
        node.name = title
        node.label = title
        node.location = x, y
        return node

    def math(op, a, b, x, y):
        node = new("Math", "Canal_" + op, x, y)
        node.operation = op
        link(a, node.inputs[0])
        if isinstance(b, (int, float)):
            node.inputs[1].default_value = b
        else:
            link(b, node.inputs[1])
        return node.outputs[0]

    water = next(
        n
        for n in tree.nodes
        if n.type == "BSDF_PRINCIPLED" and n.inputs["IOR"].default_value < 1.4
    )
    point = new("NewGeometry", "WorldRiver", -1600, -2900).outputs["Position"]
    axis = new("SeparateXYZ", "RiverWidth", -1370, -2890)
    link(point, axis.inputs[0])
    delta = math("SUBTRACT", axis.outputs["X"], canal["center_x_m"], -1160, -2890)
    distance = math("ABSOLUTE", delta, 0, -950, -2890)
    edge = new("MapRange", "Shoal", -740, -2900)
    edge.interpolation_type = "SMOOTHSTEP"
    link(distance, edge.inputs[0])
    edge.inputs[1].default_value = canal["width_m"] * 0.24
    edge.inputs[2].default_value = canal["width_m"] * 0.50
    mix = new("MixRGB", "ShoreTint", -445, -2820)
    link(edge.outputs[0], mix.inputs[0])
    mix.inputs[1].default_value = (0.53, 1.04, 1.14, 1)
    mix.inputs[2].default_value = (1.08, 1.1, 0.916, 1)
    source = water.inputs["Base Color"].links[0].from_socket
    tint = new("MixRGB", "DepthColour", 355, -2670)
    tint.blend_type = "MULTIPLY"
    tint.inputs[0].default_value = 0.92
    link(source, tint.inputs[1])
    link(mix.outputs[0], tint.inputs[2])
    link(tint.outputs[0], water.inputs["Base Color"])
    scale = new("VectorMath", "RiverDirection", -1280, -3330)
    scale.operation = "MULTIPLY"
    link(point, scale.inputs[0])
    scale.inputs[1].default_value = (0.292, 0.888, 0.1)
    noise = new("TexNoise", "Current", -960, -3370)
    link(scale.outputs[0], noise.inputs[0])
    noise.inputs["Scale"].default_value = 1.38
    noise.inputs["Detail"].default_value = 3.7
    noise.inputs["Distortion"].default_value = 0.28
    rough = math("MULTIPLY", noise.outputs["Fac"], 0.075, -595, -3360)
    rough = math("ADD", rough, 0.048, -376, -3360)
    link(rough, water.inputs["Coat Roughness"])
    normal = water.inputs["Normal"].links[0].from_socket
    bump = new("Bump", "BroadRipples", 160, -3200)
    bump.inputs["Strength"].default_value = 0.22
    bump.inputs["Distance"].default_value = 0.038
    link(noise.outputs["Fac"], bump.inputs["Height"])
    link(normal, bump.inputs["Normal"])
    for name in ("Normal", "Coat Normal"):
        link(bump.outputs["Normal"], water.inputs[name])
