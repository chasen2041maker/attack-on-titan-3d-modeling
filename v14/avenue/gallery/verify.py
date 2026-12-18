"""离线核对本批次图集、机位平面、放大还原、步行视点和本地文件链接。"""

import argparse
import json
from pathlib import Path
from urllib.parse import quote, unquote, urlparse

from playwright.sync_api import expect, sync_playwright

WINDOWS = ((1440, 900), (390, 844))


def _width(page):
    size = page.viewport_size["width"]
    width = page.evaluate("document.documentElement.scrollWidth")
    assert width <= size, (size, width)


def _files(page, output):
    links = page.locator("a[href]").evaluate_all(
        "items => items.map(item =>item.getAttribute('href'))"
    )
    for link in links:
        if link.startswith("#"):
            continue
        assert not urlparse(link).scheme, link
        path = (output / unquote(link)).resolve(strict=True)
        assert path.is_relative_to(output) and path.is_file(), link
    if (output / "report.md").is_file():
        assert "report.md" in links


def _zoom(page, button):
    page.locator(button).click()
    surface = page.locator("dialog")
    expect(surface).to_be_visible()
    page.locator("#plus").click()
    expect(page.locator("#scale")).to_contain_text("150%")
    box = page.locator("#canvas").bounding_box()
    x, y = box["x"] + box["width"] / 2, box["y"] + box["height"] / 2
    page.mouse.move(x, y)
    page.mouse.down()
    page.mouse.move(x + 32, y)
    page.mouse.up()
    assert page.locator("#full").evaluate(
        "image=>image.style.transform.startsWith('translate(32px')"
    )
    page.locator("#scale").click()
    expect(page.locator("#scale")).to_contain_text("100%")
    page.mouse.move(x, y)
    page.mouse.wheel(0, -110)
    expect(page.locator("#scale")).to_contain_text("120%")
    page.locator("#canvas").dblclick()
    expect(page.locator("#scale")).to_contain_text("100%")
    page.keyboard.press("Escape")
    expect(surface).to_be_hidden()


def _check_photo(page, output, photo):
    relative = "shots/" + quote(photo.name)
    button = page.locator(f'#photos button:has(img[src="{relative}"])')
    button.click()
    expect(button).to_have_attribute("aria-pressed", "true")
    expect(page.locator("#main")).to_have_attribute("src", relative)
    expect(page.locator("#original")).to_have_attribute("href", relative)
    image = page.locator("#main").evaluate("img=>[img.naturalWidth,img.naturalHeight]")
    assert all(image)
    meta = photo.with_suffix(".json")
    if not meta.is_file():
        expect(page.locator("#metadata")).to_be_hidden()
        return
    data = json.loads(meta.read_text(encoding="utf-8-sig"))
    if data.get("width") and data.get("height"):
        assert image == [data["width"], data["height"]]
    source = "shots/" + quote(meta.name)
    expect(page.locator("#metadata")).to_have_attribute("href", source)
    assert (output / unquote(source)).is_file()
    assert page.locator("#preview").is_visible() == bool(data.get("preview"))
    if data.get("position_m"):
        x, y, _ = data["position_m"]
        pin = page.locator("#pin")
        visible = -57 < x < 57 and -213 < y < 213
        assert pin.is_visible() == visible
        if visible:
            projected = pin.evaluate(
                "pin=>{const offset=pin.transform.baseVal[0].matrix;return [offset.e,offset.f]}"
            )
            assert abs(projected[0] - x) < 0.001 and abs(projected[1] + y) < 0.001


def _photographs(page, output):
    photos = sorted((output / "shots").glob("*.png"))
    expect(page.locator("#photos button")).to_have_count(len(photos))
    if not photos:
        expect(page.locator("#empty")).to_be_visible()
        return
    if (output / "shots/Cannon.png").is_file():
        expect(page.locator("#main")).to_have_attribute("src", "shots/Cannon.png")
        expect(page.locator("#note")).to_contain_text("WallArtillery")
        if (output / "walk-frames/cannons.png").is_file():
            page.locator("#goto-cannon").click()
            expect(page.locator("#walk-img")).to_have_attribute(
                "src", "walk-frames/cannons.png"
            )
            page.locator('nav a[href="#gallery"]').click()
            expect(page.locator("#gallery")).to_be_visible()
    first = page.locator("#main").get_attribute("src")
    page.keyboard.press("ArrowLeft")
    last = page.locator("#main").get_attribute("src")
    assert (first != last) == (len(photos) > 1)
    page.keyboard.press("ArrowRight")
    expect(page.locator("#main")).to_have_attribute("src", first)
    page.locator("#parameters summary").click()
    for photo in photos:
        _check_photo(page, output, photo)
    for button in page.locator("[data-zone]:enabled").all():
        button.click()
        expect(button).to_have_attribute("aria-pressed", "true")
    map_box = page.locator("#detail").bounding_box()
    for name, fraction in (("north", 0.09), ("street", 0.5), ("south", 0.9)):
        button = page.locator(f'[data-zone="{name}"]')
        if button.is_enabled():
            page.locator("#detail").click(
                position={"x": map_box["width"] / 2, "y": map_box["height"] * fraction}
            )
            expect(button).to_have_attribute("aria-pressed", "true")
    _width(page)
    _zoom(page, "#open")


def _walk(page, output):
    page.locator('nav a[href="#walk"]').click()
    expect(page.locator("#walk")).to_be_visible()
    keys = ["inner", "avenue", "south", "return", "rose", "outer"]
    keys.extend(["cannons", "south_cannons"])
    while len(keys) > 6 and not (output / f"walk-frames/{keys[-1]}.png").is_file():
        keys.pop()
    if len(keys) > 6:
        expect(page.locator("#return-guide")).to_be_visible()
    expect(page.locator("#walk-views button")).to_have_count(len(keys))
    for i, key in enumerate(keys, 1):
        path = f"walk-frames/{key}.png"
        button = page.locator("#walk-views button").nth(i - 1)
        if not (output / path).is_file():
            expect(button).to_be_disabled()
            continue
        page.keyboard.press(str(i))
        expect(page.locator("#walk-img")).to_have_attribute("src", path)
        expect(button).to_have_attribute("aria-pressed", "true")
        button.click()
    if page.locator("#walk-open").is_visible():
        _zoom(page, "#walk-open")
    _width(page)
    page.locator('nav a[href="#gallery"]').click()
    expect(page.locator("#gallery")).to_be_visible()


def verify(output):
    """在现有输出目录内检查 file:// 页面，只读。任一断链或渲染数据不一致都会报错。"""
    errors = []
    with sync_playwright() as session:
        browser = session.chromium.launch(headless=True, args=["--disable-gpu"])
        page = browser.new_page(offline=True)
        page.on("pageerror", lambda event: errors.append(str(event)))
        page.on("requestfailed", lambda event: errors.append(event.url))
        for width, height in WINDOWS:
            page.set_viewport_size({"width": width, "height": height})
            page.goto((output / "index.html").as_uri())
            _width(page)
            _files(page, output)
            _photographs(page, output)
            _walk(page, output)
            print(f"file:// {width}x{height} offline OK")
        browser.close()
    assert not errors, errors


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--output", type=Path, required=True)
    verify(cli.parse_args().output.resolve())
