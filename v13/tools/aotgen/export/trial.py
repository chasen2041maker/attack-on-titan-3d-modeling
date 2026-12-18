"""M4 导出试跑。只从米制资产生成器和自有清单取数，在空白进程中输出可独立移动的 FBX 包。"""

from hashlib import sha256
import json
from pathlib import Path
import shutil
import subprocess
import sys
from tempfile import TemporaryDirectory

import bpy

if __name__ == "__main__":
    sys.dont_write_bytecode = True
    sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from aotgen.core.assembly import dump
from aotgen.export.binary import CM_PER_M, FBX_VERSION, normalize
from aotgen.export.roundtrip import check_roundtrip
from aotgen.export.samples import SEED, build_samples
from aotgen.export.scene import export_sample
from aotgen.materials.street import SCANS

MATERIAL_LIMIT_S = 900
SUPPORTED_VERSION = (4, 5, 17)


def _checked_materials(root, samples):
    used = sorted({k for s in samples for m in s.models for k in m.keys})
    versions = {}
    for key in used:
        master = SCANS[key].master
        name = "MI_Street_" + key
        path = root / "v13/assets/materials" / (name + ".json")
        item = json.loads(path.read_text("utf8"))
        if (
            item["record_type"] != "asset"
            or item["aot_kind"] != "material"
            or item["aot_asset_id"] != name
            or item["material_slots"] != {master: name}
            or not item["sources"]
            or any(not s["license"] for s in item["sources"])
        ):
            raise ValueError(f"材质记录不符 {name}")
        versions[name] = item["version"]
    return used, versions


def _maps(root, output, samples):
    host = shutil.which("python")
    if not host:
        raise FileNotFoundError("未找到系统 Python")
    keys, versions = _checked_materials(root, samples)
    metadata = output / "maps.json"
    subprocess.run(
        [
            host,
            "-B",
            str(Path(__file__).with_name("channels.py")),
            str(root / "textures"),
            str(output),
            *keys,
        ],
        check=True,
        timeout=MATERIAL_LIMIT_S,
    )
    maps = json.loads(metadata.read_text("utf8"))
    if versions.keys() != maps["materials"].keys():
        raise ValueError("转换结果存在遗漏的材质")
    for name, version in versions.items():
        maps["materials"][name]["version"] = version
    metadata.unlink()
    return maps


def _export(output, sample, budget):
    record = export_sample(output, sample, budget)
    path = output / record["fbx"]
    normalize(path)
    result = check_roundtrip(path, sample, record, budget)
    record.update(
        sha256=sha256(path.read_bytes()).hexdigest(),
        check=result,
        blender_enhancement=False,
        ue_export=True,
        uv_sets=["UV0", "UV1"],
        evidence="推断",
        license="Project original",
    )
    print("M4_FBX", sample.asset, record["sha256"], flush=True)
    return record


