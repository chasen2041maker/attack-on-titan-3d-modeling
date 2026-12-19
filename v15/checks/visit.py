"""复现步行控制器按 P 后的实际领路逻辑，覆盖停靠、弯道、坡面以及往返。"""

import json
from pathlib import Path
import math
import sys

MAX_FRAMES = 250000
SPEED = 4.0
FRAME_INTERVALS = (0.017, 0.041, 0.03, 0.075, 0.025)


def simulate(route, guide, data, nav, key):
    name = route.group(key)
    trip = route.trip(data, name)
    tour = guide.Visit(nav, trip)
    yaw, pitch = tour.heading(), guide.REST_PITCH
    stops = set()
    for index in range(MAX_FRAMES):
        dt = FRAME_INTERVALS[index % len(FRAME_INTERVALS)]
        yaw, pitch = tour.aim(yaw, pitch, dt)
        eye = tour.tick(dt, SPEED)
        if not all(math.isfinite(t) for t in (*eye, yaw, pitch)):
            raise ValueError(("非有限视点", name, index))
        if tour.look:
            stops.add(tour.look)
        if tour.complete:
            if math.dist(eye[:2], trip["path"][-1]) > 0.001 or stops != set(
                trip["stops"].values()
            ):
                raise ValueError(("终点或停靠点不符", key))
            return dict(route=name, frames=index + 1, stops=sorted(stops), end=eye)
    raise ValueError(("导览未完成", key))


def main(folder, dest):
    sys.path.insert(0, str(folder))
    from walk import route, guide

    data = route.load(folder / "walk")
    nav = route.viewer(data)
    log = {}
    for key in ("G1", "inner", "yard", "ferry", "room01", *route.FIELDS.values()):
        log[key] = simulate(route, guide, data, nav, key)
    dest.write_text(json.dumps(log, allow_nan=False, indent=2) + "\n", encoding="utf8")
    print(
        "VISIT",
        len(log),
        sum(i["frames"] for i in log.values()),
        sorted({i["route"] for i in log.values()}),
    )


if __name__ == "__main__":
    main(*map(Path, sys.argv[1:]))
