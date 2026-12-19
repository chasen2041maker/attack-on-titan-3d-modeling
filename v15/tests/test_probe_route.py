"""用真实的足迹、台阶和分格逻辑验证探针输出，不启动 Blender。"""

from math import inf, nan
from types import SimpleNamespace

import pytest

from aotgen.walk.navigation import Navigation
from probe_route import probe


def _nav(floor, blockers=()):
    return Navigation(
        dict(bounds_m=[[-4, -4], [4, 4]], cell_size_m=2, blockers=blockers), floor
    )


def test_slope_sampling_and_cell_transitions():
    nav = _nav(lambda x, y: 0.5 * x + y / 4)
    path = [(0.25, 0.25), (1.25, 0.25), (1.25, 2.25)]
    expected = dict(steps=12, distance_m=3, crossings=1, max_dz_m=0.125)
    assert probe(nav, path, 0.25) == expected
    assert probe(nav, path[::-1], 0.25) == expected
    # 0.75 米不能被 0.2 米整除，须等分为四段并走到终点。
    assert probe(nav, [(0.0, 0.0), (0.75, 0.0)], 0.2) == dict(
        steps=4, distance_m=0.75, crossings=0, max_dz_m=0.09375
    )


def test_obstacles_and_excessive_slope_block_motion():
    nav = _nav(
        lambda x, y: 0, [[(-0.25, -0.25), (0.25, -0.25), (0.25, 0.25), (-0.25, 0.25)]]
    )
    with pytest.raises(ValueError, match="起点受阻"):
        probe(nav, [(0, 0), (1, 1)])
    with pytest.raises(ValueError, match="受阻"):
        probe(nav, [(-1, 0.1), (1, 0.1)])
    with pytest.raises(ValueError, match="受阻"):
        probe(_nav(lambda x, y: float(x >= 0)), [(-1, 0), (1, 0)])


@pytest.mark.parametrize("step", [-0.1, 0, nan, inf, -inf])
def test_invalid_spacing_never_counts_as_passed(step):
    with pytest.raises(ValueError):
        probe(_nav(lambda x, y: 0), [(0, 0), (1, 0)], step)


@pytest.mark.parametrize(
    "path",
    [
        [],
        [(1, 1)],
        [(1, 1), (1, 1)],
        [(0, 0), (1, nan)],
        [(0, 0), (inf, 0)],
        [(0, 0, 0), (1, 1, 1)],
    ],
)
def test_invalid_route_never_counts_as_passed(path):
    with pytest.raises(ValueError):
        probe(_nav(lambda x, y: 0), path)


@pytest.mark.parametrize(
    "bad", [(nan, 0, 1), (0, inf, 1), (0, 0, -inf), (0.1, 0, nan), None]
)
def test_invalid_eye_rejected_during_step(bad):
    nav = SimpleNamespace(
        cells=SimpleNamespace(center=(0, 0)),
        place=lambda x, y: (x, y, 1),
        advance=lambda *args: bad,
        floor=lambda x, y: 0,
    )
    with pytest.raises(ValueError):
        probe(nav, [(0, 0), (0.1, 0)])


def test_invalid_eye_rejected_before_step():
    with pytest.raises(ValueError):
        probe(_nav(lambda x, y: nan), [(0.0, 0.0), (1.0, 0.0)])
