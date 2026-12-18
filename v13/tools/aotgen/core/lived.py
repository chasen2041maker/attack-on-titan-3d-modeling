"""独立重建 M4。架构和材料库来自生成器，对照相机只读取已冻结的数字记录。"""

from .assembly import dump
from .district import ROOT, _host, _read
from .daycycle import _generate
from . import dressing
from ..qa.block import digest

MODEL = "shiganshina-m4.blend"
EVENING = "shiganshina-m4-evening.blend"


def _assemble(opts, out, spec, base):
    import bpy
    from .block_scene import link, save
    from ..lighting import daylight
    from ..qa.street_check import audit
    from ..qa.texels import report
    from ..walk import export_runtime
    from ..walk.route import check_starts

    meta = _read(base / "cells.json")
    if (
        meta["sha256"] != digest(spec)
        or meta["seed"] != opts.seed
        or meta["enhanced"] == opts.export_layer
    ):
        raise ValueError("街区参数变化，请重建资产库")
    _host("core.district", "validate", out)
    check_starts(_read(out / "navigation.json"))
    link(out, meta["assets"], spec, opts.seed, "morning")
    dressing.attach(out, spec, opts.seed)
    result = dressing.review(out, spec, audit(out))
    print("M4_MANIFEST", digest(result), result["levels"], flush=True)
    if opts.stage in {"render", "report"}:
        if result != _read(out / "build_manifest.json"):
            raise ValueError("场景清单不符")
        return
    dump(out / "build_manifest.json", result)
    density = report(bpy.context.scene, result, spec)
    dump(out / "density.json", density)
    print("M4_UV", len(density["below_minimum"]), flush=True)
    daylight.change(out, "evening")
    save(out, EVENING)
    daylight.change(out, "morning")
    save(out, MODEL)
    export_runtime(out, "M4")
    _host("qa.life_report", out)


def build(options):
    """按阶段建库、重排陈设、组装、出图和核验。对照页需要另行只读生成的旧版原片。"""
    import bpy
    from .street_library import build as furniture
    from ..lighting.series import render

    out = options.out.resolve()
    forbidden = ("shiganshina-m2.blend", "shiganshina-m3.blend", "apothecary.blend")
    if (
        "第十二版" in out.parts
        or out.is_relative_to(ROOT.parent)
        or any((out / k).exists() for k in forbidden)
    ):
        raise ValueError("M4 需要单独的输出目录")
    out.mkdir(parents=True, exist_ok=True)
    base = out / "v13/assets"
    _host("core.district", "prepare", out, options.spec.resolve())
    spec = _read(out / "spec.json")
    stage = options.stage
    if stage in {"assets", "build", "all"}:
        _generate(options, out, spec, base)
        furniture(base, spec, options.seed, not options.export_layer)
    if stage in {"assets", "build", "all", "dress"}:
        dressing.positions(out, spec, options.seed)
    if stage in {"assets", "dress"}:
        return
    _assemble(options, out, spec, base)
    if stage in {"render", "all"}:
        render(out, options.preset, options.shots, options.cpu, comparison=True)
    if stage in {"report", "all"}:
        from ..qa.compare import IDS

        _host("qa.bench", bpy.app.binary_path, out, "--measure")
        target = out.parent / "对比"
        # 从空目录重建新街区不需要旧版工程。显式报告阶段始终要求核对完整的原位图。
        if stage == "all" and not any(
            (target / (key + ext)).exists() for key in IDS for ext in (".png", ".json")
        ):
            print(
                "M4_PENDING 对比页待补齐五个旧版机位和原始记录，再运行 aotgen.qa.compare",
                flush=True,
            )
        else:
            _host("qa.compare", out, target)
