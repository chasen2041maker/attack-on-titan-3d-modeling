"""M1 材质色稿与实拍表面索引，统一使用十六进制 sRGB 中间调。"""

from typing import NamedTuple


class Finish(NamedTuple):
    """记录逻辑槽、材料名称、底图、色稿、粗糙度与纹理强度。"""

    master: str
    label: str
    scan: str
    tone: str
    roughness: float
    contrast: float
    normal: float
    weather: float
    repeat: float = 1.0
    metal: float = 0.0


# 以实拍灰度的近似线性平均值作为染色基准，微观明暗取自原图。
MID = {
    "RoughWood": (0.132, 0.51),
    "FineWood": (0.033, 0.89),
    "Plaster": (0.249, 0.91),
    "Stone": (0.295, 0.85),
    "Iron": (0.016, 0.56),
    "Linen": (0.394, 0.66),
}
FINISH = {
    "plaster": Finish(
        "M_Plaster", "旧石灰", "Plaster", "e2d7bf", 0.83, 0.64, 0.70, 1.0, 1.35
    ),
    "ochre": Finish(
        "M_Plaster", "土黄抹灰", "Plaster", "dac5a3", 0.84, 0.69, 0.72, 0.99, 1.4
    ),
    "wood": Finish(
        "M_Timber", "老橡木", "RoughWood", "594132", 0.65, 0.87, 0.80, 0.72, 1.75
    ),
    "wood2": Finish(
        "M_Timber", "烟熏栗木", "RoughWood", "80573d", 0.62, 0.91, 0.72, 0.66, 1.9
    ),
    "oak": Finish(
        "M_Timber", "蜜色橡木", "FineWood", "a87648", 0.54, 1.13, 1.68, 0.52, 2.3
    ),
    "dark": Finish(
        "M_Timber", "深木缝", "FineWood", "2d231f", 0.80, 0.85, 1.3, 0.3, 2.0
    ),
    "teal": Finish(
        "M_Timber", "旧绿漆", "RoughWood", "405e58", 0.63, 0.67, 0.68, 0.80, 2.1
    ),
    "red": Finish(
        "M_Timber", "退色红漆", "RoughWood", "8b4335", 0.64, 0.68, 0.68, 0.82, 2.25
    ),
    "roof": Finish(
        "M_RoofTile", "铁红瓦", "Stone", "814e40", 0.76, 1.04, 0.54, 0.71, 1.65
    ),
    "roof2": Finish(
        "M_RoofTile", "日晒瓦", "Stone", "8d5948", 0.83, 1.03, 0.56, 0.76, 1.8
    ),
    "roof3": Finish(
        "M_RoofTile", "烟熏瓦", "Stone", "77453a", 0.74, 1.08, 0.55, 0.75, 1.7
    ),
    "roof4": Finish(
        "M_RoofTile", "旧烧瓦", "Stone", "865042", 0.81, 1.02, 0.61, 0.73, 1.9
    ),
    "stone": Finish("M_Stone", "暖灰石", "Stone", "998875", 0.84, 1.24, 0.99, 1.0),
    "stone2": Finish("M_Stone", "灰白石", "Stone", "b5a38a", 0.84, 1.16, 0.91, 0.95),
    "stone3": Finish("M_Stone", "青灰石", "Stone", "706d63", 0.81, 1.3, 1.04, 1.0),
    "brick": Finish("M_Stone", "熟砖", "Stone", "794738", 0.85, 1.12, 0.98, 0.81, 1.47),
    "mortar": Finish("M_Stone", "旧灰缝", "Plaster", "887964", 0.9, 0.85, 1, 0.82),
    "iron": Finish("M_Metal", "锻铁", "Iron", "454241", 0.45, 1.86, 2, 0.71, 2, 0.74),
    "brass": Finish(
        "M_Metal", "旧黄铜", "Iron", "ba8743", 0.33, 1.5, 1.24, 0.48, 2, 0.86
    ),
    "glass": Finish(
        "M_Glass", "窗玻璃", "Iron", "fafcfb", 0.029, 0.06, 0.08, 0.045, 1.2
    ),
    "bottle": Finish(
        "M_Glass", "墨绿药瓶", "Iron", "376047", 0.16, 0.28, 0.57, 0.16, 2
    ),
    "tonic": Finish("M_Glass", "茶色药瓶", "Iron", "89502e", 0.16, 0.26, 0.52, 0.16, 2),
    "amber": Finish("M_Emission", "暖芯", "Iron", "ffa74f", 0.53, 0.37, 0.57, 0.04),
    "linen": Finish(
        "M_Fabric", "米白亚麻", "Linen", "d9c7a4", 0.76, 0.86, 0.70, 0.29, 4.35
    ),
    "bread": Finish(
        "M_Food", "烘烤麦包", "Plaster", "be7634", 0.73, 0.89, 0.88, 0.08, 2.6
    ),
    "leaf": Finish("M_Leaf", "深橄榄叶", "Stone", "4b6029", 0.64, 1.1, 0.47, 0.12, 3),
    "leaf2": Finish("M_Leaf", "黄绿叶", "Stone", "88943d", 0.59, 0.98, 0.40, 0.12, 3),
    "flower": Finish(
        "M_Leaf", "赭红花瓣", "Plaster", "c44b31", 0.66, 0.6, 0.25, 0.09, 3
    ),
    "ceramic": Finish(
        "M_Ceramic", "手工陶釉", "Plaster", "d8ccb2", 0.34, 0.36, 0.32, 0.22, 2.4
    ),
    "cobble": Finish("M_Cobble", "铺路石", "Stone", "887f70", 0.78, 1.47, 1, 0.69, 1.8),
    "dirt": Finish(
        "M_DirtRoad", "泥土路", "Stone", "836a4d", 0.9, 1.47, 1.15, 0.7, 1.5
    ),
}

MASTER = {key: finish.master for key, finish in FINISH.items()}
MASTER_SLOTS = tuple(sorted(set(MASTER.values()) | {"M_WallMasonry", "M_Water"}))
