"""沿用地表材质的真实米制贴图，在世界空间中缓慢改变表面色调。"""

FIELDS = {
    "lea": ((0.076, 0.121, 0.029), (0.30, 0.369, 0.106)),
    "hollow": ((0.057, 0.105, 0.027), (0.205, 0.295, 0.067)),
    "rye": ((0.176, 0.164, 0.041), (0.465, 0.384, 0.117)),
    "hay": ((0.12, 0.147, 0.032), (0.351, 0.329, 0.084)),
    "sward": ((0.068, 0.118, 0.028), (0.248, 0.312, 0.069)),
    "orchard": ((0.027, 0.064, 0.018), (0.14, 0.224, 0.056)),
    "ride": ((0.214, 0.147, 0.076), (0.492, 0.388, 0.208)),
    "track": ((0.124, 0.086, 0.043), (0.334, 0.231, 0.116)),
    "ridge": ((0.089, 0.119, 0.021), (0.288, 0.308, 0.091)),
    "copse": ((0.019, 0.048, 0.013), (0.079, 0.166, 0.038)),
    "crown": ((0.051, 0.092, 0.021), (0.153, 0.229, 0.043)),
    "shade": ((0.011, 0.03, 0.008), (0.042, 0.087, 0.022)),
}


def install(palette):
    """给精模调色板增加郊野材质，复用原有图像及 UV 密度。缺少底材或节点即报错。"""
    for key, (dark, light) in FIELDS.items():
        mat = palette["dirt"].copy()
        mat.name = "MI_Countryside_" + key
        mat.diffuse_color = (
            *(0.5 * (a + b) for a, b in zip(dark, light, strict=True)),
            1,
        )
        tree = mat.node_tree
        shader = next(n for n in tree.nodes if n.type == "BSDF_PRINCIPLED")
        socket = shader.inputs["Base Color"]
        color = socket.links[0].from_socket

        def node(kind, x):
            result = tree.nodes.new("ShaderNode" + kind)
            result.location = (shader.location.x + x, shader.location.y + 580)
            return result

        world = node("NewGeometry", -995)
        noise = node("TexNoise", -771)
        noise.inputs["Scale"].default_value = (
            0.168 if key in {"copse", "crown", "shade"} else 0.0214
        )
        noise.inputs["Detail"].default_value = 6
        noise.inputs["Roughness"].default_value = 0.641
        tree.links.new(world.outputs["Position"], noise.inputs["Vector"])
        ramp = node("ValToRGB", -545)
        for element, shade, position in zip(
            ramp.color_ramp.elements, (dark, light), (0.333, 0.682), strict=True
        ):
            element.color = (*shade, 1)
            element.position = position
        tree.links.new(noise.outputs["Fac"], ramp.inputs[0])
        mix = node("MixRGB", -229)
        mix.inputs[0].default_value = 0.961
        tree.links.new(color, mix.inputs[1])
        tree.links.new(ramp.outputs["Color"], mix.inputs[2])
        tree.links.new(mix.outputs[0], socket)
        palette[key] = mat
