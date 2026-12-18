"""三段式染布架、吊染绳、退浆桶和带压边的布匹。"""

from math import sin, cos, tau
from aotgen.props.craft import line
from avenue.streets.furnish import _drop

from .fittings import cloth, post, trough, lamp


def _rack(m):
    for i, x in enumerate((-2.091, 0, 2.091)):
        post(m, x, 1.216, 4.476, 0.161)
        m.box("trim", (x, 0.424, 4.31), (0.146, 2.091, 0.168), 0.011)
        m.beam("wood", (x, 1.216, 3.213), (x, -0.024, 4.317), 0.099, 0.126, 0.006)
        m.box("wood", (x, 1.063, 0.102), (0.174, 1.352, 0.209), 0.007)
        for s in [-1, 1]:
            if 0 <= i + s <= 2:
                m.beam(
                    "trim",
                    (x, 1.216, 3.364),
                    (x + s * 0.791, 1.216, 4.431),
                    0.115,
                    0.108,
                    0.009,
                )
    for z, y in ((4.397, 1.052), (4.378, -0.498), (2.702, 0.739)):
        m.cyl("wood", (-2.362, y, z), (2.362, y, z), 0.086, 10)
    for x in [-2.091, 0, 2.091]:
        m.beam("wood", (x, 0.769, 2.703), (x, 1.213, 2.703), 0.127, 0.124, 0.005)
    for x in [-2.091, 2.091]:
        lamp(m, x, 1.216, 3.448)


def _hang(m):
    for i, key in enumerate(("teal", "crimson", "ochre", "teal")):
        x = -1.548 + i * 1.034
        cloth(m, key, x, 1.044, 4.343, 0.804, 3.1 + 0.172 * sin(i * 3.9), i * 4.13)
    for x in (-1.617, 1.647):
        cloth(m, "linen", x, -0.476, 4.331, 0.591, 1.938 if x < 0 else 1.433, 2 + x)
    cloth(m, "teal", -0.462, -0.478, 4.325, 0.932, 2.619, 0.55)
    cloth(m, "crimson", 0.609, -0.489, 4.329, 0.84, 1.86, 1.115)
    for sign in (-1, 1):
        m.beam(
            "iron", (sign * 2.031, -0.476, 4.392), (sign * 2.054, -0.476, 3.948), 0.032
        )


def _skeins(m):
    """色纱环绕小杆后靠自重垂下，绕线横截面略有错落。"""
    for i in range(4):
        center = -1.56 + i * 1.033
        col = ("ochre", "linen", "fabric", "teal")[i]
        for j in range(1 if m.lod else 5):
            count = 12 if m.lod else 24
            x = center + (j - 2) * 0.027
            points = []
            for k in range(count + 1):
                a = tau * k / count
                points.append(
                    (
                        x + 0.071 * sin(a * 2 + j * 0.028),
                        0.669 + 0.179 * cos(a),
                        2.077 + 0.724 * sin(a) - 0.021 * cos(j),
                    )
                )
            line(m, col, points, 0.023 if not m.lod else 0.047)
        m.box("sign", (center, 0.665, 1.592), (0.305, 0.334, 0.053), 0.006)


def _tubs(m):
    trough(m, -1.489, -1.026, 0, 0.551, "shutter_blue")
    trough(m, 0.026, -0.925, 0, 0.616, "wine")
    _drop(m, "bucket", -0.775, -1.611, 0, -0.266)
    _drop(m, "spindle", 1.547, -1.061, 0, 0.203, "B")
    _drop(m, "stool", 2.302, -1.176, 0, 0.284)


def _stock(m):
    _drop(m, "bale", 1.713, -0.044, 0, 0.082, "A", "ochre")
    _drop(m, "bale", 1.714, -0.043, 0.607, -0.086, "B", "crimson")
    _drop(m, "bale", 1.717, -0.024, 1.214, 0.031, "A", "teal")
    _drop(m, "laundry", 0.883, -1.427, 0, 0.145)
    _drop(m, "basket", -2.141, -0.163, 0, -0.135)
    _drop(m, "weeds", 2.417, 0.788, 0, 0.091)
    _drop(m, "weeds", -2.436, 1.067, 0, 0.371)


def pieces(part):
    for name, builder in [
        ("Rack", _rack),
        ("Linen", _hang),
        ("Yarn", _skeins),
        ("Vats", _tubs),
        ("Stock", _stock),
    ]:
        key, m = part(name)
        builder(m)
        yield key, m
