"""第 06 批十间室内的独立器物，统一原点在底面外包矩形中心，朝向为局部 −Y。"""

from aotgen.core.geometry import Mesh, seeded

VARIANTS = ("A", "B", "C")
ITEMS = (
    (
        ("knead_bench", "揉面案"),
        ("bread_oven", "拱砖焙炉"),
        ("bread_board", "麦包切板"),
        ("tart", "烤果馅饼"),
        ("flour_sieve", "木圈面筛"),
        ("butter_dish", "黄油盅"),
    ),
    (
        ("cutting_table", "裁布长案"),
        ("warp_loom", "立式手织机"),
        ("thread_reel", "缠线轴"),
        ("trim_roll", "织带卷"),
        ("shears", "裁布剪"),
        ("pin_cushion", "插针垫"),
    ),
    (
        ("glaze_cabinet", "釉料屉柜"),
        ("pot_rack", "陶器陈列架"),
        ("pitcher", "釉彩水罐"),
        ("bowls", "圈足叠碗"),
        ("jar", "双耳陶瓮"),
        ("ewer", "长嘴壶"),
    ),
    (
        ("scribe_desk", "抄写长桌"),
        ("folio_shelf", "藏书格架"),
        ("codex", "皮面装帧册"),
        ("scroll", "封缄卷轴"),
        ("inkwell", "鹅笔墨座"),
        ("quarto", "摊页抄本"),
    ),
    (
        ("pine_table", "松木饭桌"),
        ("berth", "帷幔木床"),
        ("potage", "浓汤配木勺"),
        ("mug", "带柄陶杯"),
        ("candle", "短烛灯台"),
        ("spoons", "木匙筒"),
    ),
    (
        ("sideboard", "镶铜餐边柜"),
        ("throne_chair", "软垫高背椅"),
        ("goblet", "银脚高杯"),
        ("mantel_clock", "鎏铜座钟"),
        ("jewel_case", "珠宝匣"),
        ("candelabra", "多枝烛台"),
    ),
    (
        ("gutting_block", "鱼案"),
        ("curing_frame", "挂鱼风干架"),
        ("float", "软木浮标"),
        ("hook_line", "延绳钩具"),
        ("knife", "剖鱼刀砧"),
        ("salt_crock", "粗盐罐"),
    ),
    (
        ("shaving_bench", "刨床"),
        ("gouge_rack", "凿具立架"),
        ("plane", "木工手刨"),
        ("square", "曲尺"),
        ("mallet", "木榔头"),
        ("auger", "手钻"),
    ),
    (
        ("swage_table", "锻铜台"),
        ("brazier", "鼓风炉"),
        ("kettle", "吊提铜锅"),
        ("tongs", "锻夹"),
        ("rivets", "铆钉盒"),
        ("crucible", "耐火坩埚"),
    ),
    (
        ("dispatch_desk", "签收台"),
        ("freight", "捆带货垛"),
        ("ledger", "系带账本"),
        ("stamp", "铜印台"),
        ("weights", "砝码座"),
        ("labels", "货签索牌"),
    ),
)


def catalog():
    """返回按房间、类别、变体排列的独立记录。尺寸是布置上限，承托平面为相对底面的米数。"""
    records = {}
    for room, group in enumerate(ITEMS):
        for index, (kind, label) in enumerate(group):
            mount, w, d, h = ("top", 0.33, 0.42, 0.49)
            if index == 0:
                mount, w, d, h = ("counter", 1.60, 0.68, 0.90)
            elif index == 1:
                mount, w, d, h = (
                    "floor",
                    2.12 if kind == "berth" else 1.65,
                    0.95,
                    2.40,
                )
            title = "".join(word.title() for word in kind.split("_"))
            for variant in VARIANTS:
                records[f"WI_{title}_{variant}"] = dict(
                    type=kind,
                    label=label,
                    room=room,
                    variant=variant,
                    mount=mount,
                    width=w,
                    depth=d,
                    height=h,
                    support=[h] if mount == "counter" else [],
                )
    return records


def model(key, lod):
    """输入目录中的标识与 0/1 档，返回独立米制网格。未知标识抛 KeyError，无效档位抛 ValueError。"""
    from . import counters, fixtures, goods

    if lod not in (0, 1):
        raise ValueError("室内道具只提供精模和步行两档")
    row = catalog()[key]
    m = Mesh(seeded(845, key), lod)
    i = VARIANTS.index(row["variant"])
    if row["mount"] == "counter":
        counters.build(m, row["room"], i)
    elif row["mount"] == "floor":
        fixtures.build(m, row["room"], i)
    else:
        goods.build(m, row["type"], i)
    x, y, z = zip(*m.verts)
    ox, oy, oz = (min(x) + max(x)) / 2, (min(y) + max(y)) / 2, min(z)
    m.verts = [(x - ox, y - oy, z - oz) for x, y, z in m.verts]
    return m
