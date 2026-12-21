"""离线读取成品，检查全部机位和两种水闸操作，保留对照截图。"""

from pathlib import Path
import sys
from playwright.sync_api import sync_playwright


def ready(tab):
    tab.locator("#loading").wait_for(state="hidden")
    assert tab.locator("#error").is_hidden()
    assert tab.eval_on_selector_all(
        "#stage img", "imgs=>imgs.every(p=>p.naturalWidth>0 && p.complete)"
    )


def inspect(tab, root, scratch, width):
    errors = []
    tab.on("pageerror", lambda e: errors.append(str(e)))
    tab.goto((root / "index.html").as_uri())
    ready(tab)
    names = tab.locator("#list button")
    assert names.count() == 14
    tab.locator("#slider").focus()
    tab.keyboard.press("ArrowRight")
    assert tab.locator("#slider").input_value() == "46"
    if width > 1200:
        tab.screenshot(path=str(scratch / "album.png"))
    for j in range(names.count()):
        names.nth(j).click()
        ready(tab)
        assert tab.locator("#number").inner_text() == f"{j + 1:02}"
        if j in (3, 4):
            tab.locator("#open").click()
            ready(tab)
            assert tab.locator("#after").get_attribute("src").endswith("Open.png")
            tab.locator("#both").click()
            ready(tab)
            assert tab.locator("#before").get_attribute("src").startswith("frames/")
            tab.locator("#closed").click()
            ready(tab)
        assert tab.evaluate("document.documentElement.scrollWidth<=window.innerWidth")
    tab.locator("#prev").click()
    ready(tab)
    assert tab.locator("#number").inner_text() == "13"
    tab.locator("#next").click()
    ready(tab)
    tab.locator("#whole").click()
    assert not tab.locator("#before").is_visible()
    tab.locator("#twice").click()
    assert tab.locator("#before").is_visible()
    tab.locator("#compare").click()
    assert tab.locator("#slider").is_visible()
    assert not errors, errors
    tab.goto((root / "pairs.html").as_uri())
    tab.eval_on_selector_all(
        "img",
        "imgs=>Promise.all(imgs.map(im=>{im.loading='eager';return im.decode()}))",
    )
    assert tab.locator("img").count() == 28
    if width > 1200:
        for name in ("Basin", "LongRoad", "G1", "Bird", "G2", "Highland"):
            tab.locator("#" + name).screenshot(path=str(scratch / (name + ".png")))
    assert not errors, errors
    print("OFFLINE_UI", width, "14/14", flush=True)


def verify(root, scratch):
    scratch.mkdir(exist_ok=True, parents=True)
    with sync_playwright() as api:
        app = api.chromium.launch(headless=True, args=["--disable-gpu"])
        for w, h in ((1500, 990), (950, 864), (390, 844), (320, 660)):
            tab = app.new_page(viewport=dict(width=w, height=h), offline=True)
            tab.set_default_timeout(16000)
            inspect(tab, root, scratch, w)
            tab.close()
        app.close()


if __name__ == "__main__":
    verify(*map(Path, sys.argv[1:]))
