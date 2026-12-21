"""同机位比较和城外用地边界回归。"""

import json
from math import tau

import numpy as np
from PIL import Image
import pytest

from v151.biomes.context import river
from v151.compare.album import proof
from reach.horizon import mountain
from reach.soil import mask, tilled


def test_farm_is_north():
    x = np.arange(-310, -20, 0.5)[None, :]
    y = np.arange(-640, -390, 1)[:, None]
    assert not np.any(tilled(x, y))
    yard, crop = tilled(x, np.array([[505], [549]]))
    assert yard[0].max() > 0.99 and crop[1].max() > 0.99


def test_outer_dirt_two_wheels():
    c = river()
    x = np.linspace(-14, 14, 601)[None, :]
    y = np.array([[-210.0]])
    data = mask(c, x, y)
    assert data.shape == (1, 601, 3)
    assert np.max(data[:, :, 1]) == 0
    selected = data[0, :, 2] > 0.5
    assert np.count_nonzero(np.diff(selected.astype(int)) == 1) == 2


def test_horizon_continuity():
    for r in (1690, 2870, 4100):
        assert abs(mountain(0, r) - mountain(tau, r)) < 1e-6
        heights = [mountain(a, r) for a in np.linspace(0, tau, 1024)]
        assert np.ptp(heights) > 55


@pytest.mark.parametrize(
    "field",
    ("lens", "samples", "percent", "camera_matrix", "solar_vector", "pixels", "ok"),
)
def test_pose(tmp_path, field):
    a, b = tmp_path / "a.png", tmp_path / "b.png"
    data = np.arange(300, dtype="uint8").reshape(10, 10, 3)
    for i, p in enumerate((a, b)):
        Image.fromarray(data if i == 0 or field == "pixels" else data[::-1]).save(p)
        entry = dict(
            lens=35,
            samples=16,
            percent=75,
            camera_matrix=np.eye(4).tolist(),
            solar_vector=[1, 2, 3],
            device="GPU",
            mode="review",
        )
        if i and field in entry:
            entry[field] = np.add(entry[field], 1).tolist()
        p.with_suffix(".json").write_text(json.dumps(entry), encoding="utf8")
    if field == "ok":
        assert proof(a, b, "same")["max_abs_matrix_delta"] == 0
    else:
        with pytest.raises(ValueError):
            proof(a, b, "mismatch")