def _report(output, manifest):
    lines = [
        "# M4　FBX 样品回读报告",
        "",
        "Blender 4.5.17 LTS 导出与回读。另以二进制解析核对单位、顶点及层级。本次未执行 UE5 编辑器导入。",
        "",
        "| 样品 | 三角面 LOD0 / 1 / 2 | UCX 数 | 原始最大坐标误差 cm | 回读最大包围盒误差 m |",
        "|---|---:|---:|---:|---:|",
    ]
    for record in manifest["assets"]:
        a = record["check"]
        count = " / ".join(str(lod["triangles"]) for lod in record["lods"])
        lines.append(
            f"| [{record['display_name_zh']}]({record['fbx']}) | {count} | {len(record['collisions'])} | {a['max_fbx_vertex_error_cm']:.8f} | {a['max_import_bounds_error_m']:.9f} |"
        )
    lines += [
        "",
        "厘米换算只在导出时进行，+Z 向上，源局部 +Y 朝街道。每个 FBX 含一个 LodGroup 和与之并列的 UCX 闭合凸包，按 LOD0 网格名配对。主街 H010 导出整栋主体，另有院落、邻墙和陈设未在试跑中导出。门为封闭木门，窗模块的碰撞体保留窗洞。",
        "",
        "## 纹理坐标和光照贴图",
        "",
        "| 样品 | 档位 | 三角形基础密度 px/m | UV1 边长 px | UV1 利用率 |",
        "|---|---|---:|---:|---:|",
    ]
    for record in manifest["assets"]:
        for lod in record["lods"]:
            low, high = lod["texel_px_m"]
            lines.append(
                f"| {record['aot_asset_id']} | {lod['level']} | {low:.2f}–{high:.2f} | {lod['lightmap_px']} | {lod['lightmap_fill']:.2%} |"
            )
    files = {
        row["file"]
        for m in manifest["materials"].values()
        for row in m["textures"].values()
    }
    lines += [
        "",
        "逐三角形检查 UV0 和 UV1。UV1 按米制面积打包，单岛预留 2 像素边距，回读后用分离轴检验，未发现越界、重叠或退化。中档密度略高于 256 px/m，近景采用保守的门窗下限。图像边长取较短边。",
        "",
        "## 材质接入",
        "",
        f"共 {len(manifest['materials'])} 种材质、{len(files)} 张独立贴图。纹理及 FBX 的相对路径、SHA-256、来源与许可见 [ue_manifest.json](ue_manifest.json)。原始亚麻保留 2048 × 2052，其余为 2048 × 2048。所有 PNG 均按 RGB8 回读逐像素检查。",
        "",
        "BaseColor 用 sRGB。法线已转 DirectX，绿色仅反相一次，勿再次翻转。ORM 为线性 RGB，依次接 AO、粗糙度、金属度。Wear 顶点色承载局部遮蔽、曲率、滴水。色稿和基本凹凸已导出，玻璃的透射与环境反射、屋瓦增强层和气氛效果需另建引擎材质。",
        "",
        "FBX 内保留材质槽，贴图通过清单另接。后续试导入请核对 [Epic 静态网格导入选项](https://dev.epicgames.com/documentation/unreal-engine/fbx-import-options-reference-in-unreal-engine)，启用 Import Mesh LODs，保留 UV1 和自定义碰撞，缩放取 1。最终导入结果尚待实机检查。",
        "",
    ]
    (output / "report.md").write_text("\n".join(lines), encoding="utf8", newline="\n")


def _produce(root, output):
    spec = json.loads((root / "spec.json").read_text("utf8"))
    samples = build_samples(root)
    output.mkdir()
    (output / "fbx").mkdir()
    assets = [_export(output, s, spec["budgets"]["quality"]) for s in samples]
    maps = _maps(root, output, samples)
    manifest = dict(
        schema_version=1,
        milestone="M4",
        seed=SEED,
        blender=bpy.app.version_string,
        fbx_version=FBX_VERSION,
        source_units="m",
        fbx_units="cm",
        cm_per_m=CM_PER_M,
        up="+Z",
        local_front="+Y",
        asset_source="v13/tools/aotgen/export/samples.py",
        channel_layout={
            "uv0": "surface",
            "uv1": "lightmap",
            "Normal": "DirectX",
            "ORM": ["Occlusion", "Roughness", "Metallic"],
            "Wear": ["Occlusion", "Curvature", "Drip"],
        },
        assets=assets,
        **maps,
        ue_import_status="not_run",
    )
    dump(output / "ue_manifest.json", manifest)
    _report(output, manifest)


def _digests(path):
    return {
        f.relative_to(path): sha256(f.read_bytes()).hexdigest()
        for f in path.rglob("*")
        if f.is_file()
    }


def main():
    """仅从 M4 成品目录取输入。完整验证后才发布，复跑有差异时保留既有导出物。"""
    if (
        not bpy.app.background
        or bpy.app.version != SUPPORTED_VERSION
        or bpy.data.filepath
    ):
        raise RuntimeError("需要 Blender 4.5.17 空白后台进程")
    args = sys.argv[sys.argv.index("--") + 1 :]
    if len(args) != 1:
        raise ValueError("仅接受一项参数，M4 街区输出目录")
    root = Path(args[0]).resolve(strict=True)
    if "第十二版" in root.parts or not (root / "lots.json").is_file():
        raise ValueError("需要独立的第十三版 M4 输出")
    target = root / "ue"
    with TemporaryDirectory(dir=root, prefix="export-") as temp:
        staged = Path(temp) / "ue"
        _produce(root, staged)
        if not target.exists():
            staged.rename(target)
        elif target.is_symlink() or _digests(target) != _digests(staged):
            raise FileExistsError("现有 ue 目录内容不同，请使用新的 M4 输出目录")
    print(
        "M4_EXPORT_OK",
        sha256((target / "ue_manifest.json").read_bytes()).hexdigest(),
        flush=True,
    )


if __name__ == "__main__":
    main()
