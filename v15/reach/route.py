"""向城内既有操作接入田野、风车、山丘三段，不更改原有十间室内。"""

import json
from . import base_route as core
from .navigation import Navigation
from .ground import Surface

OUTDOOR = core.OUTDOOR
ROOMS = core.ROOMS
LABELS = core.LABELS
FOCUS_M, LENS = core.FOCUS_M, core.LENS
EYE_M = core.EYE_M
AERIAL = core.AERIAL
FIELDS = {"F1": "Tree", "F2": "Mill", "F3": "Vale", "F4": "Farm", "F5": "Oaks"}
VIEWS = core.VIEWS + tuple(FIELDS.values())
FIELD_PATHS = {
    "Tree": "hill",
    "Oaks": "north_fields",
    "Mill": "mill",
    "Farm": "mill",
    "Vale": "south_fields",
}


def pose(data, key):
    return core.pose(data, key)


def lens(data, key):
    return core.lens(data, key)


def group(key):
    return FIELD_PATHS.get(key, core.group(key))


def trip(data, name):
    if name in FIELD_PATHS.values():
        path = data["routes"][name]
        return dict(path=path + path[-2::-1], stops={})
    return core.trip(data, name)


def viewer(data):
    city = core.viewer(data)
    land = data["terrain"]

    def floor(x, y):
        if -202.0 <= y <= 196:
            return city.floor(x, y)
        if y > 1200 or y < -1220 or not -480 < x < 370:
            return None
        if -207 < y < 201:
            return -0.012 if abs(x) < 4.15 else None
        if -224 < y < 215 and abs(x) > 4.15 + (min(abs(y - 201), abs(y + 207)) * 0.64):
            return None
        return land.height(x, y)

    return Navigation(dict(data, bounds_m=[[-490, -1240], [410, 1210]]), floor)


def load(folder):
    data = core.load(folder)
    field = json.loads((folder / "exterior.json").read_bytes())
    data["index_offset"] = [-9, -24]
    data["terrain"] = Surface.read(folder / "relief.bin")
    data["routes"].update(field["routes"])
    data["shots"].update(field["shots"])
    data["blockers"] += field["blockers"]
    return data
