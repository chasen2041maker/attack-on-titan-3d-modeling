"""沿用两门的实际净空检查，目标改为本批两个文件。"""

import json
from pathlib import Path
import sys
import bpy

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "v13/tools"))
from avenue.portals.probe import probe, FLOAT_TOLERANCE
from inside.build import MODES


if __name__ == "__main__":
    folder = Path(sys.argv[sys.argv.index("--") + 1])
    data = dict(
        blender=bpy.app.version_string,
        scope="KW_*",
        roundoff_tolerance_m=FLOAT_TOLERANCE,
        scenes=[probe(folder / f"shiganshina-{mode}.blend") for mode in MODES],
    )
    (folder / "verify-gates.json").write_text(
        json.dumps(data, indent=2) + "\n", encoding="utf8"
    )
    print("GATE_PROBE_OK", MODES)
