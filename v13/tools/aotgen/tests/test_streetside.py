"""M4 布景和既有步行数据的衔接。使用实际路网与米制的简化道具包围盒。"""

from copy import deepcopy
import json
from math import dist, pi
from pathlib import Path
import random

import pytest

from aotgen.core.district import _nav
from aotgen.layout import streetside as dress
from aotgen.layout.street_height import floor_height
from aotgen.layout.waterfront_height import waterblockers, wharf, WHARF_Z, WATER_Z
from aotgen.props import catalog
from aotgen.walk import route

SPEC = Path(__file__).resolve().parents[3] / "spec"
SEED = 845


@pytest.fixture
def spec():
    district = SPEC / "districts/shiganshina"
    result = {
        key: json.loads((district / f"{key}.json").read_text("utf8"))
        for key in ("district", "streets", "sample_block")
    }
    result["golden"] = json.loads((SPEC / "cameras/golden.json").read_text("utf8"))
    return result


@pytest.fixture
def navigation(spec):
    # 除桥岸固有碰撞外，再保留一个来自上一版的路边障碍。
    return _nav(spec, [*waterblockers(spec), dress.rectangle(-20, 70, 0, 1, 1)])


def _asset(key, variant="A", w=0.48, d=0.32, collision=True):
    name = (
        catalog.asset_id(key, variant)
        if key in catalog.LABELS
        else f"SM_{key}_{variant}"
    )
    return dict(
        key=key,
        variant=variant,
        asset=name,
        size=[w, d, 0.6],
        extent=[w / 2, d / 2],
        collision=collision,
    )


@pytest.fixture
def library():
    # 仅造布局层所需的元数据，避免把网格生成或 Blender 依赖引入布景测试。
    records = []
    sizes = {"bench": (2.4, 0.6), "table": (1.6, 0.72), "barrel": (0.6, 0.6)}
    for key in catalog.LABELS:
        for variant in catalog.VARIANTS:
            records.append(
                _asset(
                    key, variant, *sizes.get(key, (0.48, 0.32)), collision=key != "rope"
                )
            )
    records.extend(
        _asset(k)
        for k in ("seal", "chaff", "litter", "smoke", "shed", "orchard", "garden_wall")
    )
    records.append(_asset("elm", w=6, d=5))
    return records


@pytest.fixture
def scene(spec, library, navigation):
    return dress.Dresser(spec, library, navigation, SEED)


@pytest.fixture
def lot():
    return dict(
        building_id="H006",
        grade="main",
        front_center_m=[40, 40, 0],
        street_normal_xy=[0, 1],
        frontage_m=6.014,
        body_depth_m=10,
        archetype="shop_house",
        floors=2,
        ridge_m=11.4,
        design=dict(
            entry=0,
            bays=2,
            awning=False,
            levels=[3.25, 3],
            blind=True,
            style=1,
            extension=0.5,
            chimney=1,
            gable=True,
        ),
    )


@pytest.mark.parametrize(
    ("x", "y", "expected"),
    [(0, 0, True), (2, 0, False), (1.99, 0, True), (1.8, 1.8, False), (1.2, 1.2, True)],
)
def test_convex_overlap_in_both_orders(x, y, expected):
    square = dress.rectangle(0, 0, 0, 1, 1)
    # 右上角两个样例的轴对齐包围盒均相交，必须依靠菱形的斜边轴判定。
    diamond = [(x - 1, y), (x, y - 1), (x + 1, y), (x, y + 1)]
    assert dress._overlap(square, diamond) is expected
    assert dress._overlap(diamond[::-1], square) is expected


def test_cells_use_rotated_extent_even_on_wall_mounts(scene):
    # 内分界 x=10。长凳横放跨格，转向后能贴着边界落入左侧格。
    assert not scene.put("bench", 9, 38, fixed=True)
    assert scene.put("bench", 9, 38, pi / 2)
    assert scene.rows[-1]["cell"] == "CELL_0_1"
    assert scene.put("bench", 11, 38, pi / 2)
    assert scene.rows[-1]["cell"] == "CELL_1_1"
    assert not scene.put("bench", -40, 38)
    assert not scene.put("bench", 165, 38)
    assert not scene.put("bench", 38, 166)
    assert len(scene.rows) == len(scene.extra) == 2


