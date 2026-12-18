"""据米制地块轮廓、街网与原有门桥生成上北下南的等比例总平面图。"""

from html import escape
from math import cos, radians, sin, sqrt

MAP_FRAME = "-410 -237 820 482"
LABELS = {"compact": "紧凑", "wide": "宽松"}
CORE_END = 120
INK = """
.atlas{--paper:#f5f1e7;--soil:#e4decf;--ink:#273a39;--muted:#6f7c75;
--core:#ae573e;--new:#476662;--yard:#d8c497;--river:#81b3c1;--wall:#425450;
--line:#b8b2a4;--canvas:#f9f7f0;--focus:#ed6425;--commons:#bbc7aa}
.atlas text{font:600 11px 'Microsoft YaHei',sans-serif;fill:var(--ink);
text-anchor:middle;paint-order:stroke;stroke:var(--paper);stroke-width:3;stroke-linejoin:round}
.atlas .minor{font:9px Georgia,'Microsoft YaHei',serif}
.atlas .ground{fill:var(--soil)}.atlas .paper{fill:var(--paper)}
.atlas .water{fill:var(--river)}.atlas .street{stroke:var(--canvas);fill:none;stroke-linejoin:round}
.atlas .yard{fill:var(--yard);stroke:var(--muted);stroke-width:.25}
.atlas .footprint{fill:var(--new);stroke:var(--paper);stroke-width:.5}
.atlas .base .footprint{fill:var(--core)}
.atlas .wall{stroke:var(--wall);fill:none}
.atlas .sample{fill:none;stroke:var(--core);stroke-dasharray:3 2;stroke-width:.9}
.atlas .reserve{fill:var(--commons)}
.atlas .dark{fill:var(--ink)}.atlas .gate{fill:var(--canvas);stroke:var(--ink);stroke-width:1.7}
.atlas .map-tag{pointer-events:none}
.atlas .symbol{fill:var(--core)}
.atlas .lot-name{display:none;pointer-events:none;fill:var(--canvas);stroke:none;
font:bold 1.5px "Segoe UI",sans-serif;dominant-baseline:central}
"""


def xy(points):
    """把世界 XY 点列转成 SVG 坐标，保留毫米精度。"""
    return " ".join(f"{x:.3f},{-y:.3f}" for x, y, *_ in points)


def _parcel(lot, outlines):
    code = escape(lot["building_id"], quote=True)
    group = "base" if int(code[1:]) <= CORE_END else "expansion"
    x, y = [sum(coords) / 4 for coords in zip(*outlines["body_m"])]
    return (
        f'<g class="plot {group}" data-lot="{code}">'
        f'<polygon class="yard" points="{xy(outlines["yard_m"])}"/>'
        f'<polygon class="footprint" points="{xy(outlines["body_m"])}"/>'
        f'<text class="lot-name" x="{x:.3f}" y="{-y:.3f}">{code}</text></g>'
    )


def _road_sections(plan):
    pieces = []
    for road in plan["roads"]:
        width = float(road["width_m"])
        pieces.append(
            f'<polyline class="street" stroke-width="{width}" points="{xy(road["points_m"])}"/>'
        )
    return "".join(pieces)


def _outer_wall(radius, north, south, width, main_radius):
    # 主墙按世界半径精确弯曲，外弧与主墙相接处用短线延长，门口留空。
    right = [
        (x, north + main_radius - sqrt(main_radius**2 - x**2))
        for x in range(6, int(radius) + 1, 3)
    ]
    cutoff = north + main_radius - sqrt(main_radius**2 - radius**2)
    right.append((radius, cutoff))
    gate = sqrt(radius**2 - 6**2) - north
    edge = f"M{xy(right)}V{-north}A{radius} {radius} 0 0 1 6 {gate}"
    edge = f'<path d="{edge}"/><path transform="scale(-1 1)" d="{edge}"/>'
    line = []
    for stroke, w in [
        ("var(--wall)", width),
        ("var(--paper)", width - 3),
        ("var(--line)", width - 6),
    ]:
        line.append(
            f'<g fill="none" stroke="{stroke}" stroke-width="{w}" stroke-linejoin="round">{edge}</g>'
        )
    line.append('<g class="wall" stroke-width=".55" opacity=".55">')
    for i in range(1, 100):
        if i == 50:
            continue
        angle = radians(180 * i / 100)
        x, y = radius * cos(angle), radius * sin(angle) - north
        line.append(
            f'<path d="M-6 0h12" transform="translate({x:.3f} {y:.3f}) rotate({1.8 * i:.3f})"/>'
        )
    for x in range(-360, 361, 12):
        if x:
            y = -(north + main_radius - sqrt(main_radius**2 - x**2))
            line.append(f'<path d="M{x} {y - 6:.3f}v12"/>')
    line.append("</g>")
    for gate_y in (-north, -south):
        line.append(
            f'<g class="gate" transform="translate(0 {gate_y})"><path d="M-14 -10h8v20h-8zM6 -10h8v20h-8z"/></g>'
        )
    return "".join(line)


