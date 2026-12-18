"""独立读取 M3 或 M4 单元，按实际采样坐标和世界三角形面积测量基础图像的纹素密度。"""

from collections import defaultdict
import json
from math import sqrt, isclose
from pathlib import Path
import sys

import numpy as np


CHANNELS = ("BaseColor", "ARM", "NormalGL")
DETAIL_SLOTS = {"M_Glass", "M_Timber", "M_Metal", "M_Fabric", "M_Stone"}
GROUPS = ("LOD0_detail", "LOD0_general", "LOD1", "LOD2")
NOTES = [
    "LOD0_detail 保守纳入有 building_id 的整栋木材、玻璃、金属、织物和石材，覆盖门窗、百叶、招牌，也包含梁、石墙等。单元内没有逐面门窗标签，无法精确拆开。",
    "采用基础色、ARM、切线法线中像素最少的一张。面积密度无法识别方向性拉伸、纹理内容清晰度、遮挡或重复花纹。辅助风化遮罩、瓦行、窗内视差和水纹不计作基础分辨率。",
    "actual 使用材质采样路径。UV0 等比缩放用 uv_repeat，旋转不改变面积。若材质直接采用世界 XY 投影，垂直面会坍缩。uv0_only 为原始 UV0 不乘重复率的参照值。",
    "按展开的所有单元三角形统计，包括背面、内部与小金属件。LOD1 给出 256 下限及超额比例，LOD2 同时报 64 下限与 64–128 区间。高于目标属于资源开销风险。浮点误差按原值计。",
]


def _buffer(data, field, width, dtype=np.float32):
    buf = np.empty(len(data) * width, dtype=dtype)
    data.foreach_get(field, buf)
    return buf.reshape(-1, width)


def _source(socket):
    if len(socket.links) != 1:
        raise ValueError("底图采样输入缺失或重复")
    return socket.links[0].from_node


def _projection(node, repeat):
    if node.type == "MAPPING":
        uv = _source(node.inputs[0])
        if uv.type != "UVMAP" or uv.uv_map != "UV0" or node.vector_type != "POINT":
            raise ValueError("无法按 UV0 测算")
        if any(abs(v) > 1e-7 for v in node.inputs["Rotation"].default_value[:2]):
            raise ValueError("非平面旋转")
        if not all(
            isclose(v, repeat, rel_tol=1e-6)
            for v in node.inputs["Scale"].default_value[:2]
        ):
            raise ValueError("uv_repeat 与 Mapping 的缩放不一致")
        return "UV0", repeat
    if node.type != "COMBXYZ":
        raise ValueError("未知投影 " + node.type)
    scales = []
    for axis, field in enumerate(node.inputs[:2]):
        mul = _source(field)
        if mul.type != "MATH" or mul.operation != "MULTIPLY" or mul.inputs[1].is_linked:
            raise ValueError("未知平面映射")
        sep = _source(mul.inputs[0])
        if (
            sep.type != "SEPXYZ"
            or mul.inputs[0].links[0].from_socket != sep.outputs[axis]
        ):
            raise ValueError("坐标轴不是 X、Y")
        pos = _source(sep.inputs[0])
        if (
            pos.type != "NEW_GEOMETRY"
            or sep.inputs[0].links[0].from_socket.name != "Position"
        ):
            raise ValueError("映射未使用世界位置")
        scales.append(float(mul.inputs[1].default_value))
    return "world_xy", sqrt(abs(scales[0] * scales[1]))


def material_info(mat):
    """返回三通道最低像素数和坐标映射，遇到缺图、未连接或非受支持采样时中止。"""
    images = {}
    scan = mat["texture_set"]
    source = None
    for n in mat.node_tree.nodes:
        if n.type != "TEX_IMAGE" or not n.image:
            continue
        name = Path(n.image.filepath).stem
        if name not in {f"T_{scan}_{ch}" for ch in CHANNELS}:
            continue
        if (
            not n.outputs[0].is_linked
            or min(n.image.size) <= 0
            or n.projection != "FLAT"
        ):
            raise ValueError(f"图像不可采样 {name}")
        images[name] = list(n.image.size)
        coord = _source(n.inputs[0])
        if source is not None and coord != source:
            raise ValueError("三通道投影不一致 " + mat.name)
        source = coord
    if len(images) != len(CHANNELS):
        raise ValueError("缺少基础三贴图 " + mat.name)
    repeat = float(mat["uv_repeat"])
    method, scale = _projection(source, repeat)
    return dict(
        images=images,
        master=mat["master_slot"],
        uv_repeat=repeat,
        method=method,
        scale=scale,
        linear_px=sqrt(min(w * h for w, h in images.values())),
    )


