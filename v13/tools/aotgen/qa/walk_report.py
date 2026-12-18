"""街区实测编排。只读打开本版主文件，分进程记录两种载入方式和绘制数据。"""

import argparse
from hashlib import sha256
import json
import math
import os
from pathlib import Path
from statistics import median
import subprocess
import tempfile
import time

from aotgen.walk.route import VIEWS


QA = Path(__file__).resolve().parent
BUDGETS = QA.parents[2] / "spec/budgets.json"
LOAD_LIMIT_S = 180
DRAW_LIMIT_S = 420
MODEL = "shiganshina-m2.blend"
DAY_MODEL = "shiganshina-m3.blend"
LIFE_MODEL = "shiganshina-m4.blend"
LOADS = ("background", "foreground")
TITLES = dict(background="后台", foreground="前台")
REFERENCE_MS = {"G1": 30.9, "G2": 19.7}
MODES = {
    "solid": ("实体", "solid_material_color_ms_max"),
    "material": ("材质", "eevee_preview_ms_max"),
}
MARK = {"pass": "通过", "fail": "未通过", "not_measured": "未测"}


def _read(path):
    return json.loads(path.read_text(encoding="utf8"))


def _hidden():
    if os.name != "nt":
        return {}
    startup = subprocess.STARTUPINFO()
    startup.dwFlags |= subprocess.STARTF_USESHOWWINDOW
    startup.wShowWindow = subprocess.SW_HIDE
    return dict(startupinfo=startup)


def _model(out):
    models = [
        out / name for name in (MODEL, DAY_MODEL, LIFE_MODEL) if (out / name).is_file()
    ]
    if len(models) > 1:
        raise ValueError("街区版本须分目录测量")
    return models[0] if models else out / MODEL


def _life_identity(out):
    """仅绑定实际参与 M4 测速的工程、清单和导航，目录移动不影响复核。"""
    raw = (out / "build_manifest.json").read_bytes()
    if json.loads(raw).get("milestone") != "M4":
        raise ValueError("M4 工程与构建清单版本不匹配")
    return dict(
        manifest_sha256=sha256(raw).hexdigest(),
        blend_sha256=sha256((out / LIFE_MODEL).read_bytes()).hexdigest(),
        navigation_file_sha256=sha256(
            (out / "navigation.json").read_bytes()
        ).hexdigest(),
    )


def _check_life_view(run, manifest):
    # 视口含单元和布景组。只核实有完整的单元数量且全为中档，布景组数取决于布局。
    visible = run.get("visible_lods", {})
    count = visible.get("LOD1")
    if (
        set(visible) != {"LOD1"}
        or type(count) is not int
        or count < manifest["cell_count"]
    ):
        raise ValueError("M4 测速须使用默认 LOD1 视口")


def _stamp_life(out, work, identity, run):
    if identity != _life_identity(out):
        raise ValueError("M4 测速期间工程、清单或导航发生变化，请重新测量")
    _check_life_view(run, _read(out / "build_manifest.json"))
    # 在子进程全部退出后统一关联三份记录，摘要计算不占用任何一次测量的时间。
    stamp = dict(identity, measurement_ns=time.time_ns())
    for name in ("walk_bench", *("load_" + mode for mode in LOADS)):
        path = work / (name + ".json")
        data = dict(_read(path), **stamp)
        path.write_text(
            json.dumps(data, indent=2, ensure_ascii=False, allow_nan=False) + "\n",
            encoding="utf8",
            newline="\n",
        )


def _verify_life(out, manifest, run, loads):
    _check_life_view(run, manifest)
    measured = run.get("measurement_ns")
    if type(measured) is not int or measured <= 0:
        raise ValueError("M4 测速记录缺少本轮标识，请重新测量")
    expected = dict(_life_identity(out), measurement_ns=measured)
    for record in (run, *loads.values()):
        if not expected.items() <= record.items():
            raise ValueError("M4 测速记录并非当前工程的同一轮测量")


