"""M2 河岸与城墙几何入口。全景、浏览层和碰撞共用同一套规格。"""

from aotgen.core.geometry import Mesh, seeded
from .waterfront_bridge import build_bridge
from .waterfront_boats import boats
from .waterfront_canal import build_canal, build_wharf
from .waterfront_height import (
    bridge_blockers,
    canal_blockers,
    wharf_blockers,
    waterblockers,
    walk_height,
)
from .waterfront_wall import wall_features

__all__ = ["features", "waterblockers", "walk_height"]


def features(spec, seed, lod, relief=False):
    """按固定顺序返回部件编号、城区坐标米制网格和二维凸阻挡面。"""
    if lod not in (0, 1, 2):
        raise ValueError("岸线仅提供 LOD0 至 LOD2")
    yield from wall_features(spec, seed, lod, relief=relief)
    for key, build, blockers in (
        ("SM_Canal", build_canal, canal_blockers),
        ("SM_Quay", build_wharf, wharf_blockers),
        ("SM_StoneBridge", build_bridge, bridge_blockers),
    ):
        mesh = Mesh(seeded(seed, key), lod)
        build(mesh, spec)
        yield key, mesh, blockers(spec)
    yield from boats(spec, seed, lod)
