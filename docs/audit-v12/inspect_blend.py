"""只读审计：统计 .blend 的场景、集合、网格、实例、材质、贴图、灯光与渲染设置。
用法: blender -b file.blend --factory-startup -P inspect_blend.py -- out.json
不保存任何修改。
"""
import bpy, sys, json, time, collections, math
import numpy as np

t0 = time.time()
out_path = sys.argv[sys.argv.index("--") + 1]
R = {"file": bpy.data.filepath}

def tri_count(me):
    n = len(me.polygons)
    if n == 0:
        return 0
    lt = np.empty(n, dtype=np.int32)
    me.polygons.foreach_get("loop_total", lt)
    return int((lt - 2).clip(min=0).sum())

# ---------- scene / render ----------
sc = bpy.context.scene
R["scenes"] = [s.name for s in bpy.data.scenes]
r = sc.render
cy = sc.cycles if hasattr(sc, "cycles") else None
R["render"] = {
    "engine": r.engine, "res": [r.resolution_x, r.resolution_y, r.resolution_percentage],
    "unit_scale": sc.unit_settings.scale_length, "unit_system": sc.unit_settings.system,
    "view_transform": sc.view_settings.view_transform, "look": sc.view_settings.look,
    "exposure": sc.view_settings.exposure, "gamma": sc.view_settings.gamma,
    "display_device": sc.display_settings.display_device,
    "film_transparent": r.film_transparent,
    "use_simplify": r.use_simplify, "simplify_subdiv": r.simplify_subdivision,
    "simplify_child_particles": r.simplify_child_particles,
    "motion_blur": r.use_motion_blur,
    "frame_range": [sc.frame_start, sc.frame_end],
    "camera": sc.camera.name if sc.camera else None,
    "markers": [(m.frame, m.name, m.camera.name if m.camera else None) for m in sc.timeline_markers],
    "custom_props": {k: (v if isinstance(v, (int, float, str)) else str(v)) for k, v in sc.items()},
}
if cy:
    R["render"]["cycles"] = {
        "device": cy.device, "samples": cy.samples, "adaptive": cy.use_adaptive_sampling,
        "adaptive_threshold": cy.adaptive_threshold, "preview_samples": cy.preview_samples,
        "denoise": cy.use_denoising, "denoiser": cy.denoiser,
        "max_bounces": cy.max_bounces, "diffuse": cy.diffuse_bounces, "glossy": cy.glossy_bounces,
        "transmission": cy.transmission_bounces, "volume": cy.volume_bounces,
        "transparent": cy.transparent_max_bounces, "caustics": [cy.caustics_reflective, cy.caustics_refractive],
        "clamp": [cy.sample_clamp_direct, cy.sample_clamp_indirect],
        "light_tree": getattr(cy, "use_light_tree", None),
        "texture_limit": cy.texture_limit_render, "use_camera_cull": cy.use_camera_cull,
        "camera_cull_margin": cy.camera_cull_margin, "use_distance_cull": cy.use_distance_cull,
        "distance_cull_margin": cy.distance_cull_margin,
        "volume_step_rate": cy.volume_step_rate,
        "persistent_data": r.use_persistent_data,
    }
try:
    R["render"]["eevee"] = {"taa_render": sc.eevee.taa_render_samples,
                            "raytrace": getattr(sc.eevee, "use_raytracing", None),
                            "shadow_res": getattr(sc.eevee, "shadow_resolution_scale", None)}
except Exception as e:
    R["render"]["eevee"] = str(e)

# ---------- world ----------
w = sc.world
if w:
    nodes = []
    if w.use_nodes:
        for n in w.node_tree.nodes:
            d = {"type": n.bl_idname, "name": n.name}
            if n.bl_idname == "ShaderNodeTexSky":
                d.update(sky_type=n.sky_type, sun_elev=math.degrees(getattr(n, "sun_elevation", 0)),
                         air=getattr(n, "air_density", None), dust=getattr(n, "dust_density", None))
            if n.bl_idname == "ShaderNodeBackground":
                d["strength"] = n.inputs[1].default_value
            if n.bl_idname == "ShaderNodeTexEnvironment" and n.image:
                d["image"] = [n.image.name, list(n.image.size)]
            nodes.append(d)
    R["world"] = {"name": w.name, "nodes": nodes,
                  "volume": bool(w.use_nodes and w.node_tree.nodes.get("Volume Scatter") or
                                 any(n.bl_idname in ("ShaderNodeVolumeScatter", "ShaderNodeVolumePrincipled")
                                     for n in (w.node_tree.nodes if w.use_nodes else [])))}

# ---------- lights / cameras ----------
R["lights"] = []
for o in bpy.data.objects:
    if o.type == "LIGHT":
        L = o.data
        R["lights"].append({"name": o.name, "type": L.type, "energy": L.energy,
                            "color": list(L.color), "angle": math.degrees(getattr(L, "angle", 0)),
                            "size": getattr(L, "shadow_soft_size", None),
                            "rot": [round(math.degrees(a), 1) for a in o.rotation_euler],
                            "in_scene": o.name in sc.objects})
