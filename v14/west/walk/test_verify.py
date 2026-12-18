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
        ("navigation_sha256", controls / "west.json"),
        ("guide_sha256", controls / "guide.py"),
        ("route_sha256", controls / "route.py"),
        ("controls_sha256", controls / "controls.py"),
    ):
        file.write_text(
            json.dumps({"path": [[0, -170], [0, -137], [0, -170]]})
            if key == "navigation_sha256"
            else key,
            encoding="utf8",
        )
        data[key] = verify._digest(file)
    data["status"] = "complete"
    events = {key: {} for key in ("tour", "tour_stop", "tour_override", "tour_jump")}
    turns = [(-3, 2), (-2, 3), (-3, 2), (-2, 2), (-3, 3), (-2, 2), (-3, 2)]
    shots = {}
    for i, name in enumerate(
        ("south", "haul", "wheel", "dye", "yard", "homes", "inner")
    ):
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
            route_m=[[0, -170], [0, -137], [0, -170]],
            views=shots,
            walk={
                k: dict(
                    crossings=[
                        dict(from_cell=a, to_cell=b) for a, b in zip(turns, turns[1:])
                    ]
                    if k == "turns"
                    else [0] * n
                )
                for k, n in [("outbound", 32), ("return", 32), ("turns", 6)]
            },
        ),
    )
    (folder / "shiganshina-west.blend").write_text("west", encoding="utf8")
    for kind in ["west", "walk"]:
        _dump(
            folder / f"walk_probe_{kind}.json",
            dict(
                model_sha256=verify._digest(folder / f"shiganshina-{kind}.blend"),
                navigation_sha256=data["navigation_sha256"],
                route_sha256=data["route_sha256"],
                crossings=dict(
                    walls=[{}] * 17, views=shots, corner=[{}] * 40, issues=[]
                ),
                issues=[],
                horizontal=dict(issues=[]),
                counts=dict(center=13675),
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
        "walk/west.json",
        "shiganshina-west.blend",
        "shiganshina-walk.blend",
        "walk-frames/inner.png",
    ],
)
def test_stale(review, item):
    (review / item).write_bytes(b"changed")
    with pytest.raises(ValueError):
        verify.verify(review, review)


@pytest.mark.parametrize("sample", ("walls", "corner", "issues"))
def test_bad_crossing(review, sample):
    report = review / "walk_probe_west.json"
    data = json.loads(report.read_text(encoding="utf8"))
    if sample == "issues":
        data["crossings"][sample].append({"name": "wall"})
    else:
        data["crossings"][sample].pop()
    _dump(report, data)
    with pytest.raises(ValueError):
        verify.verify(review, review)


@pytest.mark.parametrize(
    "fault",
    (
        "missed_corner",
        "missing_cells",
        "tour_path",
        "missing_frames",
        "missing_tour",
        "smoke",
    ),
)
def test_broken_walkthrough(review, fault):
    target = review / (
        "walk_input.json" if fault == "missing_tour" else "walk_bench.json"
    )
    report = json.loads(target.read_text(encoding="utf8"))
    if fault == "missed_corner":
        report["walk"]["turns"]["crossings"][0]["from_cell"] = [-2, 2]
    if fault == "missing_cells":
        report["walk"]["turns"]["crossings"][0]["to_cell"] = [-2, 2]
    if fault == "tour_path":
        report["route_m"].pop()
    if fault == "missing_frames":
        report["walk"]["outbound"]["crossings"].pop()
    if fault == "missing_tour":
        report["events"].pop("tour_override")
    if fault == "smoke":
        report["smoke"] = True
    _dump(target, report)
    with pytest.raises(ValueError):
        verify.verify(review, review)
