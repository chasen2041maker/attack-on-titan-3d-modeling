"""校验 v12 重渲与 M4 正式帧，输出不依赖网络的对照资料。"""

import json
import math
from pathlib import Path
from shutil import copyfile

from PIL import Image

from ..day_review import SHOTS
from .plates import attach_archive, check_plate, pair
from .png import digest
from .rig import GOLDEN, FRAME, REFS, SPEC


HERE = Path(__file__).resolve().parent
BUDGET = json.loads((SPEC / "budgets.json").read_text(encoding="utf8"))["offline"]
VIEWS = {v["id"]: v for v in GOLDEN["golden"]}
CAPTION = {
    "v12_ref_10": ("街心的树荫", "从街面向西抬头，观察树冠投影与两侧木构的层次。"),
    "v12_ref_20": ("石桥与码头", "站在石桥上看向水门，对照船只、两岸高差与水面倒影。"),
    "v12_ref_extra_14": ("水街民居", "观察窗棂与木梁的进深，以及连续立面如何交接。"),
    "v12_ref_extra_23": ("仰望内门", "沿街心向上看，比较门徽、拱券与砌块的比例。"),
    "v12_ref_extra_33": (
        "东岸街屋",
        "与水街民居相距很近，眼点低约 9 厘米，焦距短 1 毫米。",
    ),
    **{key: (title, detail) for key, title, detail, *_ in SHOTS},
}
MATRIX_TOLERANCE = 1e-5


def _read(source):
    return json.loads(source.read_text(encoding="utf8"))


def _check_matrix(row, record):
    # 五个冻结视点不容许偏差。新设黄金镜头原始参数为双精度，Blender 变换以单精度计算。
    if record["id"] in REFS:
        return row["matrix_world"] == record["matrix_world"]
    matrix = row["matrix_world"]
    return len(matrix) == 4 and all(
        len(a) == 4
        and all(abs(x - y) <= MATRIX_TOLERANCE for x, y in zip(a, b, strict=True))
        for a, b in zip(matrix, record["matrix_world"], strict=True)
    )


def _validate(row, camera, manifest):
    old = manifest is None
    key = camera["id"]
    expected = dict(
        id=key if old else "morning_" + key,
        camera=key,
        preset="legacy" if old else "morning",
        clock="原场景" if old else "08:30",
        lens_mm=camera["lens_mm"],
        samples=GOLDEN["source"]["render"]["cycles"]["samples"]
        if old
        else BUDGET["samples_max"],
        resolution=FRAME,
    )
    if old:
        expected.update(device="CPU", source_sha256=GOLDEN["source"]["source_sha256"])
    else:
        expected.update(manifest_sha256=manifest)
    if row.get("device") not in {"CPU", "CUDA"} or not expected.items() <= row.items():
        raise ValueError(f"{key} 出图记录与冻结设置或当前工程不符")
    if not _check_matrix(row, camera):
        raise ValueError(f"{key} 世界矩阵与机位不符")
    if not math.isfinite(row["seconds"]) or row["seconds"] <= 0:
        raise ValueError(f"{key} 缺少真实耗时")


def _inspect(root, camera, manifest=None):
    name = ("" if manifest is None else "morning_") + camera["id"]
    file = root / (name + ".png")
    meta = _read(root / (name + ".json"))
    _validate(meta, camera, manifest)
    if digest(file) != meta["png_sha256"]:
        raise ValueError(f"{name} 图片摘要与出图记录不同")
    with Image.open(file) as image:
        if image.format != "PNG" or list(image.size) != FRAME or image.mode != "RGB":
            raise ValueError(f"{name} 需要 1920 × 1080 RGB PNG")
        if image.info.get("Camera", camera["id"]) != camera["id"]:
            raise ValueError(f"{name} PNG 相机名不符")
        if any(c in str(image.info.get("File", "")) for c in ("/", "\\")):
            raise ValueError(f"{name} 含本机路径元数据")
        image.verify()
    return dict(meta, file=file.name)