def test_blocked_candidate_does_not_consume_variant_or_space(scene):
    assert not scene.put("barrel", -20, 70)
    assert scene.put("barrel", -18, 70)
    assert not scene.put("barrel", -17.7, 70)
    assert scene.put("barrel", -17, 70)
    assert [item["asset"] for item in scene.rows] == ["PR_Barrel_A", "PR_Barrel_B"]
    assert len(scene.extra) == 2
    # 固定的挂件和无碰撞软绳均可叠放，不为步行另加障碍。
    assert scene.put("barrel", -18, 70, z=2.5, fixed=True, host="H006")
    assert scene.put("rope", -18, 70)
    assert all(not r["blocker"] for r in scene.rows[-2:])
    assert scene.rows[-2]["host"] == "H006"
    assert len(scene.extra) == 2


def test_route_and_camera_clearance(scene, navigation):
    for key in route.STREET_VIEWS:
        x, y, _ = navigation["shots"][key]["position_m"]
        assert not scene.put("barrel", x, y)
    first, second = route.route(navigation)[:2]
    assert not scene.put("barrel", *((x + y) / 2 for x, y in zip(first, second)))
    assert not scene.rows and not scene.extra


def test_canopy_preserves_footpath_under_tree(scene):
    assert scene.put("elm", 36, 72)
    assert not scene.put("barrel", 36.5, 72)
    assert scene.put("barrel", 37.4, 72)
    trunk = scene.extra[0]
    assert dist(trunk[0], trunk[1]) == pytest.approx(1.04)


@pytest.mark.parametrize(
    ("grade", "archetype", "zone", "allowed"),
    [
        ("alley", "house", "lane", dress.HOME),
        ("side", "warehouse", "front", dress.GOODS),
        ("side", "workshop", "front", dress.TRADE),
        ("side", "house", "front", dress.HOME),
    ],
)
def test_side_street_uses_goods_for_its_frontage(
    scene, lot, grade, archetype, zone, allowed
):
    lot.update(grade=grade, archetype=archetype)
    dress._shop(scene, lot, *dress._frame(lot))
    # 远离入口的一侧放与建筑用途相符的物品，门边单独放花盆。
    [item] = [r for r in scene.rows if r["zone"] == zone and r["xyz"][0] == 41.5]
    assert item["key"] in allowed
    assert not {"canopy", "counter", "table"} & {r["key"] for r in scene.rows}


@pytest.mark.parametrize("awning", [False, True])
def test_featured_store_has_goods_without_a_second_awning(scene, lot, awning):
    lot["design"].update(awning=awning, bays=3)
    scene.rng = random.Random(0)
    dress._shop(scene, lot, *dress._frame(lot))
    keys = [r["key"] for r in scene.rows]
    assert keys.count("canopy") == int(not awning)
    assert keys.count("counter") + keys.count("table") == 1
    assert len(set(keys) & set(dress.FOOD)) == 2


def test_regular_store_can_keep_front_clear_of_sales_tables(scene, lot):
    lot["building_id"] = "H123"
    scene.rng = random.Random(0)
    dress._shop(scene, lot, *dress._frame(lot))
    keys = {r["key"] for r in scene.rows}
    assert keys & {"cask", "bench", "barrel_stack", "board", "sacks"}
    assert not keys & {"table", "counter", *dress.FOOD}


def test_table_and_food_mount_as_one_obstacle(scene, navigation):
    scene.table(23, 39, pi / 2, foods=("bread", "apples"))
    table, *goods = scene.rows
    assert {r["key"] for r in goods} == {"bread", "apples"}
    assert len(scene.extra) == 1 and table["blocker"]
    level = floor_height(23, 39, navigation["roads"], navigation["sample_block"])
    assert table["xyz"][2] == pytest.approx(level - 0.006, abs=1e-6)
    for row, offset in zip(goods, (-0.38, 0.38), strict=True):
        assert row["xyz"] == pytest.approx([23, 39 + offset, table["xyz"][2] + 0.851])
        assert not row["blocker"]
    scene.table(23, 39, pi / 2)
    assert len(scene.rows) == 3


