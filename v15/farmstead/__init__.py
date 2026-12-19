"""农庄组件，正面朝南，单位为米。"""

from aotgen.core.geometry import Mesh, seeded

# 碰撞用最大半宽与半深，含门扇和凸出的基脚，风车的翼板和架空步廊另算。
FOOTPRINT = {
    "mill": (3.95, 3.95),
    "barn": (5.3, 7.3),
    "cottage": (4.3, 5.3),
    "cart": (1.05, 2.3),
    "fence": (1.5, 0.15),
    "haystack": (1.55, 1.55),
    "well": (1.3, 1.3),
}
ENVELOPE = {
    **FOOTPRINT,
    "mill": (11.4, 5.5),
    "barn": (5.9, 7.9),
    "cottage": (5, 6),
    "haystack": (1.65, 1.65),
    "well": (1.7, 1.55),
}
KINDS = tuple(FOOTPRINT)


def build(kind: str, variant: int, lod: int) -> Mesh:
    """返回一个落在局部原点的独立网格。类别取 KINDS，变体和细节档均为 0–2，越界报错。"""
    if kind not in KINDS or any(
        type(i) is not int or i not in range(3) for i in (variant, lod)
    ):
        raise ValueError(f"未知的农庄组件或档位 {(kind, variant, lod)}")
    mesh = Mesh(seeded(845, f"farmstead/{kind}/{variant}"), lod)
    if kind == "mill":
        from .windmill import windmill

        windmill(mesh, variant)
    elif kind in ("cottage", "barn"):
        from .buildings import residence

        residence(mesh, variant, kind == "barn")
    else:
        from .yard import OBJECTS

        OBJECTS[kind](mesh, variant)
    return mesh
