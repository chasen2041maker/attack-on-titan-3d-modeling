import bpy, sys, json, collections
sc = bpy.context.scene
out = sys.argv[sys.argv.index("--") + 1]
R = {"unit": sc.unit_settings.scale_length}
def coll_of(o):
    return [c.name for c in o.users_collection][:1]
rows = []
seen = collections.Counter()
for o in sc.objects:
    if o.type != "MESH":
        continue
    key = None
    for p in ("街屋", "民居", "墙身", "南弧", "内墙", "门楼", "王都市街", "王都宅邸", "村落", "营房", "林木", "近墙街坊", "地下街", "主墙", "山丘", "希干希纳 · ", "运河", "石桥", "码头"):
        if p in o.name:
            key = p; break
    if key is None or seen[key] >= 4:
        continue
    seen[key] += 1
    mw = o.matrix_world
    rows.append([o.name, coll_of(o), [round(d, 3) for d in o.dimensions], [round(v, 2) for v in mw.translation], [round(s, 3) for s in o.scale]])
R["rows"] = rows
# per-collection median house height
import statistics
heights = {}
for c in bpy.data.collections:
    hs = [o.dimensions.z for o in c.objects if o.type == "MESH" and ("街屋" in o.name or "民居" in o.name or "住宅" in o.name)]
    if len(hs) > 20:
        heights[c.name] = [len(hs), round(statistics.median(hs), 3), round(min(hs), 3), round(max(hs), 3)]
R["house_heights_by_collection"] = heights
# texture coordinate usage in image materials
tc = collections.Counter()
for m in bpy.data.materials:
    if not (m.use_nodes and m.node_tree):
        continue
    for n in m.node_tree.nodes:
        if n.bl_idname == "ShaderNodeTexImage":
            v = n.inputs["Vector"]
            if v.is_linked:
                src = v.links[0].from_node
                chain = src.bl_idname
                if src.bl_idname in ("ShaderNodeMapping", "ShaderNodeVectorMath") and src.inputs[0].is_linked:
                    l = src.inputs[0].links[0]
                    chain += "<-" + l.from_node.bl_idname + "." + l.from_socket.name
                tc[chain + " proj=" + n.projection] += 1
            else:
                tc["UNLINKED(UV) proj=" + n.projection] += 1
R["image_coord_sources"] = dict(tc)
# toon usage sample
toon = []
for m in bpy.data.materials:
    if m.use_nodes and m.node_tree and any(n.bl_idname == "ShaderNodeBsdfToon" for n in m.node_tree.nodes):
        toon.append(m.name)
R["toon_materials_sample"] = toon[:25]
R["toon_count"] = len(toon)
# sample a house material graph
def graph(mname):
    m = bpy.data.materials.get(mname)
    if not m or not m.node_tree: return None
    return [[l.from_node.bl_idname + ":" + l.from_socket.name, l.to_node.bl_idname + ":" + l.to_socket.name] for l in m.node_tree.links]
names = [m.name for m in bpy.data.materials]
pick = [n for n in names if any(k in n for k in ("灰泥", "抹灰", "墙面", "屋瓦", "瓦", "木", "石"))][:12]
R["mat_names_sample"] = pick
R["mat_graph_samples"] = {n: graph(n) for n in pick[:5]}
R["all_material_names"] = names
json.dump(R, open(out, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
print("WROTE")
