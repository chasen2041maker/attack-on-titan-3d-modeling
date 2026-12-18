"""三角形分离轴判定。共边不算重叠，任意内部相交直接报告面号。"""

import numpy as np

TOLERANCE = 1e-9
BATCH_PAIRS = 65536


def _candidates(triangles):
    lo, hi = triangles.min(axis=1), triangles.max(axis=1)
    order = np.argsort(lo[:, 0], kind="stable")
    ranges = np.searchsorted(lo[order, 0], hi[order, 0] - TOLERANCE)
    start = np.arange(len(order)) + 1
    lengths = np.maximum(ranges - start, 0)
    a = np.repeat(start - 1, lengths)
    b = np.arange(len(a)) + np.repeat(ranges - np.cumsum(lengths), lengths)
    a, b = order[a], order[b]
    overlap_y = np.minimum(hi[a, 1], hi[b, 1]) - np.maximum(lo[a, 1], lo[b, 1])
    keep = overlap_y > TOLERANCE
    return a[keep], b[keep]


def _separated(a, b):
    edges = np.roll(a, -1, axis=1) - a
    perpendicular = np.stack((-edges[:, :, 1], edges[:, :, 0]), axis=2)
    axes = perpendicular / np.linalg.norm(perpendicular, axis=2, keepdims=True)
    first = np.matmul(axes, a.swapaxes(1, 2))
    second = np.matmul(axes, b.swapaxes(1, 2))
    overlap = np.minimum(first.max(axis=2), second.max(axis=2))
    overlap -= np.maximum(first.min(axis=2), second.min(axis=2))
    return (overlap <= TOLERANCE).any(axis=1)


def area(triangles):
    """逐面计算 UV 面积，遇到缺少角点、非有限或退化数据时拒绝。"""
    if triangles.ndim != 3 or triangles.shape[1:] != (3, 2) or not len(triangles):
        raise ValueError("UV 数据形状错误")
    u = triangles[:, 1] - triangles[:, 0]
    v = triangles[:, 2] - triangles[:, 0]
    values = abs(u[:, 0] * v[:, 1] - u[:, 1] * v[:, 0]) * 0.5
    if not np.isfinite(values).all() or values.min() <= 0:
        raise ValueError("UV 三角形退化")
    return values


def verify_lightmap(triangles):
    """验证回读的 UV1 未超边界且不重叠，返回实际面积利用率。"""
    areas = area(triangles)
    if triangles.min() <= 0 or triangles.max() >= 1:
        raise ValueError("UV1 超出有效区域")
    first, second = _candidates(triangles)
    for start in range(0, len(first), BATCH_PAIRS):
        a = first[start : start + BATCH_PAIRS]
        b = second[start : start + BATCH_PAIRS]
        left, right = triangles[a], triangles[b]
        indices = np.flatnonzero(~(_separated(left, right) | _separated(right, left)))
        if len(indices):
            i = indices[0]
            raise ValueError(f"UV1 重叠 {a[i]}、{b[i]}")
    return round(float(areas.sum()), 6)
