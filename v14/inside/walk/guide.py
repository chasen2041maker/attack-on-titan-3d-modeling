"""街道步行和进屋使用同一碰撞器，在十间房的看街机位停留并自然回身。"""

from math import asin, atan2, dist

if __package__ == "walk":
    from .tour import Tour, REST_PITCH, turn
else:
    from west.walk.guide import Tour, REST_PITCH, turn
from . import route

LOOK_SECONDS = 3.6


class Visit(Tour):
    """按动线进入各房间，在回望机位停步后继续沿原路出门。"""

    def __init__(self, nav, data):
        super().__init__(nav, data["path"])
        self.data = data
        self.look = None
        self.remaining = 0.0

    def aim(self, yaw, pitch, seconds):
        """以实际朝向为起点平滑转向行进方向或室内参考视点。"""
        if self.look:
            dx, dy, dz = route.pose(self.data, self.look)[1]
            target = atan2(dx, dy)
            tilt = asin(dz)
        else:
            target = self.heading()
            tilt = REST_PITCH
        return turn(yaw, target, seconds), turn(pitch, tilt, seconds)

    def tick(self, seconds, speed):
        """在实际经过的时间中前进。到达停靠点时固定脚下位置，禁止跨过家具和门框。"""
        if seconds < 0 or speed <= 0:
            raise ValueError("时间步长或行走速度无效")
        if self.remaining > 0:
            self.remaining = max(0.0, self.remaining - seconds)
            if not self.remaining:
                self.look = None
            return self.eyes
        travel = seconds * speed
        while travel > 0 and not self.complete:
            length = dist(self.eyes[:2], self.points[self.index])
            take = min(length, travel)
            before = self.index
            self.advance(take)
            travel -= take
            if before != self.index:
                self.look = self.data["stops"].get(str(before))
                if self.look:
                    self.remaining = LOOK_SECONDS
                    break
        return self.eyes
