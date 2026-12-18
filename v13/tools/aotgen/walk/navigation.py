"""以足底中心为基准的步行。静态障碍只读导航数据，不读取 Blender 可见性。"""

from collections import defaultdict
import math


EYE_M = 1.65
RADIUS_M = 0.24
MAX_STEP_M = 0.26
SUBSTEP_M = 0.10
WALK_MPS = 2.45
RUN_MPS = 5.0


def _outline(points):
    ring = tuple(map(tuple, points))
    if len(ring) < 3 or any(
        len(p) != 2 or not all(map(math.isfinite, p)) for p in ring
    ):
        raise ValueError("碰撞轮廓至少需要三个有限的平面点")
    xs, ys = zip(*ring)
    return ring, (
        min(xs) - RADIUS_M,
        min(ys) - RADIUS_M,
        max(xs) + RADIUS_M,
        max(ys) + RADIUS_M,
    )


def _edges(points):
    result = []
    for a, b in zip(points, points[1:] + points[:1]):
        dx, dy = b[0] - a[0], b[1] - a[1]
        length2 = dx * dx + dy * dy
        if length2:
            result.append((*a, dx, dy, 1 / length2))
    if len(result) < 3:
        raise ValueError("退化的碰撞轮廓")
    return result


def _hit(edges, x, y):
    inside = False
    for px, py, dx, dy, inv in edges:
        vx, vy = x - px, y - py
        if (py > y) != (py + dy > y) and vx < dx * vy / dy:
            inside = not inside
        t = min(1.0, max(0.0, (vx * dx + vy * dy) * inv))
        e, f = vx - t * dx, vy - t * dy
        if e * e + f * f < RADIUS_M * RADIUS_M:
            return True
    return inside


class Cells:
    """按单元增量构建邻域内的碰撞边。粗索引仅保存稳定编号与外包框。"""

    def __init__(self, data):
        self.bounds = data["bounds_m"]
        self.size = data["cell_size_m"]
        lo, hi = self.bounds
        if (
            not 2 * RADIUS_M < self.size
            or min(b - a for a, b in zip(lo, hi)) < self.size
        ):
            raise ValueError("无效的步行范围或单元尺寸")
        self.counts = [math.ceil((b - a) / self.size) for a, b in zip(lo, hi)]
        self.obstacles = [_outline(r) for r in data["blockers"]]
        self.lookup = defaultdict(list)
        self.active = {}
        self.center = None
        self.loads = self.evictions = 0
        # 扩张人体半径后分配到可能发生接触的单元。同次查询只用一个单元。
        for i, (_, (a, b, c, d)) in enumerate(self.obstacles):
            x0, y0 = self.key(a, b)
            x1, y1 = self.key(c, d)
            for x in range(x0, x1 + 1):
                for y in range(y0, y1 + 1):
                    self.lookup[x, y].append(i)

    def key(self, x, y):
        """返回左下闭、右上开的单元下标，越界点只用于包围框裁切。"""
        lo = self.bounds[0]
        return (
            max(0, min(self.counts[0] - 1, math.floor((x - lo[0]) / self.size))),
            max(0, min(self.counts[1] - 1, math.floor((y - lo[1]) / self.size))),
        )

    def warm(self, cell):
        """预取本格与八邻域。进入新格时仅增建新邻格和回收离开的单元。"""
        if cell == self.center:
            return
        a, b = cell
        neighbors = {
            (x, y)
            for x in range(max(a - 1, 0), min(a + 2, self.counts[0]))
            for y in range(max(b - 1, 0), min(b + 2, self.counts[1]))
        }
        for item in self.active.keys() - neighbors:
            del self.active[item]
            self.evictions += 1
        for item in sorted(neighbors - self.active.keys()):
            self.active[item] = [
                (self.obstacles[i][1], _edges(self.obstacles[i][0]))
                for i in self.lookup[item]
            ]
            self.loads += 1
        self.center = cell

    def clear(self, x, y):
        """调用前应先预取当前脚下单元。边界、水面、墙体和固定陈设不可穿过。"""
        lo, hi = self.bounds
        if not (
            lo[0] + RADIUS_M <= x <= hi[0] - RADIUS_M
            and lo[1] + RADIUS_M <= y <= hi[1] - RADIUS_M
        ):
            return False
        for (a, b, c, d), edges in self.active[self.key(x, y)]:
            if a <= x <= c and b <= y <= d and _hit(edges, x, y):
                return False
        return True


class Navigation:
    """二维足迹加支撑面高度。楼内、跳跃、登船和水下行走不在 M2 的导航范围。"""

    def __init__(self, data, floor):
        self.cells = Cells(data)
        self.floor = floor

    def place(self, x, y):
        """在指定平面点落地，返回眼睛的米制坐标。无法站立则返回 None。"""
        cell = self.cells.key(x, y)
        self.cells.warm(cell)
        if not self.cells.clear(x, y):
            return None
        z = self.floor(x, y)
        if z is None:
            return None
        return (x, y, z + EYE_M)

    def _step(self, x, y, z):
        if not self.cells.clear(x, y):
            return None
        floor = self.floor(x, y)
        if floor is None or abs(floor + EYE_M - z) > MAX_STEP_M:
            return None
        self.cells.warm(self.cells.key(x, y))
        return (x, y, floor + EYE_M)

    def advance(self, eyes, dx, dy):
        """沿米制水平位移前进。限步防止穿透，斜向受阻时沿未阻挡的轴滑行。"""
        steps = math.ceil(math.hypot(dx, dy) / SUBSTEP_M)
        if not steps:
            return eyes
        dx, dy = dx / steps, dy / steps
        self.cells.warm(self.cells.key(*eyes[:2]))
        for _ in range(steps):
            x, y, z = eyes
            after = self._step(x + dx, y + dy, z)
            if after is None and abs(dx) > 1e-9 and abs(dy) > 1e-9:
                after = self._step(x + dx, y, z) or self._step(x, y + dy, z)
            if after is None:
                break
            eyes = after
        return eyes
