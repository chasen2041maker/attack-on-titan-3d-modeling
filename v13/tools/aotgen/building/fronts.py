"""M2 白模的沿街开间。外墙在局部 Y=0，窗扇与托木朝 +Y。"""

from math import cos, sin, pi

from aotgen.core.geometry import Mesh, ZERO
from aotgen.building import quiet


class StudyMesh(Mesh):
    """白模方材用六张平面和独立米制 UV。弧面和斜构件沿用套件。"""

    def __init__(self, seed, lod=0):
        super().__init__(seed, lod)
        self.openings = []

    def box(self, mat, center, size, bevel=0, rot=ZERO):
        if bevel or rot != ZERO:
            return super().box(mat, center, size, bevel, rot)
        if min(size) <= 0:
            raise ValueError(size)
        x, y, z = center
        w, d, h = size
        k = len(self.verts)
        self.verts.extend(
            (x + a * w / 2, y + b * d / 2, z + c * h / 2)
            for c in (-1, 1)
            for a, b in ((-1, -1), (1, -1), (1, 1), (-1, 1))
        )
        for face, u, v in (
            ((0, 3, 2, 1), d, w),
            ((4, 5, 6, 7), w, d),
            ((0, 1, 5, 4), w, h),
            ((1, 2, 6, 5), d, h),
            ((2, 3, 7, 6), w, h),
            ((3, 0, 4, 7), d, h),
        ):
            self.faces.append(tuple(k + i for i in face))
            self.keys.append(mat)
            s = (1.97, 8, 16)[self.lod]
            self.uv.append([(0, 0), (u / s, 0), (u / s, v / s), (0, v / s)])


def arch(m, x, y, z, width, key):
    radius = width / 2
    centers = [
        (x + radius * cos(pi * i / 10), z + radius * sin(pi * i / 10))
        for i in range(11)
    ]
    m.panel(key, centers, y + 0.015, y + 0.06)
    for i, ((a, b), (c, d)) in enumerate(zip(centers, centers[1:])):
        m.beam(
            "stone",
            (a, y + 0.09, b),
            (c, y + 0.09, d),
            0.135 if i in (4, 5) else 0.114,
            0.16,
            0,
        )


def door(m, x, y, w, raised, archway, wide):
    width = min(w - 0.29, 2.62 if wide else 1.28)
    height = 2.23
    m.openings.append(("door", width, height))
    top = raised + height
    spring = top - width / 2 if archway else top
    m.box(
        "wood", (x, y + 0.033, (spring + raised) / 2), (width, 0.082, spring - raised)
    )
    if m.lod == 2:
        return
    m.box("stone", (x, y + 0.21, raised / 2), (width + 0.36, 0.52, raised))
    for dx in (-width / 2, width / 2):
        m.box(
            "stone",
            (x + dx, y + 0.1, (spring + raised) / 2),
            (0.145, 0.23, spring - raised + 0.055),
        )
    if archway:
        arch(m, x, y, spring, width, "wood")
    else:
        m.box("trim", (x, y + 0.113, top + 0.085), (width + 0.38, 0.274, 0.19))
    if m.lod:
        return
    boards = 12 if wide else 7
    for i in range(1, boards):
        m.box(
            "dark",
            (x - width / 2 + i * width / boards, y + 0.08, (spring + raised) / 2),
            (0.013, 0.018, spring - raised),
        )
    for h in (0.45, spring - 0.23):
        m.box("iron", (x, y + 0.1, h), (width * 0.91, 0.048, 0.075))
    if wide:
        for sign in (-1, 1):
            m.beam(
                "trim",
                (x + 0.06 * sign, y + 0.135, 0.5),
                (x + sign * width * 0.43, y + 0.135, spring - 0.32),
                0.09,
                0.05,
                0,
            )
    else:
        m.cyl("iron", (x - 0.35, y + 0.08, 1.08), (x - 0.35, y + 0.177, 1.08), 0.065, 8)


