"""M2 独立构建。系统 Python 校验规格，Blender 仅负责建库、链接与渲染。"""

import json
from pathlib import Path
import shutil
import subprocess
import sys

from aotgen.core.assembly import dump

ROOT = Path(__file__).resolve().parents[3]
VIEWS = ("G1", "G2", "G3", "G4", "G5", "G6", "Measure")


def _read(path):
    return json.loads(path.read_text(encoding="utf8"))


def _host(module, *args):
    executable = shutil.which("python")
    if not executable:
        raise FileNotFoundError("请将系统 Python 加入 PATH")
    subprocess.run(
        [executable, "-m", "aotgen." + module, *map(str, args)],
        cwd=ROOT / "tools",
        timeout=1200,
        check=True,
    )


def prepare(out, spec):
    from aotgen.qa.spec import check_specs

    dump(out / "spec.json", check_specs(spec, ROOT))


def validate(out):
    from jsonschema import Draft202012Validator

    validator = Draft202012Validator(_read(ROOT / "spec/schemas/asset.schema.json"))
    root = out / "v13/assets"
    for entry in _read(root / "cells.json")["assets"]:
        path = root / "kits/building" / (entry["asset"] + ".json")
        validator.validate(_read(path))
    for path in (root / "materials").glob("MI_*.json"):
        validator.validate(_read(path))
    if (root / "street_library.json").exists():
        for row in _read(root / "street_library.json")["assets"]:
            validator.validate(_read(root / row["group"] / (row["asset"] + ".json")))


def _nav(spec, blockers):
    block = spec["sample_block"]
    return dict(
        blockers=blockers,
        bounds_m=block["bounds_m"],
        cell_size_m=block["cell_size_m"],
        district=spec["district"],
        sample_block=block,
        roads=spec["streets"]["roads"],
        shots={c["id"]: c for c in spec["golden"]["golden"]},
    )


def build(options):
    import bpy
    from aotgen.core.block_scene import link, save
    from aotgen.core.block_assets import build_assets
    from aotgen.qa.block import inspect, digest
    from aotgen.layout.block import plan
    from aotgen.lighting.block import render
    from aotgen.walk import export_runtime
    from aotgen.walk.route import check_starts

    out = options.out.resolve()
    if (
        "第十二版" in out.parts
        or out.is_relative_to(ROOT.parent)
        or (out / "apothecary.blend").exists()
        or (out / "shiganshina-m3.blend").exists()
    ):
        raise ValueError("M2 须使用独立输出目录")
    out.mkdir(parents=True, exist_ok=True)
    base = out / "v13/assets"
    stage = options.stage
    _host("core.district", "prepare", out, options.spec.resolve())
    spec = _read(out / "spec.json")
    seed = options.seed
    if stage in ("assets", "build", "all"):
        lots = plan(spec, seed)
        index, blockers = build_assets(base, spec, lots, seed)
        dump(base / "cells.json", dict(assets=index, seed=seed, sha256=digest(spec)))
        dump(out / "lots.json", lots)
        dump(out / "navigation.json", _nav(spec, blockers))
    meta = _read(base / "cells.json")
    if meta["seed"] != seed or meta["sha256"] != digest(spec):
        raise ValueError("规格或种子变化，请先重新建库")
    _host("core.district", "validate", out)
    lots = _read(out / "lots.json")
    nav = _read(out / "navigation.json")
    check_starts(nav)
    link(out, meta["assets"], spec, seed)
    result = inspect(spec, meta["assets"], nav, lots, seed)
    manifest = out / "build_manifest.json"
    if stage in ("render", "report") and result != _read(manifest):
        raise ValueError("场景已变化，须重建")
    dump(manifest, result)
    print("M2_MANIFEST", digest(result), result["levels"], flush=True)
    if stage in ("assemble", "build", "all"):
        save(out)
        export_runtime(out)
    if stage in ("render", "all"):
        shots = options.shots or VIEWS
        if "Measure" in shots:
            from aotgen.lighting.ruler import add_gauge

            add_gauge()
        render(out, shots, options.cpu)
    if stage in ("report", "all"):
        _host("qa.bench", bpy.app.binary_path, out, "--measure")
        _host("qa.block_review", out)


if __name__ == "__main__":
    if sys.argv[1] == "prepare":
        prepare(Path(sys.argv[2]), Path(sys.argv[3]))
    elif sys.argv[1] == "validate":
        validate(Path(sys.argv[2]))
    else:
        raise ValueError(sys.argv[1])
