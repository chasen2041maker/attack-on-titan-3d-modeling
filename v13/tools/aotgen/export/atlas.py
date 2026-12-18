"""将米制表面的投影岛按面积重新排版，逐岛留出独立光照纹理边距。"""

from math import sqrt
import numpy as np

from aotgen.layout.finish import balance
from aotgen.materials.street import SCANS

BASE_SIDE = 2048
GUTTER_PX = 2
SEARCH_STEPS = 16


def _shelves(sizes, order, side, factor):
    # 按高度递减逐行排放。每个岛四周单独保留边距，十分细的窗框也至少占一像素。
    rects = np.maximum(np.ceil(sizes * factor), 1).astype(int) + GUTTER_PX * 2
    if rects.max() > side:
        return None
    origins = np.empty_like(rects)
    x = y = h = 0
    for i in order:
        w, d = rects[i]
        if x + w > side:
            y += h
            h = x = 0
        if y + d > side:
            return None
        origins[i] = (x + GUTTER_PX, y + GUTTER_PX)
        x += w
        h = max(h, d)
    return origins


def _lightmap(local, index, counts, side):
    # UV0 的纹理倍率因材质而异。按世界面积还原每个岛的实际尺寸后再排版。
    starts = np.cumsum(counts) - counts
    lo = np.minimum.reduceat(local, starts, axis=0)
    size = np.maximum.reduceat(local, starts, axis=0) - lo
    if np.any(size <= 0) or not np.isfinite(size).all():
        raise ValueError("存在零尺寸岛")
    spin = size[:, 0] < size[:, 1]
    uv = local - lo[index]
    # 只旋转，不镜像，保持三角形的绕序。
    uv[spin[index]] = np.stack((uv[:, 1], size[index, 0] - uv[:, 0]), axis=1)[
        spin[index]
    ]
    size[spin] = size[spin, ::-1]
    order = np.argsort(-size[:, 1], kind="stable")
    lower, upper = 0, side / sqrt(float(np.prod(size, axis=1).sum()))
    packing = None
    for _ in range(SEARCH_STEPS):
        factor = (lower + upper) / 2
        result = _shelves(size, order, side, factor)
        if result is None:
            upper = factor
        else:
            lower = factor
            packing = result
    if packing is None:
        raise ValueError("UV1 排版空间不足")
    scale = np.maximum(size * lower, 1.0) / size
    atlas = (uv * scale[index] + packing[index]) / side
    if np.any(atlas <= 0) or np.any(atlas >= 1):
        raise ValueError("UV1 超出 0–1")
    return atlas


def _area(uv, triangles):
    a, b, c = (uv[triangles[:, i]] for i in range(3))
    u, v = b - a, c - a
    return (u[:, 0] * v[:, 1] - u[:, 1] * v[:, 0]) / 2


def _triangles(mesh):
    mesh.calc_loop_triangles()
    n = len(mesh.loop_triangles)
    tris = np.empty(n * 3, dtype="i")
    faces = np.empty(n, dtype="i")
    geo = np.empty(n, dtype="f")
    mesh.loop_triangles.foreach_get("loops", tris)
    mesh.loop_triangles.foreach_get("polygon_index", faces)
    mesh.loop_triangles.foreach_get("area", geo)
    if np.any(geo <= 0) or not np.isfinite(geo).all():
        raise ValueError("三角面无效")
    return tris.reshape(-1, 3), faces, geo


def _projected(model, budget):
    mapping = {k: {"uv_repeat": SCANS[k].repeat} for k in set(model.keys)}
    balance(model, mapping, budget)
    coords = []
    for key, ring in zip(model.keys, model.uv, strict=True):
        f = SCANS[key]
        if f.master == "M_Timber":
            ring = [(-v, u) for u, v in ring]
        coords.extend((u * f.repeat, v * f.repeat) for u, v in ring)
    return np.asarray(coords)


def _check_winding(values, faces, length):
    if np.any(values == 0) or not np.isfinite(values).all():
        raise ValueError("UV 退化")
    signs = np.bincount(faces, weights=np.sign(values), minlength=length)
    if np.any(abs(signs) != np.bincount(faces, minlength=length)):
        raise ValueError("同一岛内的三角面折叠")


def write_layers(mesh, model, budget, side):
    """写入 UV0 与 UV1，返回各环对应图层和密度范围。遇退化或密度不足时停止。"""
    triangles, faces, geo = _triangles(mesh)
    counts = np.asarray([len(ring) for ring in model.uv])
    length = len(counts)
    index = np.repeat(np.arange(length), counts)
    uv = _projected(model, budget)
    signed = _area(uv, triangles)
    _check_winding(signed, faces, length)
    ratios = abs(signed) / geo
    minimum = np.full(length, np.inf)
    np.minimum.at(minimum, faces, ratios)
    # 极细倒角和非平面手工屋瓦以最小三角形密度为准，保留每岛纹理方向。
    target = (budget["door_window_sign_min"], budget["mid"], budget["far"][0])[
        model.lod
    ]
    scales = np.maximum(1, (target * 1.003 / BASE_SIDE) / np.sqrt(minimum))
    uv *= scales[index, None]
    physical = uv / ((np.sqrt(minimum) * scales)[index, None])
    atlas = _lightmap(physical, index, counts, side)
    density = np.sqrt(abs(_area(uv.astype("f"), triangles)) / geo) * BASE_SIDE
    if density.min() < target or (model.lod == 2 and density.max() > budget["far"][1]):
        raise ValueError(f"{mesh.name} 密度超界 {density.min()}–{density.max()}")
    light_area = _area(atlas.astype("f"), triangles)
    _check_winding(light_area, faces, length)
    for name, data in (("UV0", uv), ("UV1", atlas)):
        mesh.uv_layers.new(name=name, do_init=False).data.foreach_set(
            "uv", data.astype("f").ravel()
        )
    mesh.uv_layers.active_index = 0
    mesh.uv_layers[0].active_render = True
    return dict(
        texel_px_m=[round(float(x), 3) for x in (density.min(), density.max())],
        islands=length,
        gutter_px=GUTTER_PX,
        lightmap_px=side,
        lightmap_fill=round(float(np.abs(light_area).sum()), 6),
    )
