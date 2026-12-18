"""东岸独立货栈。台阶沿用西码头的踏面宽、级高和水位。"""

from math import ceil
from aotgen.layout.waterfront_height import (
    STAIRS_COUNT,
    STAIRS_RUN,
    RISER,
    WHARF_Z,
    WATER_Z,
)
from avenue.streets.furnish import _drop

BANK = 144.54
EDGE = BANK - 6.1
SOUTH, NORTH = 63.0, 117.0
STAIRS = ((68.0, 71.0), (109.0, 112.0))
DECK = WHARF_Z


def _walk(m, start, end, right):
    # 木板下暗衬托住板缝。两列底梁在潮水线以上。
    x = (right + EDGE) / 2
    w = right - EDGE
    m.box("dark", (x, (start + end) / 2, DECK - 0.092), (w, end - start, 0.162), 0)
    pitch = 0.237 if not m.lod else 0.56
    n = ceil((end - start) / pitch)
    step = (end - start) / n
    for i in range(n):
        y = start + (i + 0.5) * step
        mat = m.rng.choices(["wood", "trim", "sign"], [9, 2, 1])[0]
        m.box(mat, (x, y, DECK - 0.052), (w - 0.005, step - 0.006, 0.104), 0.004)
        if not m.lod and i % 2 == 0:
            for at in [EDGE + 0.31, right - 0.225]:
                m.cyl("iron", (at, y, DECK - 0.006), (at, y, DECK + 0.003), 0.018, 6)
    for u in [EDGE + 0.135, right - 0.22]:
        m.box(
            "trim",
            (u, (start + end) / 2, DECK - 0.241),
            (0.25, end - start, 0.19),
            0.012,
        )


def _steps(m, a, b):
    pitch = STAIRS_RUN / STAIRS_COUNT
    for i in range(STAIRS_COUNT):
        x = BANK - (i + 0.5) * pitch
        top = -(i + 1) * RISER
        m.box("quay", (x, (a + b) * 0.5, top - 0.501), (pitch, b - a, 1.002), 0)
        for v in [a, b]:
            m.box("curb", (x, v, top + 0.066), (pitch - 0.006, 0.149, 0.153), 0.009)
    for v in [a, b]:
        for i in (0, 3, 6):
            x = BANK - i * pitch
            m.box("wood", (x, v, 0.459 - i * RISER), (0.118, 0.124, 1.071), 0.008)
            m.box("iron", (x, v, 0.892 - i * RISER), (0.127, 0.133, 0.086), 0.005)
        for h, r in ((0.466, 0.058), (0.928, 0.104)):
            m.beam("wood", (BANK, v, h), (BANK - STAIRS_RUN, v, DECK + h), r, r, 0.007)
    _walk(m, a, b, BANK - STAIRS_RUN)


def _edge(m, start, end):
    n = ceil((end - start) / 2.86)
    step = (end - start - 0.28) / n
    x = BANK + 0.044
    for i in range(n + 1):
        y = start + 0.14 + i * step
        m.box("quay", (x, y, 0.132), (0.322, 0.234, 0.421), 0.012)
        m.box("wood", (x, y, 0.632), (0.162, 0.161, 0.756), 0.012)
        m.box("iron", (x, y, 0.91), (0.179, 0.177, 0.091), 0.008)
        if i == 0:
            continue
        for z, w in [(0.387, 0.08), (0.895, 0.115)]:
            m.box("wood", (x, y - step * 0.5, z), (0.104, step - 0.14, w), 0.008)


def landing(m):
    lo = SOUTH
    for a, b in STAIRS:
        _walk(m, lo, a, BANK)
        _edge(m, lo, a)
        _steps(m, a, b)
        lo = b
    _walk(m, lo, NORTH, BANK)
    _edge(m, lo, NORTH)
    for y in (SOUTH + 0.062, NORTH - 0.062):
        for i in range(4):
            x = EDGE + 0.152 + i * 1.94
            m.box("trim", (x, y, DECK + 0.47), (0.122, 0.122, 1.04), 0.009)
        m.box("wood", ((BANK + EDGE) / 2, y, DECK + 0.918), (BANK - EDGE, 0.132, 0.114))
        m.box("wood", ((BANK + EDGE) / 2, y, DECK + 0.34), (BANK - EDGE, 0.095, 0.084))


def fenders(m):
    x = EDGE - 0.06
    for i in range(19):
        y = SOUTH + 0.41 + i * (NORTH - SOUTH - 0.82) / 18
        m.cyl("wood", (x, y, WATER_Z - 0.5), (x, y, DECK + 0.434), 0.19, 10, 0.168)
        m.cyl("iron", (x, y, DECK + 0.35), (x, y, DECK + 0.402), 0.176, 10)
        m.cyl(
            "iron", (x - 0.23, y, DECK + 0.276), (x + 0.263, y, DECK + 0.276), 0.038, 8
        )
        if not m.lod:
            for z in (0.088, 0.129, 0.17):
                m.cyl("sign", (x, y, DECK + z), (x, y, DECK + z + 0.038), 0.188, 14)
        if i % 3 == 0:
            m.box("dark", (x - 0.195, y, DECK - 0.398), (0.225, 0.27, 1.173), 0.031)
            for h in (-0.733, -0.033):
                m.box("iron", (x - 0.195, y, DECK + h), (0.231, 0.277, 0.062), 0.005)
    for y in (63.5, 65.1, 86.2, 96.1, 115.3):
        _drop(m, "reeds", EDGE - 0.415, y, WATER_Z - 0.12, 0.32 * y, "B")
