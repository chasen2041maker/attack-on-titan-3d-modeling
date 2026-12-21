"""主墙的雨痕与分段老化。遮罩只读取世界空间，墙芯高度与门洞不变。"""


def node(tree, kind, x, y):
    n = tree.nodes.new("ShaderNode" + kind)
    n.location = (x, y)
    return n


def noise(tree, position, scale, xy, detail=4):
    x, y = xy
    stretch = node(tree, "VectorMath", x, y)
    stretch.operation = "MULTIPLY"
    stretch.inputs[1].default_value = scale
    tree.links.new(position, stretch.inputs[0])
    grain = node(tree, "TexNoise", x + 185, y)
    grain.inputs["Scale"].default_value = 1
    grain.inputs["Detail"].default_value = detail
    grain.inputs["Roughness"].default_value = 0.62
    tree.links.new(stretch.outputs[0], grain.inputs["Vector"])
    return grain.outputs["Fac"]


def ramp(tree, fac, stops, x, y):
    grad = node(tree, "ValToRGB", x, y)
    curve = grad.color_ramp
    curve.interpolation = "EASE"
    for i, (at, color) in enumerate(stops):
        stop = curve.elements[i] if i < 2 else curve.elements.new(at)
        stop.position = at
        stop.color = (*color, 1)
    tree.links.new(fac, grad.inputs[0])
    return grad.outputs[0]


def mix(tree, factor, a, b, xy, mode="MIX"):
    combine = node(tree, "MixRGB", *xy)
    combine.blend_type = mode
    for i, item in enumerate((factor, a, b)):
        if hasattr(item, "node"):
            tree.links.new(item, combine.inputs[i])
        else:
            combine.inputs[i].default_value = item
    return combine.outputs[0]


def weather(palette):
    mat = palette["wall"].copy()
    mat.name = "MI_Wall_Sheltered"
    palette["wall"] = mat
    tree = mat.node_tree
    shader = next(n for n in tree.nodes if n.type == "BSDF_PRINCIPLED")
    surface = shader.inputs["Base Color"]
    old = (
        surface.links[0].from_socket
        if surface.is_linked
        else tuple(surface.default_value)
    )
    p = node(tree, "NewGeometry", -1410, -1490).outputs["Position"]
    cloud = noise(tree, p, (0.084, 0.084, 0.103), (-1170, -1680))
    water = noise(tree, p, (1.12, 1.12, 0.075), (-1170, -1300))
    wet = ramp(
        tree, water, [(0.31, (0.4, 0.365, 0.315)), (0.565, (1, 1, 1))], -765, -1290
    )
    stain = ramp(
        tree,
        cloud,
        [(0.315, (0.55, 0.545, 0.49)), (0.63, (1.07, 1.06, 1.02))],
        -772,
        -1700,
    )
    base = mix(tree, 0.77, old, stain, (-452, -1600), "MULTIPLY")
    broken = ramp(
        tree, cloud, [(0.45, (0, 0, 0)), (0.676, (0.87, 0.87, 0.87))], -720, -2020
    )
    top = mix(tree, broken, base, wet, (-200, -1380), "MULTIPLY")
    tree.links.new(top, surface)