R["cameras"] = [{"name": o.name, "lens": o.data.lens, "clip": [o.data.clip_start, o.data.clip_end],
                 "dof": o.data.dof.use_dof, "loc": [round(v, 2) for v in o.location]}
                for o in bpy.data.objects if o.type == "CAMERA"][:60]

# ---------- meshes ----------
mesh_info = {}
for me in bpy.data.meshes:
    tris = tri_count(me)
    smooth = 0
    np_ = len(me.polygons)
    if np_:
        sm = np.empty(np_, dtype=bool)
        me.polygons.foreach_get("use_smooth", sm)
        smooth = float(sm.mean())
    mesh_info[me.name] = {"tris": tris, "verts": len(me.vertices), "users": me.users,
                          "uv": len(me.uv_layers), "mats": len(me.materials),
                          "smooth": smooth, "attrs": len(me.attributes),
                          "color_attr": len(me.color_attributes)}
R["mesh_totals"] = {
    "datablocks": len(bpy.data.meshes),
    "unique_tris": sum(m["tris"] for m in mesh_info.values()),
    "unique_verts": sum(m["verts"] for m in mesh_info.values()),
    "no_uv_tris": sum(m["tris"] for m in mesh_info.values() if m["uv"] == 0),
    "flat_tris": sum(m["tris"] for m in mesh_info.values() if m["smooth"] < 0.05),
    "with_color_attr": sum(1 for m in mesh_info.values() if m["color_attr"]),
}
R["top_meshes"] = sorted(([k, v["tris"], v["users"], v["uv"], round(v["smooth"], 2)] for k, v in mesh_info.items()),
                         key=lambda x: -x[1])[:40]

# signature duplicates (same topology stored repeatedly = missed instancing)
sig = collections.defaultdict(list)
for me in bpy.data.meshes:
    if len(me.vertices) < 50:
        continue
    sig[(len(me.vertices), len(me.polygons))].append(me.name)
dups = sorted(((k, len(v), v[:3]) for k, v in sig.items() if len(v) > 1), key=lambda x: -x[1] * x[0][1])
R["duplicate_topology"] = {"groups": len(dups),
                           "wasted_tris_estimate": int(sum((len(v) - 1) * mesh_info[v[0]]["tris"] for k, v in sig.items() if len(v) > 1)),
                           "top": [[list(k), n, ex] for k, n, ex in dups[:15]]}

# ---------- objects ----------
types = collections.Counter(o.type for o in bpy.data.objects)
R["object_types"] = dict(types)
mods = collections.Counter()
gn_groups = collections.Counter()
particle = []
inst_coll = collections.Counter()
props = collections.Counter()
scene_objs = set(o.name for o in sc.objects)
obj_rows = []
per_group = collections.defaultdict(lambda: [0, 0, 0])  # count, tris(object-level), hidden_render
hidden_v = hidden_r = 0
for o in bpy.data.objects:
    for m in o.modifiers:
        mods[m.type] += 1
        if m.type == "NODES" and m.node_group:
            gn_groups[m.node_group.name] += 1
        if m.type == "PARTICLE_SYSTEM":
            ps = m.particle_system.settings
            particle.append([o.name, ps.type, ps.count, ps.render_type,
                             ps.instance_collection.name if ps.instance_collection else (ps.instance_object.name if ps.instance_object else None)])
    if o.instance_type == "COLLECTION" and o.instance_collection:
        inst_coll[o.instance_collection.name] += 1
    for k in o.keys():
        props[k] += 1
    if o.name not in scene_objs:
        continue
    t = mesh_info[o.data.name]["tris"] if o.type == "MESH" else 0
    g = o.name.split(" · ")[0].strip()[:24]
    pg = per_group[g]
    pg[0] += 1; pg[1] += t
    if o.hide_render: pg[2] += 1; hidden_r += 1
    if o.hide_viewport: hidden_v += 1
    obj_rows.append([o.name, o.type, t, o.data.name if o.data else None, o.hide_viewport, o.hide_render,
                     len(o.modifiers), [round(d, 1) for d in o.dimensions]])
R["modifiers"] = dict(mods)
R["geometry_nodes"] = dict(gn_groups)
R["particles"] = particle[:50]
R["collection_instancers"] = dict(inst_coll.most_common(40))
R["custom_object_props"] = dict(props.most_common(30))
R["hidden"] = {"viewport": hidden_v, "render": hidden_r, "scene_objects": len(scene_objs)}
R["object_level_tris_sum"] = int(sum(r[2] for r in obj_rows))
R["top_objects"] = sorted(obj_rows, key=lambda x: -x[2])[:60]
R["name_groups"] = sorted(([k] + v for k, v in per_group.items()), key=lambda x: -x[2])[:80]

