"""在独立只读进程中逐项隔离石桥成本，不保存场景。"""

from statistics import median
from time import perf_counter

import bpy

from aotgen.qa import walk_bench as base

ZONES = {"water", "quay", "pier"}


def _material_control(key):
    mat = bpy.data.materials["MI_Street_" + key]
    graph = mat.node_tree
    node = graph.get_output_node("EEVEE")
    link = node.inputs[0].links[0]
    socket = link.from_socket
    trial = graph.nodes.new("ShaderNodeBsdfPrincipled")
    trial.inputs["Base Color"].default_value = mat.diffuse_color
    trial.inputs["Roughness"].default_value = mat.roughness
    graph.links.new(trial.outputs[0], node.inputs[0])
    mat.update_tag()

    def restore():
        graph.nodes.remove(trial)
        graph.links.new(socket, node.inputs[0])
        mat.update_tag()

    return restore, mat.name


def _prop_control():
    removed = []
    for obj in list(bpy.context.visible_objects):
        if obj.get("aot_kind") != "instance" or obj.get("aot_lod") != "LOD1":
            continue
        group = obj.instance_collection
        for child in list(group.objects):
            if child.get("zone") in ZONES:
                group.objects.unlink(child)
                removed.append((group, child))
    if not removed:
        raise RuntimeError("无可测的岸边陈设")

    def restore():
        for group, child in removed:
            group.objects.link(child)

    return restore, len(removed)


def _view(buf, space, region, name="G2"):
    poses = list(base._camera(name))
    for _ in range(base.WARMUP_ROUNDS):
        base._draw(buf, space, region, *poses[base.COUNT // 2])
    times = []
    for view, proj in poses:
        start = perf_counter()
        base._draw(buf, space, region, view, proj)
        times.append(round(1000 * (perf_counter() - start), 3))
    return dict(angles_ms=times, median_ms=median(times), sha256=base._hash(buf))


def isolate(buf, space, region, order):
    """同一次启动内交替测量原版和单项替代，撤销后重复原版用于校验。"""
    trials = {}
    for key in order:
        control = _view(buf, space, region)
        restore, selection = (
            _prop_control() if key == "props" else _material_control(key)
        )
        try:
            bpy.context.view_layer.update()
            _view(buf, space, region)
            yield 1.2
            test = _view(buf, space, region)
        finally:
            restore()
            bpy.context.view_layer.update()
        _view(buf, space, region)
        yield 0.4
        restored = _view(buf, space, region)
        if test["sha256"] == control["sha256"]:
            raise RuntimeError(f"禁用 {key} 未改变 G2 帧")
        trials[key] = dict(
            control=control, test=test, restored=restored, selection=selection
        )
        print(
            "G2_AB",
            key,
            control["median_ms"],
            test["median_ms"],
            restored["median_ms"],
            flush=True,
        )
    base.RESULT["ablation"] = trials
