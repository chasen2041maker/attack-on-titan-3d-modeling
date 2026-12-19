"""根据终版实测写出可复查的数据表，拒绝把试跑记录当作完整测试。"""

from pathlib import Path
import hashlib
import sys
import json

from performance.run import verify
from performance.measure import verify as check_viewport
from gallery.album import PLATES, plate

WALK_KEYS = {
    "m4": "样板街区",
    "gates": "两道城门",
    "quay": "码头与桥",
    "west": "西翼街巷",
    "inside": "室内进出",
    "turns": "四格交点折返",
    "bridge_turns": "桥头折返",
    "hill": "老栎山丘",
    "mill": "风磨坊",
    "north_fields": "北方原野",
    "south_fields": "南方远征道",
}


def read(folder, key):
    return json.loads((folder / (key + ".json")).read_bytes())


def sha(path):
    with path.open("rb") as file:
        return hashlib.file_digest(file, "sha256").hexdigest()


def line(row):
    return "| " + " | ".join(str(v) for v in row) + " |"


def walk_table(walk):
    sections = walk["walk"]
    count = sum(len(r["frames_ms"]) for r in sections.values())
    worst = min(sections, key=lambda k: sections[k]["fps"])
    slowest = max(sections, key=lambda k: sections[k]["max_crossing_ms"])
    stalled = sum(ms > 100 for r in sections.values() for ms in r["frames_ms"])
    worst_ms = max(max(r["frames_ms"]) for r in sections.values())
    text = [
        "## 连续行走\n",
        f"共 {count:,} 帧，{len(sections)} 段。最慢一段为 `{worst}`，平均 {sections[worst]['fps']:.2f} fps。最长跨格帧发生在 `{slowest}`，用时 {sections[slowest]['max_crossing_ms']:.2f} ms。统计所有行走帧时，最大 {worst_ms:.2f} ms，超过 100 ms 的共 {stalled} 帧。",
        "",
        "| 路段 | 米 | 帧数 | fps | P50 ms | P95 ms | 最大 ms | 跨格次数 | 跨格最大 ms | 切档帧 |",
        "|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|",
    ]
    for key, row in sections.items():
        name = WALK_KEYS[key.removesuffix("_return")] + (
            " 回程" if key.endswith("_return") else ""
        )
        values = [f"{row[k]:.2f}" for k in ("fps", "p50_ms", "p95_ms", "max_ms")]
        text.append(
            line(
                [
                    name,
                    round(row["distance_m"], 2),
                    len(row["frames_ms"]),
                    *values,
                    len(row["crossings"]),
                    round(row["max_crossing_ms"], 2),
                    len(row["changes"]),
                ]
            )
        )
    text.extend(
        [
            "",
            "以上为 Blender 1280 × 720 实体视图。帧时含碰撞、分档、绘制和显卡读回。截图摘要和逐楼号审计另计。回程沿同一路线反向通过。测量不包含屏幕刷新等待、其他应用或高分辨率显示器的额外耗时。",
        ]
    )
    return "\n".join(text)


def viewport_table(walk, view):
    groups = [
        ("步行实体", walk, 33),
        ("精模实体", view["solid"], 33),
        ("精模材质预览", view["material"], 66),
        ("精模材质复测", view["repeat"], 66),
    ]
    rows = [
        "## 固定机位与资源\n",
        "每档 27 个视点，每个视点转动 13 个角度，列出机位中位数最慢的一项。材质模式在预热后测量，首次编译耗时不在表内。",
        "",
        "| 档位 | 最慢机位 | 中位 ms | 上限 ms | 结果 |",
        "|---|---|---:|---:|---|",
    ]
    for title, data, budget in groups:
        who = max(data["views"], key=lambda k: data["views"][k]["p50_ms"])
        ms = data["views"][who]["p50_ms"]
        if ms != data["max_static_ms"]:
            raise ValueError(("统计不一致", title))
        rows.append(
            line([title, who, f"{ms:.3f}", budget, "达标" if ms <= budget else "超出"])
        )
    rows += [
        "",
        "| 档位 | 进程峰值 GB | 整卡起始 MiB | 整卡采样峰值 MiB |",
        "|---|---:|---:|---:|",
    ]
    for label, data in (("步行", walk), ("摄影", view)):
        rows.append(
            line(
                [
                    label,
                    round(data["peak_working_set_bytes"] / 1e9, 3),
                    data["gpu0_before_mib"],
                    data["gpu0_peak_mib"],
                ]
            )
        )
    rows += [
        "",
        f"步行进程至可测状态 {walk['open_s']:.3f} 秒。记录来自 Blender {walk['blender']}。本机 Windows 显示设备为 GTX 1650 4 GB，显卡工具按秒记录整卡占用，包含桌面和其他程序。单独测得的实体、材质与离线结果不可互换。",
    ]
    return "\n".join(rows)


def image_table(folder):
    lines = [
        "## 镜头\n",
        "精渲采用 Cycles CUDA 自适应采样，1080p 单张参考上限 900 秒。巡查图用于看位置与构图。",
        "",
        "| 位置 | 镜头 | 宽度 | 采样上限 | 秒 |",
        "|---|---:|---:|---:|---:|",
    ]
    for spec in PLATES:
        info = plate(folder, spec)
        key = info["name"]
        meta = read(folder, "frames/" + key)
        lines.append(
            line(
                [
                    f"[{info['title']}](frames/{key}.png)",
                    f"{info['lens']:g} mm",
                    info["width"],
                    info["samples"],
                    meta["seconds"],
                ]
            )
        )
    return "\n".join(lines)


