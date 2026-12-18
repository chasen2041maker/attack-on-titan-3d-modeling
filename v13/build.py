"""第十三版唯一构建入口。M0 仅开放规格校验和定位清单。"""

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
    parser.add_argument("--target", choices=["sample_block"], required=True)
    parser.add_argument("--stage", choices=["spec"], required=True)
    parser.add_argument("--seed", type=int, default=845)
    parser.add_argument("--spec", type=Path, default=ROOT / "spec")
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument(
        "--plan", type=Path, help="附加生成 M0 叠加图，使用冻结的 plan.png"
    )
    return parser.parse_args(argv)


def main():
    """只接受显式的规格阶段，校验失败时返回非零退出码。"""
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
        arguments(argv)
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
    sys.path.insert(0, str(ROOT / "tools"))
    from aotgen.core.plan import run

    run(options.spec, options.seed, options.out, ROOT, options.plan)


if __name__ == "__main__":
    main()
