"""各树种的林缘成树形态。高度和冠半径以米为单位，冠基用比例表示。"""

from dataclasses import dataclass
from random import Random

from aotgen.core.geometry import seeded


@dataclass(frozen=True)
class Habit:
    """枝条的生长规则与轮廓参数。按原型修改，不在场景中缩放。"""

    species: str
    height: float
    spread: float
    girth: float
    base: float
    leader: float
    lift: float
    dome: float
    drift: float
    density: float
    leaf_width: float
    branches: int
    seed: int
    ancient: bool = False


# 轴高、冠幅半径、胸高半径、分叉比、主轴占比、枝梢抬头、圆顶宽度、向光偏移、叶量与叶宽。
SHAPES = {
    "oak": (13.6, 5.7, 0.42, 0.186, 0.70, 0.217, 0.92, 0.53, 1.06, 0.55, 17),
    "beech": (16.1, 5.3, 0.37, 0.186, 0.795, 0.193, 1.28, 0.27, 1.14, 0.64, 18),
    "linden": (13.6, 4.6, 0.35, 0.137, 0.79, 0.203, 1.15, 0.25, 1.04, 0.72, 17),
    "ash": (16.8, 5.7, 0.34, 0.274, 0.712, 0.28, 1.11, 0.67, 0.82, 0.375, 15),
    "birch": (14.8, 3.47, 0.186, 0.182, 0.84, 0.152, 1.21, 0.83, 0.82, 0.51, 16),
    "poplar": (20.1, 2.07, 0.271, 0.145, 0.739, 0.258, 1.35, 0.19, 1.10, 0.68, 19),
    "willow": (12.5, 5.76, 0.48, 0.193, 0.65, 0.29, 0.79, 0.49, 1.22, 0.183, 15),
    "spruce": (19.3, 3.59, 0.34, 0.076, 0.986, 0.019, 0.67, 0.123, 0.94, 0.23, 14),
    "fir": (17.9, 3.92, 0.33, 0.104, 0.977, 0.041, 0.8, 0.151, 1.1, 0.26, 13),
    "pine": (18.4, 4.28, 0.347, 0.373, 0.927, 0.083, 1.37, 0.74, 0.93, 0.21, 10),
}
SPECIES = tuple(SHAPES)
CONIFERS = frozenset(("spruce", "fir", "pine"))
ELDER = Habit(
    "oak",
    14.8,
    9.45,
    0.955,
    0.182,
    0.678,
    0.243,
    0.967,
    0.843,
    1.0,
    0.518,
    23,
    seeded(845, "Warden"),
    True,
)


def habit(species, variant):
    """同龄树也改变自然树势和枝序。未知树种或变体不在 0–2 会抛 ValueError。"""
    if species not in SHAPES or type(variant) is not int or variant not in range(3):
        raise ValueError((species, variant))
    seed = seeded(845, f"Woodland_{species}_{variant}")
    rng = Random(seed)
    height, spread, girth, base, axis, lift, dome, drift, density, width, count = (
        SHAPES[species]
    )
    scale = (1.0, 0.806, 1.084)[variant]
    return Habit(
        species,
        height * scale,
        spread * scale * (1, 1.09, 0.951)[variant],
        girth * scale,
        base * rng.uniform(0.91, 1.13),
        axis,
        lift,
        dome,
        drift * (1, 1.4, 0.76)[variant],
        density,
        width,
        count,
        seed,
    )