def measure(blender, out):
    """三个独立新进程分别测后台、前台、GPU 路线。失败即停止，不混用旧测量。"""
    model = _model(out).resolve(strict=True)
    if "第十二版" in model.parts or model.parent != out.resolve():
        raise ValueError("仅可测量第十三版独立工程")
    identity = _life_identity(out) if model.name == LIFE_MODEL else None
    args = [
        str(blender.resolve(strict=True)),
        "--factory-startup",
        "--disable-autoexec",
    ]
    scene = [str(model), "--python-exit-code", "2", "-P"]
    with tempfile.TemporaryDirectory(dir=out, prefix="measure-") as tmp:
        work = Path(tmp)
        for mode in LOADS:
            path = work / f"load_{mode}.json"
            cmd = args + (["-b"] if mode == "background" else []) + scene
            options = _hidden()
            subprocess.run(
                [
                    *cmd,
                    str(QA / "walk_load.py"),
                    "--",
                    str(path),
                    str(time.perf_counter_ns()),
                ],
                check=True,
                timeout=LOAD_LIMIT_S,
                **options,
            )
            if _read(path)["mode"] != mode:
                raise RuntimeError(f"{mode} 载入状态不符")
        path = work / "walk_bench.json"
        # 前台窗口使用独立输入输出句柄，避免宿主终端状态影响长时间绘制。
        with (work / "draw.log").open("wb") as stream:
            subprocess.run(
                [*args, *scene, str(QA / "walk_bench.py"), "--", str(path)],
                check=True,
                timeout=DRAW_LIMIT_S,
                stdin=subprocess.DEVNULL,
                stdout=stream,
                stderr=subprocess.STDOUT,
                **_hidden(),
            )
        run = _read(path)
        if run["status"] != "complete":
            pending = (
                "材质预览"
                if "walk" in run
                else "步行"
                if "solid" in run
                else "实体视图"
            )
            phase = run.get("phase", pending)
            reason = run.get("error", "窗口提前退出，未生成完整记录")
            raise RuntimeError(f"离屏测试中断 {phase} {reason}")
        if identity:
            _stamp_life(out, work, identity, run)
        for item in work.glob("*.json"):
            item.replace(out / item.name)


def _status(value):
    return "pass" if value else "fail"


def _check(observed, limit, minimum=False):
    return dict(
        observed=observed,
        limit=limit,
        direction="min" if minimum else "max",
        status=_status(observed >= limit if minimum else observed <= limit),
    )


def _validate_angles(run, budget):
    if run["resolution_px"] != budget["resolution_px"] or run["status"] != "complete":
        raise ValueError("测速分辨率不符或数据未完成")
    count = budget["angles"]
    if len(set(run["yaw_deg"])) != count or run["warmups_per_view"] <= 0:
        raise ValueError("视口转角不足或未预热")
    modes = [*MODES]
    if "material_repeat" in run:
        modes.append("material_repeat")
    for mode in modes:
        views = run[mode]["views"]
        for key in VIEWS:
            row = views[key]
            values = row["angles_ms"]
            if len(values) != count or any(
                not math.isfinite(x) or x <= 0 for x in values
            ):
                raise ValueError(f"缺失或无效的角度采样 {mode}/{key}")
            if row["median_ms"] != median(values):
                raise ValueError(f"视口中位数不符 {mode}/{key}")
        if run[mode]["median_ms"] != max(views[k]["median_ms"] for k in VIEWS):
            raise ValueError(f"最慢机位中位数不符 {mode}")


