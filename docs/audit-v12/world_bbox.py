import bpy, sys, json
from mathutils import Vector
sc = bpy.context.scene
u = sc.unit_settings.scale_length
out = sys.argv[sys.argv.index("--") + 1]
def wb(o):
    cs = [o.matrix_world @ Vector(c) for c in o.bound_box]
    lo = [min(c[i] for c in cs) for i in range(3)]; hi = [max(c[i] for c in cs) for i in range(3)]
    return [round((hi[i] - lo[i]) * u, 1) for i in range(3)], [round(lo[2] * u, 1), round(hi[2] * u, 1)]
want = ["西纳 · 墙身", "罗塞 · 墙身", "玛利亚 · 墙身", "南弧  ·  外门与水闸", "埃尔米哈区 · 南推定 · 街屋 001", "罗塞  /  特罗斯特区", "街屋 0304", "王都宅邸", "王都市街", "无名巨人  01  /  15 米 · 迈步", "超大型巨人", "山丘上的大树  ·  位置与形态推定", "01  山脉与河床  /  直径 1090 km", "村落 · 道帕村 001", "希干希纳 · 运河水面", "横跨运河  ·  石拱桥 1"]
R = {"unit": u}
for o in sc.objects:
    for w in want:
        if o.name.startswith(w) and w not in R and o.type == "MESH":
            R[w] = [o.name, *wb(o), o.parent.name if o.parent else None]
# trost houses
tro = [o for o in sc.objects if "特罗斯特区" in o.name and "街屋" in o.name][:3]
R["trost_houses"] = [[o.name, *wb(o)] for o in tro]
json.dump(R, open(out, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
print("WROTE")