def _legend(mode, count):
    return (
        '<g class="map-tag map-key">'
        f'<text x="-321" y="-212">希干希纳区　{LABELS[mode]} · {count} 栋</text>'
        '<g transform="translate(-388 201)">'
        '<text class="minor" x="31" y="7">原有建筑</text><rect class="symbol" width="8" height="8"/>'
        '<text class="minor" x="96" y="7">新增建筑</text><rect fill="var(--new)" x="65" width="8" height="8"/>'
        '<text class="minor" x="151" y="7">后院</text><rect fill="var(--yard)" x="130" width="8" height="8"/>'
        '<text class="minor" x="196" y="7">运河</text><rect class="water" x="175" width="8" height="8"/>'
        '<text class="minor" x="251" y="7">预留地</text><rect class="reserve" x="225" width="8" height="8"/></g>'
        '<g transform="translate(340 131)">'
        '<path class="dark" d="M0 -18L7 10 0 5 -7 10z"/><path class="paper" d="M0 -13V4L5 8z"/>'
        '<text y="-24">N</text></g>'
        '<path class="dark" d="M287 209h50v4h-50z"/>'
        '<path class="wall" stroke-width=".8" d="M287 209h100v4h-100z"/>'
        '<text x="287" y="204" class="minor">0</text><text x="337" y="204" class="minor">50</text>'
        '<text x="387" y="204" class="minor">100 m</text></g>'
    )


def _landmarks(district, sample):
    (left, bottom), (right, top) = sample["bounds_m"]
    canal = district["canal"]
    x, width = canal["center_x_m"], canal["width_m"]
    low, high = canal["quay_y_m"]
    bridge = sample["bridge"]["center_m"][1]
    mx, my = sample["market"]["center_m"]
    return (
        '<g class="map-tag">'
        f'<rect class="sample" x="{left}" y="{-top}" width="{right - left}" height="{top - bottom}"/>'
        f'<path fill="var(--yard)" stroke="var(--ink)" stroke-width="1" d="M{x - width / 2} {-bridge - 3}h{width}v6h{-width}z"/>'
        f'<path fill="var(--new)" d="M{x - width / 2} {-high}h3v{high - low}h-3z"/>'
        f'<text x="{mx}" y="{5 - my}" class="minor">市集</text>'
        f'<text x="{x}" y="{3 - (low + high) / 2}" class="minor">码头</text>'
        f'<text x="{x}" y="{-bridge + 14}" class="minor">石桥</text>'
        '<text x="0" y="-211">内门</text><text x="0" y="224">外门</text></g>'
    )


def draw(plan, district, sample, world):
    """以两份密度方案的实际轮廓出图，图幅固定以供同位置切换。"""
    radius = district["district_arc"]["span_m"] / 2
    north, south = district["inner_gate_m"][1], district["outer_gate_m"][1]
    canal = district["canal"]
    x, width = canal["center_x_m"], canal["width_m"]
    mode = plan["mode"]
    commons = "".join(
        f'<polygon class="reserve" points="{xy(points)}"/>'
        for points in plan["commons"].values()
    )
    base = f"M{-radius} {-north} H{radius} a{radius} {radius} 0 0 1 {-2 * radius} 0Z"
    lots = "".join(
        _parcel(lot, plan["outlines"][lot["building_id"]]) for lot in plan["lots"]
    )
    main_radius = world["wall_radius_real_km"]["maria"] * world["distance_scale"] * 1000
    wall = _outer_wall(
        radius, north, south, district["wall_thickness_parameter_m"], main_radius
    )
    grid = sample["cell_size_m"]
    x0, y0 = sample["bounds_m"][0]
    return (
        f'<svg class="atlas" viewBox="{MAP_FRAME}" xmlns="http://www.w3.org/2000/svg" '
        f'role="img" aria-label="希干希纳{LABELS[mode]}方案 · {len(plan["lots"])} 栋">'
        f'<style>{INK}</style><defs><clipPath id="outline-{mode}"><path d="{base}"/></clipPath>'
        f'<pattern id="grid-{mode}" x="{x0}" y="{-y0}" width="{grid}" height="{grid}" patternUnits="userSpaceOnUse">'
        f'<path d="M{grid} 0H0V{grid}" class="wall" stroke-width=".7"/></pattern></defs>'
        '<rect x="-1200" y="-800" width="2400" height="1600" class="paper"/>'
        f'<path d="{base}" class="ground"/>'
        f'<g clip-path="url(#outline-{mode})">'
        f'<rect class="water" x="{x - width / 2}" y="{-north}" width="{width}" height="{radius}"/>'
        f"{commons}{_road_sections(plan)}{lots}"
        f'<path class="mesh map-tag" d="{base}" fill="url(#grid-{mode})" opacity=".6" visibility="hidden"/></g>'
        f"{wall}{_landmarks(district, sample)}{_legend(mode, len(plan['lots']))}</svg>"
    )
