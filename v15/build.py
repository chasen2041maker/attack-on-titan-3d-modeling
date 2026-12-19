"""从 M4 资产与冻结的紧凑地块在新目录重建 V15，随后独立复核。"""

import argparse
from dataclasses import dataclass
import os
from pathlib import Path
import subprocess
import sys

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
MODES = ("walk", "city")
FINALS = ("Tree", "Oaks", "Mill", "Bird")
REVIEWS = (
    "Highland",
    "Harvest",
    "Crest",
    "Farm",
    "Vale",
    "MillClose",
    "LongRoad",
    "Dawn",
    "G1",
    "G2",
    "Evening",
    "City",
    "Rose",
)
M4_FILES = (
    "lots.json",
    "navigation.json",
    "dressing.json",
    "v13/assets/street_library.json",
)
PLAN_FILES = ("plan.json", "house_colliders.json")
STEP_SECONDS = 3600
RENDER_SECONDS = 6 * STEP_SECONDS
BENCH_SECONDS = 4 * STEP_SECONDS


@dataclass(frozen=True)
class _Step:
    title: str
    argv: tuple
    outputs: tuple
    timeout: int = STEP_SECONDS


def _python(script, *args):
    return (sys.executable, "-B", HERE / script, *args)


def _blender(executable, script, *args, scene=None):
    model = (scene,) if scene else ()
    return (
        executable,
        "-b",
        "--factory-startup",
        "--disable-autoexec",
        *model,
        "--python-exit-code",
        "3",
        "-P",
        HERE / script,
        "--",
        *args,
    )


def _rebuild(args):
    out, m4, blender = args.output, args.m4, args.blender
    yield _Step(
        "准备地块和步行脚本",
        _python("prepare.py", m4, args.compact, out),
        (
            *PLAN_FILES,
            "walk/start.py",
            "walk/city.json",
            "T_AvenueTracks.png",
            "T_WestRuts.png",
        ),
    )
    yield _Step(
        "制作素材库",
        _blender(blender, "catalog.py", m4, out),
        ("scenery.blend", "assets.json"),
    )
    for mode in MODES:
        yield _Step(
            f"重建城区 {mode}",
            _blender(blender, "base.py", m4, out, mode),
            (f"shiganshina-base-{mode}.blend",),
        )
    # 步行地形同时生成两份工程共用的高度与路线，必须在组装之前完成。
    for mode in MODES:
        navigation = ("walk/relief.bin", "walk/exterior.json") if mode == "walk" else ()
        yield _Step(
            f"重建城外 {mode}",
            _blender(blender, "land.py", m4, out, mode),
            (
                f"fields-{mode}.blend",
                f"layout-{mode}.json",
                f"land-{mode}.json",
                *navigation,
            ),
        )
    for mode in MODES:
        base = out / f"shiganshina-base-{mode}.blend"
        yield _Step(
            f"合并场景 {mode}",
            _blender(blender, "compose.py", out, mode, scene=base),
            (f"shiganshina-{mode}.blend",),
        )


def _verify(args):
    out, blender = args.output, args.blender
    for mode in MODES:
        scene = out / f"shiganshina-{mode}.blend"
        report = f"check-{mode}.json"
        yield _Step(
            f"重新打开并检查 {mode}",
            _blender(
                blender, "checks/inspect_scene.py", out, out / report, scene=scene
            ),
            (report,),
        )
    yield _Step("双向走测", _python("probe_route.py", out), ("probe.json",))
    command = _blender(
        blender, "exchange/export.py", out / "scenery.blend", out / "exchange"
    )
    reports = ("exchange/manifest.json", "exchange/report.md")
    yield _Step("导出并回读静态样品", command, reports)
    yield _Step("独立复核交换文件", (*command, "--verify-only"), reports)
    yield _Step(
        "绘制方位复核图", _python("atlas/chart.py", out), ("anchors.json", "atlas.html")
    )

    tree = out / "hill-oak-v15.blend"
    yield _Step("提取老栎精模", _blender(blender, "exchange/oak.py", out), (tree.name,))
    yield _Step(
        "重开独立老栎",
        _blender(
            blender,
            "exchange/oak.py",
            out,
            "--verify-only",
            out / "oak.json",
            scene=tree,
        ),
        ("oak.json",),
    )


