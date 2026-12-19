"""独立核对文件单位、网格数据和逐角 UV，不依赖 Blender 上下文。"""

from dataclasses import dataclass
import json
import struct

import numpy as np

SAMPLES = (
    "AS_mill_0_L0",
    "AS_cottage_0_L0",
    "AS_barn_1_L0",
    "AS_cart_2_L0",
    "AS_oak_0_L0",
    "AS_willow_1_L1",
    "AS_pine_2_L2",
    "AS_meadow_0_L0",
    "AS_wheat_0_L0",
    "AS_ancient_0_L1",
)
CM_PER_M = 100
POINT_LIMIT_M = 2e-5
UV_LIMIT = 3e-6


def bounds(xyz):
    """对非空的有限坐标表取逐轴最小值和最大值，非法数据抛错。"""
    vertices = np.asarray(xyz, dtype=np.float64)
    if (
        vertices.ndim != 2
        or vertices.shape[1] != 3
        or not vertices.size
        or not np.isfinite(vertices).all()
    ):
        raise ValueError("无效顶点数据")
    return np.stack((vertices.min(axis=0), vertices.max(axis=0)))


def distance(actual, expected, limit, label):
    """比较同形数值表，在给定绝对容差内返回最大分量误差。"""
    a, b = np.asarray(actual, dtype=np.float64), np.asarray(expected, dtype=np.float64)
    if a.shape != b.shape or not a.size:
        raise ValueError(f"{label} 维度不同或为空")
    err = float(np.max(np.abs(a - b)))
    if not np.isfinite(err) or err > limit:
        raise ValueError(f"{label} 误差超限 {err}")
    return err


@dataclass(frozen=True)
class Sample:
    """三角化后同序的角坐标、逐角 UV、每三角形的材质名和源图层名。"""

    xyz: np.ndarray
    uv: tuple
    names: tuple
    materials: tuple

    def validate(self):
        """只接受带两套以上 UV、非退化的静态三角形。"""
        if len(self.uv) < 2 or len(self.uv) != len(self.names):
            raise ValueError("UV 数量不足")
        bounds(self.xyz)
        if len(self.materials) * 3 != len(self.xyz):
            raise ValueError("材质槽与三角形数量不对应")
        tri = self.xyz.reshape(-1, 3, 3)
        area = np.cross(tri[:, 1] - tri[:, 0], tri[:, 2] - tri[:, 0])
        if np.any(np.linalg.norm(area, axis=1) <= 0):
            raise ValueError("三维退化三角形")
        for name, uv in zip(self.names, self.uv, strict=True):
            if uv.shape != (len(self.xyz), 2) or not np.isfinite(uv).all():
                raise ValueError(f"{name} 数量或坐标无效")
            p = uv.reshape(-1, 3, 2)
            a, b = p[:, 1] - p[:, 0], p[:, 2] - p[:, 0]
            if np.any(a[:, 0] * b[:, 1] == a[:, 1] * b[:, 0]):
                raise ValueError(f"{name} 退化三角形")
        if self.uv[1].min() < -UV_LIMIT or self.uv[1].max() > 1 + UV_LIMIT:
            raise ValueError("UV1 超出图集")

    def order(self):
        # 格式转换会重排原始顶点。以逐面图集 UV 为主键，保留同一点在不同接缝上的 UV。
        slots = np.repeat(np.asarray(self.materials), 3)
        return np.lexsort(
            (
                self.xyz[:, 2],
                self.xyz[:, 1],
                self.xyz[:, 0],
                self.uv[0][:, 1],
                self.uv[1][:, 1],
                self.uv[0][:, 0],
                self.uv[1][:, 0],
                slots,
            )
        )


def _topology(order, group):
    # 三角形的起始角和记录顺序允许变化，绕序翻转或重新连面则须报错。
    ids = np.empty_like(order)
    ids[order] = group
    tris = ids.reshape(-1, 3)
    rotation = (np.argmin(tris, axis=1)[:, None] + np.arange(3)) % 3
    rows = np.take_along_axis(tris, rotation, axis=1)
    return rows[np.lexsort(rows.T)]


def compare(before, after):
    """回读后允许顶点被拆分和重排，几何、UV、附着位置和材质必须一致。"""
    before.validate()
    after.validate()
    if len(before.uv) != len(after.uv) or sorted(before.materials) != sorted(
        after.materials
    ):
        raise ValueError("回读的 UV 层数或材质使用不同")
    box = distance(bounds(after.xyz), bounds(before.xyz), POINT_LIMIT_M, "包围盒")
    a, b = before.order(), after.order()
    points = distance(after.xyz[b], before.xyz[a], POINT_LIMIT_M, "世界坐标")
    layers = {}
    for i, name in enumerate(before.names):
        layers[name] = distance(after.uv[i][b], before.uv[i][a], UV_LIMIT, name)
    corners = np.column_stack((before.xyz, *before.uv))[a]
    differences = np.any(corners[1:] != corners[:-1], axis=1)
    groups = np.cumsum(np.r_[True, differences])
    if not np.array_equal(_topology(a, groups), _topology(b, groups)):
        raise ValueError("三角形连接或绕序发生变化")
    return dict(
        bounds_max_error_m=box,
        position_max_error_m=points,
        uv_max_error=layers,
        readback_layers=after.names,
    )


def glb_header(path, reference):
    """从 GLB 二进制解析米制 Y 向上坐标，检查所有材质图元及 UV 通道。"""
    with path.open("rb") as stream:
        magic, version, size, length, tag = struct.unpack("<4sIII4s", stream.read(20))
        if (
            (magic, version, tag) != (b"glTF", 2, b"JSON")
            or size != path.stat().st_size
            or length > size - 20
        ):
            raise ValueError("GLB 文件头错误")
        doc = json.loads(stream.read(length))
    if (
        len(doc["meshes"]) != 1
        or doc.get("animations")
        or any("uri" in b for b in doc["buffers"])
    ):
        raise ValueError("需要一个自包含的静态 GLB 网格")
    parts = []
    for primitive in doc["meshes"][0]["primitives"]:
        attributes = primitive["attributes"]
        if any(f"TEXCOORD_{i}" not in attributes for i in range(len(reference.uv))):
            raise ValueError("GLB 缺少 UV")
        positions = doc["accessors"][attributes["POSITION"]]
        parts.extend([positions["min"], positions["max"]])
    points = np.asarray(parts, dtype=np.float64)
    # glTF 的 +Y 为竖直方向，-Z 与美术工程的 +Y 对应。
    z_up = points[:, [0, 2, 1]] * [1, -1, 1]
    return dict(
        unit="m",
        up="+Y",
        file_bounds_error_m=distance(
            bounds(z_up), bounds(reference.xyz), POINT_LIMIT_M, "GLB 米制包围盒"
        ),
    )
