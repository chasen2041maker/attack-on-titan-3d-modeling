"""用两栋合并楼、一栋常驻楼的微型街区验证清单、面范围与视图层。"""

from copy import deepcopy
from types import SimpleNamespace
import json

import numpy as np
import pytest

from city import audit


CELL = "CELL_N1_0"
HOME = "CELL_0_0"
GRID = dict(cell_size_m=50, bounds_m=[[0, 0], [200, 200]])
ADDRESS = {"A": CELL, "B": CELL, "C": HOME}


class Rows(list):
    def foreach_get(self, key, values):
        values[:] = np.asarray([getattr(v, key) for v in self]).ravel()


class Object(dict):
    def __init__(self, name, level, ids, visible):
        super().__init__(
            city_lod=level,
            city_ids=ids,
            aot_lod=audit.BY_LEVEL[level],
            city_key=CELL,
            aot_cell=CELL,
            city_xy=[-1, 0],
        )
        self.name = name
        self.visible = visible
        self.hide_render = level != "M"
        self.type = "MESH"
        self.display_type = "TEXTURED"
        self.matrix_world = np.eye(4)
        self.matrix_world[0, 3] = -50
        self.data = SimpleNamespace(
            polygons=Rows([SimpleNamespace(loop_start=k) for k in (0, 3)]),
            loops=Rows([SimpleNamespace(vertex_index=k) for k in range(6)]),
            vertices=Rows(
                [
                    SimpleNamespace(co=(x, y, z))
                    for x in (2, 15)
                    for y, z in ((0, 0), (2, 0), (0, 7))
                ]
            ),
        )

    def visible_get(self):
        return self.visible


class Objects(dict):
    def __iter__(self):
        return iter(self.values())


class Scene(dict):
    def __init__(self):
        super().__init__(
            city_size=50,
            city_origin=[0, 0],
            city_houses="A B C",
            building_count=3,
            city_lod_counts=json.dumps({"H": 0, "M": 1, "L": 2}),
        )
        self.objects = Objects({t: Object(t, t, "A B", t == "L") for t in "HML"})
        fixed = Object("C", "M", "C", True)
        fixed.update(building_id="C", city_key="C", aot_cell=HOME, city_xy=[0, 0])
        self.objects["C"] = fixed


@pytest.fixture
def levels():
    names = {t: t for t in "HML"}
    slots = {
        t: dict(object=t, faces=2, ranges={"A": [0, 1], "B": [1, 2]}) for t in names
    }
    homes = {k: dict(cell=CELL, fixed=False, levels=names.copy()) for k in ["A", "B"]}
    homes["C"] = dict(cell=HOME, fixed=True, levels={"M": "C"})
    return dict(
        count=3,
        cells={CELL: dict(xy=[-1, 0], ids=["A", "B"], levels=slots)},
        fixed={"C": "C"},
        buildings=homes,
        cell_size_m=50,
        initial=dict(
            visible=3, missing=0, duplicates=0, level_counts={"H": 0, "M": 1, "L": 2}
        ),
        high_cells=[CELL],
        high_buildings=2,
    )


@pytest.fixture
def lots():
    return {
        k: dict(building_id=k, front_center_m=[x, 0, 0], ridge_m=7)
        for k, x in zip("ABC", [-48, -35, 1], strict=True)
    }


def test_index_and_view(levels, lots):
    scene = Scene()
    view = audit._IndividualHomes(scene, 1)
    assert view["building_count"] == 1 and scene["building_count"] == 3
    assert view["city_houses"] == scene["city_houses"]
    mapped = audit._index(levels, ADDRESS, {"C"})
    report = audit._tags(scene, mapped, levels, lots)
    assert report["cells"] == report["fixed"] == 1
    assert report["face_ranges"] == 6
    visible = audit._visible(scene.objects, ADDRESS)
    assert visible["mesh_objects"] == 2
    assert visible["triangles"] == 4 and visible["polygons"] == 4
    assert visible["buildings"]["LOD2"]["homes"] == 2
    assert visible["buildings"]["LOD0"]["homes"] == 0
    assert audit._saved_state(scene, levels, GRID, visible)["high_buildings"] == 2
    levels["initial"]["visible"] = 4
    with pytest.raises(ValueError):
        audit._saved_state(scene, levels, GRID, visible)


@pytest.mark.parametrize(
    "defect",
    ["id", "grid", "tier", "reverse", "overlap", "gap", "fixed", "duplicate", "empty"],
)
def test_bad_map(levels, defect):
    cell = levels["cells"][CELL]
    if defect == "id":
        cell["ids"] = ["A", "A"]
    elif defect == "grid":
        cell["xy"] = [0, -1]
    elif defect == "tier":
        del cell["levels"]["M"]
    elif defect == "reverse":
        levels["buildings"]["A"]["levels"]["L"] = "M"
    elif defect == "overlap":
        cell["levels"]["M"]["ranges"]["B"] = [0, 2]
    elif defect == "gap":
        cell["levels"]["M"]["faces"] = 3
    elif defect == "fixed":
        levels["fixed"] = {}
    elif defect == "duplicate":
        cell["levels"]["M"]["object"] = "H"
    elif defect == "empty":
        cell["levels"]["L"]["ranges"]["A"] = [0, 0]
    with pytest.raises(ValueError):
        audit._index(levels, ADDRESS, {"C"})


