"""用渲染网格相同的三角形插值脚下高度，跨单元共享边界。"""

import struct
from math import floor, isfinite
from collections import defaultdict

TILE = 10
ROW = struct.Struct("<9f")
MAGIC = b"SG15"


def _check(row):
    if not all(map(isfinite, row)):
        raise ValueError("地形点含非有限坐标或高程")


class Surface:
    """稀疏瓦片索引。无落点返回 None，损坏的文件抛出异常。"""

    def __init__(self, rows):
        self.cells = defaultdict(list)
        for row in rows:
            ax, ay, az, bx, by, bz, cx, cy, cz = row
            _check((ax, ay, az, bx, by, bz, cx, cy, cz))
            ux, uy = bx - ax, by - ay
            vx, vy = cx - ax, cy - ay
            det = ux * vy - uy * vx
            if det <= 1e-10:
                raise ValueError(("地表退化或翻转", ax, ay, det))
            value = (
                ax,
                ay,
                az,
                vy / det,
                -vx / det,
                -uy / det,
                ux / det,
                bz - az,
                cz - az,
            )
            for i in range(
                floor(min(ax, bx, cx) / TILE), floor(max(ax, bx, cx) / TILE) + 1
            ):
                for j in range(
                    floor(min(ay, by, cy) / TILE), floor(max(ay, by, cy) / TILE) + 1
                ):
                    self.cells[i, j].append(value)

    def height(self, x, y):
        _check((x, y))
        for ax, ay, az, aa, ab, ba, bb, h, k in self.cells.get(
            (floor(x / TILE), floor(y / TILE)), ()
        ):
            dx, dy = x - ax, y - ay
            u = aa * dx + ab * dy
            v = ba * dx + bb * dy
            if u >= -1e-6 and v >= -1e-6 and u + v <= 1.000001:
                return az + h * u + k * v
        return None

    @classmethod
    def read(cls, path):
        data = path.read_bytes()
        if (
            data[:4] != MAGIC
            or len(data) < 8
            or len(data) != 8 + ROW.size * int.from_bytes(data[4:8], "little")
        ):
            raise ValueError("地形高度表长度或版号不符")
        return cls(ROW.iter_unpack(data[8:]))


def encode(meshes, *, walk):
    buffer = bytearray()
    for m in meshes:
        for face in m.faces:
            a, b, c = [m.verts[idx] for idx in face]
            _check((*a, *b, *c))
            if walk and (min(a[0], b[0], c[0]) > 380 or max(a[0], b[0], c[0]) < -490):
                continue
            buffer.extend(ROW.pack(*a, *b, *c))
    return MAGIC + (len(buffer) // ROW.size).to_bytes(4, "little") + buffer
