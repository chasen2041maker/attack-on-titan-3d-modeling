"""黄金镜头的几何复核和旧机位保真检查。可在 Blender 之外运行。"""

import hashlib
from itertools import product
import json
import math


# 按机位 ID 排序后，源测量记录和全部相机统一序列化。固定摘要用于发现原始值被改写。
_SURVEY_DIGEST = "6f3788e3b85b505a4cafb1c8666a1eaaa613327a6335471acab95ebc27aa0e5f"
_EPSILON = 1e-6
_FRAME = [1920, 1080]
_ROOF_LIMIT_M = 20
_WALL_HEIGHT_M = 50
# M0 约定的高度、焦距下限和上限。G2 以推定桥面 2.30 m 加上眼高计算。
_SHOTS = {
    "G1": (1.65, 35, 35),
    "G2": (3.95, 28, 35),
    "G3": (1.65, 24, 28),
    "G4": (1.65, 35, 35),
    "G5": (15, 50, 50),
    "G6": (120, 50, 50),
}


def _vector(values, length):
    if (
        not isinstance(values, (tuple, list))
        or len(values) != length
        or any(type(x) not in (int, float) or not math.isfinite(x) for x in values)
    ):
        raise ValueError(f"需要 {length} 维有限实数向量")
    return values


def _inside(position, bounds):
    return all(bounds[0][axis] <= position[axis] <= bounds[1][axis] for axis in (0, 1))


def _legacy(data, bounds):
    refs = data["references"]
    cameras = sorted(refs + data["archive"], key=lambda camera: camera["id"])
    survey = {**data["source"], "cameras": cameras}
    encoded = json.dumps(
        survey,
        sort_keys=True,
        ensure_ascii=False,
        allow_nan=False,
        separators=(",", ":"),
    ).encode("utf-8")
    if hashlib.sha256(encoded).hexdigest() != _SURVEY_DIGEST:
        raise ValueError("v12 原始测量与冻结记录不一致，请检查原位矩阵、参数和相机清单")
    selected = {cam["id"] for cam in cameras if _inside(cam["position_m"], bounds)}
    if (
        selected != {cam["id"] for cam in refs}
        or not {"v12_ref_10", "v12_ref_20"} <= selected
    ):
        raise ValueError(
            "按闭区间筛选的 v12 相机与 references 不符，或缺少街心树、石桥机位"
        )


def _basis(cam):
    eye = _vector(cam["position_m"], 3)
    target = _vector(cam["target_m"], 3)
    dx, dy, dz = (a - b for a, b in zip(target, eye))
    length = math.hypot(dx, dy, dz)
    span = math.hypot(dx, dy)
    if span <= _EPSILON or not math.isfinite(length):
        raise ValueError(f"{cam['id']} 视线方向未定义或垂直，无法确定水平轴")
    forward = (dx / length, dy / length, dz / length)
    right = (dy / span, -dx / span, 0)
    up = (-dx / span * forward[2], -dy / span * forward[2], span / length)
    matrix = cam["matrix_world"]
    expected = list(zip(right, up, (-x for x in forward), eye)) + [(0, 0, 0, 1)]
    if not isinstance(matrix, list) or len(matrix) != 4:
        raise ValueError(f"{cam['id']} 需要 4×4 世界矩阵")
    for row, reference in zip(matrix + [cam["forward"]], expected + [forward]):
        if math.dist(_vector(row, len(reference)), reference) > _EPSILON:
            raise ValueError(f"{cam['id']} 的世界矩阵或前向与机位、目标不一致")
    return right, up, forward


def _visible(cam, basis, point):
    delta = [x - y for x, y in zip(point, cam["position_m"])]
    x, y, depth = (sum(a * b for a, b in zip(axis, delta)) for axis in basis)
    half_width = depth * cam["sensor_width_mm"] / (2 * cam["lens_mm"])
    half_height = half_width * _FRAME[1] / _FRAME[0]
    if not (
        cam["clip_start_m"] <= depth <= cam["clip_end_m"]
        and abs(x) <= half_width
        and abs(y) <= half_height
    ):
        raise ValueError(f"{cam['id']} 取景或裁剪范围未覆盖 {tuple(point)}")


def _golden(cam, bounds):
    name = cam["id"]
    basis = _basis(cam)
    height, low, high = _SHOTS[name]
    lens, near, far = _vector(
        [cam["lens_mm"], cam["clip_start_m"], cam["clip_end_m"]], 3
    )
    if not (low <= lens <= high and 0 < near < far):
        raise ValueError(f"{name} 焦距或裁剪参数超界")
    if (
        cam["type"] != "PERSP"
        or cam["sensor_fit"] != "HORIZONTAL"
        or (cam["sensor_width_mm"], cam["sensor_height_mm"]) != (36, 24)
        or (cam["shift_x"], cam["shift_y"]) != (0, 0)
        or abs(cam["position_m"][2] - height) > _EPSILON
    ):
        raise ValueError(f"{name} 透视、传感器、移轴或高度不符")
    if name != "G6" and not _inside(cam["position_m"], bounds):
        raise ValueError(f"{name} 位置超出样板区")
    if name in ("G1", "G2", "G3", "G4") and cam["dof"]["enabled"] is not True:
        raise ValueError(f"{name} 人眼镜头需要轻微景深")
    target = cam["target_m"]
    _visible(cam, basis, target)
    if name in ("G1", "G5"):
        if target[1] <= bounds[1][1]:
            raise ValueError(f"{name} 应朝向北侧主墙")
        for z in (0, _WALL_HEIGHT_M):
            _visible(cam, basis, (target[0], target[1], z))
    elif not _inside(target, bounds):
        raise ValueError(f"{name} 目标超出样板区")
    if name == "G6":
        for corner in product(*zip(*bounds), (0, _ROOF_LIMIT_M)):
            _visible(cam, basis, corner)


def validate_cameras(data, bounds):
    """复核已按 golden.schema.json 解码的字典和 [[西, 南], [东, 北]] 米制闭区间。

    校验原始测量摘要、原位筛选及黄金镜头的几何一致性。成功返回 None，失败抛 ValueError。
    """
    try:
        minimum, maximum = bounds
        if any(a >= b for a, b in zip(_vector(minimum, 2), _vector(maximum, 2))):
            raise ValueError("样板区边界必须从西南到东北")
        comparison = data["comparison"]
        if (
            data["schema_version"] != 1
            or comparison["resolution_px"] != _FRAME
            or comparison["pixel_aspect"] != [1, 1]
        ):
            raise ValueError("镜头规格版本或对比画幅不符")
        _legacy(data, bounds)
        shots = data["golden"]
        if len(shots) != len(_SHOTS) or {shot["id"] for shot in shots} != set(_SHOTS):
            raise ValueError("G1 至 G6 必须各出现一次")
        for shot in shots:
            _golden(shot, bounds)
    except (KeyError, IndexError, TypeError, OverflowError) as exc:
        raise ValueError("镜头规格或边界缺失、格式错误或数值溢出") from exc