def window(m, x, y, bottom, width, height, style, shop=False, *, wall_bay=None):
    hinged = wall_bay is not None and style in (1, 2) and not shop
    if hinged:
        width = min(width, (wall_bay - quiet.BAY_CLEARANCE) / 2)
    m.openings.append(("display" if shop else "window", width, height))
    z = bottom + height / 2
    m.box("glass", (x, y + 0.019, z), (width, 0.055, height))
    if m.lod == 2:
        return
    m.box(
        "stone" if shop else "trim",
        (x, y + 0.11, bottom - 0.04),
        (width + 0.28, 0.29, 0.106),
    )
    m.box("wood", (x, y + 0.072, z), (0.055, 0.082, height + 0.05))
    if hinged:
        quiet.shutters(m, x, y, z, width, height)
    if m.lod == 1:
        if style == 1 and not hinged:
            m.box("wood", (x - width * 0.58, y + 0.08, z), (width * 0.30, 0.09, height))
        return
    for s in (-1, 1):
        m.box("trim", (x + s * width / 2, y + 0.071, z), (0.078, 0.16, height + 0.07))
        if style == 3 or shop:
            m.box("wood", (x + s * width * 0.247, y + 0.062, z), (0.034, 0.056, height))
        if style in (1, 2) and not shop and not hinged:
            # 半开的木板向外折，扇面不会穿过墙。
            angle = (0.11 if style == 1 else 1.14) * s
            sw = width * 0.36
            m.box(
                "wood",
                (
                    x + s * width * 0.55 + s * cos(angle) * sw / 2,
                    y + 0.13 + abs(sin(angle)) * sw / 2,
                    z,
                ),
                (sw, 0.065, height - 0.07),
                rot=(0, 0, angle),
            )
    m.box("trim", (x, y + 0.083, bottom + height + 0.02), (width + 0.19, 0.19, 0.114))
    for f in (0.35, 0.72) if shop else (0.61,):
        m.box("wood", (x, y + 0.076, bottom + height * f), (width, 0.075, 0.045))
    if style == 0 and not shop:
        m.box("wood", (x, y + 0.241, bottom + 0.1), (width + 0.057, 0.29, 0.22))
        m.box("dark", (x, y + 0.24, bottom + 0.21), (width - 0.032, 0.24, 0.035))


def brace(m, x, y, z, w, h, style):
    span = w * 0.39
    bottom = z + 0.15
    top = bottom + h - 0.33
    if style == 2:
        top = bottom + 0.76
    for side in (1, -1) if style in (0, 2, 3) else (1,):
        m.beam(
            "wood",
            (x + span * side, y + 0.044, bottom),
            (x if style == 3 else x - span * side, y + 0.044, top),
            0.10,
            0.08,
            0,
        )


def storefront(m, x, y, w, awning):
    width = min(w - 0.27, 1.95)
    window(m, x, y, 0.86, width, 1.69, 3, True)
    if not awning or m.lod == 2:
        return
    n = 6 if not m.lod else 1
    for i in range(n):
        center = x + (i - (n - 1) * 0.5) * (width + 0.22) / n
        span = (width + 0.22) / n
        m.box(
            "fabric" if i % 2 == 0 else "linen",
            (center, y + 0.607, 2.56),
            (span, 1.12, 0.068),
            rot=(-0.327, 0, 0),
        )
        m.box(
            "fabric" if i % 2 == 0 else "linen",
            (center, y + 1.13, 2.328),
            (span, 0.05, 0.15),
        )
    for s in (-1, 1):
        a = x + s * width / 2
        m.beam("wood", (a, y + 0.05, 2.03), (a, y + 1.11, 2.37), 0.056, bevel=0)


