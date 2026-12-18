"""启动 M4 独立副本的石桥视口，仅改变当前会话的预览采样和眼位。"""

from pathlib import Path
import sys

import bpy

ROOT = Path(__file__).resolve().parent / "sample"
TARGET = ROOT / "shiganshina-m4.blend"
SAMPLES = {"optimized": 2, "original": 4}


def _bridge():
    ctx = bpy.context
    area = next(a for a in ctx.window.screen.areas if a.type == "VIEW_3D")
    region = next(r for r in area.regions if r.type == "WINDOW")
    with ctx.temp_override(area=area, region=region):
        result = bpy.ops.view3d.m2_view(view_id="G2")
        if result != {"FINISHED"}:
            raise RuntimeError("无法进入石桥视角")
        space = ctx.space_data
        space.shading.type = "MATERIAL"
        space.shading.use_scene_lights = False
        space.shading.use_scene_world = False
        area.tag_redraw()
    print("V14_BRIDGE", ctx.scene.camera.name, ctx.scene.eevee.taa_samples, flush=True)


def main(mode):
    """从本目录启动的前台场景注册街区步行工具，模式仅支持双采样和原四采样。"""
    if bpy.app.version != (4, 5, 17) or bpy.app.background:
        raise RuntimeError("请使用 Blender 4.5.17 LTS 前台启动")
    if not TARGET.samefile(bpy.data.filepath) or mode not in SAMPLES:
        raise ValueError("石桥包或模式无效")
    sys.path.insert(0, str(ROOT))
    try:
        from walk.controls import register

        register(TARGET)
    finally:
        sys.path.pop(0)
    bpy.context.scene.eevee.taa_samples = SAMPLES[mode]
    # 等待原启动器进入主街后，再切换到未移动过的 G2。
    bpy.app.timers.register(_bridge, first_interval=0.65)


if __name__ == "__main__":
    main(sys.argv[sys.argv.index("--") + 1])
