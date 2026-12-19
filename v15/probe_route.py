"""沿两道门和室内实走，逐段验证高度、碰撞与导航衔接。"""

from pathlib import Path
import sys
import math
from numbers import Real
import json
from hashlib import sha256


def _finite(value):
    return (
        isinstance(value, Real) and not isinstance(value, bool) and math.isfinite(value)
    )


def _point(values, size):
    return values is not None and len(values) == size and all(map(_finite, values))


def probe(nav, path, step=0.18):
    """沿有限二维折线采样，返回距离、跨格与抬升。步长、动线或落脚点无效时抛错。"""
    if not _finite(step) or step <= 0:
        raise ValueError("路径采样步长必须为有限正数")
    if len(path) < 2 or not all(_point(p, 2) for p in path):
        raise ValueError("动线至少需要两个有限二维点")
    count = 0
    length = 0
    dz = 0
    cross = 0
    eye = nav.place(*path[0])
    if not _point(eye, 3):
        raise ValueError(("起点受阻", path[0]))
    for a, b in zip(path, path[1:]):
        d = math.dist(a, b)
        if d <= 0 or not math.isfinite(d / step):
            raise ValueError(("动线段长度错误", a, b))
        n = math.ceil(d / step)
        for k in range(1, n + 1):
            x = a[0] + (b[0] - a[0]) * k / n
            y = a[1] + (b[1] - a[1]) * k / n
            cell = nav.cells.center
            new = nav.advance(eye, x - eye[0], y - eye[1])
            if not _point(new, 3):
                raise ValueError(("动线落脚坐标错误", x, y, new))
            if math.hypot(new[0] - x, new[1] - y) > 0.0001:
                raise ValueError(("受阻", x, y, new, nav.floor(x, y)))
            cross += int(cell != nav.cells.center)
            dz = max(abs(eye[2] - new[2]), dz)
            length += d / n
            eye = new
            count += 1
    return dict(
        steps=count, distance_m=round(length, 4), crossings=cross, max_dz_m=round(dz, 5)
    )


def verify(folder):
    sys.path.insert(0, str(folder))
    from walk import route

    root = folder / "walk"
    data = route.load(root)
    nav = route.viewer(data)
    stats = {}
    for name in route.VIEWS:
        if name in route.AERIAL:
            continue
        eye, direction = route.pose(data, name)
        if not _point(eye, 3) or not _point(direction, 3):
            raise ValueError(("书签坐标错误", name))
        q = nav.place(*eye[:2])
        if not _point(q, 3) or math.dist(eye, q) > 0.05:
            raise ValueError(("书签高度错误", name, q, eye))
    trip = data["routes"]
    paths = dict(trip)
    paths["traverse"] = (
        trip["north_fields"][:0:-1] + trip["gates"] + trip["south_fields"][1:]
    )
    for name, path in paths.items():
        print("TEST", name, flush=True)
        stats[name] = [probe(nav, p) for p in (path, path[::-1])]
    digest = sha256((root / "relief.bin").read_bytes()).hexdigest()
    log = dict(relief=digest, routes=stats)
    print("CROSS", stats["traverse"], flush=True)
    return log


if __name__ == "__main__":
    root = Path(sys.argv[1]).resolve()
    result = verify(root)
    if len(sys.argv) > 2:
        check = json.loads((Path(sys.argv[2]) / "probe.json").read_bytes())
        if result != check:
            raise ValueError("复测数据不一致")
    else:
        (root / "probe.json").write_text(json.dumps(result, indent=2), encoding="utf8")
