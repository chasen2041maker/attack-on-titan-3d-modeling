"""M1 单栋建模回归。用局部米制检查几何与装配，不启动 Blender。"""

from collections import Counter
import json
from math import degrees, dist, hypot, isfinite
from operator import eq
from pathlib import Path
from statistics import mean

import pytest

from aotgen.building import shop
from aotgen.building.shop_door import doorway
from aotgen.core.assembly import PARTS, catalog_id, hulls, metadata, mounts
from aotgen.core.geometry import Mesh, ZERO, add, rotate
from aotgen.materials.palette import MASTER
from aotgen.qa.spec import read, validate_mount, validate_schema


SPEC = Path(__file__).resolve().parents[3] / "spec"
QUALITY = read(SPEC / "budgets.json")["quality"]
DIMENSIONS = QUALITY["dimensions_m"]
SLOTS = set(read(SPEC / "schemas/asset.schema.json")["$defs"]["master"]["enum"])
SEED = 845
LEVELS = (0, 1, 2)
TEXTURE_PX = 2048
PART_BY_ID = {part.key: part for part in PARTS}


@pytest.fixture(scope="module")
def models():
    return {part.key: [part.model(SEED, lod) for lod in LEVELS] for part in PARTS}


def _check_repeat(first, second):
    # 失败时保留字段名称，避免输出几十万行坐标。
    for field in ("verts", "faces", "keys", "uv", "placements"):
        assert eq(getattr(first, field), getattr(second, field)), field
    assert first.prototypes.keys() == second.prototypes.keys()
    for key, prototype in first.prototypes.items():
        _check_repeat(prototype, second.prototypes[key])


@pytest.mark.parametrize("key", PART_BY_ID)
def test_rebuild_and_linked_instances(models, key):
    for lod, model in enumerate(models[key]):
        assert model.lod == lod
        _check_repeat(model, PART_BY_ID[key].model(SEED, lod))
        assert {ref for ref, _, _ in model.placements} == model.prototypes.keys()
        for ref, pos, rot in model.placements:
            child = model.prototypes[ref]
            assert child.lod == lod and not child.placements
            assert len(pos) == len(rot) == 3 and all(map(isfinite, (*pos, *rot)))
            a, b = child.verts[:2]
            placed = [add(rotate(v, rot), pos) for v in (a, b)]
            assert dist(*placed) == pytest.approx(dist(a, b))


def _density(vertices, uv):
    # 多边形使用面积向量，凹形截面避免把扇形剖分的负面积重复相加。
    x = y = z = t = 0.0
    for a, b, c, d in zip(
        vertices, vertices[1:] + vertices[:1], uv, uv[1:] + uv[:1], strict=True
    ):
        x += a[1] * b[2] - a[2] * b[1]
        y += a[2] * b[0] - a[0] * b[2]
        z += a[0] * b[1] - a[1] * b[0]
        t += c[0] * d[1] - c[1] * d[0]
    twice_area = hypot(x, y, z)
    assert isfinite(twice_area) and twice_area > 0
    assert isfinite(t) and abs(t) > 0
    return TEXTURE_PX * (abs(t) / twice_area) ** 0.5


def _check_surface(mesh, shop):
    assert mesh.faces and len(mesh.keys) == len(mesh.faces) == len(mesh.uv)
    assert set(mesh.keys) <= MASTER.keys()
    assert {MASTER[key] for key in mesh.keys} <= SLOTS
    assert all(len(v) == 3 and all(map(isfinite, v)) for v in mesh.verts)
    budget = QUALITY["texel_px_per_m"]
    for face, uv, mat in zip(mesh.faces, mesh.uv, mesh.keys, strict=True):
        assert len(face) >= 3 and len(set(face)) == len(face) == len(uv)
        assert all(len(p) == 2 for p in uv)
        assert 0 <= min(face) and max(face) < len(mesh.verts)
        density = _density([mesh.verts[i] for i in face], uv)
        if mesh.lod == 0:
            detail = shop or MASTER[mat] == "M_Glass"
            assert density >= budget["door_window_sign_min" if detail else "near_min"]
        elif mesh.lod == 1:
            # 非共面四边形的局部切平面投影与面积向量有微小浮点差。
            assert density == pytest.approx(budget["mid"], abs=0.01)
        else:
            assert budget["far"][0] <= density <= budget["far"][1]