def _metrics(run, loads, budget):
    _validate_angles(run, budget)
    walk = run["walk"]
    frames = walk["frames_ms"]
    if not walk["crossings"] or len(frames) != walk["frame_count"] or not frames:
        raise ValueError("步行样本或越界记录缺失")
    if min(frames) <= 0 or round(1000 * len(frames) / sum(frames), 3) != walk["fps"]:
        raise ValueError("步行平均帧率与帧时记录不符")
    if max(frames[c["index"]] for c in walk["crossings"]) != walk["max_crossing_ms"]:
        raise ValueError("跨单元停顿与原始帧时不符")
    metrics = {
        key: _check(run[mode]["median_ms"], budget[key])
        for mode, (_, key) in MODES.items()
    }
    metrics["solid_walk_fps_min"] = _check(
        walk["fps"], budget["solid_walk_fps_min"], True
    )
    metrics["cell_pause_ms_max"] = _check(
        walk["max_crossing_ms"], budget["cell_pause_ms_max"]
    )
    for mode, load in loads.items():
        metrics[f"{mode}_open_s_max"] = _check(load["ready_s"], budget["open_s_max"])
        metrics[f"{mode}_peak_memory_gb_max"] = _check(
            load["peak_rss_bytes"] / 1e9, budget["peak_memory_gb_max"]
        )
    metrics["blend_mb_max"] = _check(
        loads["foreground"]["blend_bytes"] / 1e6, budget["blend_mb_max"]
    )
    return metrics


def _renders(out, budget, day=False, life=False):
    shots = {}
    names = (
        [p + "_" + k for p in ("morning", "evening") for k in (*VIEWS, "Garrison")]
        if day
        else [*VIEWS, "Measure"]
    )
    if life:
        from .compare import IDS

        names = ["morning_" + key for key in (*VIEWS, *IDS)]
        manifest_sha = sha256((out / "build_manifest.json").read_bytes()).hexdigest()
    for name in names:
        file = out / (name + ".json")
        if not file.exists():
            shots[name] = {"status": "not_measured"}
            continue
        row = _read(file)
        if row["id"] != name or not (out / (name + ".png")).is_file():
            raise ValueError(f"镜头记录或图片不符 {name}")
        if life and (
            row.get("manifest_sha256") != manifest_sha
            or row.get("png_sha256")
            != sha256((out / (name + ".png")).read_bytes()).hexdigest()
            or row.get("preset") != "morning"
            or row.get("camera") != name.removeprefix("morning_")
            or not math.isfinite(row["seconds"])
            or row["seconds"] <= 0
        ):
            raise ValueError(f"M4 镜头、耗时或摘要与当前工程不符 {name}")
        exact = (
            row["resolution"] == budget["resolution_px"]
            and row["samples"] == budget["samples_max"]
        )
        reference = (
            row["seconds"] <= budget["reference_seconds_max"]
            and row["device"] == budget["device"]
        )
        shots[name] = dict(**row, status=_status(exact and reference))
    return shots


def collect(out):
    """复算预算并组装完整数据。缺少实测记录、工程不匹配或样本不完整时失败。"""
    manifest = _read(out / "build_manifest.json")
    run = _read(out / "walk_bench.json")
    budgets = _read(BUDGETS)
    loads = {key: _read(out / f"load_{key}.json") for key in LOADS}
    model = _model(out)
    life = model.name == LIFE_MODEL
    if life:
        _verify_life(out, manifest, run, loads)
    for key, load in loads.items():
        if load["mode"] != key or load["blend_bytes"] != model.stat().st_size:
            raise ValueError(f"加载数据不属于当前工程 {key}")
        if load["object_count"] != manifest["object_count"]:
            raise ValueError(f"场景对象数与构建清单不符 {key}")
    metrics = _metrics(run, loads, budgets["realtime"])
    day = model.name == DAY_MODEL
    renders = _renders(out, budgets["offline"], day, life)
    asset_size = sum(
        file.stat().st_size for file in (out / "v13/assets").rglob("*.blend")
    )
    return dict(
        milestone="M4" if life else "M3" if day else "M2",
        budgets=budgets,
        metrics=metrics,
        realtime_status=_status(
            all(item["status"] == "pass" for item in metrics.values())
        ),
        loads=loads,
        linked_asset_bytes=asset_size,
        object_count=manifest["object_count"],
        material_count=len(manifest["materials"]),
        v12_city_solid_ms=REFERENCE_MS,
        levels=manifest["levels"],
        renders=renders,
        **run,
    )


