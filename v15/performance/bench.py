"""继承 V14 全城基准的 GPU 读回、跨区和失碰检查，增加四条郊外路径。"""

import sys
from pathlib import Path
import bpy

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "v14"))
from city.walk import bench, cases

if __name__ == "__main__":
    cases.SECTIONS = (*cases.SECTIONS, "hill", "mill", "north_fields", "south_fields")
    if tuple(cases.SECTIONS) != tuple(bench.route.core.PASSES) + (
        "hill",
        "mill",
        "north_fields",
        "south_fields",
    ):
        raise ValueError("步行路线顺序不符")
    bpy.app.timers.register(bench.Trial().run, first_interval=0.42)
