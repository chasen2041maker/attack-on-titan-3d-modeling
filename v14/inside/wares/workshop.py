"""渔家、木工和铜匠的手持器具。刃具与钳口按实际做工单独建形。"""

from math import tau, cos, sin
from aotgen.props.craft import line, hoop, shift
from .pottery import body


def _float(m, i):
    r = 0.033 + 0.008 * i
    half = 0.143 + 0.02 * i
    m.cyl("wood", (0, -half, r), (0, half, r), 0.008, 7)
    m.cyl("crimson", (0, -half, r), (0, -half + 0.071, r), 0.01, 8)
    m.ball(
        "sign", (0, 0, r), (2 * r, 0.154, 2 * r), 8 if m.lod else 16, 4 if m.lod else 10
    )
    for s in (-1, 1):
        hoop(
            m,
            "linen",
            (0, s * 0.026, r),
            r * 0.998,
            0.007,
            0.014,
            1,
            9 if m.lod else 16,
        )
    hoop(m, "brass", (0, half + 0.006, r), 0.013, 0.004, 0.008, 0, 8)


def _hooks(m, i):
    w = 0.167 + 0.043 * i
    m.box("trim", (0, 0.04, 0.016), (w, 0.222, 0.032), 0.006)
    for s in (-1, 1):
        m.box("sign", (0, 0.04 + s * 0.084, 0.058), (w + 0.007, 0.026, 0.054), 0.003)
    count = 3 + i
    for k in range(count):
        x = (k - (count - 1) / 2) * 0.047
        hoop(m, "linen", (x, 0.04, 0.113), 0.101, 0.017, 0.026, 0, 12 if m.lod else 20)
        m.cyl("iron", (x, -0.054, 0.104), (x, -0.147, 0.056), 0.004, 6)
        line(
            m,
            "iron",
            [
                (x, -0.146, 0.056),
                (x, -0.164, 0.041),
                (x, -0.152, 0.026),
                (x, -0.121, 0.028),
                (x, -0.119, 0.043),
            ],
            0.004,
        )


def _knife(m, i):
    w = 0.211 + 0.028 * i
    m.box("sign", (0, 0, 0.02), (w, 0.327, 0.04), 0.01)
    for y in (-0.116, 0.116):
        m.box("wood", (0, y, 0.017), (w + 0.003, 0.012, 0.027), 0.002)
    pts = [
        (-0.027, -0.037),
        (0.037, -0.037),
        (0.037, 0.086),
        (0.021, 0.11),
        (-0.027, 0.153 + 0.008 * i),
    ]
    start = len(m.verts)
    m.panel("field", pts, -0.004, 0.004)
    shift(m, start, (-0.012, 0, 0.044), (-tau / 4, 0, -0.27 + i * 0.18))
    for s in (-1, 1):
        x = s * 0.012
        m.box("trim", (x, -0.101, 0.053), (0.025, 0.141, 0.027))
        for y in (-0.055, -0.147):
            m.cyl("brass", (x, y, 0.064), (x, y, 0.072), 0.005, 7)
    m.cyl("iron", (-0.031, -0.044, 0.054), (0.031, -0.044, 0.054), 0.011, 9)


def _plane(m, i):
    h = 0.205 + 0.068 * i
    w = 0.09 + 0.019 * i
    m.box("sign", (0, 0, 0.038), (w, h, 0.076), 0.007)
    m.box("iron", (0, 0, 0.007), (w + 0.002, h + 0.002, 0.012))
    for side in (-1, 1):
        m.box("trim", (side * w * 0.437, 0, 0.067), (0.012, h, 0.064))
    angle = -0.641 + 0.085 * i
    m.box("field", (0, -0.021, 0.105), (w * 0.63, 0.014, 0.149), 0.002, (angle, 0, 0))
    m.box("trim", (0, -0.047, 0.086), (w * 0.697, 0.032, 0.087), 0.005, (angle, 0, 0))
    m.cyl("brass", (-0.5 * w, -0.043, 0.097), (0.5 * w, -0.043, 0.097), 0.008, 7)
    m.ball("wood", (0, 0.34 * h, 0.092), (0.051, 0.059, 0.052), 9 if m.lod else 14, 5)
    m.cyl("wood", (0, 0.35 * h, 0.058), (0, 0.35 * h, 0.084), 0.024, 9, 0.021)


def _square(m, i):
    w = 0.18 + 0.049 * i
    depth = 0.25 + 0.045 * i
    m.box("wood", (0, 0, 0.014), (w, 0.048, 0.028), 0.003)
    x = -0.411 * w
    m.box("field", (x, 0.5 * depth, 0.014), (0.036, depth, 0.004), 0.001)
    for j in range(1, 3):
        m.cyl("brass", (x + 0.012 * j, 0, 0.027), (x + 0.012 * j, 0, 0.031), 0.006, 8)
    if not m.lod:
        for k in range(3, int(depth * 100)):
            size = 0.013 if k % 5 == 0 else 0.006
            m.box(
                "dark", (x + 0.018 - size / 2, 0.01 * k, 0.016), (size, 0.001, 0.001), 0
            )


