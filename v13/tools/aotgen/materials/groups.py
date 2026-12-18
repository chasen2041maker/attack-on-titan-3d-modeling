"""基于 2K 图像通道、物体朝向及位置的 Blender 共享增强层。"""


class Graph:
    """声明着色连线。节点布局用像素，输入接受数值、颜色或输出插槽。"""

    def __init__(self, tree):
        self.tree = tree

    def node(self, kind, pos, label=""):
        """创建节点，未知的 Blender 类型由 bpy 抛错。"""
        n = self.tree.nodes.new("ShaderNode" + kind)
        n.location = pos
        n.label = label
        return n

    def feed(self, n, index, value):
        """连接节点或写入常量，不兼容的插槽由 bpy 抛错。"""
        if hasattr(value, "is_output"):
            self.tree.links.new(value, n.inputs[index])
        else:
            n.inputs[index].default_value = value

    def math(self, op, pos, *args, clamp=False):
        """返回标量数学运算的输出插槽，参数顺序遵循 Blender。"""
        n = self.node("Math", pos)
        n.operation = op
        n.use_clamp = clamp
        for i, arg in enumerate(args):
            self.feed(n, i, arg)
        return n.outputs[0]

    def mix(self, pos, op, factor, a, b, label=""):
        """返回颜色混合节点的输出，factor 取 0 到 1。"""
        n = self.node("MixRGB", pos, label)
        n.blend_type = op
        for i, arg in enumerate((factor, a, b)):
            self.feed(n, i, arg)
        return n.outputs[0]

    def split(self, pos, socket):
        """分离 3 通道并返回输出插槽集。"""
        n = self.node("SeparateXYZ", pos)
        self.feed(n, 0, socket)
        return n.outputs

    def visit(self, name, pos, *args):
        """复用同名增强组，按声明顺序传入图像分量和数量，返回颜色。"""
        import bpy

        tree = bpy.data.node_groups.get(name) or _make_group(name)
        n = self.node("Group", pos)
        n.node_tree = tree
        n.width = 195
        for i, arg in enumerate(args):
            self.feed(n, i, arg)
        return n.outputs[0]


def _macro(g, color, cloud):
    instance = g.node("ObjectInfo", (-800, -300)).outputs["Random"]
    low = g.math("MULTIPLY_ADD", (-540, -270), instance, 0.16, 0.81)
    tint = g.math("MULTIPLY_ADD", (-300, -120), cloud, 0.22, low)
    return g.mix((0, 0), "MULTIPLY", 1, color, tint, "跨构件斑驳")


def _weather(g, color, ao, cloud):
    geo = g.node("NewGeometry", (-1100, -570))
    z = g.split((-870, -540), geo.outputs["Position"])[2]
    damp = g.math("MULTIPLY_ADD", (-630, -490), z, -1.3, 1.1, clamp=True)
    crumb = g.math("MULTIPLY", (-410, -430), damp, cloud)
    # AO 的高频细节来自原始扫描。单元遮蔽和曲率来自部件局部烘焙的顶点通道。
    baked = g.node("Attribute", (-1100, -180), "部件遮蔽与边缘")
    baked.attribute_name = "aot_wear"
    occlusion, edges, _ = g.split((-870, -160), baked.outputs["Vector"])
    shadow = g.math("MULTIPLY_ADD", (-620, -160), occlusion, -0.49, 1)
    stain = g.math("MULTIPLY_ADD", (-180, -260), crumb, -0.69, shadow, clamp=True)
    base = g.math("MULTIPLY_ADD", (-540, 60), ao, 0.43, 0.57)
    c = g.mix((-260, 90), "MULTIPLY", 1, color, base, "凹陷积尘")
    c = g.mix((0, 80), "MULTIPLY", 1, c, stain, "墙脚和檐影")
    return g.mix((230, 80), "MULTIPLY", edges, c, (1.50, 1.4, 1.3, 1), "棱边磨损")


def _rain(g, color, rain, cloud):
    geo = g.node("NewGeometry", (-890, -380))
    nz = g.split((-650, -380), geo.outputs["Normal"])[2]
    slope = g.math("ABSOLUTE", (-430, -380), nz)
    walls = g.math("SUBTRACT", (-200, -380), 1, slope)
    baked = g.node("Attribute", (-1110, 260), "梁下落水")
    baked.attribute_name = "aot_wear"
    overhang = g.split((-890, 260), baked.outputs["Vector"])[2]
    close = g.math("POWER", (-670, 285), overhang, 3)
    drizzle = g.math("MULTIPLY_ADD", (-650, 20), cloud, 0.54, 0.22)
    streak = g.math("MULTIPLY", (-440, 5), rain, drizzle)
    wet = g.math("MULTIPLY_ADD", (-200, 145), close, 0.37, streak, clamp=True)
    runoff = g.math("MULTIPLY", (25, 20), wet, walls)
    return g.mix(
        (235, 70), "MULTIPLY", runoff, color, (0.46, 0.42, 0.35, 1), "断续雨线"
    )


def _moss(g, color, fleck):
    geo = g.node("NewGeometry", (-1050, -320))
    z = g.split((-840, -180), geo.outputs["Position"])[2]
    north = g.split((-840, -460), geo.outputs["Normal"])[1]
    shade = g.math("MULTIPLY_ADD", (-570, -440), north, 0.31, 0.62)
    root = g.math("MULTIPLY_ADD", (-570, -120), z, -1.68, 1.03, clamp=True)
    wet = g.math("MULTIPLY", (-330, -60), root, fleck)
    spot = g.math("MULTIPLY", (-100, -175), wet, shade)
    return g.mix((140, 20), "MULTIPLY", spot, color, (0.37, 0.61, 0.22, 1), "背阴湿苔")


GROUPS = {
    "NG_MacroVariation": (_macro, ["Cloud"]),
    "NG_Weathering": (_weather, ["AO", "Cloud"]),
    "NG_RainStreaks": (_rain, ["Rain", "Cloud"]),
    "NG_Moss": (_moss, ["Flecks"]),
}


def _make_group(name):
    import bpy

    fn, inputs = GROUPS[name]
    t = bpy.data.node_groups.new(name, "ShaderNodeTree")
    t.interface.new_socket(name="Color", in_out="INPUT", socket_type="NodeSocketColor")
    for i in inputs:
        t.interface.new_socket(name=i, in_out="INPUT", socket_type="NodeSocketFloat")
    t.interface.new_socket(
        name="Weathered", in_out="OUTPUT", socket_type="NodeSocketColor"
    )
    src = t.nodes.new("NodeGroupInput")
    src.location = (-1350, 170)
    dst = t.nodes.new("NodeGroupOutput")
    dst.location = (510, 80)
    socket = fn(Graph(t), *[src.outputs[i] for i in range(1 + len(inputs))])
    t.links.new(socket, dst.inputs[0])
    return t