def area2(coords):
    """返回每行一个二维三角形的绝对面积，输入维度为 N × 3 × 2。"""
    p = coords[:, 1] - coords[:, 0]
    q = coords[:, 2] - coords[:, 0]
    return 0.5 * np.abs(p[:, 0] * q[:, 1] - p[:, 1] * q[:, 0])


def _mesh(ref, ob):
    mesh = ob.data
    transform = np.asarray(ref.matrix_world.to_3x3()) @ np.asarray(
        ob.matrix_world.to_3x3()
    )
    # 平移不影响面积，先去掉单元偏移以保留小面精度。
    xyz = _buffer(mesh.vertices, "co", 3).astype(np.float64) @ transform.T
    mesh.calc_loop_triangles()
    triangles = mesh.loop_triangles
    pos = xyz[_buffer(triangles, "vertices", 3, np.int32)]
    tex = _buffer(mesh.uv_layers["UV0"].data, "uv", 2).astype(np.float64)
    uv = tex[_buffer(triangles, "loops", 3, np.int32)]
    area = 0.5 * np.linalg.norm(
        np.cross(pos[:, 1] - pos[:, 0], pos[:, 2] - pos[:, 0]), axis=1
    )
    slots = _buffer(triangles, "material_index", 1, np.int32).ravel()
    return area, area2(uv), area2(pos[:, :, :2]), slots


def _group(lod, ob, mat):
    if lod != "LOD0":
        return lod
    if ob.get("aot_item") in {"seal", "sign"} or (
        ob.get("building_id") and mat["master"] in DETAIL_SLOTS
    ):
        return "LOD0_detail"
    return "LOD0_general"


def _measure(ref, ob, info):
    area, uv, world, slots = _mesh(ref, ob)
    if not all(np.isfinite(x).all() for x in (area, uv, world)):
        raise ValueError("三角形存在非有限数值 " + ob.name)
    for i, mat in enumerate(ob.data.materials):
        if mat.name not in info:
            info[mat.name] = material_info(mat)
        opt = info[mat.name]
        mask = slots == i
        if not mask.any():
            continue
        a = area[mask]
        mapped = world if opt["method"] == "world_xy" else uv
        safe = np.where(a > 0, a, 1)
        density = np.sqrt(mapped[mask] / safe) * opt["linear_px"] * opt["scale"]
        native = np.sqrt(uv[mask] / safe) * opt["linear_px"]
        group = _group(ref["aot_lod"], ob, opt)
        yield group, mat.name, np.column_stack((a, density, native))


def stats(area, density, low, high=None):
    """返回达标面积、面积加权分位值、退化与范围外计数。高于上限单列。"""
    below = density < low
    above = density > high if high is not None else np.zeros(len(area), dtype=bool)
    in_range = ~(below | above)
    total = area.sum()
    if total <= 0:
        raise ValueError("样本没有有效面积")
    order = np.argsort(density)
    idx = np.searchsorted(np.cumsum(area[order]), total * np.array([0.05, 0.5, 0.95]))
    p05, med, p95 = density[order[idx]]

    def ratio(mask):
        return float(100 * area[mask].sum() / total)

    return dict(
        min=float(density.min()),
        triangle_median=float(np.median(density)),
        weighted_p05=float(p05),
        weighted_median=float(med),
        weighted_p95=float(p95),
        max=float(density.max()),
        at_least_min_pct=ratio(~below),
        in_range_pct=ratio(in_range),
        below_pct=ratio(below),
        above_pct=ratio(above),
        below_m2=float(area[below].sum()),
        in_range_m2=float(area[in_range].sum()),
        collapsed=int((density == 0).sum()),
        below_count=int(below.sum()),
        above_count=int(above.sum()),
    )