# ---------- collections tree ----------
def walk(c, depth=0):
    objs = list(c.all_objects)
    tris = sum(mesh_info[o.data.name]["tris"] for o in objs if o.type == "MESH")
    lc = None
    rows = [[depth, c.name, len(c.objects), len(objs), tris, c.hide_viewport, c.hide_render]]
    if depth < 3:
        for ch in c.children:
            rows += walk(ch, depth + 1)
    return rows
R["collections"] = walk(sc.collection)
R["collections_total"] = len(bpy.data.collections)

# ---------- materials ----------
mat_rows = []
node_types = collections.Counter()
mat_users = collections.Counter()
for o in sc.objects:
    for s in o.material_slots:
        if s.material:
            mat_users[s.material.name] += 1
for m in bpy.data.materials:
    row = {"name": m.name, "users": m.users, "obj_slots": mat_users.get(m.name, 0)}
    if m.use_nodes and m.node_tree:
        nt = collections.Counter(n.bl_idname for n in m.node_tree.nodes)
        node_types.update(nt.keys())
        row["n_nodes"] = len(m.node_tree.nodes)
        row["images"] = [n.image.name for n in m.node_tree.nodes if n.bl_idname == "ShaderNodeTexImage" and n.image]
        row["procedural"] = sum(v for k, v in nt.items() if k in ("ShaderNodeTexNoise", "ShaderNodeTexVoronoi", "ShaderNodeTexWave", "ShaderNodeTexMusgrave", "ShaderNodeTexMagic", "ShaderNodeTexGradient", "ShaderNodeTexBrick", "ShaderNodeTexChecker"))
        row["bump"] = nt.get("ShaderNodeBump", 0) + nt.get("ShaderNodeNormalMap", 0)
        row["disp"] = nt.get("ShaderNodeDisplacement", 0)
        row["ao"] = nt.get("ShaderNodeAmbientOcclusion", 0)
        row["attr"] = nt.get("ShaderNodeAttribute", 0) + nt.get("ShaderNodeVertexColor", 0)
        bsdf = [n for n in m.node_tree.nodes if n.bl_idname == "ShaderNodeBsdfPrincipled"]
        if bsdf:
            b = bsdf[0]
            row["rough_linked"] = b.inputs["Roughness"].is_linked
            row["rough"] = round(b.inputs["Roughness"].default_value, 2)
            row["base_linked"] = b.inputs["Base Color"].is_linked
            row["normal_linked"] = b.inputs["Normal"].is_linked
            bc = b.inputs["Base Color"].default_value
            row["base"] = [round(bc[0], 2), round(bc[1], 2), round(bc[2], 2)]
            try:
                row["sss"] = round(b.inputs["Subsurface Weight"].default_value, 2)
            except Exception:
                pass
        row["shader_types"] = [k for k in nt if "Bsdf" in k or "Emission" in k or "Toon" in k or "Volume" in k]
    else:
        row["n_nodes"] = 0
    mat_rows.append(row)
R["materials_total"] = len(bpy.data.materials)
R["material_node_type_presence"] = dict(node_types.most_common())
used = [m for m in mat_rows if m["obj_slots"]]
R["material_stats"] = {
    "used": len(used),
    "with_image": sum(1 for m in used if m.get("images")),
    "with_procedural": sum(1 for m in used if m.get("procedural")),
    "with_bump": sum(1 for m in used if m.get("bump")),
    "rough_linked": sum(1 for m in used if m.get("rough_linked")),
    "base_linked": sum(1 for m in used if m.get("base_linked")),
    "with_attr": sum(1 for m in used if m.get("attr")),
    "flat_constant": sum(1 for m in used if not m.get("base_linked") and not m.get("rough_linked") and not m.get("normal_linked")),
}
R["materials_top"] = sorted(mat_rows, key=lambda m: -m["obj_slots"])[:70]

# ---------- images ----------
R["images"] = [{"name": i.name, "size": list(i.size), "packed": bool(i.packed_file), "src": i.source,
                "path": i.filepath[-80:], "cs": i.colorspace_settings.name, "users": i.users,
                "MB": round(i.size[0] * i.size[1] * 4 / 1048576, 1)} for i in bpy.data.images]
R["image_total_MB_rgba8"] = round(sum(x["MB"] for x in R["images"]), 1)

# ---------- node groups / texts ----------
R["node_groups"] = [[g.name, g.bl_idname, g.users, len(g.nodes)] for g in bpy.data.node_groups]
R["texts"] = [[t.name, len(t.lines)] for t in bpy.data.texts]
R["libraries"] = [l.filepath for l in bpy.data.libraries]
R["workspaces"] = [w.name for w in bpy.data.workspaces]
R["armatures"] = [[a.name, len(a.bones)] for a in bpy.data.armatures]
R["curves"] = len(bpy.data.curves)
R["hair_curves"] = len(getattr(bpy.data, "hair_curves", []))
R["elapsed_static"] = round(time.time() - t0, 1)

json.dump(R, open(out_path, "w", encoding="utf-8"), ensure_ascii=False, indent=1, default=str)
print("WROTE", out_path, R["elapsed_static"])
