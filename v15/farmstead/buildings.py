"""石砌勒脚、挑檐木构农舍与带吊钩的谷仓。"""

from math import pi
from .joinery import SIDES, TIMBER, INFILL, turn, door, window
from .roofs import gable, chimney


def _base(m, w, d, variant, barn):
    h = 1.213 if barn else 0.753
    m.box(
        "quay",
        (0, 0, (h - 0.393) / 2),
        (2 * w - 0.004, 2 * d - 0.004, h + 0.393),
        0.013,
    )
    for k in range(4):
        x, y = (w, d) if k % 2 == 0 else (d, w)
        with turn(m, k * pi / 2):
            opening = 0 if k % 2 == 0 else 2.8 * (variant - 1)
            gap = (1.89 if k % 2 == 0 else 0.59) if barn else 0.59
            sides = (
                [(-x - 0.033, opening - gap), (opening + gap, x + 0.033)]
                if k % 2 == 0 or barn
                else [(-x - 0.033, x + 0.033)]
            )
            for a, b in sides:
                m.box(
                    "quay",
                    ((a + b) / 2, -y - 0.022, (h - 0.27) / 2),
                    (b - a, 0.104, h + 0.27),
                    0.011,
                )
                m.box(
                    "stone",
                    ((a + b) / 2, -y - 0.046, h - 0.046),
                    (b - a + 0.061, 0.147, 0.133),
                    0.013,
                )
            if m.lod:
                continue
            rows = 3 if barn else 2
            pitch = (h - 0.103) / rows
            for j in range(rows):
                count = round(2 * x / 0.743) + (j + variant) % 2
                for i in range(count):
                    xx = x * (2 * (i + 0.5) / count - 1)
                    if len(sides) > 1 and abs(xx - opening) < gap + x / count:
                        continue
                    key = m.rng.choice(("stone", "stone", "curb", "quay"))
                    m.box(
                        key,
                        (xx, -y - 0.08, pitch * (j + 0.5)),
                        (2 * x / count - 0.012, 0.061, pitch - 0.013),
                        0.008,
                    )


def _gable_end(m, w, d, h, rise, variant, barn):
    key = "wood" if barn else INFILL[variant]
    m.panel(key, [(-w, h - 0.047), (w, h - 0.047), (0, h + rise)], -d, d)
    for i in (0, 1):
        with turn(m, i * pi):
            m.box(
                TIMBER[variant],
                (0, -d - 0.079, h),
                (2 * w + 0.251, 0.212, 0.255),
                0.013,
            )
            for sign in SIDES:
                m.beam(
                    "trim",
                    (sign * w, -d - 0.072, h - 0.028),
                    (0, -d - 0.072, h + rise - 0.029),
                    0.183,
                    0.198,
                    0.012,
                )
            if m.lod == 2:
                continue
            y = -d - 0.08
            m.box("trim", (0, y, h + 0.6 * rise), (w * 0.86, 0.157, 0.169), 0.012)
            m.box("trim", (0, y, h + 0.793 * rise), (0.166, 0.183, rise * 0.394), 0.009)
            for sign in SIDES:
                xx = sign * w * 0.301
                m.box(
                    "trim", (xx, y, h + 0.335 * rise), (0.165, 0.165, rise * 0.69), 0.01
                )
                m.beam(
                    "trim",
                    (sign * 0.793 * w, y, h + 0.09),
                    (xx, y, h + 0.43 * rise),
                    0.147,
                    0.151,
                    0.008,
                )
            if barn:
                _loft(m, d, h, variant)
            else:
                window(m, 0, -d, h + 0.551, variant, True)


def _loft(m, d, h, variant):
    y = -d - 0.155
    m.box("dark", (0, y, h + 1.276), (2.014, 0.116, 2.167), 0.018)
    n = 8 if not m.lod else 2
    for i in range(n):
        x = 1.86 * ((i + 0.5) / n - 0.5)
        m.box(
            "wood", (x, y - 0.078, h + 1.267), (1.86 / n - 0.009, 0.079, 2.067), 0.005
        )
    for sign in SIDES:
        m.beam(
            "trim",
            (0.066 * sign, y - 0.134, h + 0.368),
            (0.87 * sign, y - 0.134, h + 2.164),
            0.097,
            0.061,
        )
        m.box("trim", (0, y - 0.134, h + 1.268 + sign * 0.934), (1.87, 0.084, 0.136))
    m.box("trim", (0, y - 0.172, h + 2.673), (0.188, 0.881, 0.167), 0.007)
    if not m.lod:
        m.cyl(
            "iron",
            (-0.049, y - 0.514, h + 2.536),
            (0.049, y - 0.514, h + 2.536),
            0.109,
            12,
        )
        m.cyl("wood", (0, y - 0.611, h + 2.55), (0, y - 0.611, h + 1.219), 0.017, 6)
        m.beam(
            "iron",
            (0, y - 0.611, h + 1.218),
            (0.078, y - 0.611, h + 1.172),
            0.032,
            0.034,
        )
        m.beam(
            "iron",
            (0.078, y - 0.611, h + 1.172),
            (0.121, y - 0.611, h + 1.246),
            0.033,
            0.033,
        )


