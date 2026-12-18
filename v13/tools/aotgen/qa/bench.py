"""预算读取和报告。规格阶段没有场景，禁止把零值计作测速结果。"""

import json


def report_pending(budgets, out):
    """记录暂无测量对象的各项预算及旧版数据，不作性能判定。"""
    reference = {"city_street_ms": 30.9, "city_bridge_ms": 19.7}
    rows = []
    for category in ("realtime", "offline"):
        for key, value in budgets[category].items():
            if key.endswith(("_max", "_min")):
                rows.append(
                    {
                        "category": category,
                        "metric": key,
                        "budget": value,
                        "observed": None,
                        "status": "not_measured",
                    }
                )
    result = {
        "stage": "spec",
        "status": "no_scene",
        "v12_readme": reference,
        "metrics": rows,
    }
    (out / "bench.json").write_text(
        json.dumps(result, indent=2) + "\n", encoding="utf8", newline="\n"
    )
    lines = [
        "# M0 预算核对",
        "",
        "当前只生成规格。没有可测场景，所有性能和实物质量项目均待测。",
        "",
        "| 分类 | 指标 | 预算 | 实测 |",
        "|---|---|---:|---|",
        *[f"| {r['category']} | {r['metric']} | {r['budget']} | 未测 |" for r in rows],
        "",
        f"v12 README 的城区主街为 {reference['city_street_ms']} ms，石桥为 {reference['city_bridge_ms']} ms。旧法对 13 个角度去掉前 3 个后取中位数。新法单独预热，取 13 个角度的中位数。首份场景实测在 M2。",
        "",
    ]
    (out / "bench.md").write_text("\n".join(lines), encoding="utf8", newline="\n")


def report_facade(out, budgets, data, shots, include_renders):
    """分开记录几何、已完成的 M1 渲染及留给城区阶段的浏览测量。"""
    from pathlib import Path
    from aotgen.core.assembly import dump

    saved = out / "apothecary.blend"
    nbytes = saved.stat().st_size if saved.exists() else None
    results = {}
    limits = budgets["offline"]
    if include_renders:
        for key, params in shots.items():
            info = out / (key + ".json")
            if not info.exists():
                continue
            shot = json.loads(info.read_text(encoding="utf8"))
            if not (out / (key + ".png")).is_file() or params != shot["params"]:
                raise ValueError(f"渲染与机位不符 {key}")
            shot["within_reference"] = (
                shot["seconds"] <= limits["reference_seconds_max"]
                and shot["samples_max"] == limits["samples_max"]
            )
            results[key] = shot
    measurements = {
        k: data[k]
        for k in (
            "building_faces",
            "building_triangles",
            "unique_faces",
            "instanced_faces",
            "linked_mesh_placements",
        )
    }
    report = dict(
        scene="apothecary",
        milestone="M1",
        blend_bytes=nbytes,
        renders=results,
        geometry=measurements,
        view_test="not_measured",
        geometry_limit=budgets["quality"]["lod0_faces_max"]["hero_building"],
        v12_city_solid_ms=dict(street=30.9, bridge=19.7),
        budgets=budgets,
    )
    dump(out / "bench.json", report)
    labels = {
        "detail": "门窗近景",
        "facade": "整栋立面",
        "roof": "屋顶特写",
        "scale": "量测底图",
    }
    lines = [
        "# 单栋样板实测 · M1",
        "",
        "Blender 4.5.17 LTS，1920 × 1080，自适应采样。单张时长包含 Cycles 准备、渲染、降噪和写入 PNG。15 分钟为镜头参考值。",
        "",
        "| 镜头 | 设备 | 采样上限 | 秒 | 参考时限 |",
        "|---|---|---:|---:|---|",
    ]
    for key, s in results.items():
        result = "满足" if s["within_reference"] else "未满足"
        lines.append(
            f"| {labels[key]} | {s['device']} | {s['samples_max']} | {s['seconds']} | {result} |"
        )
    lines += [
        "",
        f"建筑本体展开共 {data['building_faces']:,} 个多边形，{data['building_triangles']:,} 个三角形。包含瓦片、室内、托架、花箱与排水。单栋限额为 {report['geometry_limit']:,} 面。",
        "",
        f"含摄影用前场、铺地和门前草丛，主场景 LOD0 共 {data['unique_faces']:,} 个独立多边形，实例展开后 {data['instanced_faces']:,} 个多边形。表面与环境图像共 {len(data['images'])} 张。",
    ]
    if nbytes:
        lines += ["", f"主工程 {nbytes / 1e6:.3f} MB，外链库和贴图另计。"]
    lines += [
        "",
        "v12 README 城区实体视图主街 30.9 ms、石桥 19.7 ms。M1 为单栋打样。城区的 13 角度帧时、步行帧率、跨格停顿、前后台加载与内存留待 M2。没有将未测项目计入通过。",
        "",
    ]
    (out / "bench.md").write_text("\n".join(lines), encoding="utf8", newline="\n")
    if len(results) == len(shots) and (out / "scale_plate.png").is_file():
        template = Path(__file__).with_name("facade_review.html")
        page = template.read_text(encoding="utf8")
        report_path = template.parents[3] / "docs/reports/M1.md"
        published = "https://github.com/chasen2041maker/attack-on-titan-3d-modeling/releases/download/v13-m1/"
        (out / "M1.md").write_text(
            report_path.read_text(encoding="utf8").replace(published, ""),
            encoding="utf8",
            newline="\n",
        )
        for k, r in results.items():
            page = page.replace("@@" + k + "@@", f"{r['seconds']:.1f}")
        (out / "index.html").write_text(page, encoding="utf8", newline="\n")


if __name__ == "__main__":
    from aotgen.qa.walk_report import main

    main()