@pytest.mark.parametrize("key", PART_BY_ID)
def test_faces_uv_and_slots(models, key):
    for level in models[key]:
        for mesh in [level, *level.prototypes.values()]:
            _check_surface(mesh, key == "KB_Apothecary")


def _face_counts(model):
    uses = Counter(ref for ref, _, _ in model.placements)
    polygons, triangles = len(model.faces), sum(len(f) - 2 for f in model.faces)
    for ref, count in uses.items():
        faces = model.prototypes[ref].faces
        polygons += count * len(faces)
        triangles += count * sum(len(f) - 2 for f in faces)
    return polygons, triangles


def test_lod_costs_include_all_instances(models):
    # 门前石板、草丛、花盆和木桶属于外景，单栋预算包含屋顶、花箱与落水管。
    building = [key for key in models if key != "SM_Forecourt"]
    counts = {key: [_face_counts(m) for m in levels] for key, levels in models.items()}
    for key, levels in counts.items():
        for high, mid, low in zip(*levels, strict=True):
            assert high >= mid >= low > 0, key
    for metric in (0, 1):
        totals = [sum(counts[k][lod][metric] for k in building) for lod in LEVELS]
        assert totals[0] > totals[1] > totals[2]
        if metric == 0:
            assert totals[0] <= QUALITY["lod0_faces_max"]["hero_building"]
    roof = models["KB_TiledGable"][0]
    assert len(roof.placements) > len(roof.prototypes) > 0
    assert _face_counts(roof)[0] > len(roof.faces) + sum(
        len(p.faces) for p in roof.prototypes.values()
    )


def test_module_anchors_and_heights(models):
    assert len(PARTS) == len(PART_BY_ID) == 7
    shop, base, second, third, roof = [
        PART_BY_ID[key]
        for key in (
            "KB_Apothecary",
            "KB_Plinth",
            "KB_ResidenceA",
            "KB_ResidenceB",
            "KB_TiledGable",
        )
    ]
    assert shop.height == base.height and shop.xyz[2] == base.xyz[2] == 0
    for lower, upper in ((base, second), (second, third), (third, roof)):
        assert lower.xyz[2] + lower.height == upper.xyz[2]
        if upper != roof:
            assert 0.3 <= upper.xyz[1] - lower.xyz[1] <= 0.6
    for part in (shop, base, second, third):
        lo, hi = DIMENSIONS["ground_floor" if part.xyz[2] == 0 else "upper_floor"]
        assert lo <= part.height <= hi
        for model in models[part.key]:
            top = max(v[2] for v in model.verts) - part.translate[2]
            assert top == pytest.approx(part.height, abs=0.02)
    for model in models[roof.key]:
        peak = max(v[2] for v in model.verts) - roof.translate[2]
        assert 0 < peak <= roof.height


def _dimensions(model):
    lower, upper = [float("inf")] * 3, [-float("inf")] * 3
    pieces = [(model, ZERO, ZERO)]
    pieces.extend((model.prototypes[k], pos, rot) for k, pos, rot in model.placements)
    for mesh, pos, rot in pieces:
        vertices = (rotate(v, rot) for v in mesh.verts) if rot != ZERO else mesh.verts
        for i, axis in enumerate(zip(*vertices)):
            lower[i] = min(lower[i], min(axis) + pos[i])
            upper[i] = max(upper[i], max(axis) + pos[i])
    return [b - a for a, b in zip(lower, upper, strict=True)]


