"""核对两档报告的输入防护与实际输出。"""

import json

import pytest

from .report import publish


@pytest.fixture
def source(tmp_path):
    for mode in ("city", "walk"):
        data = dict(
            name=f"shiganshina-{mode}.blend",
            status="PASS",
            units="m",
            lift_m=6.746,
            closed_bottom_m=-3.22,
            raised_bottom_m=3.526,
            boats=[
                dict(id=f"B{i}", length_m=15, beam_m=4, draft_m=0.49, air_draft_m=1.94)
                for i in range(3)
            ],
            closed_rays=[dict(hits=9, samples=9) for i in range(5)],
            closed_passage=dict(hits=12, samples=12),
            open_passage=dict(hits=0, samples=12),
            sections=[
                dict(
                    section="石桥",
                    y_range_m=[1, 2],
                    centered_width_m=9.5,
                    freeboard_m=2.7,
                    vertical_margin_m=0.73,
                    depth_m=1.48,
                    keel_margin_m=0.96,
                )
            ],
        )
        (tmp_path / f"water-{mode}.json").write_text(json.dumps(data), encoding="utf8")
    return tmp_path


def test_both_reports(source):
    publish(source)
    output = (source / "water.md").read_text(encoding="utf8")
    assert output.count("45 / 45") == 2
    assert output.count("B2 | 15.000") == 2
    assert output.count("9.500 | 2.700") == 2


@pytest.mark.parametrize("case", ("leak", "blocked", "gap", "collision", "wrong"))
def test_reject_inconsistent(source, case):
    file = source / "water-walk.json"
    data = json.loads(file.read_bytes())
    if case == "leak":
        data["closed_rays"][0]["hits"] -= 1
    elif case == "blocked":
        data["open_passage"]["hits"] = 1
    elif case == "gap":
        data["sections"] *= 2
    elif case == "collision":
        data["sections"][0]["keel_margin_m"] = -0.05
    else:
        data["name"] = "shiganshina-city.blend"
    file.write_text(json.dumps(data), encoding="utf8")
    with pytest.raises(ValueError):
        publish(source)
    assert not (source / "water.md").exists()