def _stable(m, w, d, h, variant):
    m.box("trim", (0, 0, (h + 1.13) / 2), (2 * w, 2 * d, h - 1.13), 0.009)
    for k in range(4):
        x, y = (w, d) if k % 2 == 0 else (d, w)
        with turn(m, k * pi / 2):
            _planks(m, x, y, h, variant)
            if k % 2 == 0:
                door(
                    m,
                    0,
                    -y - 0.04,
                    0.039,
                    variant,
                    width=3.747,
                    height=4.021,
                    wide=True,
                )
                for s in SIDES:
                    window(m, s * 3.411, -y - 0.055, 1.84, variant, False, True)
            else:
                for j in range(-2, 3):
                    xx = (2 * x / 5) * j
                    if j == (variant - 1) * 2:
                        door(m, xx, -y - 0.041, 0.041, variant)
                    else:
                        window(
                            m,
                            xx,
                            -y - 0.043,
                            1.741 + (j % 2) * 0.093,
                            variant,
                            False,
                            True,
                        )
                    if m.lod < 2:
                        m.beam(
                            "trim",
                            (xx - 1.337, -y - 0.091, h - 1.042),
                            (xx - 0.424, -y - 0.091, h - 0.045),
                            0.146,
                            0.133,
                        )
            m.box("trim", (0, -y - 0.093, h - 0.197), (2 * x, 0.156, 0.181), 0.012)


def _planks(m, x, y, h, variant):
    if m.lod == 2:
        return
    n = round(2 * x / 0.286) if not m.lod else 5
    for i in range(n):
        xx = (2 * x / n) * (i + 0.5) - x
        mat = "wood" if (i + variant) % 9 or m.lod else "sign"
        m.box(
            mat,
            (xx, -y - 0.016, (1.219 + h) / 2),
            (2 * x / n - 0.012, 0.067, h - 1.219),
            0.005,
        )
    count = 5 if x > y else 2
    for i in range(count + 1):
        xx = x * (2 * i / count - 1)
        if not xx:
            continue
        m.box("trim", (xx, -y - 0.08, (h + 0.656) / 2), (0.193, 0.17, h - 0.656), 0.013)


def _half_timber(m, x, y, bottom, height, upper, variant, front, entrance):
    mat = TIMBER[variant]
    z = bottom + height
    m.box("trim", (0, -y - 0.056, z - 0.09), (2 * x + 0.146, 0.177, 0.205), 0.012)
    if upper:
        m.box(
            "wood",
            (0, -y - 0.049, bottom + 0.134),
            (2 * x + 0.132, 0.154, 0.164),
            0.008,
        )
    count = 3 if front else 4
    if m.lod < 2:
        for j in range(count + 1):
            xx = (2 * j / count - 1) * x
            xx2 = xx + (0.026 if j % 2 else -0.021)
            m.beam(
                mat,
                (xx, -y - 0.067, bottom + 0.047),
                (xx2, -y - 0.067, z - 0.167),
                0.161,
                0.142,
                0.012,
            )
        for s in SIDES:
            xx = s * x
            m.beam(
                mat,
                (xx, -y - 0.054, bottom + 0.159),
                (xx - s * 0.693, -y - 0.054, bottom + 0.804),
                0.127,
                0.143,
            )
    for j in range(count):
        xx = (2 * (j + 0.5) / count - 1) * x
        if entrance and j == 1:
            door(m, xx, -y - 0.028, 0.145, variant)
            m.box("stone", (xx, -y - 0.16, 0.059), (1.54, 0.273, 0.168), 0.014)
        elif (j + variant) % 3 == 0 or front or upper:
            window(
                m,
                xx,
                -y - 0.003,
                bottom + 0.854,
                variant,
                upper or (variant + j) % 2 == 0,
            )


def _home(m, w, d, eave, variant):
    m.box(INFILL[variant], (0, 0, 2.021), (2 * w, 2 * d, 2.777), 0.019)
    m.box(
        INFILL[(variant + 1) % 3],
        (0, 0, (eave + 3.36) / 2),
        (2 * w + 0.476, 2 * d + 0.476, eave - 3.36),
        0.019,
    )
    for k in range(4):
        x, y = (w, d) if k % 2 == 0 else (d, w)
        with turn(m, k * pi / 2):
            _half_timber(m, x, y, 0, 3.4, False, variant, k % 2 == 0, k in (0, 2))
            _half_timber(
                m,
                x + 0.238,
                y + 0.238,
                3.4,
                eave - 3.4,
                True,
                variant,
                k % 2 == 0,
                False,
            )
            if m.lod < 2:
                for i in range(round(2 * x / 0.697)):
                    xx = 0.697 * i - x + 0.334
                    m.box("trim", (xx, -y - 0.127, 3.269), (0.149, 0.466, 0.188), 0.008)
                    m.beam(
                        "wood",
                        (xx, -y - 0.049, 2.861),
                        (xx, -y - 0.316, 3.209),
                        0.092,
                        0.118,
                        0.007,
                    )


def residence(m, variant, barn):
    """建立农舍或谷仓。基脚延入地面，正立面朝南，宽度变化不拉伸门窗。"""
    w, d = (5.0, 7.0) if barn else (4.0, 5.0)
    rise = (5.521, 5.231, 5.612)[variant] if barn else (4.615, 4.397, 4.866)[variant]
    eave = (5.35, 5.51, 5.18)[variant] if barn else (6.3, 6.429, 6.493)[variant]
    _base(m, w, d, variant, barn)
    if barn:
        _stable(m, w, d, eave, variant)
    else:
        _home(m, w, d, eave, variant)
        w += 0.238
        d += 0.238
        chimney(m, variant, eave + rise, rise / w)
    _gable_end(m, w, d, eave, rise, variant, barn)
    gable(m, w, d, eave, rise, variant, barn)
