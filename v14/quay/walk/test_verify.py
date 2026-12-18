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
        ("navigation_sha256", controls / "quay.json"),
        ("guide_sha256", controls / "guide.py"),
        ("route_sha256", controls / "route.py"),
        ("controls_sha256", controls / "controls.py"),
    ):
        file.write_text(key, encoding="utf8")
        data[key] = verify._digest(file)
    data["status"] = "complete"
    events = {key: {} for key in ("tour", "tour_stop", "tour_override", "tour_jump")}
    shots = {}
    for i in range(7):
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
                for k, n in [("outbound", 10), ("return", 10), ("turns", 6)]
            },
        ),
    )
    (folder / "shiganshina-quay.blend").write_text("quay", encoding="utf8")
    for kind in ["quay", "walk"]:
        _dump(
            folder / f"walk_probe_{kind}.json",
            dict(
                model_sha256=verify._digest(folder / f"shiganshina-{kind}.blend"),
                navigation_sha256=data["navigation_sha256"],
                route_sha256=data["route_sha256"],
                crossings=dict(rails=[{}] * 6, stairs=[{}] * 24, issues=[]),
                issues=[],
                horizontal=dict(issues=[]),
                counts=dict(center=4030),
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
        "walk/guide.py",
        "walk/route.py",
        "walk/quay.json",
        "shiganshina-quay.blend",
        "shiganshina-walk.blend",
        "walk-frames/view6.png",
    ],
)
def test_stale(review, item):
    (review / item).write_bytes(b"changed")
    with pytest.raises(ValueError):
        verify.verify(review, review)


@pytest.mark.parametrize("sample", ("rails", "stairs", "issues"))
def test_bad_crossing(review, sample):
    report = review / "walk_probe_quay.json"
    data = json.loads(report.read_text(encoding="utf8"))
    if sample == "issues":
        data["crossings"][sample].append({"name": "bridge"})
    else:
        data["crossings"][sample].pop()
    _dump(report, data)
    with pytest.raises(ValueError):
        verify.verify(review, review)
