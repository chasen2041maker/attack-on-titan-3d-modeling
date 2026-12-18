"""绘制选址技术图。左栏投影沿用旧俯视镜头，右栏用局部平面米制。"""

from base64 import b64encode
from hashlib import sha256
import math
from pathlib import Path
import struct


def project(projection, position):
    """将城区坐标投影到旧图的像素坐标。只支持旧图的无滚转、朝北透视相机。"""
    x0, y0, z0 = projection["eye_m"]
    tx, ty, tz = projection["target_m"]
    if x0 != tx or ty <= y0:
        raise ValueError("旧俯视镜头方向不符")
    w, h = projection["resolution_px"]
    a, b = ty - y0, z0 - tz
    x, y, z = (v - s for v, s in zip(position, (x0, y0, z0), strict=True))
    depth = (a * y - b * z) / math.hypot(a, b)
    if depth <= 0:
        raise ValueError("投影点在相机背后")
    factor = w * projection["lens_mm"] / projection["sensor_width_mm"] / depth
    return w / 2 + x * factor, h / 2 - (b * y + a * z) * factor / math.hypot(a, b)


def _points(points):
    return " ".join(f"{x:.3f},{y:.3f}" for x, y in points)


def _overlay(block, references):
    (west, south), (east, north) = block["bounds_m"]
    corners = [(west, south), (west, north), (east, north), (east, south)]
    projection = block["plan_projection"]
    outline = _points(project(projection, (x, y, 0)) for x, y in corners)
    svg = [
        f'<path d="M0 0H3200V1800H0Z M{outline}Z" fill="#08201f" opacity=".42" fill-rule="evenodd"/>',
        f'<polygon points="{outline}" fill="none" stroke="#172626" stroke-width="18"/>',
        f'<polygon points="{outline}" fill="none" stroke="#ffdc76" stroke-width="10"/>',
    ]
    for camera in references:
        x, y = project(projection, camera["position_m"])
        if camera["frames"]:
            num = camera["frames"][0]
            tx, ty = (x - 260, y + 170) if num == 10 else (x + 290, y - 45)
            label = "街心树" if num == 10 else "石桥"
            svg.append(
                f'<path d="M{x} {y} L{tx} {ty}" stroke="#ffdc76" stroke-width="8"/>'
                f'<rect x="{tx - 144}" y="{ty - 53}" width="288" height="106" rx="10" fill="#ffdc76"/>'
                f'<text x="{tx}" y="{ty + 19}" text-anchor="middle" font-size="55" font-weight="700" fill="#132e2a">{num}　{label}</text>'
                f'<circle cx="{x}" cy="{y}" r="25" fill="#ffdc76" stroke="#112824" stroke-width="10"/>'
            )
        else:
            svg.append(
                f'<circle cx="{x}" cy="{y}" r="15" fill="#fff" stroke="#162b27" stroke-width="7"/>'
            )
    return "".join(svg)


def _map(data):
    block = data["sample_block"]
    (west, south), (east, north) = block["bounds_m"]

    def xy(p):
        return (p[0] - west) * 2.5, (north - p[1]) * 2.5

    def rect(x, y, w, h, color):
        return f'<rect x="{x}" y="{y}" width="{w}" height="{h}" fill="{color}"/>'

    canal = data["district"]["canal"]
    cx = xy([canal["center_x_m"], 0])[0]
    width = canal["width_m"] * 2.5
    bank = cx - width / 2
    svg = [rect(0, 0, 500, 500, "#e2dcca"), rect(bank, 0, width, 500, "#62958f")]
    for road in data["streets"]["roads"]:
        line = _points(xy(p) for p in road["points_m"])
        for offset, color in ((2, "#bfae90"), (0, "#fffaf0")):
            svg.append(
                f'<polyline points="{line}" stroke-width="{road["width_m"] * 2.5 + offset}" fill="none" stroke="{color}" stroke-linejoin="round"/>'
            )
    mx, my = xy(block["market"]["center_m"])
    mw, mh = [v * 2.5 for v in block["market"]["size_m"]]
    svg.append(rect(mx - mw / 2, my - mh / 2, mw, mh, "#e3b174"))
    start, end = canal["quay_y_m"]
    svg.append(rect(bank - 5, xy([0, end])[1], 14, (end - start) * 2.5, "#a06c42"))
    for i in range(1, 4):
        a = i * block["cell_size_m"] * 2.5
        svg.append(
            f'<path d="M{a} 0V500 M0 {a}H500" stroke="#416055" stroke-width="1" opacity=".46" stroke-dasharray="4 5"/>'
        )
    for shot in data["golden"]["golden"]:
        if shot["id"] == "G6":
            continue
        x, y = xy(shot["position_m"])
        tx, ty = xy(shot["target_m"])
        angle = math.degrees(math.atan2(ty - y, tx - x))
        svg.append(
            f'<g transform="translate({x} {y})"><path d="M10 -8L30 0L10 8Z" fill="#a5442c" transform="rotate({angle})"/>'
            f'<circle r="16" fill="#953c27" stroke="white" stroke-width="2"/><text text-anchor="middle" y="5" font-size="14" font-weight="bold" fill="white">{shot["id"]}</text></g>'
        )
    return "".join(svg)


def write_site(data, plan, output):
    """用原图字节和独立图层生成离线文档。原图摘要或尺寸变动时失败。"""
    block = data["sample_block"]
    projection = block["plan_projection"]
    raw = plan.read_bytes()
    if (
        sha256(raw).hexdigest() != projection["source_sha256"]
        or list(struct.unpack(">II", raw[16:24])) != projection["resolution_px"]
    ):
        raise ValueError("选址底图版本或尺寸不符")
    page = Path(__file__).with_name("site.html").read_text(encoding="utf8")
    page = page.replace("@@PLAN@@", b64encode(raw).decode("ascii"))
    page = page.replace("@@OUTLINE@@", _overlay(block, data["golden"]["references"]))
    page = page.replace("@@DETAIL@@", _map(data))
    output.write_text(page, encoding="utf8", newline="\n")
