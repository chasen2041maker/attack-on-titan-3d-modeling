"""M1 的可重复构建、分阶段装配与独立校验。"""

import json
from pathlib import Path
import shutil
import subprocess
import sys

from aotgen.core.assembly import PARTS, dump
from aotgen.materials.palette import FINISH

ROOT = Path(__file__).resolve().parents[3]
SOURCE = ROOT / "spec"
HOST_LIMIT = 1800
SCENE = "apothecary.blend"


def host(out, action, offline=False):
    """仅调用本机解释器执行离线规格和元数据检查，或核对贴图来源。"""
    python = shutil.which("python")
    if not python:
        raise RuntimeError("缺少本机 Python")
    subprocess.run(
        [python, "-m", "aotgen.core.produce", action, str(out), str(int(offline))],
        check=True,
        cwd=ROOT / "tools",
        timeout=HOST_LIMIT,
    )


def _host_actions(out, action, offline):
    from aotgen.qa.spec import check_specs, read, validate_mount, validate_schema
    from aotgen.materials.prepare import prepare

    if action == "prepare":
        check_specs(SOURCE, ROOT)
        validate_schema(
            SOURCE, "apothecary", read(SOURCE / "prototypes/apothecary.json")
        )
        print("M1_IMAGES", prepare(out / "textures", offline), flush=True)
    elif action == "validate":
        assets = out / "v13/assets"
        keys = [f"materials/MI_{key}" for key in FINISH] + [
            f"{p.catalog}/{p.key}" for p in PARTS
        ]
        for key in keys:
            entry = read(assets / (key + ".json"))
            validate_schema(SOURCE, "asset", entry)
            validate_mount(entry)
            if (
                entry["record_type"] != "asset"
                or not (assets / (key + ".blend")).is_file()
            ):
                raise ValueError(key)
        print("M1_METADATA", len(keys), flush=True)
    elif action == "plate":
        from aotgen.qa.scale_plate import create_plate

        create_plate(out)
    else:
        raise ValueError(action)


def save_relative(out):
    import bpy

    filename = out / SCENE
    bpy.context.preferences.filepaths.save_version = 0
    for lib in bpy.data.libraries:
        if not lib.parent:
            lib.filepath = bpy.path.relpath(lib.filepath, start=str(out))
    for image in bpy.data.images:
        if not image.library and image.source == "FILE":
            image.filepath = bpy.path.relpath(image.filepath, start=str(out))
    result = bpy.ops.wm.save_as_mainfile(
        filepath=str(filename), relative_remap=False, compress=True
    )
    if result != {"FINISHED"}:
        raise RuntimeError(f"保存失败 {result}")


def build(options):
    """M1 从空场景启动。单独重跑装配或渲染时，只能引用同一个种子的库。"""
    import bpy
    from aotgen.core.library_io import create_assets, link_house
    from aotgen.lighting import studio
    from aotgen.qa.facade import inspect_scene
    from aotgen.qa.bench import report_facade

    out = options.out.resolve()
    if (
        out.is_relative_to(ROOT.parent)
        or "第十二版" in out.parts
        or options.spec.resolve() != SOURCE
    ):
        raise ValueError("M1 须用项目规格，输出至仓库和第十二版以外的目录")
    assets = out / "v13/assets"
    out.mkdir(parents=True, exist_ok=True)
    budgets = json.loads((SOURCE / "budgets.json").read_text(encoding="utf8"))
    stage = options.stage
    host(out, "prepare", options.offline)
    if stage in ("all", "assets", "build"):
        create_assets(assets, out / "textures", options.seed)
        dump(assets / "catalog.json", dict(seed=options.seed, revision=1))
    index = json.loads((assets / "catalog.json").read_text(encoding="utf8"))
    if index != {"seed": options.seed, "revision": 1}:
        raise ValueError("资产目录的版本或种子不匹配，请重建资产库")
    host(out, "validate")
    bpy.ops.wm.read_factory_settings(use_empty=True)
    link_house(assets)
    studio.setup(out)
    bpy.context.scene.cycles.seed = options.seed
    data = inspect_scene(out, options.seed, budgets)
    if stage in ("assemble", "all", "build"):
        save_relative(out)
    if stage in ("render", "all"):
        for shot in options.shots or list(studio.SHOTS):
            studio.render(out, shot, cpu=options.cpu)
        if not options.shots or "scale" in options.shots:
            host(out, "plate")
    report_facade(
        out, budgets, data, studio.SHOTS, stage in ("all", "render", "report")
    )


if __name__ == "__main__":
    _host_actions(Path(sys.argv[2]), sys.argv[1], bool(int(sys.argv[3])))
