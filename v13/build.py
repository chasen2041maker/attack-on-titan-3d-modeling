"""第十三版构建入口。支持选址、药剂铺、白模、晨昏着色和街区布景。"""

import argparse
from pathlib import Path
import shutil
import subprocess
import sys


ROOT = Path(__file__).resolve().parent
BLENDER_VERSION = (4, 5, 17)
CHECK_TIMEOUT_SECONDS = 120


def arguments(argv):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--target", choices=["sample_block", "facade"], required=True)
    parser.add_argument("--milestone", choices=["M2", "M3", "M4"], default="M4")
    parser.add_argument("--preset", choices=["morning", "evening", "both"])
    parser.add_argument(
        "--export-layer", action="store_true", help="建库时整体关闭 Blender 材质增强层"
    )
    parser.add_argument(
        "--stage",
        choices=[
            "spec",
            "assets",
            "dress",
            "assemble",
            "build",
            "render",
            "report",
            "all",
        ],
        default="all",
    )
    parser.add_argument(
        "--offline", action="store_true", help="只校验本地贴图和烘焙，不下载"
    )
    parser.add_argument("--cpu", action="store_true", help="显存不足时显式回退至 CPU")
    parser.add_argument("--shots", nargs="+")
    parser.add_argument("--seed", type=int, default=845)
    parser.add_argument("--spec", type=Path, default=ROOT / "spec")
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument(
        "--plan", type=Path, help="附加生成 M0 叠加图，使用冻结的 plan.png"
    )
    opts = parser.parse_args(argv)
    if opts.preset is None:
        opts.preset = (
            "morning"
            if opts.milestone == "M4" and opts.target == "sample_block"
            else "both"
        )
    if opts.stage == "dress" and (
        opts.milestone != "M4" or opts.target != "sample_block"
    ):
        parser.error("布景阶段仅支持 M4 街区")
    if opts.target == "facade" and opts.stage == "spec":
        parser.error("spec 仅用于样板街区规格校验")
    allowed = (
        {"detail", "facade", "roof", "scale"}
        if opts.target == "facade"
        else {"G1", "G2", "G3", "G4", "G5", "G6"}
    )
    if opts.target == "sample_block" and opts.milestone == "M2":
        allowed.add("Measure")
    if opts.target == "sample_block" and opts.milestone == "M3":
        allowed.add("Garrison")
    if opts.target == "sample_block" and opts.milestone == "M4":
        sys.path.insert(0, str(ROOT / "tools"))
        from aotgen.qa.compare import IDS

        allowed.update(IDS)
    if opts.shots and not set(opts.shots) <= allowed:
        parser.error(f"机位应选自 {sorted(allowed)}")
    return opts


def main():
    """使用指定 Blender 建模。规格检查可直接在 Python 下运行。"""
    if "bpy" in sys.modules:
        import bpy

        if (
            bpy.app.version != BLENDER_VERSION
            or not bpy.app.background
            or bpy.data.filepath
            or "--factory-startup" not in sys.argv
        ):
            raise RuntimeError("请用指定的 Blender 4.5.17 在后台从出厂设置启动")
        argv = sys.argv[sys.argv.index("--") + 1 :]
        opts = arguments(argv)
        if opts.target == "sample_block" and opts.stage != "spec":
            sys.path.insert(0, str(ROOT / "tools"))
            if opts.milestone == "M4":
                from aotgen.core.lived import build as build_district
            elif opts.milestone == "M3":
                from aotgen.core.daycycle import build as build_district
            else:
                from aotgen.core.district import build as build_district

            build_district(opts)
            return
        if opts.target == "facade":
            sys.path.insert(0, str(ROOT / "tools"))
            from aotgen.core.produce import build

            build(opts)
            return
        # JSON Schema 由本机 Python 校验，不改动 Blender 附带的解释器。
        python = shutil.which("python")
        if not python:
            raise RuntimeError("需在 PATH 提供安装了 jsonschema 的 Python")
        subprocess.run(
            [python, str(ROOT / "build.py"), *argv],
            check=True,
            timeout=CHECK_TIMEOUT_SECONDS,
        )
        return
    options = arguments(sys.argv[1:])
    if options.target != "sample_block" or options.stage != "spec":
        raise RuntimeError("场景生成需要 Blender 4.5.17 LTS")
    sys.path.insert(0, str(ROOT / "tools"))
    from aotgen.core.plan import run

    run(options.spec, options.seed, options.out, ROOT, options.plan)


if __name__ == "__main__":
    main()
