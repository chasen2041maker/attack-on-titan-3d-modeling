"""在同一碰撞层中实走预设路线。方向键可解除引导，导览不能穿越普通步行障碍。"""

from math import atan2, sin, cos, dist, hypot


LOOK_RADIUS_M = 5.8
FOCUS_RADIUS_M = 1.25
REST_PITCH = -0.04


def observe(eyes, heading, sights):
    """接近路边陈设时稍转向目标。平滑进出观察区，保持脚下行进路径不变。"""
    x, y, z = eyes
    for center, target in sights:
        radius = dist(eyes[:2], center)
        if radius >= LOOK_RADIUS_M:
            continue
        weight = min(1.0, (LOOK_RADIUS_M - radius) / (LOOK_RADIUS_M - FOCUS_RADIUS_M))
        weight = weight**2 * (3 - 2 * weight)
        dx, dy, dz = target[0] - x, target[1] - y, target[2] - z
        delta = atan2(dx, dy) - heading
        yaw = heading + weight * atan2(sin(delta), cos(delta))
        elevation = atan2(dz, hypot(dx, dy))
        return yaw, REST_PITCH + weight * (elevation - REST_PITCH)
    return heading, REST_PITCH


class Tour:
    """从外门运输街出发，经西翼和内门沿大街返回外门。"""

    def __init__(self, nav, points):
        if len(points) < 2 or any(dist(a, b) == 0 for a, b in zip(points, points[1:])):
            raise ValueError("导览节点需要至少两处不同位置")
        self.nav = nav
        self.points = points
        self.eyes = nav.place(*points[0])
        self.index = 1
        if not self.eyes:
            raise ValueError("导览起点受阻")

    @property
    def complete(self):
        return self.index >= len(self.points)

    def heading(self):
        """以一步之外的视向为参考，拐角处由控制器限速转动。"""
        base = self.eyes[:2]
        target = self.points[self.index]
        reach = dist(base, target)
        if reach < 1.6 and self.index + 1 < len(self.points):
            after = self.points[self.index + 1]
            blend = min(1, (1.6 - reach) / dist(target, after))
            aimed = tuple(t + (e - t) * blend for t, e in zip(target, after))
            if dist(aimed, base) > 0.18:
                target = aimed
        return atan2(target[0] - base[0], target[1] - base[1])

    def advance(self, travel):
        """保持每个折点都实际踏过，允许单帧移动跨过多个目标。"""
        if travel < 0:
            raise ValueError("导览步长不能为负")
        while travel > 0 and not self.complete:
            tx, ty = self.points[self.index]
            x, y = self.eyes[:2]
            dx, dy = tx - x, ty - y
            length = hypot(dx, dy)
            fraction = min(1, travel / length)
            next_eye = self.nav.advance(self.eyes, dx * fraction, dy * fraction)
            expected = (x + dx * fraction, y + dy * fraction)
            if dist(next_eye[:2], expected) > 1e-5:
                raise ValueError(f"导览第 {self.index} 段受阻")
            self.eyes = next_eye
            if fraction == 1:
                self.index += 1
            travel -= length
        return self.eyes


def turn(now, desired, seconds):
    """取最短方向，以每秒约一百八十度为上限转动。"""
    delta = desired - now
    limit = seconds * 3.2
    return now + max(-limit, min(limit, atan2(sin(delta), cos(delta))))
