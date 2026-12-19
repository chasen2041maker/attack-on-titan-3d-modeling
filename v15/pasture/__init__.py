"""希干希纳墙外草本与田埂植物。原点位于根茎中心，坐标以米计。"""

from aotgen.core.geometry import Mesh, seeded

from .palette import COLORS

KINDS = ("meadow", "flowers", "wheat", "verge", "fern")
__all__ = ["KINDS", "COLORS", "patch", "hedge"]


def _mesh(name, variant, lod):
    for value in (variant, lod):
        if type(value) is not int or not 0 <= value <= 2:
            raise ValueError("草甸变体和精度档位须为 0、1 或 2")
    return Mesh(seeded(845, f"pasture-{name}-{variant}"), lod)


def patch(kind: str, variant: int, lod: int) -> Mesh:
    """生成边长两米的草甸或作物网格。kind 见 KINDS，变体与档位均为 0–2，其他输入抛 ValueError。"""
    from .meadow import wild
    from .wheat import field
    from .fern import dell

    if kind not in KINDS:
        raise ValueError(f"未知的草地类型 {kind}")
    model = _mesh(kind, variant, lod)
    if kind == "wheat":
        field(model, variant)
    elif kind == "fern":
        dell(model)
    else:
        wild(model, kind)
    return model


def hedge(variant: int, lod: int) -> Mesh:
    """沿 X 轴生成一段有叶和果实的树篱。变体与档位均为 0–2，其他输入抛 ValueError。"""
    from .hedge_row import row

    model = _mesh("hedge", variant, lod)
    row(model)
    return model
