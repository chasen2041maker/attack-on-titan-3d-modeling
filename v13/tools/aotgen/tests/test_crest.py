"""核对城门浮雕与白模分离，并保证每一档都能读到双玫瑰。"""

from collections import Counter
import math

import pytest
from aotgen.core.geometry import Mesh
from aotgen.layout.garrison import CENTER_Z, crest, ROSES, SCALE


@pytest.mark.parametrize("level", [0, 1, 2])
def test_rose_placement_and_size(level):
    center = 4.8
    model = Mesh(845, level)
    crest(model, center)
    parts = Counter(model.keys)
    assert parts.keys() == {"field", "rose", "wine", "edge", "silver"}
    assert len(model.faces) < 5000
    assert len(ROSES) == 2
    for pos, (cx, cy, radius, _) in enumerate(ROSES):
        x = center + (cx - 362) * SCALE
        z = CENTER_Z + (458 - cy) * SCALE
        sign = 1 if not pos else -1
        assert (x - center) * sign > 0 and (z - CENTER_Z) * sign > 0
        faces = [
            face
            for face, mat in zip(model.faces, model.keys)
            if mat in {"rose", "wine"}
            and all(
                math.dist((model.verts[i][0], model.verts[i][2]), (x, z))
                < 1.20 * radius * SCALE
                for i in face
            )
        ]
        assert len(faces) > 150
    assert max(y for _, y, _ in model.verts) < 0
    assert all(all(math.isfinite(a) for a in v) for v in model.verts)