@pytest.mark.parametrize(
    ("gable", "xy"), [(True, (0.84, -7.05)), (False, (1.316, -3.91))]
)
def test_smoke_anchor_respects_roof_direction_and_height(scene, lot, gable, xy):
    lot["design"]["gable"] = gable
    lot["street_normal_xy"] = [-1, 0]
    dress._roof(scene, lot, *dress._frame(lot))
    [smoke] = scene.rows
    assert smoke["key"] == "smoke" and smoke["host"] == lot["building_id"]
    assert smoke["xyz"] == pytest.approx(
        [40 - xy[1], 40 + xy[0], lot["ridge_m"] + 1.815]
    )
    assert not smoke["blocker"] and not scene.extra


def test_smoke_skips_guild_and_camera_closeups(scene, lot):
    dress._roof(scene, dict(lot, archetype="guild_hall"), *dress._frame(lot))
    scene.nav["shots"]["G5"]["position_m"] = [40.84, 32.95, 15]
    dress._roof(scene, lot, *dress._frame(lot))
    assert scene.rows == []


def test_window_skips_blind_bay_and_falls_back_to_courtyard(scene, lot):
    dress._windows(scene, lot, *dress._frame(lot))
    [sill] = scene.rows
    assert sill["host"] == lot["building_id"]
    assert sill["xyz"][0] == pytest.approx(38.5)
    assert sill["xyz"][1] > 40
    # 一层外挑正好把前窗移到 y=10 的分界，后院仍能挂花箱。
    lot["front_center_m"] = [40, 9.25, 0]
    dress._windows(scene, lot, *dress._frame(lot))
    rear = scene.rows[-1]
    assert rear["key"] == "flower_box" and rear["xyz"][1] < 9.25 - lot["body_depth_m"]
    assert rear["yaw"] == pytest.approx(pi)
    assert not scene.extra


def test_harbor_waterline_and_stairs(scene, spec):
    dress._banks(scene)
    pier = [r for r in scene.rows if r["zone"] == "pier"]
    water = [r for r in scene.rows if r["zone"] == "water"]
    assert pier and water
    *_, stairs = wharf(spec)
    for row in pier:
        _, y, z = row["xyz"]
        assert z == pytest.approx(WHARF_Z)
        assert not any(lo <= y <= hi for lo, hi in stairs)
    assert all(not r["blocker"] for r in water)
    assert all(
        r["xyz"][2] < WATER_Z if r["key"] == "reeds" else r["xyz"][2] > WATER_Z
        for r in water
    )


def test_plan_is_repeatable_and_preserves_old_navigation(
    spec, navigation, lot, library
):
    old = deepcopy(navigation)
    state = random.getstate()
    rows, updated = dress.plan(spec, navigation, [lot], library, SEED)
    assert random.getstate() == state
    assert (rows, updated) == dress.plan(
        spec, navigation, [lot], list(reversed(library)), SEED
    )
    assert rows != dress.plan(spec, navigation, [lot], library, SEED + 1)[0]
    assert navigation == old and updated is not navigation
    count = len(old["blockers"])
    assert updated["blockers"][:count] == old["blockers"]
    extra = updated["blockers"][count:]
    assert len(extra) == sum(r["blocker"] for r in rows) > 0
    assert route.check_starts(updated) == route.check_starts(old)
    assert route.route(updated) == route.route(old)
    # 走同一条路线，检查分区碰撞查询不会把新陈设当成通路。
    walker = route.viewer(updated)
    eyes = route.check_starts(updated)["G1"]
    for target, _, _ in route.steps(route.route(updated)):
        eyes = walker.advance(eyes, target[0] - eyes[0], target[1] - eyes[1])
        assert eyes[:2] == pytest.approx(target)
