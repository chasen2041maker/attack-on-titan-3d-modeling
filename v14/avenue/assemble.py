"""Blender 命令行构建入口。"""

from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "v13/tools"))

from avenue.scene import create


if __name__ == "__main__":
    origin, folder, mode = sys.argv[sys.argv.index("--") + 1 :]
    if mode not in ("walk", "avenue"):
        raise ValueError(mode)
    create(Path(origin).resolve(), Path(folder).resolve(), mode == "walk")
