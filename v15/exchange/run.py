"""在本地素材库的副本上生成独立静态交换附件，并在交付前回读。"""

from pathlib import Path
from tempfile import TemporaryDirectory
import argparse
import hashlib
import json
import sys

import bpy

from exchange import adapters
from exchange.checks import SAMPLES, POINT_LIMIT_M, UV_LIMIT, bounds

REPORT = "report.md"
MANIFEST = "manifest.json"
FORMATS = ("fbx", "glb")


def _hash(path):
    h = hashlib.sha256()
    with path.open("rb") as data:
        for block in iter(lambda: data.read(1024 * 1024), b""):
            h.update(block)
    return h.hexdigest()


def _report(doc):
    rows = [
        "# 希干希纳郊野 · V15 静态网格交换试跑",
        "",
        f"使用 Blender {doc['blender']}。十件样品各生成一个 FBX 和一个 GLB。每份文件分别在空白场景回读，UE 编辑器未实测。",
        "",
        "源库和 GLB 使用米。FBX 的顶点按厘米写入，UnitScaleFactor 为 1。每件物体保留局部原点，去掉素材库中用于展示的排布平移。校验同时读取文件头、坐标和导入后的世界变换。",
        "",
        "| 样品 | 三角面 | 高度 m | UV 层 | 包围盒最大误差 m | 各角坐标最大误差 m | UV 最大误差 |",
        "| --- | ---: | ---: | ---: | ---: | ---: | ---: |",
    ]
    for item in doc["samples"]:
        name = item["name"]
        links = " · ".join(f"[{ext.upper()}]({name}.{ext})" for ext in FORMATS)
        runs = list(item["files"].values())
        box = max(run["bounds_max_error_m"] for run in runs)
        delta = max(run["position_max_error_m"] for run in runs)
        uv = max(max(run["uv_max_error"].values()) for run in runs)
        height = item["bounds_m"][1][2] - item["bounds_m"][0][2]
        rows.append(
            f"| {name} · {links} | {item['triangles']:,} | {height:.4f} | {len(item['layers'])} | {box:.4g} | {delta:.4g} | {uv:.4g} |"
        )
    rows.extend(
        [
            "",
            "## 接手时请留意",
            "",
            "- 每个文件只带名称标明的一档。古树使用 L1。未导出成套 LOD 组、碰撞体、道路系统或散布规则。",
            "- 按通道序号使用 UV0、UV1 和个别建筑的第三套屋面坐标。GLB 回读时图层名可能重命名。已测逐角值和 UV 面积非零，未测引擎内的光照烘焙。",
            "- 交付材质槽和基础颜色。复杂 Blender 节点、贴图、玻璃、风化与植物透光需要在引擎端重建。植物建议开启双面着色。",
            "- [逐件数据与文件摘要](manifest.json) 记录源库和各文件 SHA-256，以及材质槽基础色、文件内单位、误差和容差。",
            "",
        ]
    )
    return "\n".join(rows)


def _sample(source, dest, name, write):
    geometry, colors = adapters.prepare(source, name)
    item = dict(
        name=name,
        triangles=len(geometry.materials),
        layers=geometry.names,
        bounds_m=bounds(geometry.xyz).tolist(),
        materials=colors,
        files={},
    )
    if write:
        adapters.save_pair(dest, name)
    for ext in FORMATS:
        file = dest / (name + "." + ext)
        record = adapters.readback(file, geometry)
        item["files"][ext] = dict(
            **record, sha256=_hash(file), bytes=file.stat().st_size
        )
    print("ROUNDTRIP", name, item["triangles"], flush=True)
    return item


def _run(source, dest, write):
    checksum = _hash(source)
    samples = [_sample(source, dest, name, write) for name in SAMPLES]
    if _hash(source) != checksum:
        raise ValueError("执行过程中素材库发生变化")
    doc = dict(
        schema=1,
        blender=bpy.app.version_string,
        source=source.name,
        library_sha256=checksum,
        point_limit_m=POINT_LIMIT_M,
        uv_limit=UV_LIMIT,
        unreal_editor_tested=False,
        samples=samples,
    )
    content = json.dumps(doc, indent=2, ensure_ascii=False, allow_nan=False) + "\n"
    if write:
        (dest / MANIFEST).write_text(content, encoding="utf8")
        (dest / REPORT).write_text(_report(doc), encoding="utf8")
    else:
        if json.loads((dest / MANIFEST).read_bytes()) != json.loads(content):
            raise ValueError("重读静态文件和库的记录与首次交付不一致")
        if _report(doc) != (dest / REPORT).read_text(encoding="utf8"):
            raise ValueError("随附报告与实测结果不一致")


def main():
    parser = argparse.ArgumentParser(description="导出或复测 V15 静态样品")
    parser.add_argument("library", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument("--verify-only", action="store_true")
    args = parser.parse_args(sys.argv[sys.argv.index("--") + 1 :])
    if not bpy.app.background:
        raise RuntimeError("本流程会重置当前场景，请使用 Blender 后台模式")
    source = args.library.resolve(strict=True)
    dest = args.output.resolve()
    if args.verify_only:
        _run(source, dest, False)
    else:
        if dest.exists() and (not dest.is_dir() or any(dest.iterdir())):
            raise FileExistsError(f"请使用空白目标目录 {dest.name}")
        dest.parent.mkdir(exist_ok=True, parents=True)
        with TemporaryDirectory(prefix="v15-stage-", dir=dest.parent) as scratch:
            stage = Path(scratch) / "exchange"
            stage.mkdir()
            _run(source, stage, True)
            if not dest.exists():
                stage.rename(dest)
            else:
                for file in stage.iterdir():
                    file.rename(dest / file.name)
    print("V15_EXCHANGE_OK", len(SAMPLES), len(SAMPLES) * len(FORMATS), flush=True)