def trim_floor(m, y, z, h, w, n, pattern, overhang, restrained=False):
    m.box("wood", (0, y + 0.07, z + h - 0.064), (w - 0.012, 0.17, 0.20))
    if m.lod == 2:
        return
    for i in range(n + 1):
        x = (w - 0.18) * (i / n - 0.5)
        m.box("wood", (x, y + 0.056, z + h / 2), (0.143, 0.151, h - 0.08))
        if overhang and not m.lod and (not restrained or i in (0, n)):
            m.beam(
                "trim",
                (x, y + 0.088, z + h - 0.65),
                (x, y + overhang + 0.025, z + h - 0.10),
                0.123,
                0.113,
                0,
            )
    if m.lod:
        return
    m.box("wood", (0, y + 0.04, z + 0.775), (w - 0.016, 0.123, 0.108))
    for i in range(n):
        x = w * ((i + 0.5) / n - 0.5)
        if pattern == 2 and restrained:
            quiet.short_brace(m, x, y, z, w / n, 1 if i % 2 else -1)
        elif pattern == 2:
            brace(m, x, y, z, w / n, h, pattern)
        elif i in (0, n - 1) and (not restrained or i == (n - 1 if int(z) % 2 else 0)):
            s = 1 if i == 0 else -1
            a = (i / n - 0.5) * w + 0.15 * s if s > 0 else w * 0.5 - 0.15
            m.beam(
                "wood",
                (a, y + 0.055, z + 0.84),
                (a + s * 0.467, y + 0.055, z + h - 0.165),
                0.084,
                0.082,
                0,
            )
    if overhang:
        for i in range(0, n * 2 + 1, 2 if restrained else 1):
            x = (w - 0.31) * (i / (2 * n) - 0.5)
            m.box(
                "wood", (x, y + 0.159, z + h - 0.103), (0.118, overhang + 0.28, 0.156)
            )


def ground(m, lot, design):
    w = lot["frontage_m"]
    n = design["bays"]
    kind = lot["archetype"]
    commercial = lot.get("street_display", kind in ("shop_house", "workshop"))
    featured = lot.get("quiet_avenue", False)
    public = kind == "guild_hall"
    large = kind == "warehouse"
    for i in range(n):
        x = w * ((i + 0.5) / n - 0.5)
        if i == design["entry"] or public:
            door(m, x, 0, w / n, 0.16, public or (design["round"] and not large), large)
        elif commercial:
            storefront(m, x, 0, w / n, design["awning"])
        else:
            window(
                m,
                x,
                0,
                0.86,
                min(1.27, w / n - 0.51),
                1.55,
                design["style"],
                wall_bay=w / n if featured else None,
            )
    if (m.lod and not (m.lod == 1 and featured)) or not commercial:
        return
    x = (w - 0.61) * 0.5
    m.beam("iron", (x, 0.062, 2.81), (x, 1.072, 2.81), 0.062, bevel=0)
    m.beam("iron", (x, 0.086, 3.19), (x, 0.562, 2.8), 0.042, bevel=0)
    for u in (0.41, 0.88):
        m.box("iron", (x, u, 2.69), (0.034, 0.038, 0.273))
    if design["round"]:
        m.cyl("wood", (x - 0.061, 0.65, 2.327), (x + 0.061, 0.65, 2.327), 0.317, 12)
    else:
        m.box("wood", (x, 0.65, 2.321), (0.113, 0.723, 0.49))
    if featured:
        quiet.mark(m, x, design["round"], lot["seed"])


def upper(m, lot, design, level, z, h, y):
    w = lot["frontage_m"]
    n = design["bays"]
    for i in range(n):
        a = w * ((i + 0.5) / n - 0.5)
        style = (design["style"] + level + i) % 4
        if i == 1 and level == 1 and design["blind"] and not m.lod:
            brace(m, a, y, z, w / n, h, design["pattern"])
            continue
        if i == 1 and level == 1 and design["blind"]:
            continue
        width = min(1.23, w / n - 0.66)
        window(
            m,
            a,
            y,
            z + 0.85,
            width,
            1.47,
            style,
            wall_bay=w / n if lot.get("quiet_avenue") else None,
        )
        if lot["archetype"] == "guild_hall" and not m.lod:
            arch(m, a, y, z + 2.32, width, "glass")