def _summary(items, limits):
    s, d, n = np.concatenate(items, axis=0).T
    mask = s > 0
    return dict(
        triangles=len(s),
        zero_area=int((~mask).sum()),
        m2=float(s.sum()),
        limits=limits,
        actual=stats(s[mask], d[mask], *limits),
        uv0_only=stats(s[mask], n[mask], *limits),
    )


def survey(scene, budget):
    """对分区集合的每次实例化进行测量，未知材质坐标映射与缺少单元会报错。"""
    if scene.unit_settings.scale_length != 1:
        raise ValueError("场景需使用米制")
    limits = dict(
        LOD0_detail=[budget["door_window_sign_min"]],
        LOD0_general=[budget["near_min"]],
        LOD1=[budget["mid"], budget["mid"]],
        LOD2=budget["far"],
    )
    entries = defaultdict(list)
    info = {}
    anomalies = []
    for ref in scene.objects:
        if ref.get("aot_kind") not in {"cell", "instance"}:
            continue
        for ob in ref.instance_collection.objects:
            for group, name, values in _measure(ref, ob, info):
                entries[group, name].append(values)
                bad = values[:, 1] < limits[group][0]
                if bad.any():
                    anomalies.append(
                        dict(
                            group=group,
                            object=ob.name,
                            material=name,
                            below_m2=float(values[bad, 0].sum()),
                            count=int(bad.sum()),
                        )
                    )
    rows = {
        g: _summary(
            [a for (k, _), v in entries.items() if g == k for a in v], limits[g]
        )
        for g in GROUPS
    }
    by_material = [
        dict(group=g, material=name, **_summary(v, limits[g]))
        for (g, name), v in sorted(entries.items())
    ]
    anomalies.sort(key=lambda x: -x["below_m2"])
    return dict(
        notes=NOTES,
        groups=rows,
        materials=info,
        breakdown=by_material,
        below_minimum=anomalies,
    )


def report(scene, manifest, spec):
    """按三个层次的实物计算密度，数量和清单不符时中止。"""
    result = survey(scene, spec["budgets"]["quality"]["texel_px_per_m"])
    result["geometry_sha256"] = manifest["geometry_sha256"]
    if sum(g["triangles"] for g in result["groups"].values()) != sum(
        g["triangles"] for g in manifest["levels"].values()
    ):
        raise ValueError("三角形数量与清单不符")
    return result


def main():
    import bpy

    root, output = [Path(p).resolve() for p in sys.argv[sys.argv.index("--") + 1 :]]
    if bpy.app.version != (4, 5, 17) or not bpy.app.background or bpy.data.filepath:
        raise RuntimeError("需要 Blender 4.5.17 后台空场景")
    if (
        output.is_relative_to(root)
        or output.suffix != ".json"
        or "第十二版" in output.parts
    ):
        raise ValueError("报告需存于交付目录之外的独立 JSON")
    if "第十二版" in root.parts:
        raise ValueError("仅供 M3 和 M4 工程使用")
    manifest = json.loads((root / "build_manifest.json").read_text(encoding="utf8"))
    names = {"M3": "shiganshina-m3.blend", "M4": "shiganshina-m4.blend"}
    if manifest.get("milestone") not in names:
        raise ValueError("需要 M3 或 M4 的构建清单")
    bpy.ops.wm.open_mainfile(
        filepath=str(root / names[manifest["milestone"]]),
        load_ui=False,
        use_scripts=False,
    )
    spec = json.loads((root / "spec.json").read_text(encoding="utf8"))
    result = report(bpy.context.scene, manifest, spec)
    output.write_text(
        json.dumps(result, indent=2, ensure_ascii=False, allow_nan=False) + "\n",
        encoding="utf8",
    )
    for k, g in result["groups"].items():
        print(k, g["m2"], g["actual"], flush=True)


if __name__ == "__main__":
    main()