def _loading(r):
    m = r["metrics"]
    fg = r["loads"]["foreground"]
    size = m["blend_mb_max"]
    lines = [
        "## 文件与打开时间",
        "",
        f"主文件 {size['observed']:.3f} MB，预算 ≤ {size['limit']} MB，{MARK[size['status']]}。随附资产库合计 {r['linked_asset_bytes'] / 1e6:.3f} MB，含备用变体。主场景对象 {r['object_count']:,} 个，材质 {r['material_count']} 个，外部图像 {fg['texture_count']} 张，解码占用估算 {fg['texture_bytes'] / 1e6:.3f} MB。",
        "",
        "| 方式 | 读入 s | 就绪 s | 上限 s | 峰值工作集 GB | 上限 GB | 结果 |",
        "|---|---:|---:|---:|---:|---:|---|",
    ]
    for mode, load in r["loads"].items():
        seconds = m[f"{mode}_open_s_max"]
        rss = m[f"{mode}_peak_memory_gb_max"]
        ok = all(item["status"] == "pass" for item in (seconds, rss))
        lines.append(
            f"| {TITLES[mode]} | {load['file_s']:.3f} | {load['ready_s']:.3f} | {seconds['limit']} | {rss['observed']:.3f} | {rss['limit']} | {MARK[_status(ok)]} |"
        )
    lines.extend(
        [
            "",
            "两次均新开进程，计时含启动和加载外链。后台就绪以视图层更新结束计，前台隐藏窗口，另含首次同步重绘。保留系统文件缓存。峰值取该进程截至就绪的工作集，不含显存与后续离线渲染。MB 和 GB 按十进制计。",
            "",
            "| 层级 | 网格（独立 / 展开） | 独立多边形 | 展开多边形 | 展开三角形 |",
            "|---|---:|---:|---:|---:|",
        ]
    )
    for lod, level in r["levels"].items():
        lines.append(
            f"| {lod} | {level.get('unique_meshes', level['meshes']):,} / {level['meshes']:,} | {level.get('unique_faces', level['faces']):,} | {level['faces']:,} | {level['triangles']:,} |"
        )
    visible = "、".join(f"{lod} × {count}" for lod, count in r["visible_lods"].items())
    lines.extend(
        [
            "",
            f"测速视口显示 {visible}，统计单元集合与布景集合。离线渲染使用 LOD0。每层各单元仅放置一次，网格不含碰撞体和摄影辅助物。",
        ]
    )
    return lines


def _viewport(r):
    budget = r["budgets"]["realtime"]
    width, height = r["resolution_px"]
    lines = [
        "## 视口与步行",
        "",
        f"{r['blender']} · {r['gpu']} · {width} × {height}。每机位先单独预热 {r['warmups_per_view']} 次，再从 −6° 到 +6° 测足 {budget['angles']} 个角度。每帧 GPU 离屏绘制后同步读回。实体使用材质颜色，材质预览使用 EEVEE，视口采样设置为 {r.get('eevee_view_samples') or '未记录'}。",
        "",
        "| 机位 | 实体中位 ms | 材质中位 ms | v12 实体参考 ms |",
        "|---|---:|---:|---:|",
    ]
    for name in VIEWS:
        solid, mat = (r[key]["views"][name]["median_ms"] for key in MODES)
        lines.append(
            f"| {name} | {solid:.3f} | {mat:.3f} | {REFERENCE_MS.get(name, '—')} |"
        )
    lines.extend(
        [
            "",
            "v12 取仓库 README 城区主街与石桥的历史记录，当时从 13 帧中去掉前 3 帧，场景和机位也有差异，仅供参考。此处用六个机位中最慢的中位数判定。",
            "",
        ]
    )
    for mode, (name, key) in MODES.items():
        item = r["metrics"][key]
        lines.append(
            f"- {name}最慢机位 {r[mode]['slowest_view']}，{item['observed']:.3f} ms，预算 ≤ {item['limit']} ms，{MARK[item['status']]}。"
        )
    if "material_repeat" in r:
        repeat = r["material_repeat"]
        lines.append(
            f"- 紧接着按相同方法重测材质预览，最慢机位 {repeat['slowest_view']} 为 {repeat['median_ms']:.3f} ms。复测仅供判断首轮开销，不替代首轮判定。"
        )
    walk = r["walk"]
    fps = r["metrics"]["solid_walk_fps_min"]
    pause = r["metrics"]["cell_pause_ms_max"]
    lines.extend(
        [
            f"- 主街往返并过桥返回，全程 {walk['distance_m']:.2f} m，{walk['frame_count']:,} 帧。平均 {walk['fps']:.2f} fps，预算 ≥ {fps['limit']} fps，{MARK[fps['status']]}。",
            f"- 帧时中位数 {walk['median_ms']:.3f} ms，第 95 百分位 {walk['p95_ms']:.3f} ms，全程最大 {walk['max_ms']:.3f} ms。",
            f"- 双向越界 {len(walk['crossings'])} 次，跨格帧最长 {walk['max_crossing_ms']:.3f} ms，预算 ≤ {pause['limit']} ms，{MARK[pause['status']]}。",
            "",
            f"路测每帧最多走 {walk['max_interval_m']:.2f} m。帧时包括落脚、碰撞索引增量更新、视图矩阵、绘制和同步读回。浏览层保持稳定，按需更新相邻单元碰撞数据。计时不含桌面合成、鼠标键盘事件和定时器等待。实际交互还会受窗口尺寸与后台负载影响。",
        ]
    )
    return lines


