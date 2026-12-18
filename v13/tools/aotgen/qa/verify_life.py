"""从两个独立构建目录核验 M4 及其随包漫游，不保存工程。"""

from hashlib import sha256
from pathlib import Path
import sys

import bpy

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

FILES = (
    "build_manifest.json",
    "density.json",
    "spec.json",
    "dressing.json",
    "navigation.json",
    "lots.json",
    "v13/assets/cells.json",
    "v13/assets/street_library.json",
)


def _scene(base, name, preset, manifest, spec):
    from aotgen.core.dressing import review
    from aotgen.lighting import daylight
    from aotgen.qa.compare import IDS, verify as check_camera
    from aotgen.qa.street_check import audit
    from aotgen.qa.verify_day import open_checked

    scene = open_checked(base, name, preset, manifest, spec)
    graph = bpy.context.evaluated_depsgraph_get()
    for key in IDS:
        cam = scene.objects[key]
        check_camera(cam)
        check_camera(cam.evaluated_get(graph))
    result = review(base, spec, audit(base))
    if preset == "evening":
        if result["transforms_sha256"] == manifest["transforms_sha256"]:
            raise ValueError("晨暮太阳与云影未切换")
        daylight.change(base, "morning")
        result = review(base, spec, audit(base))
    if result != manifest:
        keys = sorted(
            k
            for k in result.keys() | manifest.keys()
            if result.get(k) != manifest.get(k)
        )
        raise ValueError(f"{name} 重开后清单差异 {keys}")
    print("M4_SCENE", name, len(result["maps"]), len(result["textures"]), len(IDS))


def verify(base, reference):
    """验证解压后路径、晨暮预设、实物、参考机位和固定路线；目录不独立或结果不符即报错。"""
    from aotgen.core.lived import MODEL, EVENING
    from aotgen.core.district import _read
    from aotgen.qa.verify_block import _walk

    if bpy.app.version != (4, 5, 17) or not bpy.app.background or bpy.data.filepath:
        raise RuntimeError("请从 Blender 4.5.17 后台空场景启动")
    if base.samefile(reference) or any(
        "第十二版" in p.parts for p in (base, reference)
    ):
        raise ValueError("需要两个独立的 M4 目录")
    for file in FILES:
        if (base / file).read_bytes() != (reference / file).read_bytes():
            raise ValueError("构建差异 " + file)
    path = base / "build_manifest.json"
    manifest = _read(path)
    spec = _read(base / "spec.json")
    _scene(base, EVENING, "evening", manifest, spec)
    _scene(base, MODEL, "morning", manifest, spec)
    previous = sys.dont_write_bytecode
    try:
        sys.dont_write_bytecode = True
        _walk(base, "M4")
    finally:
        sys.dont_write_bytecode = previous
    print("M4_MATCH", sha256(path.read_bytes()).hexdigest())


if __name__ == "__main__":
    verify(
        *(Path(p).resolve(strict=True) for p in sys.argv[sys.argv.index("--") + 1 :])
    )