def test_asset_record_and_collision(models):
    catalogs = {part.catalog for part in PARTS}
    assert len({catalog_id(path) for path in catalogs}) == len(catalogs)
    for part in PARTS:
        levels = models[part.key]
        slots = {
            MASTER[k]: MASTER[k]
            for m in levels
            for obj in (m, *m.prototypes.values())
            for k in obj.keys
        }
        shapes = hulls(part)
        assert shapes and all(min(size) > 0 for _, size, _ in shapes)
        sizes = _dimensions(levels[0])
        assert min(sizes) > 0 and max(sizes) <= 50
        fields = dict(
            size_m=sizes,
            collision=[r for _, _, r in shapes],
            lods={
                f"LOD{i}": {"texel_px_per_m": n} for i, n in enumerate((1024, 256, 128))
            },
            uv_sets=["UV0", "UV1"],
            **mounts(part),
        )
        record = metadata(
            part.key,
            part.label,
            part.kind,
            part.catalog,
            slots,
            [
                {
                    "kind": "authored",
                    "license": "Project original",
                    "reference": "aotgen/building",
                }
            ],
            fields,
        )
        serialized = json.loads(json.dumps(record, ensure_ascii=False, allow_nan=False))
        validate_schema(SPEC, "asset", serialized)
        validate_mount(serialized)
        assert serialized["aot_asset_id"] == part.key
        assert serialized["material_slots"] == slots
        if part.bays and part.height:
            assert len(serialized["mount"]["bay_widths_m"]) == 3


@pytest.mark.parametrize("lod", LEVELS)
def test_door_and_windows(lod):
    shop = PART_BY_ID["KB_Apothecary"]
    sockets = mounts(shop)["sockets"]
    threshold = sockets["door_00"]["position_m"]
    riser_min, riser_max = DIMENSIONS["riser"]
    assert riser_min <= threshold[2] <= riser_max
    sill_min, sill_max = DIMENSIONS["sill"]
    for socket in ("window_00", "window_01"):
        assert sill_min <= sockets[socket]["position_m"][2] <= sill_max
    # 在临街面之后的门扇中缝测拱顶，避开门楣与凸出的石券。
    door = Mesh(SEED, lod)
    doorway(door)
    front = shop.translate[1] + threshold[1]
    top = max(
        z
        for indices, mat in zip(door.faces, door.keys, strict=True)
        if MASTER[mat] == "M_Timber"
        for i in indices
        for x, y, z in [door.verts[i]]
        if abs(x) < 0.05 and y < front
    )
    door_min, door_max = DIMENSIONS["door"]
    assert door_min <= top - threshold[2] <= door_max


def test_drain_and_sagging_roof(models):
    roof = models["KB_TiledGable"][0]
    gutter_z = min(z for x, y, z in roof.verts)
    for drain in models["SM_Rainpipe"]:
        assert max(v[2] for v in drain.verts) == pytest.approx(gutter_z)
        for side in (-1, 1):
            rims = []
            for model in (roof, drain):
                rim = [
                    (x, y)
                    for x, y, z in model.verts
                    if side * x > 0 and abs(z - gutter_z) < 1e-6
                ]
                rims.append([mean(axis) for axis in zip(*rim)])
            assert len(rims[0]) == 2 and rims[0] == pytest.approx(rims[1], abs=0.001)
    # 检查两侧坡瓦的实际安装旋转与纵向的挠度，排除水平脊瓦和老虎窗。
    outer = max(abs(p[0]) for _, p, _ in roof.placements)
    tiles = [
        (pos, rot) for _, pos, rot in roof.placements if abs(pos[0]) > outer - 0.03
    ]
    assert tiles and {pos[0] > 0 for pos, _ in tiles} == {True, False}
    assert all(50 <= degrees(rot[1]) <= 60 for _, rot in tiles)
    for side in (-1, 1):
        row = sorted((y, z) for (x, y, z), _ in tiles if side * x > 0)
        assert row[len(row) // 2][1] < min(row[0][1], row[-1][1])


def test_invalid_dimensions_and_unsupported_lod():
    with pytest.raises(ValueError):
        Mesh(SEED).box("wood", ZERO, (1, 0, 2))
    with pytest.raises(ValueError):
        shop.make(Mesh(SEED, lod=3))


def test_bevel_keeps_dimensions_and_adds_sloping_faces():
    size = (0.2, 0.4, 1.0)
    beveled, plain = Mesh(SEED), Mesh(SEED)
    beveled.box("wood", ZERO, size, bevel=0.005)
    plain.box("wood", ZERO, size, bevel=0)
    assert len(beveled.faces) > len(plain.faces)
    for mesh in (beveled, plain):
        assert [max(axis) - min(axis) for axis in zip(*mesh.verts)] == pytest.approx(
            size
        )
    assert all(v not in plain.verts for v in beveled.verts)
    assert any(
        all(len(set(axis)) > 1 for axis in zip(*(beveled.verts[i] for i in face)))
        for face in beveled.faces
    )
