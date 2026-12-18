"""按脚下 50 m 单元切换现成 LOD 集合，离线可见性和本地资产不变。"""

from collections import defaultdict, Counter
from math import floor

import bpy

# 只使用 V13 场景的分组属性，不靠对象名和排列序号。
KINDS = {"cell", "instance"}
MEDIUM = "LOD1"
FAR = "LOD2"
NEIGHBORS = 1


def _cell(key):
    tag, x, y = key.split("_")
    if tag != "CELL":
        raise ValueError(f"未知分格坐标 {key}")
    return int(x.replace("N", "-")), int(y.replace("N", "-"))


class Preview:
    """从同一导航输入和场景中建立可切换集合的索引。"""

    def __init__(self, nav):
        self.base = nav["bounds_m"][0]
        self.size = nav["cell_size_m"]
        self.center = None
        self.groups = defaultdict(dict)
        self.active = {}
        for obj in bpy.context.scene.objects:
            if obj.get("aot_kind") not in KINDS:
                continue
            key = (_cell(obj["aot_cell"]), obj["aot_kind"])
            level = obj["aot_lod"]
            if level not in (MEDIUM, FAR):
                continue
            if level in self.groups[key]:
                raise ValueError(f"重复的可见集合 {key} {level}")
            self.groups[key][level] = obj
            if not obj.hide_get():
                self.active[key] = level
        if len(self.active) != len(self.groups) or any(
            MEDIUM not in levels or (key[1] == "cell" and FAR not in levels)
            for key, levels in self.groups.items()
        ):
            raise ValueError("M4 单元缺少远档或中档")
        self.check()

    def check(self):
        """每个单元的建筑或布景只显示一档。返回可见集合数。"""
        for key, pair in self.groups.items():
            shown = [level for level, obj in pair.items() if not obj.hide_get()]
            if shown != [self.active[key]]:
                raise RuntimeError(f"显示与导航不同步 {key}")
        return dict(Counter(self.active.values()))

    def move(self, x, y):
        """以米制眼位更新可见集合。静止时跳过扫描，只在分格变化时提交一次。"""
        center = tuple(floor((p - a) / self.size) for p, a in zip((x, y), self.base))
        if self.center == center:
            return 0
        self.center = center
        changes = 0
        for key, pair in self.groups.items():
            delta = max(abs(i - j) for i, j in zip(center, key[0]))
            # 没有远档的零散陈设保持中档，避免桥头短暂丢件。
            target = MEDIUM if delta <= NEIGHBORS or FAR not in pair else FAR
            previous = self.active[key]
            if target != previous:
                pair[target].hide_set(False)
                pair[previous].hide_set(True)
                self.active[key] = target
                changes += 1
        if changes:
            bpy.context.view_layer.update()
        return changes
