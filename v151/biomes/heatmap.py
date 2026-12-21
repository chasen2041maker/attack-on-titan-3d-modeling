"""同一网格和颜色刻度绘制两期林密度，另附按树种分类的逐株位置图。"""

from collections import Counter
from math import floor
from reach import groves
from city.outskirts.river import bend

GRID_M = 50
CELL_PX = 8
HALF = 240
SCALE = CELL_PX / GRID_M
ORIGIN = 1500
PANEL_Y = 180
RAMP = ("#d6ddc5", "#b4c9a9", "#7ca98a", "#397764", "#155044", "#063934")
STEPS = (1, 3, 6, 10, 18, 30)
HABITAT = ("#027a98", "#a2642e", "#448054")
INK = "#1c3932"


def histogram(points):
    bins = Counter((floor(x / GRID_M), floor(y / GRID_M)) for k, (x, y, z) in points)
    if any(not (-30 <= x < 30 and -30 <= y < 30) for x, y in bins):
        raise ValueError("散布超出热力图范围")
    return bins


def xy(x, y):
    return f"{(ORIGIN + x) * SCALE:.1f},{(ORIGIN - y) * SCALE:.1f}"


def caption(x, y, line, size=16, ink=INK, weight=400):
    return f'<text x="{x}" y="{y}" font-size="{size}" fill="{ink}" font-weight="{weight}">{line}</text>'


def density(points):
    for (x, y), n in sorted(histogram(points).items()):
        color = RAMP[sum(n >= t for t in STEPS) - 1]
        yield f'<rect x="{HALF + x * CELL_PX}" y="{HALF - (y + 1) * CELL_PX}" width="8" height="8" fill="{color}"/>'


def families(points):
    for k, (x, y, z) in points:
        i = 0 if k in groves.BANK_TREES else 1 if k in groves.HIGHLAND_TREES else 2
        px, py = xy(x, y).split(",")
        yield f'<circle cx="{px}" cy="{py}" r="1.15" fill="{HABITAT[i]}" opacity=".9"/>'


def geography(channel):
    for x in (80, 160, 240, 320, 400):
        yield f'<path d="M{x},0v480M0,{x}h480" stroke="#31564a" opacity=".13" stroke-width=".65"/>'
    line = []
    for y in range(197, 1411, 6):
        _, lo, hi = bend(channel, y - channel.north)
        line.append(xy((lo + hi) / 2, y))
    yield f'<polyline points="{" ".join(line)}" fill="none" stroke="#78afbc" stroke-width="1.65"/>'
    radius = channel.shape.radius
    arc = radius * SCALE
    y = channel.shape.center
    yield f'<path d="M{xy(-radius, y)}a{arc},{arc} 0 0 0 {2 * arc},0 Z" fill="#d8cbb1" stroke="#735530" stroke-width="1.6"/>'
    edge = " ".join(xy(x, channel.shape.front(x)) for x in range(-1500, 1501, 75))
    yield f'<polyline points="{edge}" stroke="#735530" stroke-width="1.8" fill="none"/>'
    yield caption(214, 244, "希干希纳", 13, "#5a4c37", 700)
    yield '<path d="M16,459h80M16,454v9M96,454v9" stroke="#173e34" stroke-width="2"/>'
    yield caption(25, 449, "500 m", 13)
    yield '<path d="M457,10l-6,20 6,-4 6,4Z" fill="#173e34"/>'
    yield caption(452, 45, "北", 12)


def panel(channel, x, title, line, points, by_species=False):
    yield f'<g transform="translate({x} {PANEL_Y})">'
    yield caption(0, -44, title, 22, INK, 700)
    yield caption(0, -15, line, 16, "#486058")
    yield '<rect width="480" height="480" fill="#edece2"/>'
    yield from families(points) if by_species else density(points)
    yield from geography(channel)
    yield "</g>"


def draw(channel, source, points, old, new, target):
    charts = [
        '<svg xmlns="http://www.w3.org/2000/svg" width="1560" height="798" viewBox="0 0 1560 798" font-family="Microsoft YaHei, Noto Sans CJK SC, sans-serif">',
        '<rect width="1560" height="798" fill="#fbfaf5"/>',
        caption(36, 55, "希干希纳城郊   /   林分与水岸", 32, INK, 700),
        caption(
            36,
            88,
            "正北朝上。两版使用同一 50 米见方网格、同一色阶。密集格指格内至少有 10 株乔木。",
            17,
            "#56675f",
        ),
    ]
    for x, label, data, dots in (
        (36, "01   改前   V15", old, source),
        (540, "02   改后   V15.1", new, points),
    ):
        charts.extend(
            panel(
                channel,
                x,
                label,
                f"乔木 {data['trees']:,} 株　·　其中密集格内占 {data['dense_cell_pct']:.1f}%",
                dots,
            )
        )
    charts.extend(
        panel(
            channel,
            1044,
            "03   改后树种分带",
            f"另有野灌木 {new['scrub']:,} 株，蕨类 {new['fern']:,} 簇",
            points,
            True,
        )
    )
    charts.append(caption(36, 709, "每格乔木数", 16, INK, 700))
    for i, color in enumerate(("#edece2", *RAMP)):
        left = 151 + 118 * i
        charts.append(
            f'<rect x="{left}" y="693" width="27" height="18" fill="{color}"/>'
        )
        charts.append(
            caption(
                left + 35,
                708,
                ("0", "1–2", "3–5", "6–9", "10–17", "18–29", "≥ 30")[i],
                15,
            )
        )
    for i, name in enumerate(("柳与杨", "松、杉", "其他阔叶树")):
        left = 1051 + i * 144
        charts.append(f'<circle cx="{left}" cy="702" r="7" fill="{HABITAT[i]}"/>')
        charts.append(caption(left + 16, 708, name, 16))
    charts.append(
        caption(
            36,
            761,
            "统计范围为城郊景观层，含丘顶老栎，不计城内庭院树和灌草。棕线为城墙，蓝线为河道。林分与树种分布为建模推定。",
            16,
            "#586660",
        )
    )
    charts.append("</svg>")
    target.write_text("\n".join(charts) + "\n", encoding="utf8")
