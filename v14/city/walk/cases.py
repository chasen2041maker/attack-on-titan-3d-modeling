"""从交付包的原始路线取测试段，冷热回程不更换道路或起点。"""

from math import dist

SECTIONS = ("m4", "gates", "quay", "west", "inside", "turns", "bridge_turns")


def _subset(street, east, west):
    def point(x):
        for a, b in zip(street, street[1:]):
            if a[0] >= x >= b[0]:
                return [x, a[1] + (b[1] - a[1]) * (x - a[0]) / (b[0] - a[0])]
        raise ValueError("西集街边界超出测试折线")

    return [point(east), *(p for p in street if west < p[0] < east), point(west)]


def trials(data, smoke=False, segments=None):
    """快速模式连续穿越三条纵向格线。正式模式逐段正反走，另重复两处交点折返。"""
    if smoke:
        strip = _subset(data["inside"]["street_m"], -86, -194)
        yield "outbound", strip
        yield "return", strip[::-1]
        yield "repeat", strip
        for name in ("turns", "bridge_turns"):
            yield name, data["routes"][name]
        return
    for name in segments or SECTIONS:
        if name not in SECTIONS:
            raise ValueError("未知段 " + name)
        path = data["routes"][name]
        if sum(dist(a, b) for a, b in zip(path, path[1:])) <= 0:
            raise ValueError("空路线 " + name)
        yield name, path
        if name not in ("turns", "bridge_turns"):
            yield name + "_return", path[::-1]
