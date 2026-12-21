"""地形参数通过现用城区规格读取，不依赖 Blender 模块。"""

from pathlib import Path
import json

from quay.river.channel import Channel


def river():
    path = Path(__file__).resolve().parents[2] / "v13/spec"
    zone = path / "districts/shiganshina"
    return Channel.load(
        dict(
            world=json.loads((path / "world.json").read_bytes()),
            district=json.loads((zone / "district.json").read_bytes()),
            sample_block=json.loads((zone / "sample_block.json").read_bytes()),
        )
    )