def trial(folder):
    sample = folder / "viewport-limited.json"
    if not sample.exists():
        return ""
    v = read(folder, "viewport-limited")
    check_viewport(v, folder / "shiganshina-city.blend", v["start_utc"])
    if v["samples"] != 1 or v["viewport_texture_limit"] != "CLAMP_512":
        raise ValueError("低开销模式配置不符")
    return f"""## 预览设置对照

额外的 `Start-Preview.cmd` 只把交互视图贴图上限设为 512，EEVEE 预览降为 1 采样。没有改动正式渲染资产和几何。原始计时与 [低开销计时](viewport-limited.json) 分别保留。

相同 27 个机位，材质预览最慢中位数为 {v["material"]["max_static_ms"]:.2f} ms，重复测量为 {v["repeat"]["max_static_ms"]:.2f} ms，仍超出 66 ms 目标。峰值工作集 {v["peak_working_set_bytes"] / 1e9:.3f} GB，整卡采样峰值 {v["gpu0_peak_mib"]} MiB。建议自由查看时使用步行版。原精模保留完整贴图。

精模测速首次因视口配置接口缺失中断，恢复配置入口后从头复跑。失败记录未纳入表中。步行首次启动有一帧超过 100 ms，发生在主街首帧，跨格帧单独统计。"""


def geometry_table(folder):
    rows = [
        "## 模型与一致性\n",
        "两次从空目录构建，种子 845。复核对象和拓扑、变换、材质、贴图、散布、镜头及双向地形探针。场景摘要不依赖二进制保存时间和目录。",
        "",
        "| 档位 | 去重三角面 | 网格 | 双 UV | 郊外散布数 | 场景 SHA-256 |",
        "|---|---:|---:|---:|---:|---|",
    ]
    for label, mode in (("摄影", "city"), ("步行", "walk")):
        d = read(folder, "check-" + mode)
        g = d["geometry"]
        rows.append(
            line(
                [
                    label,
                    f"{g['triangles']:,}",
                    g["meshes"],
                    g["dual_uv_meshes"],
                    d["landscape"]["instances"],
                    d["scene_sha256"],
                ]
            )
        )
    rows += [
        "",
        "单 UV 对象是精模的云影辅助面。去重面数不等于实例展开面数。城外同种同档共享原型。建筑沿 50 米格切档，植物按重点区域预选档位，离开区域时不会动态换成近景树。",
        "",
        "| 文件 | MB | SHA-256 |",
        "|---|---:|---|",
    ]
    for name in (
        "shiganshina-city",
        "shiganshina-walk",
        "fields-city",
        "fields-walk",
        "scenery",
        "hill-oak-v15",
    ):
        p = folder / (name + ".blend")
        rows.append(line([p.name, round(p.stat().st_size / 1e6, 2), sha(p)]))
    return "\n".join(rows)


def publish(folder):
    verify(folder)
    if read(folder, "comparison")["status"] != "MATCH":
        raise ValueError("缺少独立复核")
    w = read(folder, "walk_bench")
    v = read(folder, "viewport")
    check_viewport(v, folder / "shiganshina-city.blend", v["start_utc"])
    route = read(folder, "probe")["routes"]["traverse"]
    visits = read(folder, "visits")
    summary = f"""# 希干希纳北坡与南郊 · 第十五版复核

[图册](index.html) · [方位图](atlas.html) · [转交复核](review.md)

范围是原有 966 栋城内建筑、两侧郊外道路、丘顶老栎、磨坊与农田。其他十一处城区只标了方位。三墙全境、米特拉斯、地下街、角色制作、UE 实机与 20 公里远景均未在本次验证。

从北端穿过两门到南端单程 {route[0]["distance_m"]:.2f} m，双向共 {sum(k["steps"] for k in route):,} 步。单步高差不超过 {max(k["max_dz_m"] for k in route):.5f} m。碰撞高度来自步行地形三角面。导览逻辑另以 {len(visits)} 个起点复验 {len(set(p["route"] for p in visits.values()))} 条路径，含十间室内。"""
    closing = """## 边界与复查

墙高 50 米。三墙的 140 / 320 / 480 公里是个人方案，墙间水平距离按十分之一处理，模型主墙半径 14 / 32 / 48 公里。只在希干希纳制作局部主墙与突出区。地块、墙厚、房间、植被、丘树地点和磨坊是美术推定。老栎用独立模型，其他树分 10 种、每种 3 个形态。远山仍是背景，田地分界和远树重复可见。

在精模中渲染，在步行版中用 F6 漫游。步行控制器限制在设定路面和郊外安全边界。桥、水闸、屋内和树干用近似碰撞，未逐个检查所有任意路线。已有城区内门两炮及弹药合并网格单件超预算、少量中档贴图密度偏差等继承项见上一版报告。独立导出文件只检查了 Blender 回读。

记录包括 [双构建对比](comparison.json)、[几何探针](probe.json)、[导览实走](visits.json)、[输入实测](walk_input.json)、[逐帧记录](walk_bench.json)、[精模记录](viewport.json)、[独立老栎](oak.json)、[导出说明](exchange/report.md)。"""
    sections = [
        summary,
        viewport_table(w, v),
        trial(folder),
        walk_table(w),
        image_table(folder),
        geometry_table(folder),
        closing,
    ]
    (folder / "report.md").write_text("\n\n".join(sections) + "\n", encoding="utf8")
    print("MEASURES", len(w["walk"]), len(w["views"]))


if __name__ == "__main__":
    publish(Path(sys.argv[1]))
