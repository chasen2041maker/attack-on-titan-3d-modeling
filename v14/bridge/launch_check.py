"""额外验证便携启动器直达 G2，记录首次同步读回，独立于六机位主测试。"""

import hashlib
import json
from pathlib import Path
import sys
from time import perf_counter
import traceback

import bpy
import gpu

HERE = Path(__file__).resolve().parent


def _runtime():
    sys.path[:0] = [str(HERE), str(HERE.parents[1] / "v13/tools")]
    from aotgen.qa import walk_bench
    from diagnostics import _view
    from crossings import _save

    return walk_bench, _view, _save


base, _view, _save = _runtime()

FOLDER = Path(bpy.data.filepath).parent.parent
MODE = sys.argv[sys.argv.index("--") + 1]
SAMPLES = {"optimized": 2, "original": 4}
OUT = FOLDER / f"launch_{MODE}.json"
ROW = {"status": "running", "mode": MODE}


def _compile():
    try:
        return bpy.app.is_job_running("SHADER_COMPILATION")
    except (TypeError, ValueError) as exc:
        # 部分构建未向 Python 公开此作业枚举，保留不可用原因。
        return str(exc)


def _verify_order(off, space, region):
    from diagnostics import _prop_control

    groups = [
        (obj.instance_collection, list(obj.instance_collection.objects))
        for obj in list(bpy.context.visible_objects)
        if obj.get("aot_kind") == "instance" and obj.get("aot_lod") == "LOD1"
    ]

    def changed():
        return sum(list(group.objects) != items for group, items in groups)

    control = _view(off, space, region)
    restore, count = _prop_control()
    bpy.context.view_layer.update()
    isolated = _view(off, space, region)
    restore()
    bpy.context.view_layer.update()
    reordered = _view(off, space, region)
    different = changed()
    for group, items in groups:
        if list(group.objects) == items:
            continue
        for child in list(group.objects):
            group.objects.unlink(child)
        for child in items:
            group.objects.link(child)
    bpy.context.view_layer.update()
    restored = _view(off, space, region)
    ROW["order"] = dict(
        count=count,
        control=control,
        isolated=isolated,
        reordered=reordered,
        changed_groups=different,
        restored=restored,
        missing_groups=changed(),
    )


def _rounds():
    ctx = bpy.context
    if ctx.scene.camera.name != "G2" or ctx.scene.eevee.taa_samples != SAMPLES[MODE]:
        raise RuntimeError("入口未选中石桥或采样数错误")
    assets = [
        Path(bpy.path.abspath(lib.filepath)).resolve() for lib in bpy.data.libraries
    ]
    assets.extend(
        Path(bpy.path.abspath(image.filepath, library=image.library)).resolve()
        for image in bpy.data.images
        if image.source == "FILE" and image.filepath and not image.packed_file
    )
    missing = [
        str(path)
        for path in assets
        if not path.is_file() or not path.is_relative_to(FOLDER / "sample")
    ]
    if missing:
        raise RuntimeError(f"便携包缺文件 {missing[:3]}")
    ROW.update(
        camera=ctx.scene.camera.name,
        samples=ctx.scene.eevee.taa_samples,
        lods=base._details(),
        libraries=len(bpy.data.libraries),
        source=hashlib.sha256(Path(bpy.data.filepath).read_bytes()).hexdigest(),
        missing=missing,
        resolution_px=[base.WIDTH, base.HEIGHT],
    )
    off = gpu.types.GPUOffScreen(base.WIDTH, base.HEIGHT)
    try:
        space = ctx.space_data
        if space.shading.type != "MATERIAL":
            raise RuntimeError("启动器未使用材质模式")
        region = ctx.region
        pose = list(base._camera("G2"))[base.COUNT // 2]
        ROW["compile"] = {"before": _compile()}
        start = perf_counter()
        base._draw(off, space, region, *pose)
        ROW["direct_ms"] = round((perf_counter() - start) * 1000, 3)
        ROW["compile"]["first_draw"] = _compile()
        ROW["first"] = _view(off, space, region, "G2")
        ROW["compile"]["first_sweep"] = _compile()
        yield base.COMPILE_WAIT_S
        ROW["compile"]["after_wait"] = _compile()
        for view in ("G2", "G1"):
            ROW[view] = _view(off, space, region, view)
            ROW[view + "_repeat"] = _view(off, space, region, view)
            ROW["compile"][view] = _compile()
        base._draw(off, space, region, *pose)
        ROW["image_sha256"] = _save(off, FOLDER, f"launch_{MODE}")
        if MODE == "original":
            _verify_order(off, space, region)
        ROW["status"] = "complete"
    finally:
        off.free()


def _run():
    ctx = bpy.context
    try:
        area = next(a for a in ctx.window.screen.areas if a.type == "VIEW_3D")
        region = next(r for r in area.regions if r.type == "WINDOW")
        with ctx.temp_override(area=area, region=region):
            return next(ROUNDS, None)
    finally:
        if (error := sys.exc_info()[1]) is not None:
            traceback.print_exc()
            ROW.update(status="failed", error=str(error))
        if ROW["status"] != "running":
            OUT.write_text(
                json.dumps(ROW, indent=2, allow_nan=False) + "\n", encoding="utf8"
            )
            bpy.ops.wm.quit_blender()


if __name__ == "__main__":
    ROUNDS = _rounds()
    bpy.app.timers.register(_run, first_interval=0.9)
