"""按 05 批的西翼街道与南门车场预留地，放置四组室外生产、生活布景。"""

from dataclasses import dataclass
from math import pi

from aotgen.core.geometry import Mesh, seeded
from aotgen.layout.street_height import BASE
from aotgen.props.craft import shift


@dataclass(frozen=True)
class Site:
    """冻结布局中的坐标、局部平面转角与预留地边界，单位为米。"""

    name: str
    origin: tuple
    rotation: float
    bounds: tuple

    def outline(self):
        left, south, right, north = self.bounds
        return [(left, south), (right, south), (right, north), (left, north)]


SITES = (
    Site("Coach", (-18, -151), pi, (-29, -161, -7, -141)),
    Site("Wright", (-92.75, -100), -pi / 2, (-97, -110, -88.5, -91)),
    Site("Dyer", (-153, -51), 0, (-155.7, -53, -150.35, -49)),
    Site("Garden", (-280.25, -29), 0, (-285, -35, -275.5, -23)),
)


def footprints():
    """返回四块道具区的逆时针外框，供物理路径避让。"""
    return [s.outline() for s in SITES]


def features(spec, plan, lod):
    """细节档 0 与预览档 1 使用相同场地，返回带独立种子的部件。"""
    from . import coach, wright, dyer, garden

    if lod not in (0, 1) or plan["seed"] != 845 or plan["mode"] != "compact":
        raise ValueError("请使用第 02 批紧凑地块与种子 845")
    if spec["district"]["inner_gate_m"][1] != 184.282:
        raise ValueError("城门基线已改变")
    for site, module in zip(SITES, (coach, wright, dyer, garden), strict=True):

        def part(suffix):
            key = "Trade_" + site.name + "_" + suffix
            return key, Mesh(seeded(plan["seed"], key), lod)

        for key, m in module.pieces(part):
            shift(m, 0, (*site.origin, BASE), (0, 0, site.rotation))
            yield key, m
