"""希干希纳码头、系船桩、岸墙和水面。栈桥有两处接街台阶。"""

from math import ceil, cos, sin

from .waterfront_height import (
    RISER,
    STAIRS_COUNT,
    STAIRS_RUN,
    WATER_Z,
    WHARF_WIDTH,
    WHARF_Z,
    bridge_profile,
    moorings,
    wharf,
)


def _water(m, left, right, lo, hi):
    nx, ny = ((38, 184), (22, 100), (12, 48))[m.lod]
    pts = []
    faces = []
    for j in range(ny + 1):
        y = lo + (hi - lo) * j / ny
        for i in range(nx + 1):
            x = left + (right - left) * i / nx
            z = (
                WATER_Z
                + 0.014 * sin(2.4 * x + 0.92 * y)
                + 0.009 * cos(0.5 * x - 1.81 * y)
                + m.rng.uniform(-0.012, 0.012)
            )
            pts.append((x, y, z))
            k = j * (nx + 1) + i
            if i and j:
                faces.extend([(k - nx - 2, k - nx - 1, k), (k - nx - 2, k, k - 1)])
    m.poly("water", pts, faces)


def _stonework(m, x, side, lo, hi):
    # 沿河立面，压顶露出地面 5 cm。用水线以下的一层深色石头提示吃水。
    for row, (z, height) in enumerate(
        (
            (-2.38, 0.658),
            (-1.72, 0.14),
            (-1.578, 0.66),
            (-0.916, 0.658),
            (-0.256, 0.299),
        )
    ):
        width = (1.85, 3.4, 7.8)[m.lod]
        n = ceil((hi - lo) / width)
        for i in range(n):
            shift = (row % 2) * 0.46
            a = lo if not i else lo + (hi - lo) * (i + shift) / n
            b = hi if i == n - 1 else lo + (hi - lo) * (i + 1 + shift) / n
            mat = ("stone", "dark", "stone", "stone", "trim")[row]
            depth = 0.56 if row == 4 else 0.48 + m.rng.uniform(-0.02, 0.018)
            m.box(
                mat,
                (x + side * (depth / 2 - 0.036), (a + b) / 2, z + height / 2),
                (depth, b - a - 0.012, height),
                0,
            )


def _bank_fence(m, x, lo, hi):
    n = ceil((hi - lo) / 3.04)
    for i in range(n + 1):
        y = lo + (hi - lo) * i / n
        m.box("stone", (x, y, 0.426), (0.28, 0.27, 0.883), 0)
        m.box("trim", (x, y, 0.907), (0.35, 0.35, 0.12), 0)
        if i:
            gap = (hi - lo) / n
            for h in (0.365, 0.82):
                m.box("wood", (x, y - gap / 2, h), (0.108, gap - 0.22, 0.112), 0)


def _corridor(m, spec, x0, x1, edge, north):
    west, east = (
        spec["sample_block"]["bounds_m"][0][0],
        spec["sample_block"]["bounds_m"][1][0],
    )
    toe = north - spec["district"]["wall_thickness_parameter_m"] - 2.91
    for a, b in ((west, x0), (x1, east)):
        m.face(
            "paving",
            [(a, edge, -0.06), (b, edge, -0.06), (b, toe, 0), (a, toe, 0)],
        )
        m.face("paving", [(a, toe, 0), (b, toe, 0), (b, north, 0), (a, north, 0)])
    gx = spec["district"]["inner_gate_m"][0]
    m.box("paving", (gx, (edge + north) / 2, -0.043), (10, north - edge, 0.10), 0)
    for s in (-1, 1):
        m.box(
            "stone",
            (gx + 5.13 * s, (edge + north) / 2, 0.033),
            (0.26, north - edge, 0.21),
            0,
        )
        if not m.lod:
            for i in range(67):
                x = m.rng.uniform(west, east)
                if abs(x - gx) < 6.3 or x0 - 0.8 < x < x1 + 0.8:
                    continue
                y = toe + m.rng.uniform(0.61, 2.0)
                h = m.rng.uniform(0.092, 0.36)
                m.ball("stone", (x, y, -0.03), (h * 1.42, h, h * 0.89), 5, 3)
                for j in range(3):
                    k = m.rng.uniform(0.12, 0.42)
                    m.face(
                        "leaf",
                        [
                            (x + 0.094 * j, y - 0.08, -0.061),
                            (x + 0.094 * j + 0.053, y - 0.09, -0.061),
                            (x + 0.142 * j - 0.02, y - 0.13, k),
                        ],
                    )


