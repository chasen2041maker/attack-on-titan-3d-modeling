"""校验石桥复测原始记录和实帧，汇总给离线对照页。"""

from hashlib import sha256
import json
from pathlib import Path
from statistics import median
import sys

RUNS = 3
FRAMES = 16
SAMPLES = {"baseline": 4, "optimized": 2}
VIEWS = ("G1", "G2", "G3", "G4", "G5", "G6")
SPECS = Path(__file__).resolve().parents[2] / "v13/spec/budgets.json"


def _load(path):
    return json.loads(path.read_text(encoding="utf8"))


def _validate(row, identity, budget):
    expected = dict(
        hashes=identity,
        status="complete",
        resolution_px=budget["resolution_px"],
        blender="4.5.17 LTS",
        visible_lods={"LOD1": 46},
        method="offscreen_readback",
        warmups_per_view=3,
    )
    if any(row[k] != value for k, value in expected.items()):
        raise ValueError("各进程的基线或测试方法不一致")


def _sweep(row, mode, budget):
    if row["eevee_view_samples"] != SAMPLES[mode]:
        raise ValueError("采样档不一致")
    for key in ("solid", "material", "material_repeat"):
        block = row[key]
        if tuple(block["views"]) != VIEWS:
            raise ValueError("机位数量或顺序有误")
        for sample in block["views"].values():
            times = sample["angles_ms"]
            if (
                len(times) != budget["angles"]
                or median(times) != sample["median_ms"]
                or min(times) <= 0
            ):
                raise ValueError("角度数据不完整")
    first = row["material"]
    repeat = row["material_repeat"]
    return dict(
        pid=row["pid"],
        first_ms=first["views"]["G2"]["median_ms"],
        repeat_ms=repeat["views"]["G2"]["median_ms"],
        initial_ms=row["first_draw_ms"]["G2"],
        solid_ms=row["solid"]["views"]["G2"]["median_ms"],
        worst_view=first["slowest_view"],
        worst_ms=first["median_ms"],
        worst_repeat_ms=repeat["median_ms"],
        worst_solid_ms=row["solid"]["median_ms"],
    )


def _ablation(row):
    result = {}
    for key, values in row["ablation"].items():
        control, test, restored = (values[k] for k in ("control", "test", "restored"))
        if control["sha256"] == test["sha256"]:
            raise ValueError("隔离未改变画面")
        result[key] = dict(
            control_ms=control["median_ms"],
            test_ms=test["median_ms"],
            restored_ms=restored["median_ms"],
            selection=values["selection"],
            restored_hash_match=control["sha256"] == restored["sha256"],
        )
    return result


def _crossings(row, mixed=False):
    result = {}
    for k, v in row.items():
        if not v["crossings"] or any(
            bool(item["changed"]) != mixed for item in v["crossings"]
        ):
            raise ValueError("换档数量与实测方式不符")
        if max(c["ms"] for c in v["crossings"]) != v["max_crossing_ms"]:
            raise ValueError("跨格耗时不符")
        result[k] = {
            key: value
            for key, value in v.items()
            if key not in {"frames_ms", "crossings"}
        }
        result[k]["frame_count"] = len(v["frames_ms"])
        result[k]["crossing_count"] = len(v["crossings"])
    return result


def _frames(folder, record):
    frames = record["frames"]
    if len(frames) != FRAMES or len({item["sha256"] for item in frames}) != FRAMES:
        raise ValueError("缺帧或画面重复")
    for i, item in enumerate(frames, 1):
        filename = f"frames/{i:02}.png"
        raw = (folder / filename).read_bytes()
        if filename != item["file"] or sha256(raw).hexdigest() != item["sha256"]:
            raise ValueError(f"帧文件不符 {filename}")
    return frames


def summarize(folder):
    """仅汇总同一 M4 版本的独立进程和同步读回数据，漏帧、错序或摘要不符拒绝发布。"""
    budget = _load(SPECS)["realtime"]
    names = ("shiganshina-m4.blend", "navigation.json", "build_manifest.json")
    hashes = {
        name: sha256((folder / "sample" / name).read_bytes()).hexdigest()
        for name in names
    }
    experiment = dict(hashes=hashes)
    pids = set()

    def read(mode, i=1):
        row = _load(folder / f"{mode}_{i}.json")
        if row["mode"] != mode:
            raise ValueError("实验名称不符")
        _validate(row, hashes, budget)
        return row

    for mode in SAMPLES:
        rows = [read(mode, i + 1) for i in range(RUNS)]
        pids.update(r["pid"] for r in rows)
        experiment[mode] = [_sweep(row, mode, budget) for row in rows]
    if len(pids) != RUNS * len(SAMPLES):
        raise ValueError("主试验进程号重复")
    experiment["ablation"] = _ablation(read("isolate"))
    walk = read("cross")
    standard = _crossings(walk["walk"])
    mixed = _crossings(walk["mixed_walk"], True)
    experiment["walk"] = {
        **standard["cold"],
        "frames": _frames(folder, read("capture")),
        "standard": standard,
        "mixed": mixed,
        "max_crossing_ms": max(item["max_crossing_ms"] for item in standard.values()),
    }
    experiment["limit_ms"] = budget["eevee_preview_ms_max"]
    return experiment


if __name__ == "__main__":
    output = Path(sys.argv[1])
    result = summarize(output)
    (output / "results.json").write_text(
        json.dumps(result, indent=2, allow_nan=False) + "\n", encoding="utf8"
    )
