"""解析局部坐标和宏观变换。在规格阶段只输出检查清单，不构造几何。"""

import hashlib
import json
import math
from pathlib import Path

from aotgen.qa.spec import check_specs
from aotgen.qa.bench import report_pending
from aotgen.qa.site import write_site

CARDINAL = {"north": (0, 1), "south": (0, -1), "east": (1, 0), "west": (-1, 0)}
M_PER_KM = 1000


def digest(data):
    """计算规范化 JSON 的摘要。非有限浮点数不可序列化。"""
    serialized = json.dumps(
        data, sort_keys=True, separators=(",", ":"), allow_nan=False
    )
    return hashlib.sha256(serialized.encode("utf8")).hexdigest()


def placement(world, district):
    """从里程计算各内门的世界坐标和城区平移，弦长超过直径时拒绝计算。"""
    radii = {
        key: km * M_PER_KM * world["distance_scale"]
        for key, km in world["wall_radius_real_km"].items()
    }
    anchors = {}
    for anchor in world["anchors"]:
        x, y = CARDINAL[anchor["direction"]]
        radius = radii[anchor["wall"]]
        anchors[anchor["id"]] = [x * radius, y * radius, 0]
    radius = radii["maria"]
    half = district["district_arc"]["span_m"] / 2
    if radius <= half:
        raise ValueError("压缩后的玛利亚墙直径需大于城区跨度")
    sag = half**2 / (radius + math.sqrt(radius**2 - half**2))
    translation = [
        a - b
        for a, b in zip(anchors[district["id"]], district["inner_gate_m"], strict=True)
    ]
    return dict(
        radii_m=radii, anchors_m=anchors, sagitta_m=sag, translation_m=translation
    )


def cells(block):
    """按西南角分格，单元值为局部原点的城区坐标，尺寸必须整除。"""
    (x, y), (east, north) = block["bounds_m"]
    step = block["cell_size_m"]
    width, height = block["size_m"]
    if [east - x, north - y] != [width, height] or width % step or height % step:
        raise ValueError("框选范围与单元或样板尺寸不符")
    return {
        f"CELL_{i}_{j}": [x + i * step, y + j * step, 0]
        for j in range(height // step)
        for i in range(width // step)
    }


def manifest(spec, seed):
    """生成可复核的 M0 规格清单。零对象只代表此阶段没有建模操作。"""
    world = spec["world"]
    macro = placement(world, spec["district"])
    local = {
        "cells_m": cells(spec["sample_block"]),
        "wall_height_m": world["wall_height_m"],
        "units": world["units"],
        "district": spec["district"],
        "block": spec["sample_block"],
        "streets": spec["streets"],
        "cameras": {
            c["id"]: c["matrix_world"]
            for group in ("golden", "references")
            for c in spec["golden"][group]
        },
    }
    return {
        "stage": "spec",
        "milestone": "M0",
        "seed": seed,
        "object_count": 0,
        "unique_faces": 0,
        "instanced_faces": 0,
        "materials": [],
        "assets": [],
        "macro": macro,
        "cell_origins_m": local["cells_m"],
        "spec_sha256": digest(spec),
        "local_sha256": digest(local),
        "transforms_sha256": digest([macro, local["cells_m"], local["cameras"]]),
    }


def run(source: Path, seed: int, out: Path, root: Path, plan: Path | None = None):
    """从指定规格执行阶段一。校验失败时不产生新的清单。"""
    spec = check_specs(source, root)
    data = manifest(spec, seed)
    out = out.resolve()
    if out.is_relative_to(root.resolve()) or "第十二版" in out.parts:
        raise ValueError("交付物目录不得指向源码目录或第十二版")
    out.mkdir(exist_ok=True, parents=True)
    if plan:
        write_site(spec, plan, out / "site.html")
    report_pending(spec["budgets"], out)
    (out / "build_manifest.json").write_text(
        json.dumps(data, sort_keys=True, ensure_ascii=False, indent=2, allow_nan=False)
        + "\n",
        encoding="utf-8",
        newline="\n",
    )
    print("M0 spec OK", data["spec_sha256"], data["transforms_sha256"])
    return data
