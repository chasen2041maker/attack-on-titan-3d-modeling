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
