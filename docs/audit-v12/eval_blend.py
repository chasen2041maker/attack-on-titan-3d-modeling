"""只读：评估实例化后的真实面数（视口态与渲染态）、尺寸比例、GN 节点结构、民居复用率。不保存。"""
import bpy, sys, json, time, collections
import numpy as np

out_path = sys.argv[sys.argv.index("--") + 1]
R = {}
sc = bpy.context.scene

def tris_of_mesh(me):
    n = len(me.polygons)
    if not n:
        return 0
    lt = np.empty(n, dtype=np.int32)
    me.polygons.foreach_get("loop_total", lt)
    return int((lt - 2).clip(min=0).sum())

# --- dimensions of key objects (in BU and metres) ---
scale = sc.unit_settings.scale_length
pats = ["墙身", "希干希纳", "民居", "街屋", "无名巨人", "超大型", "铠之巨人", "女巨人", "山丘上的大树", "林木", "王宫", "门楼", "运河", "主街"]
dims = {}
for o in sc.objects:
    for p in pats:
        if p in o.name and p not in dims and o.type == "MESH":
            dims[p] = [o.name, [round(d, 4) for d in o.dimensions], [round(d * scale, 1) for d in o.dimensions]]
R["unit_scale"] = scale
R["dims_examples"] = dims

# --- GN tree node types ---
gn = {}
for g in bpy.data.node_groups:
    if g.bl_idname == "GeometryNodeTree":
        gn[g.name] = sorted(collections.Counter(n.bl_idname.replace("GeometryNode", "GN.") for n in g.nodes).items())
R["gn_nodes"] = dict(list(gn.items())[:12])

# --- house reuse in collections containing 民居/街屋 ---
reuse = {}
for c in bpy.data.collections:
    objs = [o for o in c.objects if o.type == "MESH"]
    if len(objs) >= 100:
        datas = set(o.data.name for o in objs)
        mats = set(s.material.name for o in objs for s in o.material_slots if s.material)
        t = [tris_of_mesh(o.data) for o in objs]
        reuse[c.name] = {"objects": len(objs), "unique_meshes": len(datas), "unique_mats": len(mats),
                         "avg_tris": int(np.mean(t)), "max_tris": int(np.max(t))}
R["collection_reuse"] = reuse

mesh_tris = {}
def count(label):
    t0 = time.time()
    dg = bpy.context.evaluated_depsgraph_get()
    dg.update()
    n_inst = 0; n_real = 0; tris = 0; inst_tris = 0
    by_src = collections.Counter()
    for inst in dg.object_instances:
        ob = inst.object
        if ob.type != "MESH":
            continue
        key = ob.data.name if ob.data else ob.name
        if key not in mesh_tris:
            try:
                mesh_tris[key] = tris_of_mesh(ob.data)
            except Exception:
                mesh_tris[key] = 0
        t = mesh_tris[key]
        tris += t
        if inst.is_instance:
            n_inst += 1; inst_tris += t
            by_src[(inst.parent.original.name if inst.parent else "?")[:40]] += t
        else:
            n_real += 1
    R[label] = {"real_objects": n_real, "instances": n_inst, "total_tris": tris, "instance_tris": inst_tris,
                "top_instancers_tris": [[k, v] for k, v in by_src.most_common(12)],
                "eval_seconds": round(time.time() - t0, 1)}
    print(label, R[label]["total_tris"], R[label]["eval_seconds"])

count("viewport_as_saved")
# render visibility mirror
for o in bpy.data.objects:
    try:
        o.hide_viewport = o.hide_render
        for m in o.modifiers:
            m.show_viewport = m.show_render
    except Exception:
        pass
for c in bpy.data.collections:
    c.hide_viewport = c.hide_render
for lc in [bpy.context.view_layer.layer_collection]:
    pass
mesh_tris.clear()
count("render_visibility")
json.dump(R, open(out_path, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
print("WROTE", out_path)
