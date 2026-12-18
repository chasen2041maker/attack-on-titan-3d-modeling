"""米制天气痕迹、屋面搭接、水面和窗面。变化来自图像与几何属性。"""

from .groups import Graph
from ..layout.waterfront_height import WATER_Z


def map_xy(g, x, y, loc, scale_x, scale_y):
    """将两条米制轴按指定频率打包为采样坐标。"""
    a, b = loc
    node = g.node("CombineXYZ", loc)
    g.feed(node, 0, g.math("MULTIPLY", (a - 195, b), x, scale_x))
    g.feed(node, 1, g.math("MULTIPLY", (a - 195, b - 160), y, scale_y))
    return node.outputs[0]


def tone_wall(g, p, color, mask, stone):
    x, y, z = p
    # 砌块高频纹理、跨块的灰泥矿物反光和落水带分别按不同尺度采样。
    uv = map_xy(g, x, z, (-1860, -1610), 0.064, 0.041)
    patina = stone(uv, (-1580, -1570))
    uv = map_xy(g, x, z, (-1860, -2120), 0.062, 0.021)
    runoff = mask(uv, (-1580, -2080))
    rain, cloud, _ = g.split((-1260, -2080), runoff)
    exposed = g.math("MULTIPLY_ADD", (-1030, -1540), z, 0.017, 0.22, clamp=True)
    pale = g.math("MULTIPLY_ADD", (-810, -1590), cloud, 0.42, exposed)
    broad = g.math("MULTIPLY_ADD", (-591, -1540), pale, 0.35, 0.71)
    c = g.mix((600, -1660), "MULTIPLY", 0.29, color, patina, "暖灰矿脉")
    c = g.mix((830, -1660), "MULTIPLY", 1, c, broad, "墙顶日晒")
    trail = g.math("MULTIPLY", (-810, -1890), rain, 0.75)
    return g.mix((1060, -1660), "MULTIPLY", trail, c, (0.36, 0.35, 0.32, 1), "长雨痕")


def tide(g, p, color, rough, mask):
    x, y, z = p
    uv = map_xy(g, y, z, (-1830, -1560), 0.18, 0.31)
    patina = mask(uv, (-1490, -1570))
    _, cloud, moss = g.split((-1190, -1560), patina)
    edge = g.math("MULTIPLY_ADD", (-970, -1530), cloud, 0.41, WATER_Z + 0.33)
    level = g.math("SUBTRACT", (-745, -1550), edge, z)
    splash = g.math("MULTIPLY_ADD", (-525, -1530), level, 3.6, 0.34, clamp=True)
    wet = g.mix(
        (600, -1440), "MULTIPLY", splash, color, (0.35, 0.395, 0.36, 1), "水位线"
    )
    stain = g.math("MULTIPLY", (-320, -1570), moss, splash)
    wet = g.mix((835, -1440), "MULTIPLY", stain, wet, (0.43, 0.72, 0.27, 1), "岸墙苔藓")
    amount = g.math("MULTIPLY_ADD", (-395, -1760), splash, -0.39, rough, clamp=True)
    return wet, amount


def pantiles(g, raw, color, normal):
    relief, height, _ = g.split((-1180, -1470), raw)
    depth = g.math("MULTIPLY_ADD", (-930, -1420), relief, 1.54, -0.41, clamp=True)
    tone = g.mix((690, -1380), "MULTIPLY", 1, color, depth, "鳞瓦搭口")
    bump = g.node("Bump", (770, -1640), "逐行压边")
    g.feed(bump, "Height", height)
    g.feed(bump, "Distance", 0.032)
    g.feed(bump, "Strength", 0.75)
    g.feed(bump, "Normal", normal)
    return tone, bump.outputs[0]


def ripples(g, p, color, rough, normal, wave, channel):
    x, y, z = p
    dist = g.math("SUBTRACT", (-1050, -1220), x, channel["center_x_m"])
    dist = g.math("ABSOLUTE", (-830, -1220), dist)
    margin = g.math("MULTIPLY", (-610, -1220), dist, 2 / channel["width_m"], clamp=True)
    bank = g.math("POWER", (-391, -1250), margin, 3.2)
    color = g.mix(
        (645, -1330), "MULTIPLY", bank, color, (1.86, 1.32, 0.87, 1), "浅滩与河心"
    )
    uv = map_xy(g, x, y, (-1820, -1830), 0.275, 0.245)
    image = wave(uv, (-1550, -1840))
    node = g.node("NormalMap", (-1140, -1820), "世界空间水波")
    node.space = "WORLD"
    g.feed(node, "Strength", 0.92)
    g.feed(node, "Color", image)
    mix = g.mix((702, -1750), "MIX", 0.86, normal, node.outputs[0], "复合流纹")
    gloss = g.math("MULTIPLY_ADD", (745, -2070), rough, 0.084, 0.057)
    return color, gloss, mix


def _interior():
    import bpy

    name = "NG_InteriorParallax"
    if name in bpy.data.node_groups:
        return bpy.data.node_groups[name]
    t = bpy.data.node_groups.new(name, "ShaderNodeTree")
    t.interface.new_socket(
        name="Surface", in_out="INPUT", socket_type="NodeSocketVector"
    )
    t.interface.new_socket(name="Depth", in_out="INPUT", socket_type="NodeSocketFloat")
    t.interface.new_socket(
        name="Behind", in_out="OUTPUT", socket_type="NodeSocketVector"
    )
    entry = t.nodes.new("NodeGroupInput")
    entry.location = (-1160, 300)
    end = t.nodes.new("NodeGroupOutput")
    end.location = (630, 150)
    g = Graph(t)
    geo = g.node("NewGeometry", (-1160, -150))
    incoming = geo.outputs["Incoming"]
    n = geo.outputs["Normal"]
    tangent = g.node("Tangent", (-1160, -540))
    tangent.direction_type = "UV_MAP"
    tangent.uv_map = "UV0"
    vertical = g.node("VectorMath", (-910, -490))
    vertical.operation = "CROSS_PRODUCT"
    g.feed(vertical, 0, n)
    g.feed(vertical, 1, tangent.outputs[0])
    dots = []
    for i, axis in enumerate((tangent.outputs[0], vertical.outputs[0], n)):
        part = g.node("VectorMath", (-650, 245 - i * 205))
        part.operation = "DOT_PRODUCT"
        g.feed(part, 0, incoming)
        g.feed(part, 1, axis)
        dots.append(part.outputs["Value"])
    angle = g.math("MAXIMUM", (-461, -180), dots[2], 0.38)
    depth = g.math("DIVIDE", (-240, -150), entry.outputs[1], angle)
    vec = g.node("CombineXYZ", (-389, 167))
    g.feed(vec, 0, dots[0])
    g.feed(vec, 1, dots[1])
    offset = g.node("VectorMath", (0, 130))
    offset.operation = "SCALE"
    g.feed(offset, 0, vec.outputs[0])
    g.feed(offset, "Scale", depth)
    shift = g.node("VectorMath", (242, 192))
    shift.operation = "SUBTRACT"
    g.feed(shift, 0, entry.outputs[0])
    g.feed(shift, 1, offset.outputs[0])
    t.links.new(shift.outputs[0], end.inputs[0])
    return t


def window(g, uv, color, back):
    projection = g.node("Group", (-1850, -1530))
    projection.node_tree = _interior()
    g.feed(projection, 0, uv)
    g.feed(projection, 1, 0.184)
    linen = back(projection.outputs[0], (-1490, -1510))
    return g.mix((880, -1360), "MULTIPLY", 0.075, color, linen, "透过薄纱看浅室内")