@pytest.mark.parametrize(
    "bad",
    ["double", "missing", "empty", "shift", "marker", "constant", "faces", "floor"],
)
def test_bad_view(levels, lots, bad):
    scene = Scene()
    mapped = audit._index(levels, ADDRESS, {"C"})
    objects = scene.objects
    if bad == "double":
        objects["H"].visible = True
    elif bad == "missing":
        objects["L"].visible = False
    elif bad == "empty":
        objects["M"]["city_ids"] = ""
    elif bad == "shift":
        objects["M"].matrix_world[0, 3] += 25
    elif bad == "marker":
        objects["L"]["city_xy"] = [1, 0]
    elif bad == "constant":
        objects["C"].visible = False
    elif bad == "faces":
        objects["H"].data.polygons.pop()
    elif bad == "floor":
        objects["L"].matrix_world[2, 3] += 3
    with pytest.raises(ValueError):
        audit._tags(scene, mapped, levels, lots)
    if bad in {"double", "missing", "constant"}:
        with pytest.raises(ValueError):
            audit._visible(scene.objects, ADDRESS)


def test_nonhousing_stats():
    mesh = Object("gate", "M", "", True)
    mesh["aot_lod"] = "ROOT"
    scene = Scene()
    scene.objects["gate"] = mesh
    assert audit._visible(scene.objects, ADDRESS)["lod"]["other"]["polygons"] == 2
    mesh.display_type = "BOUNDS"
    assert audit._visible(scene.objects, ADDRESS)["lod"]["other"]["polygons"] == 0


def test_facades(lots, monkeypatch):
    monkeypatch.setattr(audit, "CITY_SIZE", 3)
    records = {
        key: dict(roof_ridge_m=7, digest=key, shed=key, neighbors=[], near_sheds=[])
        for key in lots
    }
    records["A"].update(neighbors=["B"], near_sheds=["C"])
    assert audit._source(list(lots.values()), records, GRID) == (ADDRESS, 3)
    for field, other in (("digest", "B"), ("shed", "C")):
        altered = deepcopy(records)
        altered["A"][field] = other
        with pytest.raises(ValueError):
            audit._source(list(lots.values()), altered, GRID)


def test_integer_camera():
    pose = ((0, 0, 0), (0, 0, -10), 35, "样板")
    camera = SimpleNamespace(
        matrix_world=np.eye(4),
        data=SimpleNamespace(lens=35),
        location=(0, 0, 0),
        name="G1",
        type="CAMERA",
    )
    audit._pose(camera, pose)
    camera.matrix_world[2, 2] = -1
    with pytest.raises(ValueError):
        audit._pose(camera, pose)


def test_prop_hosts(monkeypatch):
    scene = Scene()
    room = dict(index=0, items=[])
    catalog = {}
    for key, kind, mount, z in (
        ("desk", "scribe_desk", "counter", 0.16),
        ("ink", "inkwell", "top", 1.06),
    ):
        piece = Object(key, "M", "", True)
        piece.update(host="C", aot_item=kind)
        piece.location = Point(11, -8, z)
        piece.rotation_euler = SimpleNamespace(z=1.57)
        scene.objects[key] = piece
        room["items"].append(dict(key=key, xyz=[11, -8, z], yaw=1.57, support="desk"))
        catalog[key] = dict(type=kind, mount=mount, room=0, support=[0.9])
    monkeypatch.setattr(audit.wares, "catalog", lambda: catalog)
    audit._props(scene, {"C": room})
    room["items"][-1]["xyz"][2] += 0.03
    scene.objects["ink"].location = Point(11, -8, 1.09)
    with pytest.raises(ValueError):
        audit._props(scene, {"C": room})
    room["items"].pop()
    with pytest.raises(ValueError):
        audit._props(scene, {"C": room})


class Point(tuple):
    def __new__(cls, x, y, z):
        return super().__new__(cls, (x, y, z))

    @property
    def z(self):
        return self[2]


class Transform:
    def __matmul__(self, co):
        return Point(*co)


def test_two_gates(tmp_path):
    scene = Scene()
    record = dict(
        height_m=50,
        m4_emblems=4,
        duplicate_faces=0,
        unmatched_edges=0,
        joint_pairs={"KW_Arc_West": 6, "KW_Arc_East": 6},
        Inner_clear_width_m=10.3,
        South_clear_width_m=10.5,
    )
    for side in ("Inner", "South"):
        for part in ("Portal", "Leaves", "Garrison_City", "Garrison_Outer"):
            name = f"KW_{side}_{part}"
            scene.objects[name] = Object(name, "M", "", True)
    for name in ("KW_Maria", "KW_Arc_West", "KW_Arc_East"):
        wall = Object(name, "M", "", True)
        wall.data.vertices.append(SimpleNamespace(co=(0, 0, 50)))
        wall.matrix_world = Transform()
        scene.objects[name] = wall
    path = tmp_path / "gates-walk.json"
    path.write_text(json.dumps(record), encoding="utf8")
    assert audit._gates(scene, audit._read(path))["emblems"] == 4
    scene.objects["KW_South_Leaves"].visible = False
    with pytest.raises(ValueError):
        audit._gates(scene, record)
    scene.objects["KW_South_Leaves"].visible = True
    scene.objects["KW_Arc_West"].data.vertices[-1].co = (0, 0, 51)
    with pytest.raises(ValueError):
        audit._gates(scene, record)


def test_versions():
    scene = Scene()
    for key in ("SM_Quay", "ST_road"):
        scene.objects[key] = Object(key, "L", "", True)
    lamp = Object("Lamp", "M", "", True)
    lamp.type = "LIGHT"
    scene.objects["Lamp"] = lamp
    assets = {}
    for obj in scene.objects:
        obj.data.name = obj.name
        assets[obj.name] = {}
    audit._versions(scene, assets, {"C"})
    assert assets["C"]["version"] == "V14-06"
    assert assets["L"]["version"] == "V14-07"
    assert assets["SM_Quay"]["version"] == "V14-04"
    assert assets["ST_road"]["version"] == "V14-05"
    assert not assets["Lamp"]
