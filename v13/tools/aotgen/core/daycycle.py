"""从样板规格组装 M3 街区。只读取已校验的图像与本轮生成的库。"""

from .assembly import dump
from .district import ROOT, _host, _nav, _read

MODEL = "shiganshina-m3.blend"
EVENING_MODEL = "shiganshina-m3-evening.blend"


def _generate(opts, out, spec, base):
    from .block_assets import build_assets
    from ..qa.block import digest
    from ..layout.block import plan

    _host(
        "materials.prepare",
        "--out",
        out / "textures",
        "--street",
        *(["--offline"] if opts.offline else []),
    )
    lots = plan(spec, opts.seed)
    index, blockers = build_assets(
        base, spec, lots, opts.seed, textured=True, enhanced=not opts.export_layer
    )
    dump(
        base / "cells.json",
        dict(
            assets=index,
            seed=opts.seed,
            sha256=digest(spec),
            enhanced=not opts.export_layer,
        ),
    )
    dump(out / "lots.json", lots)
    dump(out / "navigation.json", _nav(spec, blockers))


def _assemble(opts, out, spec, base):
    from .block_scene import link, save
    from ..qa.block import digest
    from ..qa.street_check import audit
    from ..walk import export_runtime
    from ..walk.route import check_starts

    meta = _read(base / "cells.json")
    if (
        meta["sha256"] != digest(spec)
        or meta["seed"] != opts.seed
        or meta["enhanced"] == opts.export_layer
    ):
        raise ValueError("请按当前街区参数重新建库")
    _host("core.district", "validate", out)
    check_starts(_read(out / "navigation.json"))
    link(out, meta["assets"], spec, opts.seed, "morning")
    manifest = audit(out)
    log = out / "build_manifest.json"
    if opts.stage in ("report", "render") and _read(log) != manifest:
        raise ValueError("引用库或相机与构建清单不符，请先组装")
    dump(log, manifest)
    print("M3_MANIFEST", digest(manifest), manifest["levels"], flush=True)
    if opts.stage in ("build", "assemble", "all"):
        import bpy
        from ..lighting import daylight
        from ..qa.texels import report

        dump(out / "density.json", report(bpy.context.scene, manifest, spec))
        daylight.change(out, "evening")
        save(out, EVENING_MODEL)
        daylight.change(out, "morning")
        save(out, MODEL)
        export_runtime(out, "M3")


def build(options):
    import bpy

    out = options.out.resolve()
    if (
        "第十二版" in out.parts
        or out.is_relative_to(ROOT.parent)
        or any((out / n).exists() for n in ("shiganshina-m2.blend", "apothecary.blend"))
    ):
        raise ValueError("M3 需要独立的仓库外输出目录")
    out.mkdir(parents=True, exist_ok=True)
    _host("core.district", "prepare", out, options.spec.resolve())
    spec = _read(out / "spec.json")
    base = out / "v13/assets"
    if options.stage in ("assets", "build", "all"):
        _generate(options, out, spec, base)
    _assemble(options, out, spec, base)
    if options.stage in ("render", "all"):
        from ..lighting.series import render

        render(out, options.preset, options.shots, options.cpu)
    if options.stage in ("report", "all"):
        _host("qa.bench", bpy.app.binary_path, out, "--measure")
        _host("qa.day_report", out)