def _mallet(m, i):
    w = 0.124 + 0.036 * i
    depth = 0.221 + 0.051 * i
    h = 0.066 + 0.016 * i
    if i == 1:
        m.cyl(
            "trim",
            (-w / 2, 0, h * 0.5),
            (w / 2, 0, h * 0.5),
            h * 0.5,
            8 if m.lod else 14,
        )
    else:
        m.box("wood", (0, 0, h * 0.5), (w, h, h), 0.009)
    m.cyl("sign", (0, -depth, h * 0.5), (0, h * 0.566, h * 0.5), 0.018, 8, 0.023)
    m.cyl("trim", (0, -depth, h * 0.5), (0, -depth + 0.094, h * 0.5), 0.022, 9)
    for side in (-1, 1):
        m.cyl(
            "wood",
            (side * w * 0.47, 0, h * 0.5),
            (side * w * 0.506, 0, h * 0.5),
            h * 0.465,
            9,
        )


def _auger(m, i):
    h = 0.247 + 0.041 * i
    r = 0.018 + 0.003 * i
    m.cyl("sign", (-0.122, 0, 0.024), (0.122, 0, 0.024), 0.025, 8 if m.lod else 14)
    m.cyl("iron", (0, 0, 0.024), (0, -h, 0.024), 0.009, 8)
    m.cyl("iron", (0, -h, 0.024), (0, -h - 0.027, 0.024), 0.012, 8, 0)
    m.cyl("iron", (0, 0.027, 0.024), (0, -0.047, 0.024), 0.027, 7, 0.015)
    turns = 3 + i
    count = turns * (5 if m.lod else 14)
    line(
        m,
        "field",
        [
            (
                r * cos(j * tau * turns / count),
                -h * (0.426 + 0.541 * j / count),
                0.024 + r * sin(j * tau * turns / count),
            )
            for j in range(count + 1)
        ],
        0.007,
    )


def _kettle(m, i):
    r = 0.098 + 0.017 * i
    h = 0.128 + 0.034 * i
    body(
        m,
        "brass",
        i,
        [(0, 0.734 * r), (0.014, 0.829 * r), (0.051, r), (0.819 * h, 0.97 * r), (h, r)],
    )
    for side in (-1, 1):
        x = r * side
        m.cyl("iron", (x * 0.81, 0, h - 0.021), (x * 1.124, 0, h - 0.021), 0.017, 7)
    steps = 8 if m.lod else 16
    line(
        m,
        "iron",
        [
            (
                1.069 * r * cos(tau * j / steps / 2),
                0,
                h - 0.02 + 1.348 * r * sin(tau * j / steps / 2),
            )
            for j in range(steps + 1)
        ],
        0.008,
    )


def _tongs(m, i):
    reach = 0.332 + 0.031 * i
    open_half = 0.039 + 0.026 * i
    for s in (-1, 1):
        m.beam(
            "iron",
            (s * open_half, -0.59 * reach, 0.011),
            (0, 0, 0.011 + s * 0.006),
            0.016,
            0.012,
            0.002,
        )
        m.beam(
            "iron",
            (0, 0, 0.011 + s * 0.006),
            (-s * 0.042, 0.277 * reach, 0.011 + s * 0.006),
            0.016,
            0.012,
            0.002,
        )
        m.beam(
            "iron",
            (-s * 0.042, 0.277 * reach, 0.011 + s * 0.006),
            (-s * 0.021, 0.373 * reach, 0.011 + s * 0.006),
            0.022,
            0.017,
            0.002,
        )
    m.cyl("brass", (0, 0, -0.007), (0, 0, 0.03), 0.016, 8)


def _rivets(m, i):
    count = 3 + i
    w = 0.066 * count - 0.02
    m.box("trim", (0, 0, 0.016), (w, 0.219, 0.032), 0.005)
    for k in range(count):
        x = (k - (count - 1) / 2) * 0.061
        for j in range(3):
            y = (j - 1) * 0.071
            z = 0.072 + 0.017 * ((k + j) % 4)
            m.cyl("iron", (x, y, 0.031), (x, y, z), 0.009 + 0.004 * j, 7)
            m.cyl("brass", (x, y, z), (x, y, z + 0.017), 0.022, 8, 0.017)


def _crucible(m, i):
    h = 0.144 + 0.032 * i
    r = 0.076 + 0.025 * i
    body(
        m,
        "slate",
        i,
        [
            (0, 0.67 * r),
            (0.025, 0.688 * r),
            (0.614 * h, 0.886 * r),
            (0.91 * h, 0.947 * r),
            (h, r),
        ],
    )
    hoop(m, "iron", (0, 0, h * 0.829), 0.992 * r, 0.011, 0.017, n=8 if m.lod else 18)
    for k in range(3 + i):
        a = k * tau / (3 + i)
        m.ball(
            "brass",
            (0.45 * r * cos(a), 0.45 * r * sin(a), h - 0.015),
            (0.042, 0.058, 0.047),
            6 if m.lod else 10,
            4,
        )
    m.cyl("dark", (0, 0, h - 0.042), (0, 0, h - 0.02), r * 0.87, 10)


BUILDERS = {
    "float": _float,
    "hook_line": _hooks,
    "knife": _knife,
    "plane": _plane,
    "square": _square,
    "mallet": _mallet,
    "auger": _auger,
    "kettle": _kettle,
    "tongs": _tongs,
    "rivets": _rivets,
    "crucible": _crucible,
}
