"""街坊道具目录。纯几何生成器不读取场景，供整街装配与单件导出共用。"""

from aotgen.core.geometry import Mesh, seeded
from . import cooperage, wharf, wheelwright, produce, draper, garden, joinery, yard

VARIANTS = ("A", "B")
VEGETATION = frozenset(("vine", "weeds", "reeds", "sapling"))
LABELS = {
    "barrel": "箍铁酒桶",
    "cask": "卧式木酿桶",
    "crate": "板条货箱",
    "chest": "包角储物箱",
    "sack": "束口麻袋",
    "bale": "捆扎布匹",
    "basket": "柳编提篮",
    "bucket": "汲水木桶",
    "rope": "盘绳",
    "net": "晾渔网",
    "ladder": "木梯",
    "anchor": "双爪铁锚",
    "fish_box": "鱼篓",
    "trunk": "旅行皮箱",
    "wagon": "四轮载货马车",
    "handcart": "双轮手推车",
    "wheelbarrow": "独轮土车",
    "wheel": "辐条车轮",
    "sled": "木拖撬",
    "stall": "雨篷货摊",
    "canopy": "挑檐凉篷",
    "bench": "街头长凳",
    "table": "折脚摊桌",
    "stool": "三足矮凳",
    "trough": "马槽",
    "water_tub": "石砌水槽",
    "board": "木框告示牌",
    "sign": "商号吊牌",
    "lantern": "铜框挂灯",
    "flag": "横杆长旗",
    "pennants": "节庆串旗",
    "counter": "货柜",
    "scale": "托盘天平",
    "apples": "红苹果筐",
    "pears": "青梨筐",
    "cabbages": "卷心菜盘",
    "carrots": "带缨胡萝卜",
    "bread": "烤面包盘",
    "fish": "鲜鱼盘",
    "cheese": "乳酪盘",
    "pumpkins": "南瓜筐",
    "wheat": "麦穗束",
    "herbs": "香草束",
    "bottles": "酒瓶箱",
    "pots": "陶罐盘",
    "clothesline": "晾衣绳",
    "laundry": "洗衣篮",
    "quilt": "搭晾棉被",
    "coop": "竹木鸡笼",
    "firewood": "劈柴堆",
    "chopping_block": "伐木砧",
    "saw_horse": "木马锯架",
    "tools": "铁匠工具架",
    "brush": "木把板刷",
    "rake": "木耙",
    "shovel": "铁铲",
    "broom": "麦秆扫帚",
    "spindle": "纺车",
    "washboard": "搓衣板",
    "screen": "竹篾隔屏",
    "flower_box": "窗台花箱",
    "planter": "花盆",
    "vine": "沿墙藤蔓",
    "weeds": "墙脚野草",
    "reeds": "水边芦苇",
    "sapling": "庭前小树",
    "sacks": "粮袋堆",
    "crates": "货箱堆",
    "barrel_stack": "堆叠木桶",
    "fence": "木栅栏",
    "logs": "短圆木垛",
    "rock": "岸边石块",
    "rubble": "墙根碎石",
}


def asset_id(key, variant):
    """根据目录键和 A/B 返回不带细节后缀的资产名；无效组合抛错。"""
    if key not in LABELS or variant not in VARIANTS:
        raise ValueError(f"无此道具 {key!r} {variant!r}")
    prefix = "VG" if key in VEGETATION else "PR"
    return (
        prefix + "_" + "".join(part.title() for part in key.split("_")) + "_" + variant
    )


def make(key, variant, lod=0, seed=845):
    """用目录键、变体、0–2 档和场景种子生成米制 Mesh，未知键名或层级报错。"""
    name = asset_id(key, variant)
    if lod not in (0, 1, 2):
        raise ValueError("道具只有三个细节层级")
    mesh = Mesh(seeded(seed, name), lod)
    for group in (
        cooperage,
        wharf,
        wheelwright,
        produce,
        draper,
        garden,
        joinery,
        yard,
    ):
        if key in group.BUILDERS:
            group.BUILDERS[key](mesh, variant == "B")
            break
    else:
        raise KeyError(key)
    xs, ys, zs = zip(*mesh.verts)
    x0, y0, z0 = (min(xs) + max(xs)) / 2, (min(ys) + max(ys)) / 2, min(zs)
    mesh.verts = [(x - x0, y - y0, z - z0) for x, y, z in mesh.verts]
    return mesh
