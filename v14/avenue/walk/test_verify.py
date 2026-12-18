"""散列一致性、两份场景独立检测与按键视角回归。"""

from pathlib import Path
import json
import pytest

from . import verify


def _dump(path, data):
    path.write_text(json.dumps(data), encoding="utf8")


@pytest.fixture
def review(tmp_path):
    folder = Path(tmp_path)
    controls = folder / "walk"
    controls.mkdir()
    screenshots = folder / "walk-frames"
    screenshots.mkdir()
    data = {}
    for key, file in (
        ("model_sha256", folder / "shiganshina-walk.blend"),
        ("navigation_sha256", controls / "avenue.json"),
        ("route_sha256", controls / "route.py"),
        ("controls_sha256", controls / "controls.py"),
    ):
        file.write_text(key, encoding="utf8")
        data[key] = verify._digest(file)
    data["status"] = "complete"
    events = {}
    shots = {}
    for i in range(8):
        name = f"view{i}"
        image = screenshots / (name + ".png")
        image.write_bytes(bytes([i]))
        events[name] = dict(eye_m=[1, 2, i])
        shots[name] = dict(sha256=verify._digest(image), eye_m=[1, 2, i])
    _dump(folder / "walk_input.json", dict(**data, events=events))
    _dump(
        folder / "walk_bench.json",
        dict(
            **data,
            smoke=False,
            views=shots,
            walk={
                k: dict(crossings=[0] * n)
                for k, n in [("outbound", 8), ("return", 8), ("turns", 6)]
            },
        ),
    )
    (folder / "shiganshina-avenue.blend").write_text("avenue", encoding="utf8")
    for kind in ["avenue", "walk"]:
        _dump(
            folder / f"walk_probe_{kind}.json",
            dict(
                model_sha256=verify._digest(folder / f"shiganshina-{kind}.blend"),
                navigation_sha256=data["navigation_sha256"],
                issues=[],
                horizontal=dict(issues=[]),
                counts=dict(center=3981),
            ),
        )
    return folder


def test_valid(review):
    hashes = verify.verify(review, review)
    assert hashes["controls_sha256"] == verify._digest(review / "walk/controls.py")


@pytest.mark.parametrize(
    "item",
    [
        "walk/controls.py",
        "walk/route.py",
        "walk/avenue.json",
        "shiganshina-avenue.blend",
        "shiganshina-walk.blend",
        "walk-frames/view7.png",
    ],
)
def test_stale(review, item):
    (review / item).write_bytes(b"changed")
    with pytest.raises(ValueError):
        verify.verify(review, review)
