"""可选的本机 Chromium 复验，导出两张原比例 PNG 并检查断网交互。"""

import argparse
import json
from pathlib import Path

from playwright.sync_api import expect, sync_playwright

MAP_PIXELS = {"width": 2460, "height": 1446}
WINDOWS = ({"width": 1440, "height": 900}, {"width": 390, "height": 844})


def _check_width(page):
    extent = page.evaluate("document.documentElement.scrollWidth")
    assert extent <= page.viewport_size["width"], f"页面横向溢出 {extent}"


def _export(page, output, mode, plan):
    folder = output / "review"
    path = folder / f"{mode}.svg"
    page.set_viewport_size(MAP_PIXELS)
    page.goto(path.as_uri())
    expect(page.locator(".plot")).to_have_count(len(plan["lots"]))
    expect(page.locator(".yard")).to_have_count(len(plan["lots"]))
    expect(page.locator(".footprint")).to_have_count(len(plan["lots"]))
    expect(page.locator(".street")).to_have_count(len(plan["roads"]))
    for lot in (plan["lots"][0], plan["lots"][-1]):
        key = lot["building_id"]
        points = page.locator(f'[data-lot="{key}"] .footprint').get_attribute("points")
        actual = [tuple(map(float, xy.split(","))) for xy in points.split()]
        desired = [
            (round(x, 3), round(-y, 3)) for x, y in plan["outlines"][key]["body_m"]
        ]
        assert actual == desired, f"地块轮廓与投影不一致 {key}"
    page.screenshot(path=folder / f"{mode}.png")


def _map_controls(page, plans):
    for mode, plan in plans.items():
        page.locator(f'[data-mode="{mode}"]').click()
        expect(page.locator("#total")).to_have_text(str(len(plan["lots"])))
        expect(page.locator("#print")).to_have_attribute("href", f"review/{mode}.svg")
        page.locator("#building").fill("9999")
        page.locator("#building").press("Enter")
        expect(page.locator("#notice")).to_have_class("error")
        for key in ("H086", plan["lots"][-1]["building_id"]):
            page.locator("#building").fill(key[1:])
            page.locator("#building").press("Enter")
            expect(page.locator("#address")).to_have_text(key)
            expect(page.locator("#details")).to_contain_text("CELL_")
            active = page.locator(".selected")
            expect(active).to_have_attribute("data-lot", key)
            expect(active).to_be_in_viewport()
        page.locator("#reset").click()
        page.locator("#grid").check()
        expect(page.locator("#grid-caption")).to_be_visible()
        expect(page.locator("#cells")).to_have_attribute("href", f"{mode}/cells.json")
        page.locator("#grid").uncheck()
        page.locator("#open-segments").click()
        expect(page.locator("#segments-body tr")).to_have_count(len(plan["segments"]))
        page.locator("#segments-body button").last.click()
        expect(page.locator(".road-focus")).to_be_in_viewport()
        page.locator("#back").click()
        expect(page.locator(".road-focus")).to_have_count(0)
        _check_width(page)


def _photographs(page):
    page.locator('nav a[href="#model"]').click()
    for shot in ("street", "west", "overview"):
        page.locator(f'[data-shot="{shot}"]').click()
        for key in ("wide", "compact"):
            image = page.locator(f"#{key}")
            expect(image).to_have_attribute("src", f"{key}/{shot}.png")
            image.evaluate("image => image.decode()")
            assert image.evaluate("image=> image.naturalWidth") > 0
        for value in ("0", "1000", "500"):
            page.locator(f'[data-split="{value}"]').click()
            expect(page.locator("#split")).to_have_value(value)
    _check_width(page)


def _bridge(page, output):
    page.locator('nav a[href="#bridge"]').click()
    frames = _read(output / "bridge/results.json")["walk"]["frames"]
    for index, frame in enumerate(frames):
        if index:
            page.locator("#next").click()
        image = page.locator("#still")
        expect(image).to_have_attribute("src", "bridge/" + frame["file"])
        image.evaluate("image=>image.decode()")
    expect(page.locator("#next")).to_be_disabled()
    expect(page.locator("#timings tbody tr")).to_have_count(3)
    expect(page.locator("#launch tbody tr")).to_have_count(2)
    launch = _read(output / "bridge/launch_optimized.json")
    expect(page.locator("#launch tbody tr").last).to_contain_text(
        f"{launch['first']['median_ms']:.2f}"
    )
    expect(page.locator("#direct-note")).to_be_visible()
    expect(page.locator("#restored")).to_contain_text("一致")
    expect(page.locator("#ablation tbody tr")).to_have_count(3)
    page.locator("#play").click()
    expect(page.locator("#frame")).to_have_value("1")
    page.locator("#play").click()
    _check_width(page)


def _read(path):
    return json.loads(path.read_text(encoding="utf-8-sig"))


def _compare_cameras(output):
    for shot in ("overview", "west", "street"):
        first, second = (
            _read(output / mode / f"{shot}.json") for mode in ("compact", "wide")
        )
        for key in ("camera", "lens_mm", "matrix"):
            assert first[key] == second[key], f"同名机位存在差异 {shot}/{key}"
        assert not first["draft"] and not second["draft"], f"检测到预览图 {shot}"


def verify(output, maps_only):
    """从真实产物加载页面，核对移动端和桌面端，脚本错误或资源丢失即失败。"""
    plans = {key: _read(output / key / "plan.json") for key in ("compact", "wide")}
    errors = []
    with sync_playwright() as session:
        browser = session.chromium.launch(headless=True, args=["--disable-gpu"])
        page = browser.new_page(offline=True)
        page.on("pageerror", lambda error: errors.append(str(error)))
        page.on("requestfailed", lambda request: errors.append(request.url))
        for mode, plan in plans.items():
            _export(page, output, mode, plan)
        if not maps_only:
            _compare_cameras(output)
            for size in WINDOWS:
                page.set_viewport_size(size)
                page.goto((output / "index.html").as_uri())
                page.locator('nav a[href="#map"]').click()
                _map_controls(page, plans)
                _photographs(page)
                _bridge(page, output)
        browser.close()
    assert not errors, errors
    print("SVG + PNG" if maps_only else "SVG + PNG + file:// desktop & mobile")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--maps-only", action="store_true")
    args = parser.parse_args()
    verify(args.output.resolve(), args.maps_only)
