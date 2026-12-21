"""空目录准备。唯一的城市输入为 M4 资产和 02 批紧凑布局，不读取上一版的大工程。"""

from pathlib import Path
import shutil
import sys


sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "v14"))
sys.path.insert(1, str(Path(__file__).resolve().parents[1] / "v13/tools"))
from city.build import prepare

HERE = Path(__file__).resolve().parent


def stage(m4, compact, folder):
    prepare(m4, compact, folder, restrained=True)
    runtime = folder / "walk"
    (runtime / "route.py").rename(runtime / "base_route.py")
    (runtime / "detail.py").rename(runtime / "display.py")
    for file in ("start", "route", "ground", "material", "gate_panel"):
        shutil.copyfile(HERE / "reach" / (file + ".py"), runtime / (file + ".py"))
    shutil.copyfile(HERE / "reach" / "detail.py", runtime / "detail.py")
    shutil.copyfile(HERE / "reach" / "Start-Preview.cmd", folder / "Start-Preview.cmd")
    print("V15_READY", folder)


if __name__ == "__main__":
    stage(*map(Path, sys.argv[1:]))
