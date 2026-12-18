"""只在天空中添加多层山影。不会改变天空照明、遮挡道路或引入可行走地形。"""


def install(world):
    tree = world.node_tree
    link = tree.links.new

    def node(code, name, x, y):
        shader = tree.nodes.new("ShaderNode" + code)
        shader.location = (x, y)
        shader.name = name
        shader.label = name
        return shader

    direction = tree.nodes["Direction"].outputs["Generated"]
    z = tree.nodes["Altitude"].outputs["Z"]
    sky = tree.nodes["BelowHorizon"].outputs[0]
    flat = node("VectorMath", "Bearing", -1350, -1080)
    flat.operation = "MULTIPLY"
    flat.inputs[1].default_value = (1, 1, 0)
    link(direction, flat.inputs[0])
    # 按水平方位采样。最远的山脊偏蓝，近侧用深绿灰色的林带压住地平线。
    layers = [
        (3.2, 0.035, 0.15, (0.27, 0.364, 0.5, 1)),
        (6, 0.001, 0.076, (0.15, 0.222, 0.25, 1)),
        (30, -0.014, 0.036, (0.063, 0.107, 0.09, 1)),
    ]
    composite = sky
    for index, (frequency, low, high, color) in enumerate(layers):
        y = -820 - index * 360
        noise = node("TexNoise", f"Ridge{index}", -1070, y)
        link(flat.outputs[0], noise.inputs[0])
        for key, value in (("Scale", frequency), ("Detail", 6), ("Roughness", 0.58)):
            noise.inputs[key].default_value = value
        level = node("MapRange", f"Radius{index}", -835, y)
        link(noise.outputs[0], level.inputs[0])
        for i, value in enumerate((0.23, 0.77, low, high), 1):
            level.inputs[i].default_value = value
        gap = node("Math", f"Skyline{index}", -610, y)
        gap.operation = "SUBTRACT"
        link(level.outputs[0], gap.inputs[0])
        link(z, gap.inputs[1])
        blend = node("MapRange", f"Feather{index}", -380, y)
        blend.interpolation_type = "SMOOTHSTEP"
        blend.inputs[1].default_value = -0.003
        blend.inputs[2].default_value = 0.011
        link(gap.outputs[0], blend.inputs[0])
        mix = node("MixRGB", f"Distance{index}", -120 + index * 210, y)
        link(blend.outputs[0], mix.inputs[0])
        link(composite, mix.inputs[1])
        mix.inputs[2].default_value = color
        composite = mix.outputs[0]
    visible = node("LightPath", "ViewOnly", 830, -350)
    result = node("MixRGB", "DistantHills", 1070, -50)
    link(visible.outputs["Is Camera Ray"], result.inputs[0])
    link(sky, result.inputs[1])
    # 以实景全景的地平线补上明暗与林冠变化，保留较远处的蓝灰山影。
    tint = node("MixRGB", "HillsAndClouds", 620, -125)
    tint.inputs[0].default_value = 0.46
    link(composite, tint.inputs[1])
    link(tree.nodes["Tint"].outputs[0], tint.inputs[2])
    strength = node("MapRange", "ToAir", 395, -144)
    strength.interpolation_type = "SMOOTHSTEP"
    strength.inputs[1].default_value = 0.05
    strength.inputs[2].default_value = 0.19
    link(z, strength.inputs[0])
    cloud = node("MixRGB", "UpperClouds", 840, -45)
    link(strength.outputs[0], cloud.inputs[0])
    link(tint.outputs[0], cloud.inputs[1])
    link(composite, cloud.inputs[2])
    link(cloud.outputs[0], result.inputs[2])
    tree.nodes["Light"].location = (1290, 0)
    tree.nodes["Output"].location = (1520, 0)
    link(result.outputs[0], tree.nodes["Light"].inputs[0])