def build_canal(m, spec):
    district = spec["district"]
    y_north = district["inner_gate_m"][1] + district["wall_thickness_parameter_m"] / 2
    (_, lo), (_, hi) = spec["sample_block"]["bounds_m"]
    cx, cy, _, half = bridge_profile(spec)
    x0, x1 = cx - half, cx + half
    _corridor(m, spec, x0, x1, hi, y_north)
    _water(m, x0, x1, lo, y_north)
    for x, side in ((x0, -1), (x1, 1)):
        _stonework(m, x, side, lo, y_north)
        for y0, y1 in ((lo + 0.32, cy - 3.38), (cy + 3.38, hi - 0.35)):
            if side < 0:
                a, b = district["canal"]["quay_y_m"]
                if y0 > cy:
                    _bank_fence(m, x, y0, a - 0.32)
                    _bank_fence(m, x, b + 0.31, y1)
                    continue
            _bank_fence(m, x, y0, y1)


def _stairs(m, x, lo, hi):
    tread = STAIRS_RUN / STAIRS_COUNT
    for i in range(STAIRS_COUNT):
        z = -(i + 1) * RISER
        height = z - WATER_Z + 0.08
        m.box(
            "stone",
            (x + tread * (i + 0.5), (lo + hi) / 2, z - height / 2),
            (tread - 0.005, hi - lo, height),
            0,
        )
        for y in (lo, hi):
            m.box(
                "trim",
                (x + tread * (i + 0.5), y, z + 0.094),
                (tread - 0.009, 0.15, 0.242),
                0,
            )
    for y in (lo, hi):
        m.beam(
            "wood", (x, y, 0.91), (x + STAIRS_RUN, y, WHARF_Z + 0.91), 0.106, 0.102, 0
        )
        for i in (0, 3, 6):
            m.box(
                "wood", (x + tread * i, y, 0.461 - i * RISER), (0.112, 0.114, 0.924), 0
            )


def _pontoon(m, x0, x1, a, b):
    count = ceil((b - a) / (0.254 if not m.lod else 0.81))
    for i in range(count):
        gap = (b - a) / count
        y = a + gap * (i + 0.5)
        m.box(
            "wood",
            ((x0 + x1) / 2, y, WHARF_Z - 0.061),
            (x1 - x0, gap - 0.009, 0.122),
            0,
        )
    m.box("wood", (x1 - 0.089, (a + b) / 2, WHARF_Z - 0.24), (0.172, b - a, 0.22), 0)


def _bollard(m, x, y, z):
    m.cyl("wood", (x, y, WATER_Z - 0.31), (x, y, z + 0.581), 0.151, 10, 0.139)
    for h, r in [(0.16, 0.164), (0.427, 0.157), (0.565, 0.16)]:
        m.cyl("iron", (x, y, z + h), (x, y, z + h + 0.044), r, 10)
    m.cyl("iron", (x - 0.284, y, z + 0.33), (x + 0.284, y, z + 0.33), 0.051, 8)
    if not m.lod:
        for h in (0.214, 0.246, 0.278):
            m.cyl("fabric", (x, y, z + h), (x, y, z + h + 0.03), 0.18, 12)


def build_wharf(m, spec):
    x, a, b, stairs = wharf(spec)
    (j, k), (u, v) = stairs
    for lo, hi in stairs:
        _stairs(m, x, lo, hi)
        _pontoon(m, x + STAIRS_RUN, x + WHARF_WIDTH, lo, hi)
    for lo, hi in ((a, j), (k, u), (v, b)):
        _bank_fence(m, x, lo + 0.15, hi - 0.15)
        _pontoon(m, x, x + WHARF_WIDTH, lo, hi)
    for u, v in moorings(spec):
        _bollard(m, u, v, WHARF_Z)
        if not m.lod:
            m.box(
                "wood",
                (x + WHARF_WIDTH / 2, v, WHARF_Z - 0.28),
                (WHARF_WIDTH + 0.12, 0.193, 0.26),
                0,
            )
            m.beam(
                "wood",
                (x + WHARF_WIDTH - 1.31, v, WHARF_Z - 0.185),
                (u, v, WATER_Z - 0.07),
                0.21,
                0.21,
                0,
            )
