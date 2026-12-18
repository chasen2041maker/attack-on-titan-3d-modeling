"""菜圃、墙根和窗台。枝条的向光性、叶缘折光和花序独立于摆放次序。"""

from math import tau, cos, sin, pi
from aotgen.core.geometry import add, mul, sub
from .craft import tray, vessel, line
from .produce import sprig

PHYLLOTAXIS = pi * (3 - 5**0.5)


def _flower(m, p, r, tone, a):
    x, y, z = p
    if m.lod:
        m.ball(tone, p, (r * 2, r * 2, r * 0.72), 5, 3)
        return
    for i in range(5):
        t = a + tau * i / 5
        tang = (sin(t) * 0.291 * r, -cos(t) * 0.291 * r, 0.081 * r)
        edge = (x + 0.631 * r * cos(t), y + 0.631 * r * sin(t), z + 0.212 * r)
        tip = (x + cos(t) * r, y + sin(t) * r, z + r * (0.46 + 0.14 * cos(i + z)))
        m.face(tone, [p, add(edge, tang), tip])
        m.face(tone, [p, tip, sub(edge, tang)])
    m.cyl("bread", p, (x, y, z + 0.27 * r), r * 0.21, 6, 0.12 * r)


def _bloom(m, b, x, y, z, index, reach):
    a = index * PHYLLOTAXIS
    h = m.rng.uniform(0.126, 0.282)
    r = m.rng.uniform(0.057, reach)
    head = (x + r * cos(a), y + r * sin(a), z + h)
    tones = ("flower", "chalk2", "apple", "linen", "flower")
    if not m.lod:
        elbow = (x + 0.024 * cos(a), y + 0.024 * sin(a), z + h * 0.651)
        line(m, "leaf", [(x, y, z), elbow, head], 0.0031)
        for sign in (-1, 1):
            sprig(
                m,
                "leaf2" if sign == 1 else "leaf",
                elbow,
                a + sign * 1.127,
                0.072,
                0.021,
                0.029,
            )
    else:
        m.cyl("leaf", (x, y, z), head, 0.006, 4)
    _flower(m, head, m.rng.uniform(0.023, 0.038), tones[(index + 2 * int(b)) % 5], a)


def _tuft(m, p, a, k, reach):
    r = reach * m.rng.uniform(0.612, 1.01)
    up = r * m.rng.uniform(-0.534, 1.07)
    if not m.lod:
        up += r * 0.147 * cos(a)
    tone = "leaf" if k % 3 else "leaf2"
    sprig(m, tone, p, a, r, (0.234 if not m.lod else 0.395) * r, up)


def flower_box(m, b):
    w = 0.868 if b else 0.84
    tray(m, 0, 0, 0, w, 0.252, 0.174, "shutter_green" if b else "trim")
    m.box("dirt", (0, 0, 0.133), (w - 0.049, 0.186, 0.059))
    for s in (-1, 1):
        if not m.lod:
            m.box("iron", (w * 0.337 * s, 0, 0.011), (0.037, 0.286, 0.022))
            m.box("iron", (w * 0.337 * s, 0.133, 0.088), (0.037, 0.018, 0.176))
    for k in range((59, 16, 8)[m.lod]):
        p = (0.625 * (k % 12 / 11 - 0.5), 0.021, 0.168 + m.rng.random() * 0.084)
        _tuft(m, p, k * PHYLLOTAXIS, k, 0.141)
    for k in range((17, 6, 3)[m.lod]):
        _bloom(m, b, 0.62 * (k / ((16, 5, 2)[m.lod]) - 0.5), 0.009, 0.17, k, 0.098)


def planter(m, b):
    r, h = (0.217, 0.372) if b else (0.189, 0.267)
    form = [
        (0, r * 0.61),
        (0.021, r * 0.64),
        (0.77 * h, r * 0.927),
        (0.81 * h, r * 1.021),
        (0.96 * h, r),
        (h, r * 0.937),
        (h, r * 0.81),
        (0.758 * h, r * 0.805),
    ]
    if m.lod:
        form = [form[i] for i in (0, 3, 5, 7)]
    vessel(m, "ceramic" if b else "roof", (0, 0, 0), form)
    m.cyl("dirt", (0, 0, 0.82 * h), (0, 0, 0.953 * h), r * 0.82, (16, 8, 6)[m.lod])
    for k in range((42, 16, 6)[m.lod]):
        _tuft(m, (0, 0, h), PHYLLOTAXIS * k, k, 0.309)
    for k in range((9, 4, 2)[m.lod]):
        _bloom(m, b, 0, 0, h * 0.962, k, 0.184)


def _ivy(m, p, t, s, key):
    x, y, z = p

    def corner(i, j, k):
        return (
            x + s * (cos(t) * i + sin(t) * j),
            y + s * k,
            z + s * (sin(t) * i - cos(t) * j),
        )

    leaf = [
        corner(i, j, 0.07)
        for i, j in (
            (0, 0),
            (-0.49, 0.21),
            (-0.239, 0.297),
            (-0.549, 0.601),
            (-0.23, 0.551),
            (0, 1),
            (0.23, 0.551),
            (0.549, 0.601),
            (0.239, 0.297),
            (0.49, 0.21),
        )
    ]
    if m.lod:
        leaf = leaf[::2] if m.lod == 1 else [leaf[i] for i in (0, 3, 5, 7)]
    center = corner(0, 0.382, 0.28)
    m.poly(
        key,
        [center, *leaf],
        [(0, (i + 1) % len(leaf) + 1, i + 1) for i in range(len(leaf))],
    )


