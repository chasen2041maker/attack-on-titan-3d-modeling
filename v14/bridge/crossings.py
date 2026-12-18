"""沿石桥东西往返，同时记录可见集合、碰撞热区与实际同步帧耗时。"""

import math
from statistics import median
from time import perf_counter

from mathutils import Matrix, Vector
import numpy as np
import gpu

from aotgen.qa import walk_bench as base
from aotgen.layout.waterfront_height import bridge_profile, RAMP_LIMIT
from aotgen.materials.life import _save as save_rgb

from preview import Preview

CX, CY, TOP, HALF = bridge_profile(base.DATA)
WEST = CX - RAMP_LIMIT - 1
EAST = CX + RAMP_LIMIT - 4
SEAM = (
    WEST
    + base.DATA["cell_size_m"]
    - ((WEST - base.DATA["bounds_m"][0][0]) % base.DATA["cell_size_m"])
)
SWAY_M = 0.8
PHASES = {
    "cold": [WEST, EAST, WEST],
    "repeat": [WEST, EAST, WEST],
    "rapid": [SEAM - SWAY_M, *([SEAM + SWAY_M, SEAM - SWAY_M] * 3)],
}
INTERVAL = base.ROUTE.MAX_INTERVAL_M


def _view(eye, heading):
    basis = Vector(heading).to_track_quat("-Z", "Y")
    return basis.to_matrix().transposed().to_4x4() @ Matrix.Translation(-Vector(eye))


def _stat(values):
    return dict(
        median_ms=median(values), p95_ms=base._percentile95(values), max_ms=max(values)
    )


class Traverse:
    """在同一控制器上分段测速。每次跨格都包含换档与真实提交开销。"""

    def __init__(self, mixed):
        self.walk = base.ROUTE.viewer(base.DATA)
        self.preview = Preview(base.DATA) if mixed else None

    def _pass(self, buf, space, region, key):
        nodes = [(x, CY) for x in PHASES[key]]
        proj = base._walk_projection(space)
        eye = self.walk.place(*nodes[0])
        if not eye:
            raise ValueError("桥头起点有碰撞")
        if self.preview:
            self.preview.move(*eye[:2])
        crossings = []
        times = []
        distance = 0.0
        max_delta = 0.0
        loads, evictions = self.walk.cells.loads, self.walk.cells.evictions
        for target, heading, length in base.ROUTE.steps(nodes):
            before = self.walk.cells.center
            old = eye
            start = perf_counter()
            eye = self.walk.advance(eye, target[0] - eye[0], target[1] - eye[1])
            after = self.walk.cells.center
            collision = perf_counter()
            changed = self.preview.move(*eye[:2]) if self.preview else 0
            switch = perf_counter()
            base._draw(buf, space, region, _view(eye, heading), proj)
            total = round((perf_counter() - start) * 1000, 3)
            if math.dist(eye[:2], target) > 1e-6:
                raise RuntimeError(f"步行受阻 {old} -> {target}，实际 {eye}")
            times.append(total)
            distance += length
            max_delta = max(max_delta, abs(eye[2] - old[2]))
            if before != after:
                crossings.append(
                    dict(
                        eye_m=eye,
                        from_cell=before,
                        to_cell=after,
                        changed=changed,
                        frame=len(times) - 1,
                        ms=total,
                        collision_ms=round((collision - start) * 1000, 4),
                        update_ms=round((switch - collision) * 1000, 4),
                        lods=self.preview.check() if self.preview else base._details(),
                        sha256=base._hash(buf),
                    )
                )
        if len(crossings) != len(nodes) - 1 or (
            self.preview and not all(c["changed"] for c in crossings)
        ):
            raise ValueError("未实际往返或跨区换档")
        return {
            "distance_m": round(distance, 3),
            "fps": round(1000 * len(times) / sum(times), 3),
            "frames_ms": times,
            "first_ms": times[0],
            "max_height_step_m": round(max_delta, 5),
            "loads": self.walk.cells.loads - loads,
            "evictions": self.walk.cells.evictions - evictions,
            "crossings": crossings,
            "max_crossing_ms": max(c["ms"] for c in crossings),
            **_stat(times),
        }

    def run(self, buf, space, region):
        """依次执行初次、重复和快速过桥，返回每帧连同步读回的记录。"""
        result = {}
        for key in PHASES:
            result[key] = self._pass(buf, space, region, key)
            print(
                "CROSS",
                key,
                result[key]["fps"],
                result[key]["max_crossing_ms"],
                flush=True,
            )
        return result


def _save(buffer, folder, name):
    width, height = base.WIDTH, base.HEIGHT
    with buffer.bind():
        image = gpu.state.active_framebuffer_get().read_color(
            0, 0, width, height, 4, 0, "UBYTE"
        )
        image.dimensions = width * height * 4
    rgb = np.frombuffer(bytes(image), dtype=np.uint8).reshape(height, width, 4)[
        :, :, :3
    ]
    if rgb.max() == rgb.min():
        raise RuntimeError("取帧无图像")
    return save_rgb(folder, name, rgb)["sha256"]


def _advance(walk, eye, x):
    if abs(x - eye[0]) <= 1e-5:
        return eye
    for target, _, _ in base.ROUTE.steps((eye[:2], (x, CY))):
        eye = walk.advance(eye, target[0] - eye[0], target[1] - eye[1])
        if math.dist(eye[:2], target) > 1e-6:
            raise RuntimeError("取帧行走受阻")
    return eye


def capture(buf, space, region):
    """按固定路线连续步行，沿途截取同步实帧，文件编码和截图不计入性能。"""
    folder = base.TARGET.parent / "frames"
    folder.mkdir(exist_ok=True)
    proj = base._walk_projection(space)
    walk = base.ROUTE.viewer(base.DATA)
    eye = walk.place(WEST, CY)
    frames = []
    tour = [
        WEST,
        SEAM - INTERVAL,
        SEAM,
        SEAM + INTERVAL,
        CX - HALF,
        CX,
        CX + HALF,
        EAST,
    ]
    for east, sequence in ((True, tour), (False, tour[::-1])):
        for x in sequence:
            eye = _advance(walk, eye, x)
            target = (CX + 2, CY + 11, 2.0) if east else (WEST - 14, CY + 6, 2.7)
            direction = Vector(target) - Vector(eye)
            for _ in range(base.WARMUP_ROUNDS):
                base._draw(buf, space, region, _view(eye, direction), proj)
            name = f"{len(frames) + 1:02}"
            frames.append(
                dict(
                    file=f"frames/{name}.png",
                    direction="east" if east else "west",
                    x_m=round(eye[0], 3),
                    eye_m=eye,
                    target_m=target,
                    cell=walk.cells.center,
                    sha256=_save(buf, folder, name),
                )
            )
    return frames