def _optional(args):
    out, blender = args.output, args.blender
    if args.render:
        for quality, keys in (("final", FINALS), ("review", REVIEWS)):
            # expose.py 的首个位置参数保留给素材目录，第二个才是输出根。
            command = _blender(
                blender,
                "expose.py",
                args.m4,
                out,
                quality,
                *keys,
                scene=out / "shiganshina-city.blend",
            )
            files = tuple(
                f"frames/{key}.{ext}" for key in keys for ext in ("png", "json")
            )
            yield _Step(f"渲染 {quality}", command, files, RENDER_SECONDS)
        yield _Step("组装图册", _python("gallery/album.py", out), ("index.html",))
    if args.benchmark:
        yield _Step(
            "步行版前台实测及校验",
            _python("performance/run.py", blender, out),
            ("walk_input.json", "walk_bench.json"),
            BENCH_SECONDS,
        )
        yield _Step(
            "精模视口实测",
            _python("performance/measure.py", blender, out),
            ("viewport.json",),
            BENCH_SECONDS,
        )


def _inputs(args):
    if not args.blender.is_file():
        raise FileNotFoundError(f"找不到 Blender 可执行文件 {args.blender}")
    for folder, files in ((args.m4, M4_FILES), (args.compact, PLAN_FILES)):
        for name in files:
            if not (folder / name).is_file():
                raise FileNotFoundError(f"缺少输入 {folder / name}")
    for name in ("v13/assets/materials", "textures"):
        if not (args.m4 / name).is_dir():
            raise FileNotFoundError(f"缺少 M4 目录 {args.m4 / name}")


def _parse(argv):
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    parser.add_argument(
        "--blender", type=Path, required=True, help="Blender 4.5.17 可执行文件"
    )
    parser.add_argument("--m4", type=Path, required=True, help="第十三版 M4 完整目录")
    parser.add_argument(
        "--compact", type=Path, required=True, help="第十四版 compact 目录"
    )
    parser.add_argument("--output", type=Path, required=True, help="尚不存在的输出目录")
    parser.add_argument(
        "--render", action="store_true", help="追加 4 张正式图和 13 张审阅图（CUDA）"
    )
    parser.add_argument(
        "--benchmark", action="store_true", help="追加前台步行版性能测试"
    )
    args = parser.parse_args(argv)
    try:
        args.blender = args.blender.expanduser().resolve()
        args.m4 = args.m4.expanduser().resolve()
        args.compact = args.compact.expanduser().resolve()
        _inputs(args)
        out = args.output.expanduser()
        if out.is_symlink() or out.exists():
            parser.error(f"请使用尚不存在的新目录 {out}")
        args.output = out.resolve()
        if any(args.output.is_relative_to(root) for root in (args.m4, args.compact)):
            parser.error("请在 M4 和 compact 输入目录之外另建输出")
    except (OSError, RuntimeError) as error:
        parser.error(str(error))
    return args


def _run(step, out):
    env = os.environ.copy()
    env.update(
        PYTHONUTF8="1",
        PYTHONDONTWRITEBYTECODE="1",
        PYTHONPATH=os.pathsep.join(map(str, (HERE, ROOT / "v14", ROOT / "v13/tools"))),
    )
    subprocess.run(
        list(map(str, step.argv)), check=True, cwd=ROOT, env=env, timeout=step.timeout
    )
    for name in step.outputs:
        path = out / name
        if not path.is_file() or not path.stat().st_size:
            raise OSError(f"未生成有效文件 {path}")


def main(argv=None):
    """读取命令行参数并按顺序构建。成功返回 0，执行失败返回 1，参数不合法时退出码为 2。"""
    args = _parse(argv)
    plan = (*_rebuild(args), *_verify(args), *_optional(args))
    title = "创建新目录"
    try:
        args.output.mkdir(parents=True, exist_ok=False)
        for index, step in enumerate(plan, 1):
            title = step.title
            print(f"[{index}/{len(plan)}] {title}", flush=True)
            _run(step, args.output)
    except (OSError, subprocess.SubprocessError) as error:
        print(f"{title}失败，已停止。{error}", file=sys.stderr)
        return 1
    print("V15_BUILD_OK", args.output, flush=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
