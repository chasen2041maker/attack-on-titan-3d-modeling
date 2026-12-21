"""北闸两种 LOD 的渠底封闭、航道开度、桥下通行和分离系缆。"""

from dataclasses import replace
import json
from math import sqrt
from pathlib import Path

import pytest
from aotgen.layout.waterfront_height import bridge_profile, WATER_Z
from layout.generate import read_inputs
from .channel import Channel
from .lock import lock
from .shore import landmarks
from .shutter import BLADE, LIFT, SEAL, blade


@pytest.fixture(scope="module")
def city():
    spec, _ = read_inputs()
    spec["world"] = json.loads(
        (Path(__file__).resolve().parents[3] / "v13/spec/world.json").read_bytes()
    )
    return spec


@pytest.fixture(scope="module", params=[0, 1])
def assets(request, city):
    result = dict(lock(Channel.load(city), 845, request.param))
    result.update(landmarks(city, 845, request.param))
    return result


def test_no_underflow(city, assets):
    shape = Channel.load(city).shape
    pts = assets[BLADE].verts
    z = min(v[2] for v in pts)
    assert z <= WATER_Z - 1.48
    assert z + LIFT - WATER_Z > 5.20
    # 实心芯板从水下跨越全通航宽；板缝和横撑不参与封口。
    box = pts[:8]
    for x in (-9, 9):
        assert min(p[0] for p in box) < shape.water + x < max(p[0] for p in box)
    assert max(v[2] for v in box) > z + LIFT
    assert min(p[0] for p in assets[SEAL].verts) < shape.water - shape.whalf
    assert max(p[0] for p in assets[SEAL].verts) > shape.water + shape.whalf
    assert max(p[2] for p in assets[SEAL].verts) > 11


def test_reject_narrow_channel(city):
    channel = Channel.load(city)
    small = replace(channel, shape=replace(channel.shape, whalf=8))
    with pytest.raises(ValueError, match="分水墩"):
        blade(None, small)


@pytest.mark.parametrize("number", [1, 2, 3])
def test_lighter_clears_bridge(assets, city, number):
    boat = assets[f"PR_Lighter{number:02d}"]
    mooring = assets[f"PR_Mooring{number:02d}"]
    _, _, top, half = bridge_profile(city)
    x, y, z = zip(*boat.verts)
    beam = max(x) - min(x)
    # 以最大外包宽度测拱脚的保守裕量，并预留波峰和多边形近似误差。
    roof = -1.03 + (top + 1.03 - 1.09) * sqrt(1 - (beam / (2 * half * 0.457)) ** 2)
    assert roof - max(z) > 0.68
    assert max(z) - WATER_Z < 2.0
    assert min(z) - WATER_Z > -0.51
    assert 12 < max(y) - min(y) < 18
    attached = [
        p for p in mooring.verts if min(x) < p[0] < max(x) and min(y) < p[1] < max(y)
    ]
    assert max(v[1] for v in attached) - min(v[1] for v in attached) > 0.75 * (
        max(y) - min(y)
    )
    assert set(boat.keys) >= {"wood", "fabric", "cast", "trim"}
