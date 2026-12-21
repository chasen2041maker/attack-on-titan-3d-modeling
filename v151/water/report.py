"""从两档 Blender 实测结果编排水闸射线、船体包络、沿线净空，校验失败时拒绝出具报告。"""

import json
from pathlib import Path
import sys


def read(folder, mode):
    raw = json.loads((folder / f"water-{mode}.json").read_bytes())
    if (
        raw["status"] != "PASS"
        or raw["name"] != f"shiganshina-{mode}.blend"
        or raw["units"] != "m"
    ):
        raise ValueError(("复核文件版本或状态有误", mode))
    if len(raw["boats"]) != 3 or len(raw["closed_rays"]) != 5:
        raise ValueError(("船或探测方向数量不符", mode))
    if any(r["hits"] != r["samples"] or r["samples"] <= 0 for r in raw["closed_rays"]):
        raise ValueError(("闭闸存在透光射线", mode))
    if raw["open_passage"]["hits"] or raw["open_passage"]["samples"] < 1:
        raise ValueError(("通航位被挡", mode))
    return raw


def value(z):
    return f"{z:.3f}" if z is not None else "上方敞开"


def table(data):
    rows = [
        "| 位置 | 中线对称净宽 | 有效净高 | 顶部余量 | 水深 | 龙骨下余量 |",
        "|---|---:|---:|---:|---:|---:|",
    ]
    last = None
    for section in data["sections"]:
        low, high = section["y_range_m"]
        if last is not None and low != last:
            raise ValueError("净空采样区间不连续")
        last = high
        cells = [section["section"]]
        for label in (
            "centered_width_m",
            "freeboard_m",
            "vertical_margin_m",
            "depth_m",
            "keel_margin_m",
        ):
            number = section[label]
            if number is not None and number <= 0:
                raise ValueError(("净空不足", section["section"], label))
            cells.append(value(number))
        rows.append("| " + " | ".join(cells) + " |")
    if len(rows) < 3:
        raise ValueError("净空复核缺少实测区段")
    return rows


def gate(data):
    rays = data["closed_rays"]
    shots = sum(row["samples"] for row in rays)
    hits = sum(row["hits"] for row in rays)
    full = data["closed_passage"]
    empty = data["open_passage"]
    return [
        f"闭合时底缘标高 {data['closed_bottom_m']:.3f} m，沿 Z 轴提升 {data['lift_m']:.3f} m 后底缘标高为 {data['raised_bottom_m']:.3f} m。",
        "",
        f"从主墙北侧朝城内测试。在闸口全宽和河床至拱顶的范围内，分别取正向、上下、左右共五组射线。闭闸命中 **{hits:,} / {shots:,}**，命中率 {hits / shots:.2%}。",
        "",
        f"中央 17 m 宽通航窗单独复测。闭闸命中 {full['hits']:,} / {full['samples']:,}，开闸命中 {empty['hits']:,} / {empty['samples']:,}。",
        "",
    ]


def boats(data):
    rows = ["| 驳船 | 长 | 外包宽 | 吃水 | 水面以上高度 |", "|---|---:|---:|---:|---:|"]
    for b in data["boats"]:
        values = [b["id"]] + [
            value(b[k]) for k in ("length_m", "beam_m", "draft_m", "air_draft_m")
        ]
        rows.append("| " + " | ".join(values) + " |")
    return rows


def publish(folder):
    lines = [
        "# 北水闸与无桅驳船 · 复验记录",
        "",
        "码头北向经水闸进入玛利亚墙内。石桥在码头以南，作为额外的反向通行检查。尺寸单位为米，Z 轴向上。各段数值均取实测最小值。",
        "",
        "闸板默认关闭。选中 SluiceBlade 集合里的 SM_Sluice_Blade，在位置面板把 Z 设为 6.746 m 即可打开，恢复为 0 m 即可关闭。此操作只影响水道。",
        "",
    ]
    for mode, title in (("city", "摄影版"), ("walk", "步行版")):
        data = read(folder, mode)
        lines.extend(
            [
                f"## {title}",
                "",
                "[原始测量记录](water-" + mode + ".json)",
                "",
                *gate(data),
                *boats(data),
                "",
                *table(data),
                "",
            ]
        )
    lines.extend(
        [
            "## 读数范围",
            "",
            "测量船体包括防撞材和船上货物，不计岸上系缆。以常水面标高 −1.70 m 为基准，对最大外包宽、最大吃水和最高货物分别取保守值，垂直方向另扣 0.03 m 波动余量。",
            "",
            "沿 Y 轴从 23.3 m 到 204 m，纵向最大步距 0.21 m，横向最大步距 0.125 m。净宽在船体高度带内测量，取中线到两侧障碍物距离的较小值再乘二。上方敞开表示测点向上 40 m 内未击中测试物。",
            "",
            "使用场景已落盘的桥体、码头、岸墙、闸体、停泊船只和河床三角面检测。射线命中率说明几何遮挡情况。此表只覆盖静态、直行和中线对齐的模型条件，未模拟转向、流体、载重和水密性。",
            "",
        ]
    )
    (folder / "water.md").write_text("\n".join(lines), encoding="utf8")


if __name__ == "__main__":
    publish(Path(sys.argv[1]))