def _plate(dest, key, before, after, check):
    name = (check_plate if check else pair)(dest, before, after)
    row = dict(
        key=key,
        title=CAPTION[key][0],
        caption=CAPTION[key][1],
        old=before,
        new=after,
        match=REFS[key],
        pair=name,
        pair_sha256=digest(dest / name),
    )
    candidate = GOLDEN["comparison"]["gallery_candidates"].get(key)
    if candidate:
        original = (SPEC.parents[1] / candidate).resolve(strict=True)
        if original.parent != SPEC.parents[1] / "景点":
            raise ValueError("原图须位于旧图库内")
        row["archive"] = attach_archive(
            original,
            dest / before["file"],
            dest / ("archive_" + original.name),
            check=check,
        )
    return row


def _documents(data):
    encoded = json.dumps(data, ensure_ascii=False, indent=2, allow_nan=False) + "\n"
    html = (HERE / "comparison.html").read_text(encoding="utf8")
    # 首屏和所有数据都在本地，不需 file:// 请求 JSON。渲染数据按文本插入。
    html = html.replace("@@DATA@@", encoded.replace("<", r"\u003c"))
    return {"compare.html": html, "comparison.json": encoded}


def _collect(project, dest, check):
    project = Path(project).resolve(strict=True)
    dest = Path(dest).resolve(strict=True)
    if project == dest or any(
        "第十二版" in p.parts or p.is_relative_to(SPEC.parents[1])
        for p in (project, dest)
    ):
        raise ValueError("需要仓库外独立 M4 与对比目录")
    receipt = project / "build_manifest.json"
    if _read(receipt)["milestone"] != "M4":
        raise ValueError("新版必须为 M4 正式工程")
    sha = digest(receipt)
    old = {key: _inspect(dest, ref) for key, ref in REFS.items()}
    new = {key: _inspect(project, ref, sha) for key, ref in {**REFS, **VIEWS}.items()}
    for row in new.values():
        for file in (row["file"], row["id"] + ".json"):
            if check:
                if digest(project / file) != digest(dest / file):
                    raise ValueError(f"{file} 对照目录与主目录不一致")
            else:
                copyfile(project / file, dest / file)
    pairs = [_plate(dest, key, old[key], new[key], check) for key in REFS]
    golden = [
        dict(
            key=key,
            title=CAPTION[key][0],
            caption=CAPTION[key][1],
            match=ref,
            new=new[key],
        )
        for key, ref in VIEWS.items()
    ]
    return dict(
        manifest_sha256=sha,
        source_sha256=GOLDEN["source"]["source_sha256"],
        pairs=pairs,
        golden=golden,
    )


def publish(project, dest):
    """读取 M4 完整输出和已有旧机位图的独立目录。验证成功后生成全套对照文件，任何缺图均中止。"""
    data = _collect(project, dest, False)
    for file, body in _documents(data).items():
        (Path(dest) / file).write_text(body, encoding="utf8", newline="\n")
    print(
        "M4_COMPARE", len(data["pairs"]), len(data["golden"]), data["manifest_sha256"]
    )
    return data


def check_delivery(project, dest):
    """只读校验两目录中的镜头、帧、归档和文档。返回可交付文件名元组，缺失或不一致抛错。"""
    data = _collect(project, dest, True)
    names = []
    for shot in (*data["pairs"], *data["golden"]):
        for key in ("old", "new"):
            if key in shot:
                names.extend([shot[key]["file"], shot[key]["id"] + ".json"])
        if "pair" in shot:
            names.append(shot["pair"])
        if "archive" in shot:
            names.append(shot["archive"]["file"])
    for file, body in _documents(data).items():
        if (Path(dest) / file).read_text(encoding="utf8") != body:
            raise ValueError(f"{file} 与原始镜头记录不符")
        names.append(file)
    return tuple(sorted(names))
