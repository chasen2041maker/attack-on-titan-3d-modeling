"""M2 自动回归。核对两个独立构建、重开后的实物、外链和随包步行逻辑。"""

from hashlib import sha256
import json
from pathlib import Path
import sys

import bpy

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / "tools"))


def _paths(base):
    for lib in bpy.data.libraries:
        path = Path(bpy.path.abspath(lib.filepath)).resolve(strict=True)
        if lib.is_missing or not path.is_relative_to(base):
            raise ValueError(f"外链越界或缺失 {lib.name}")
    if any(img.packed_file or img.source == "FILE" for img in bpy.data.images):
        raise ValueError("白模包不应依赖图像")
    print("M2_LIBRARIES", len(bpy.data.libraries))


def _walk(base, milestone="M2"):
    sys.path.insert(0, str(base))
    try:
        from walk import route
        from walk.controls import detail

        data = route.load_data(base)
        starts = route.check_starts(data)
        viewer = route.viewer(data)
        eye = viewer.place(*starts["G1"][:2])
        count = 0
        for target, _, _ in route.steps(route.route(data)):
            eye = viewer.advance(eye, target[0] - eye[0], target[1] - eye[1])
            if any(abs(a - b) > 1e-6 for a, b in zip(eye, target)):
                raise ValueError(f"路测未到达指定位置 {target}")
            count += 1
        print(milestone + "_STEPS", count)
        for lod in ("LOD2", "LOD0", "LOD1"):
            detail(bpy.context, lod)
            for obj in bpy.context.scene.objects:
                if obj.get("aot_kind") in {"cell", "instance"} and obj.hide_get() == (
                    obj["aot_lod"] == lod
                ):
                    raise ValueError(f"浏览实例切换错误 {obj.name}")
        print(milestone + "_LEVELS_OK")
    finally:
        sys.path.pop(0)


def verify(base, reference):
    from aotgen.core.block_scene import NAME
    from aotgen.qa.block import inspect

    if bpy.app.version != (4, 5, 17) or not bpy.app.background or bpy.data.filepath:
        raise RuntimeError("请使用 4.5.17 的后台出厂场景")
    if base.samefile(reference) or "第十二版" in base.parts:
        raise ValueError("需要两个独立的 M2 输出目录")
    for file in (
        "build_manifest.json",
        "navigation.json",
        "lots.json",
        "v13/assets/cells.json",
    ):
        if (base / file).read_bytes() != (reference / file).read_bytes():
            raise ValueError("构建差异 " + file)
    bpy.ops.wm.open_mainfile(
        filepath=str(base / NAME), load_ui=False, use_scripts=False
    )
    bpy.context.view_layer.update()
    _paths(base)

    def read(key):
        return json.loads((base / (key + ".json")).read_text(encoding="utf8"))

    catalog = read("v13/assets/cells")
    data = inspect(
        read("spec"),
        catalog["assets"],
        read("navigation"),
        read("lots"),
        catalog["seed"],
    )
    before = read("build_manifest")
    if data != before:
        raise ValueError(
            "场景与清单不符 " + str([k for k in data if data[k] != before[k]])
        )
    _walk(base)
    print("M2_MATCH", sha256((base / "build_manifest.json").read_bytes()).hexdigest())


if __name__ == "__main__":
    verify(
        *(Path(p).resolve(strict=True) for p in sys.argv[sys.argv.index("--") + 1 :])
    )
