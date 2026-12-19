"""在精模上实测五个新增机位和全城旧机位，保持同一取样方法。"""

from pathlib import Path
from hashlib import sha256
import sys

import bpy

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "v14"))
sys.path.insert(0, str(Path(bpy.data.filepath).parent))
from city.viewport import MODEL, Review, bench


class FieldReview(Review):
    """精模测量包含郊外取景，不能只读取城内导航。"""

    def __init__(self):
        self.data = dict(
            status="running",
            stage=bpy.context.scene.get("stage"),
            model_sha256=sha256(MODEL.read_bytes()).hexdigest(),
            resolution_px=[bench.WIDTH, bench.HEIGHT],
            yaw_deg=bench.ANGLES,
            blender=bpy.app.version_string,
            start_utc=bench.START,
        )
        self.navigation = bench.route.load(MODEL.parent / "walk")
        self.points = {
            key: bench.route.pose(self.navigation, key) for key in bench.route.VIEWS
        }
        self.stage = "setup"
        if "--limited" in bench.OPTIONS:
            from walk.material import limit_viewport

            limit_viewport()
            self.data["viewport_texture_limit"] = (
                bpy.context.preferences.system.gl_texture_limit
            )


if __name__ == "__main__":
    if (
        bpy.app.background
        or bpy.context.scene.get("stage") != "V15"
        or bpy.context.scene.get("walk_only")
    ):
        raise ValueError("必须在 V15 摄影工程中实测")
    bpy.app.timers.register(FieldReview().run, first_interval=0.6)