def _offline(report):
    budget = report["budgets"]["offline"]
    lines = [
        "## 离线出图",
        "",
        f"Cycles {budget['device']}，1920 × 1080，采样上限 {budget['samples_max']}，单张参考 ≤ {budget['reference_seconds_max']} s。未测项目不计通过。",
        "",
        "| 镜头 | 焦距 mm | 设备 | 分辨率 | 采样上限 | 自适应阈值 | 秒 | 参考 |",
        "|---|---:|---|---|---:|---:|---:|---|",
    ]
    for name, row in report["renders"].items():
        result = MARK[row["status"]]
        if row["status"] == "not_measured":
            lines.append(f"| {name} | — | — | — | — | — | — | {result} |")
            continue
        w, h = row["resolution"]
        lines.append(
            f"| {name} | {row['lens_mm']:.1f} | {row['device']} | {w} × {h} | {row['samples']} | {row['threshold']:.3f} | {row['seconds']:.3f} | {result} |"
        )
    return lines


def write_report(out):
    """生成可查原始样本的 JSON 和简明 Markdown，返回同一份结果。"""
    report = collect(out)
    lines = [
        "# M4　希干希纳街区布景与步行测速"
        if report["milestone"] == "M4"
        else "# M3　希干希纳晨昏街区测速"
        if report["milestone"] == "M3"
        else "# M2　希干希纳白模街区测速",
        "",
        f"**浏览预算{MARK[report['realtime_status']]}**。离线出图单独核对。逐角、逐帧和每次跨格记录见 [bench.json](bench.json)。",
        "",
        *_loading(report),
        "",
        *_viewport(report),
        "",
        *_offline(report),
        "",
    ]
    (out / "bench.md").write_text("\n".join(lines), encoding="utf8", newline="\n")
    (out / "bench.json").write_text(
        json.dumps(report, ensure_ascii=False, indent=2, allow_nan=False) + "\n",
        encoding="utf8",
        newline="\n",
    )
    return report


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("blender", type=Path)
    parser.add_argument("out", type=Path)
    parser.add_argument("--measure", action="store_true")
    args = parser.parse_args()
    out = args.out.resolve(strict=True)
    if "第十二版" in out.parts or not _model(out).is_file():
        raise ValueError("目标必须是第十三版街区输出目录")
    if args.measure:
        measure(args.blender, out)
    report = write_report(out)
    print(report["milestone"] + "_BENCH", report["realtime_status"], flush=True)


if __name__ == "__main__":
    main()