def vine(m, b):
    h = 2.291 if b else 1.772
    for branch in range(5):
        end = h * (1 - 0.123 * abs(branch - 2))
        steps = (21, 9, 5)[m.lod]
        path = []
        for i in range(steps + 1):
            u = i / steps
            x = (branch - 2) * (0.058 + 0.166 * u) + 0.043 * sin(u * 12 + branch)
            y = 0.019 * cos(u * 14 + branch) + branch * 0.015
            p = (x, y, u * end)
            path.append(p)
            if i < 1:
                continue
            a = 0.751 if (i + branch) % 2 else -0.771
            q = add(p, (0.054 * sin(a), 0.039, 0.032))
            s = (
                m.rng.uniform(0.119, 0.207)
                if not m.lod
                else (0.243 if m.lod == 1 else 0.321)
            )
            _ivy(m, q, a + 0.31 * sin(i), s, "leaf2" if (branch + i) % 4 else "leaf")
            if not m.lod:
                m.cyl("leaf", p, q, 0.0028, 4)
        line(m, "wood", path, 0.007 - branch * 0.0003)


def weeds(m, b):
    n = (44, 14, 6)[m.lod]
    for i in range(n):
        a = i * PHYLLOTAXIS
        h = m.rng.uniform(0.068, 0.261) if b else m.rng.uniform(0.048, 0.162)
        r = h * m.rng.uniform(0.24, 0.94)
        p = (m.rng.uniform(-0.159, 0.159), m.rng.uniform(-0.074, 0.074), 0)
        sprig(
            m,
            "leaf2" if i % 3 else "leaf",
            p,
            a,
            r,
            h * (0.075 if not m.lod else 0.197),
            h,
        )
        if i % 7 == 2 and m.lod == 0:
            head = add(p, (0.057 * cos(a), 0.057 * sin(a), h + 0.047))
            m.cyl("leaf", p, head, 0.0023, 4)
            _flower(m, head, 0.0169, "chalk2" if b else "bread", a)


def reeds(m, b):
    for k in range((43, 14, 6)[m.lod]):
        a = k * PHYLLOTAXIS
        x, y = m.rng.uniform(-0.186, 0.186), m.rng.uniform(-0.12, 0.12)
        h = m.rng.uniform(0.34, 0.80) if b else m.rng.uniform(0.242, 0.637)
        root = (x, y, 0)
        sprig(
            m,
            "leaf" if k % 3 else "leaf2",
            root,
            a,
            0.21,
            0.014 if not m.lod else 0.034,
            h,
        )
        if k % 5 == 0:
            head = (x + 0.106 * cos(a), y + 0.106 * sin(a), h + 0.167)
            m.cyl("leaf2", root, head, 0.005, 5)
            m.cyl("sign", head, add(head, (0.009, 0.006, 0.132)), 0.019, 6, 0.012)


def _cluster(m, tip, index, r):
    count = (19, 7, 4)[m.lod]
    for i in range(count):
        a = i * PHYLLOTAXIS + index * 1.21
        size = r * m.rng.uniform(0.52, 1.058)
        h = r * m.rng.uniform(-0.581, 1.07)
        color = "leaf" if (i + index) % 3 else "leaf2"
        span = (0.323, 0.56, 0.69)[m.lod] * r
        if m.lod:
            p = add(tip, (size * cos(a), size * sin(a), h))
            m.face(
                color,
                [
                    tip,
                    add(p, (sin(a) * span, -cos(a) * span, 0)),
                    add(p, (-sin(a) * span, cos(a) * span, 0.08)),
                ],
            )
        else:
            sprig(m, color, tip, a, size, span, h)


def sapling(m, b):
    h = 3.181 if b else 2.574
    path = [
        (0, 0, 0),
        (-0.045, 0.012, 0.31),
        (0.011, -0.016, 0.97),
        (0.124, 0.013, h * 0.6),
        (0.03, 0.053, h * 0.81),
        (0.135, 0.05, h),
    ]
    widths = (0.109, 0.073, 0.061, 0.047, 0.022, 0.009)
    for i, (p, q) in enumerate(zip(path, path[1:])):
        m.cyl("wood", p, q, widths[i], (11, 7, 5)[m.lod], widths[i + 1])
    if not m.lod:
        for k in range(5):
            a = tau * k / 5
            m.cyl(
                "wood",
                path[1],
                (0.196 * cos(a), 0.196 * sin(a), 0.016),
                0.049,
                7,
                0.017,
            )
    for i in range((17, 12, 8)[m.lod]):
        t = i / ((16, 11, 7)[m.lod])
        a = PHYLLOTAXIS * i
        z = h * (0.42 + t * 0.49)
        j = next(k for k in range(5) if path[k + 1][2] >= z)
        p = add(
            path[j],
            mul(
                sub(path[j + 1], path[j]),
                (z - path[j][2]) / (path[j + 1][2] - path[j][2]),
            ),
        )
        span = (1.04 if b else 0.84) * (0.994 - 0.578 * t)
        mid = add(p, (0.44 * span * cos(a), 0.44 * span * sin(a), 0.251))
        m.cyl("wood", p, mid, 0.031, 6, 0.017)
        for k in range((3, 2, 2)[m.lod]):
            angle = a + (k - 1) * 0.907
            tip = add(
                mid,
                (
                    span * 0.568 * cos(angle),
                    span * 0.568 * sin(angle),
                    0.196 + 0.172 * sin(a),
                ),
            )
            m.cyl("wood", mid, tip, 0.016, 5, 0.006)
            _cluster(m, tip, i + k, (0.31, 0.467, 0.61)[m.lod])


BUILDERS = {
    "flower_box": flower_box,
    "planter": planter,
    "vine": vine,
    "weeds": weeds,
    "reeds": reeds,
    "sapling": sapling,
}
