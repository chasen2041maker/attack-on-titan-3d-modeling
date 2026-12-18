"""M1 正射量测图。读取透明底原图，原像素嵌入离线页面，输出同尺寸技术图。"""

import argparse
from base64 import b64encode
from pathlib import Path
import struct
from string import Template

_WIDTH = 1920
_HEIGHT = 1080
_ORTHO_WIDTH_M = 32
_CAMERA_Z_M = 7.76
_PPM = _WIDTH / _ORTHO_WIDTH_M
_STREET_Y = _HEIGHT / 2 + _CAMERA_Z_M * _PPM
_FLOORS = (0, 3.5, 6.5, 9.5)
_TOP_M = 15.915
_RIDGE_M = 15.154
_BAY_M = 2.4
_WIDTH_M = 7.5
_PERSON_M = 1.70


def _xy(x, z):
    return _WIDTH / 2 - x * _PPM, _STREET_Y - z * _PPM


def _height_marks():
    """楼层标线终止于山墙外沿，避开上层托木和落水管。"""
    out = []
    for i, z in enumerate((*_FLOORS, _TOP_M)):
        _, y = _xy(0, z)
        if z in _FLOORS[1:]:
            out.append(f'<path class="guide" d="M1230 {y:g}H1369"/>')
        else:
            out.append(f'<path class="line" d="M1410 {y + 6:g}l12 -12"/>')
        out.append(f'<path class="line" d="M1281 {y + 6:g}l12 -12"/>')
        if not i:
            continue
        prev = _FLOORS[i - 1]
        mid = _xy(0, (prev + z) / 2)[1]
        label = ("首层", "二层", "三层", "含烟囱")[i - 1]
        value = f"{z - prev:.2f}" if i < len(_FLOORS) else f"{z - prev:.3f}"
        out.append(
            f'<text x="1306" y="{mid - 8:g}" class="minor">{label}</text>'
            f'<text x="1306" y="{mid + 22:g}" class="measure">{value}</text>'
        )
    return "\n".join(out)


def _width_marks():
    half = _WIDTH_M / 2
    y = _STREET_Y + 31
    parts = []
    for sign in (-1, 1):
        x = _xy(sign * half, 0)[0]
        parts.append(f'<path class="line" d="M{x:g} {_STREET_Y:g}V1066"/>')
    for index in range(4):
        x = _xy((1.5 - index) * _BAY_M, 0)[0]
        parts.append(
            f'<path class="fine" d="M{x:g} {_STREET_Y:g}V{y + 4:g}"/>'
            f'<path class="line" d="M{x - 5:g} {y + 5:g}l10 -10"/>'
        )
        if index < 3:
            center = x + _BAY_M * _PPM / 2
            parts.append(
                f'<text x="{center:g}" y="{y - 6:g}" class="bay">{_BAY_M:.2f}</text>'
            )
    return "\n".join(parts)


def _page(png):
    if (
        len(png) < 33
        or not png.startswith(b"\x89PNG\r\n\x1a\n")
        or png[12:16] != b"IHDR"
    ):
        raise ValueError("scale.png 的文件头无效")
    width, height, _, mode = struct.unpack_from(">IIBB", png, 16)
    if (width, height) != (_WIDTH, _HEIGHT) or mode not in (4, 6):
        raise ValueError(
            f"要求 1920 × 1080 透明底 PNG，实测 {width} × {height}，颜色类型 {mode}"
        )
    template = Template(Path(__file__).with_name("scale_plate.html").read_text("utf-8"))
    return template.substitute(
        image=b64encode(png).decode("ascii"),
        street=f"{_STREET_Y:g}",
        crest=f"{_xy(0, _TOP_M)[1]:g}",
        ridge=f"{_xy(0, _RIDGE_M)[1]:g}",
        crest_text=f"{_TOP_M:.3f}",
        ridge_text=f"{_RIDGE_M:.3f}",
        person_x=f"{_xy(5.7, 0)[0]:g}",
        person_y=f"{_xy(0, _PERSON_M)[1]:g}",
        height_marks=_height_marks(),
        width_marks=_width_marks(),
    )


def create_plate(folder):
    """在目录内用 scale.png 生成自包含网页和 PNG，返回路径。输入或浏览器错误直接抛出。"""
    from playwright.sync_api import sync_playwright

    folder = Path(folder).resolve(strict=True)
    content = _page((folder / "scale.png").read_bytes())
    html = folder / "scale_plate.html"
    output = folder / "scale_plate.png"
    html.write_text(content, encoding="utf-8", newline="\n")
    with sync_playwright() as pw:
        browser = pw.chromium.launch(headless=True)
        try:
            page = browser.new_page(
                viewport={"width": _WIDTH, "height": _HEIGHT},
                device_scale_factor=1,
                offline=True,
            )
            page.goto(html.as_uri(), wait_until="load")
            page.evaluate("document.fonts.ready")
            page.locator("img").evaluate("img => img.decode()")
            page.screenshot(path=str(output))
        finally:
            browser.close()
    return html, output


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", required=True, type=Path)
    for path in create_plate(parser.parse_args().out):
        print(path)
