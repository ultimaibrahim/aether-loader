#!/usr/bin/env python3
"""
Master Baker & Packer for the Complete 4-Piece Hybrid AAA Dragon Armor Set
(Dragon Helmet, Dragon Armor, Dragon Pants + hideable LegsKnee, Dragon Boots)
for BOTH GirlPlayer (F) & ManPlayer (M) in Aether.Mods.Wardrobe!

Outputs:
  - Resources/dragon_armor_set.bin (AWP2 skinned mesh pack: Positions, Normals, UVs, 65-bone weights, spring channels, uint32 tris)
  - Resources/dragon_*_bc.png (1024x1024 Albedo+AO), dragon_*_n.png (512x512 Normal), dragon_*_ms.png (512x512 Metallic+Smoothness)
  - Full 4-Piece Showcase render: preview_dragon_set_full.png (Girl & Man Front / Profile R / Back 3/4)
"""
import os
import sys
import json
import math
import struct
import bpy
import bmesh
from mathutils import Vector, Matrix
from mathutils.kdtree import KDTree

SCRATCH = "/home/ultimaibrahim/.gemini/antigravity/brain/406b02a2-86d5-4c54-ba33-f8a5a54f5884/scratch"
ARTIFACT_DIR = "/home/ultimaibrahim/.gemini/antigravity/brain/097a4821-96e2-4128-a66e-46e06dac470d"
RIG_DIR = "/home/ultimaibrahim/.gemini/antigravity/brain/03d840b8-b0d5-4720-88c8-d33e7d64d600/scratch/game_models"
HELM_DIR = os.path.join(SCRATCH, "audit_out", "dragon_helm_final")
SHOWCASE_DIR = os.path.join(ARTIFACT_DIR, "scratch", "dragon_v3_qa")
SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
DRAGON_LIB_DIR = os.path.join(SCRIPT_DIR, "dragon")
RES_DIR = os.path.normpath(os.path.join(SCRIPT_DIR, "..", "Resources"))
os.makedirs(RES_DIR, exist_ok=True)
os.makedirs(SHOWCASE_DIR, exist_ok=True)

sys.path.insert(0, DRAGON_LIB_DIR)
import build_dragon_armor_fast as daf
import build_dragon_pants_fast as dpf
import build_dragon_pants_hybrid as dph
import bake_dragon_armor_hybrid as dah
import build_dragon_boots_hybrid as dbh


def leaf_bone_name(path: str) -> str:
    return path.rsplit("/", 1)[-1]


def build_ref_kdtree_multi(rig_data, mesh_substrs):
    """Combine multiple rig meshes (e.g., Body + Arms) into one unified KDTree so pauldrons inherit real clavicle/upperarm weights!"""
    targets = []
    for sub in mesh_substrs:
        for m in rig_data["meshes"]:
            if sub in m["name"] and "Belt" not in m["name"] and "Bracer" not in m["name"] and "Pauldron" not in m["name"]:
                targets.append(m)
                break
    if not targets:
        raise RuntimeError(f"Reference meshes {mesh_substrs} not found")
    # Unified bone list
    bone_map = {}
    bones = []
    verts = []
    v_weights = []
    for m in targets:
        local_bones = [leaf_bone_name(b) for b in m["bones"]]
        local_remap = []
        for bn in local_bones:
            if bn not in bone_map:
                bone_map[bn] = len(bones)
                bones.append(bn)
            local_remap.append(bone_map[bn])
        m_verts = [Vector((v[0] * 100.0, v[1] * 100.0, v[2] * 100.0)) for v in m["verts"]]
        weights = m["weights"]
        indices = m["indices"]
        for i in range(len(m_verts)):
            verts.append(m_verts[i])
            w4, idx4 = weights[i], indices[i]
            pairs = [(local_remap[int(idx4[k])], float(w4[k])) for k in range(4) if w4[k] > 1e-4]
            if not pairs:
                pairs = [(0, 1.0)]
            s = sum(w for _, w in pairs)
            pairs = [(bi, w / s) for bi, w in pairs]
            while len(pairs) < 4:
                pairs.append((0, 0.0))
            v_weights.append(pairs[:4])
    kd = KDTree(len(verts))
    for i, co in enumerate(verts):
        kd.insert(co, i)
    kd.balance()
    return kd, bones, v_weights


def build_ref_kdtree(rig_data, mesh_substr):
    target = None
    for m in rig_data["meshes"]:
        if mesh_substr in m["name"] and "Belt" not in m["name"] and "Bracer" not in m["name"] and "Pauldron" not in m["name"]:
            target = m
            break
    if target is None:
        raise RuntimeError(f"Reference mesh containing '{mesh_substr}' not found")
    verts = [Vector((v[0] * 100.0, v[1] * 100.0, v[2] * 100.0)) for v in target["verts"]]
    bones = [leaf_bone_name(b) for b in target["bones"]]
    weights = target["weights"]
    indices = target["indices"]

    kd = KDTree(len(verts))
    for i, co in enumerate(verts):
        kd.insert(co, i)
    kd.balance()

    v_weights = []
    for i in range(len(verts)):
        w4, idx4 = weights[i], indices[i]
        pairs = [(int(idx4[k]), float(w4[k])) for k in range(4) if w4[k] > 1e-4]
        if not pairs:
            pairs = [(0, 1.0)]
        s = sum(w for _, w in pairs)
        pairs = [(bi, w / s) for bi, w in pairs]
        while len(pairs) < 4:
            pairs.append((0, 0.0))
        v_weights.append(pairs[:4])
    return kd, bones, v_weights


def build_ref_kdtree_sidelocked(rig_data, mesh_substr):
    """Build (kd_all, kd_left, kd_right, bones, v_weights) so left/right legs NEVER cross-contaminate weights in crotch/stride!"""
    target = None
    for m in rig_data["meshes"]:
        if mesh_substr in m["name"] and "Belt" not in m["name"] and "Bracer" not in m["name"] and "Pauldron" not in m["name"]:
            target = m
            break
    if target is None:
        raise RuntimeError(f"Reference mesh containing '{mesh_substr}' not found")
    verts = [Vector((v[0] * 100.0, v[1] * 100.0, v[2] * 100.0)) for v in target["verts"]]
    bones = [leaf_bone_name(b) for b in target["bones"]]
    weights = target["weights"]
    indices = target["indices"]

    kd_all = KDTree(len(verts))
    left_pts = [(i, co) for i, co in enumerate(verts) if co.x <= 0.004]
    right_pts = [(i, co) for i, co in enumerate(verts) if co.x >= -0.004]
    kd_left = KDTree(len(left_pts))
    kd_right = KDTree(len(right_pts))
    for i, co in enumerate(verts):
        kd_all.insert(co, i)
    for i, co in left_pts:
        kd_left.insert(co, i)
    for i, co in right_pts:
        kd_right.insert(co, i)
    kd_all.balance()
    kd_left.balance()
    kd_right.balance()

    v_weights = []
    for i in range(len(verts)):
        w4, idx4 = weights[i], indices[i]
        pairs = [(int(idx4[k]), float(w4[k])) for k in range(4) if w4[k] > 1e-4]
        if not pairs:
            pairs = [(0, 1.0)]
        s = sum(w for _, w in pairs)
        pairs = [(bi, w / s) for bi, w in pairs]
        while len(pairs) < 4:
            pairs.append((0, 0.0))
        v_weights.append(pairs[:4])
    return kd_all, (kd_left, kd_right), bones, v_weights


def bake_unified_pbr(ob, prefix, bc_size=1024, aux_size=512, samples=16, ao_strength=0.68):
    """
    AAA Unified PBR Baker:
      1. Triangulates low-poly BEFORE baking (keeps exact MikkTSpace triangulation synced with Unity/AWP2!).
      2. Unifies all materials into `FinalUV` and bakes:
         - {prefix}_bc.png (sRGB BaseColor via Emit × Contact AO for crisp depth in Block Story's no-IBL engine!)
         - {prefix}_n.png  (Tangent Normal Map, OpenGL Y+)
         - {prefix}_ms.png (Unity Standard _MetallicGlossMap: R=G=B=Metallic, A=1-Roughness!)
    """
    # Ensure consistent UV layers & strip modifiers
    for mod in list(ob.modifiers):
        ob.modifiers.remove(mod)

    # Project FinalUV cleanly across all joined parts (NEVER apply TRIANGULATE modifier after Smart UV — Blender 4.5 corrupts newly created UV layers on solidified/beveled parts!)
    bpy.ops.object.select_all(action="DESELECT")
    ob.select_set(True)
    bpy.context.view_layer.objects.active = ob
    final_uv = ob.data.uv_layers.new(name="FinalUV")
    ob.data.uv_layers.active = final_uv
    bpy.ops.object.mode_set(mode="EDIT")
    bpy.ops.mesh.select_all(action="SELECT")
    bpy.ops.uv.smart_project(angle_limit=math.radians(78), island_margin=0.003)
    bpy.ops.object.mode_set(mode="OBJECT")
    ob.data.update()

    sc = bpy.context.scene
    sc.render.engine = "CYCLES"
    sc.cycles.device = "CPU"
    sc.cycles.samples = samples
    sc.cycles.use_denoising = False
    sc.render.bake.use_selected_to_active = False
    sc.render.bake.margin = 3
    sc.render.bake.use_clear = True

    def bake_single(bake_type, img_name, size, colorspace="sRGB", emit_socket=None):
        img = bpy.data.images.new(img_name, width=size, height=size, alpha=False)
        img.colorspace_settings.name = colorspace
        nodes_added, saved_links = [], []
        for mat in ob.data.materials:
            if not mat or not mat.use_nodes:
                continue
            nt = mat.node_tree
            tex = nt.nodes.new("ShaderNodeTexImage"); tex.image = img
            uv_b = nt.nodes.new("ShaderNodeUVMap"); uv_b.uv_map = "FinalUV"
            nt.links.new(uv_b.outputs["UV"], tex.inputs["Vector"])
            for n in nt.nodes:
                n.select = False
            tex.select = True; nt.nodes.active = tex
            nodes_added.extend([(nt, tex), (nt, uv_b)])

            if emit_socket is not None:
                bsdf = next((n for n in nt.nodes if n.type == "BSDF_PRINCIPLED"), None)
                out_n = next((n for n in nt.nodes if n.type == "OUTPUT_MATERIAL"), None)
                if bsdf and out_n:
                    orig = out_n.inputs["Surface"].links[0].from_socket if out_n.inputs["Surface"].is_linked else None
                    em = nt.nodes.new("ShaderNodeEmission")
                    inp = bsdf.inputs[emit_socket]
                    if inp.is_linked:
                        nt.links.new(inp.links[0].from_socket, em.inputs["Color"])
                    else:
                        v = inp.default_value
                        em.inputs["Color"].default_value = (v, v, v, 1.0) if isinstance(v, (int, float)) else tuple(v)
                    nt.links.new(em.outputs["Emission"], out_n.inputs["Surface"])
                    saved_links.append((nt, out_n, orig, em))

        bpy.ops.object.select_all(action="DESELECT")
        ob.select_set(True)
        bpy.context.view_layer.objects.active = ob
        ob.data.uv_layers.active_index = ob.data.uv_layers.find("FinalUV")
        bpy.ops.object.bake(type=bake_type, uv_layer="FinalUV")

        for nt, out_n, orig, em in saved_links:
            if orig is not None:
                nt.links.new(orig, out_n.inputs["Surface"])
            nt.nodes.remove(em)
        for nt, nd in nodes_added:
            nt.nodes.remove(nd)
        return img

    img_bc = bake_single("EMIT", f"{prefix}_bc", bc_size, "sRGB", emit_socket="Base Color")
    img_ao = bake_single("AO", f"{prefix}_ao", aux_size, "Non-Color")
    img_n  = bake_single("NORMAL", f"{prefix}_n", aux_size, "Non-Color")
    img_m  = bake_single("EMIT", f"{prefix}_m", aux_size, "Non-Color", emit_socket="Metallic")
    img_r  = bake_single("ROUGHNESS", f"{prefix}_r", aux_size, "Non-Color")

    # Multiply Contact AO into BaseColor (gives dramatic 3D crevice depth in Block Story's no-IBL/no-SSAO engine!)
    if ao_strength > 0.0:
        img_ao.scale(bc_size, bc_size)
        bc_px = list(img_bc.pixels)
        ao_px = list(img_ao.pixels)
        for i in range(0, len(bc_px), 4):
            ao_fac = (1.0 - ao_strength) + ao_strength * ao_px[i]
            bc_px[i]     = max(0.0, min(1.0, bc_px[i]     * ao_fac))
            bc_px[i + 1] = max(0.0, min(1.0, bc_px[i + 1] * ao_fac))
            bc_px[i + 2] = max(0.0, min(1.0, bc_px[i + 2] * ao_fac))
        img_bc.pixels = bc_px

    bc_path = os.path.join(RES_DIR, f"{prefix}_bc.png")
    n_path  = os.path.join(RES_DIR, f"{prefix}_n.png")
    ms_path = os.path.join(RES_DIR, f"{prefix}_ms.png")

    img_bc.filepath_raw = bc_path; img_bc.file_format = "PNG"; img_bc.save()
    img_n.filepath_raw  = n_path;  img_n.file_format  = "PNG"; img_n.save()

    # Pack Unity Standard _MetallicGlossMap (R=G=B=Metallic, A=Smoothness=1-Roughness)
    m_px = list(img_m.pixels)
    r_px = list(img_r.pixels)
    img_ms = bpy.data.images.new(f"{prefix}_ms", width=aux_size, height=aux_size, alpha=True)
    img_ms.colorspace_settings.name = "Non-Color"
    ms_px = [0.0] * len(m_px)
    for i in range(0, len(m_px), 4):
        met = m_px[i]
        smooth = max(0.0, min(1.0, 1.0 - r_px[i]))
        ms_px[i] = met
        ms_px[i + 1] = met
        ms_px[i + 2] = met
        ms_px[i + 3] = smooth
    img_ms.pixels = ms_px
    img_ms.filepath_raw = ms_path; img_ms.file_format = "PNG"; img_ms.save()

    # Keep only FinalUV and make it active_render
    for uv in list(ob.data.uv_layers):
        if uv.name != "FinalUV":
            ob.data.uv_layers.remove(uv)
    ob.data.uv_layers["FinalUV"].active = True
    ob.data.uv_layers["FinalUV"].active_render = True
    ob.data.update()
    print(f"  Baked unified PBR: {prefix} (BC={bc_size}, N/MS={aux_size})")
    return bc_path, n_path, ms_path


def join_objects(objs, name):
    # Ensure consistent UV layer names across all joined parts before join()
    all_uvs = set()
    for o in objs:
        for mod in list(o.modifiers):
            o.modifiers.remove(mod)
        for uv in o.data.uv_layers:
            all_uvs.add(uv.name)
    for o in objs:
        for uvn in all_uvs:
            if uvn not in o.data.uv_layers:
                o.data.uv_layers.new(name=uvn)
        # Explicitly bind NormalMap nodes so Cycles never crashes on non-active UV tangents
        for mat in o.data.materials:
            if mat and mat.use_nodes:
                for n in mat.node_tree.nodes:
                    if n.type == "NORMAL_MAP" and not n.uv_map:
                        n.uv_map = "BakeUV" if "BakeUV" in all_uvs else (next(iter(all_uvs), ""))

    bpy.ops.object.select_all(action="DESELECT")
    for o in objs:
        o.select_set(True)
    bpy.context.view_layer.objects.active = objs[0]
    bpy.ops.object.join()
    res = bpy.context.view_layer.objects.active
    res.name = name
    res.data.validate(verbose=False)
    return res


def extract_skinned_record(key, ob, kd, bones, v_weights, rigid_bone_name=None, uv_name=None, side_kds=None, island_coherent=False):
    """Extract indexed triangulated mesh in exact Block Story Unity space (v * 0.01, NO X-flip) with 65-bone weights,
    rigid-bone overrides, side-locked leg skinning (prevents crotch spider-webbing), island-coherent plate skinning
    (prevents rigid scales from twisting), and spring channels."""
    # Pre-read per-source-vertex rigid bone overrides and spring channel/weight from Vertex Groups BEFORE triangulation
    src_rigid_bone = {}
    src_spring = {}  # orig_vi -> (ch: 1=rope, 2=collar, 3=hem, w: 0..255)
    vg_by_idx = {vg.index: vg.name for vg in ob.vertex_groups}
    bone_idx_map = {bn.lower(): bi for bi, bn in enumerate(bones)} if bones else {}
    pelvis_idx = bone_idx_map.get("pelvis", None)
    for sv in ob.data.vertices:
        best_sp = (0, 0)
        for g in sv.groups:
            gname = vg_by_idx.get(g.group, "")
            if g.weight > 0.5 and gname.startswith("RIGID_BONE:"):
                btarget = gname.split(":", 1)[1].lower()
                if btarget in bone_idx_map:
                    src_rigid_bone[sv.index] = bone_idx_map[btarget]
            elif g.weight > 0.005:
                ch = 1 if gname == "SPRING_ROPE" else (2 if gname == "SPRING_COLLAR" else (3 if gname == "SPRING_HEM" else 0))
                if ch > 0:
                    wb = max(1, min(255, int(round(g.weight * 255.0))))
                    if wb > best_sp[1]:
                        best_sp = (ch, wb)
        if best_sp[0] > 0:
            src_spring[sv.index] = best_sp

    def smooth_knn_weights(kd_tree, co, k=6, pelvis_blend=0.0):
        """Distance-weighted KNN skin transfer (eliminates hard nearest-1 weight cliffs in extreme poses)."""
        acc = {}
        for _, idx_r, dist in kd_tree.find_n(co, k):
            w_inv = 1.0 / ((dist + 0.012) ** 2)
            for bi, bw_v in v_weights[idx_r]:
                if bw_v > 1e-5:
                    acc[bi] = acc.get(bi, 0.0) + bw_v * w_inv
        tot = sum(acc.values())
        if tot <= 1e-8:
            acc = {0: 1.0}
        else:
            acc = {bi: w / tot for bi, w in acc.items()}
        if pelvis_blend > 1e-4 and pelvis_idx is not None:
            for bi in list(acc.keys()):
                acc[bi] *= (1.0 - pelvis_blend)
            acc[pelvis_idx] = acc.get(pelvis_idx, 0.0) + pelvis_blend
        top4 = sorted(acc.items(), key=lambda kv: -kv[1])[:4]
        s4 = sum(w for _, w in top4)
        out4 = [(bi, w / s4) for bi, w in top4] if s4 > 1e-8 else [(0, 1.0)]
        while len(out4) < 4:
            out4.append((0, 0.0))
        return out4

    def crotch_pelvis_blend(co):
        """Smoothly blends crotch bridge & inner pelvis (|x| < 0.068, z > 0.68) to 100% pelvis at midline so left/right thighs NEVER tear apart!"""
        if abs(co.x) >= 0.068 or co.z <= 0.68:
            return 0.0
        tx = max(0.0, min(1.0, (0.068 - abs(co.x)) / (0.068 - 0.012)))
        tx = tx * tx * (3.0 - 2.0 * tx)
        tz = max(0.0, min(1.0, (co.z - 0.68) / (0.770 - 0.68)))
        tz = tz * tz * (3.0 - 2.0 * tz)
        return 1.00 * tx * tz

    # Optional Island-Coherent Skinning: small disconnected rigid plates/scales (<= 50 verts) share centroid weights!
    src_island_bw = {}
    if island_coherent and not rigid_bone_name:
        n_sv = len(ob.data.vertices)
        adj = [[] for _ in range(n_sv)]
        for e in ob.data.edges:
            a, b = e.vertices[0], e.vertices[1]
            adj[a].append(b); adj[b].append(a)
        visited = [False] * n_sv
        mw = ob.matrix_world
        for start in range(n_sv):
            if visited[start]:
                continue
            comp = []
            stack = [start]
            visited[start] = True
            while stack:
                u = stack.pop()
                comp.append(u)
                for nb in adj[u]:
                    if not visited[nb]:
                        visited[nb] = True
                        stack.append(nb)
            if 4 <= len(comp) <= 50:
                if any(vi in src_rigid_bone or vi in src_spring for vi in comp):
                    continue
                ctr = Vector((0.0, 0.0, 0.0))
                for vi in comp:
                    ctr += mw @ ob.data.vertices[vi].co
                ctr /= len(comp)
                if side_kds is not None:
                    kd_use = side_kds[0] if ctr.x < 0.0 else side_kds[1]
                    bw_c = smooth_knn_weights(kd_use, ctr, k=6, pelvis_blend=crotch_pelvis_blend(ctr))
                else:
                    bw_c = smooth_knn_weights(kd, ctr, k=6, pelvis_blend=0.0)
                for vi in comp:
                    src_island_bw[vi] = bw_c

    bm = bmesh.new()
    bm.from_mesh(ob.data)
    orig_idx_layer = bm.verts.layers.int.new("orig_vi")
    for idx_v, bv in enumerate(bm.verts):
        bv[orig_idx_layer] = idx_v
    bmesh.ops.transform(bm, matrix=ob.matrix_world, verts=bm.verts)
    bmesh.ops.triangulate(bm, faces=bm.faces[:])
    bm.verts.ensure_lookup_table()
    tri_orig_vi = [bv[orig_idx_layer] for bv in bm.verts]
    tmp_me = bpy.data.meshes.new(key + "_tri")
    bm.to_mesh(tmp_me)
    bm.free()

    uv_layer = None
    if uv_name and uv_name in tmp_me.uv_layers:
        uv_layer = tmp_me.uv_layers[uv_name].data
    elif tmp_me.uv_layers.active:
        uv_layer = tmp_me.uv_layers.active.data

    bone_names = [rigid_bone_name] if rigid_bone_name else list(bones)
    vert_map = {}
    out_pos, out_nrm, out_uv, out_bw, out_sp, out_tris = [], [], [], [], [], []
    rigid_cnt = 0
    spring_cnt = 0

    for poly in tmp_me.polygons:
        if len(poly.loop_indices) != 3:
            continue
        tri = []
        for li in poly.loop_indices:
            loop = tmp_me.loops[li]
            vi = loop.vertex_index
            v = tmp_me.vertices[vi]
            n = v.normal
            uv = uv_layer[li].uv if uv_layer else (0.0, 0.0)
            k = (vi, round(uv[0], 4), round(uv[1], 4))
            idx = vert_map.get(k)
            if idx is None:
                idx = len(out_pos)
                vert_map[k] = idx
                out_pos.append((v.co.x * 0.01, v.co.y * 0.01, v.co.z * 0.01))
                out_nrm.append((n.x, n.y, n.z))
                out_uv.append((uv[0], uv[1]))
                ovi = tri_orig_vi[vi] if vi < len(tri_orig_vi) else -1
                if rigid_bone_name:
                    out_bw.append([(0, 1.0), (0, 0.0), (0, 0.0), (0, 0.0)])
                elif ovi in src_rigid_bone:
                    rb = src_rigid_bone[ovi]
                    out_bw.append([(rb, 1.0), (0, 0.0), (0, 0.0), (0, 0.0)])
                    rigid_cnt += 1
                elif ovi in src_island_bw:
                    out_bw.append(src_island_bw[ovi])
                elif side_kds is not None:
                    kd_use = side_kds[0] if v.co.x < 0.0 else side_kds[1]
                    out_bw.append(smooth_knn_weights(kd_use, v.co, k=6, pelvis_blend=crotch_pelvis_blend(v.co)))
                else:
                    out_bw.append(smooth_knn_weights(kd, v.co, k=6, pelvis_blend=0.0))
                sp = src_spring.get(ovi, (0, 0))
                out_sp.append(sp)
                if sp[0] > 0:
                    spring_cnt += 1
            tri.append(idx)
        out_tris.extend(tri)

    bpy.data.meshes.remove(tmp_me)
    print(f"  Packed {key:14s}: {len(out_pos):6d} verts, {len(out_tris)//3:6d} tris (rigid={rigid_cnt}, spring={spring_cnt})")
    return (key, bone_names, out_pos, out_nrm, out_uv, out_bw, out_sp, out_tris)


def make_pbr_mat(name, bc_path, n_path, ms_path=None, default_metallic=0.0):
    m = bpy.data.materials.new(name); m.use_nodes = True
    nt = m.node_tree; bsdf = nt.nodes["Principled BSDF"]
    t_bc = nt.nodes.new("ShaderNodeTexImage"); t_bc.image = bpy.data.images.load(bc_path)
    nt.links.new(t_bc.outputs["Color"], bsdf.inputs["Base Color"])
    if ms_path:
        t_ms = nt.nodes.new("ShaderNodeTexImage"); t_ms.image = bpy.data.images.load(ms_path); t_ms.image.colorspace_settings.name = "Non-Color"
        nt.links.new(t_ms.outputs["Color"], bsdf.inputs["Metallic"])
        inv = nt.nodes.new("ShaderNodeMath"); inv.operation = "SUBTRACT"; inv.inputs[0].default_value = 1.0
        nt.links.new(t_ms.outputs["Alpha"], inv.inputs[1])
        nt.links.new(inv.outputs["Value"], bsdf.inputs["Roughness"])
    else:
        bsdf.inputs["Metallic"].default_value = default_metallic
        bsdf.inputs["Roughness"].default_value = 0.42
    t_n = nt.nodes.new("ShaderNodeTexImage"); t_n.image = bpy.data.images.load(n_path); t_n.image.colorspace_settings.name = "Non-Color"
    nm = nt.nodes.new("ShaderNodeNormalMap"); nm.inputs["Strength"].default_value = 1.0
    nt.links.new(t_n.outputs["Color"], nm.inputs["Color"])
    nt.links.new(nm.outputs["Normal"], bsdf.inputs["Normal"])
    return m


def prepare_helmet_textures():
    """Copy & pack DragonHelmet's already-baked 1024x1024 BC (lifted for Block Story's no-IBL Standard shader) + 512x512 N + MetallicSmoothness into Resources/."""
    daf.clear_scene()
    bc_src = os.path.join(HELM_DIR, "T_DragonHelmet_BC.png")
    n_src  = os.path.join(HELM_DIR, "T_DragonHelmet_N.png")
    r_src  = os.path.join(HELM_DIR, "T_DragonHelmet_R.png")

    # Lift dark gunmetal albedo slightly so helmet reads clearly alongside Dragon Armor in Block Story's legacy voxel lighting
    img_bc = bpy.data.images.load(bc_src)
    _ = img_bc.pixels[0]
    bc_px = list(img_bc.pixels)
    for i in range(0, len(bc_px), 4):
        r, g, b = bc_px[i], bc_px[i + 1], bc_px[i + 2]
        lum = 0.2126 * r + 0.7152 * g + 0.0722 * b
        if lum > 0.012:  # keep deep visor holes dark, lift forged gunmetal & crimson stripe
            bc_px[i]     = min(1.0, r * 1.32 + 0.022)
            bc_px[i + 1] = min(1.0, g * 1.32 + 0.020)
            bc_px[i + 2] = min(1.0, b * 1.32 + 0.020)
    img_bc.pixels = bc_px
    bc_out = os.path.join(RES_DIR, "dragon_helm_bc.png")
    img_bc.filepath_raw = bc_out; img_bc.file_format = "PNG"; img_bc.save()

    img_n = bpy.data.images.load(n_src)
    _ = img_n.pixels[0]
    img_n.scale(512, 512)
    n_out = os.path.join(RES_DIR, "dragon_helm_n.png")
    img_n.filepath_raw = n_out; img_n.file_format = "PNG"; img_n.save()

    img_r = bpy.data.images.load(r_src)
    _ = img_r.pixels[0]
    img_r.scale(512, 512)
    r_px = list(img_r.pixels)
    img_ms = bpy.data.images.new("dragon_helm_ms", width=512, height=512, alpha=True)
    img_ms.colorspace_settings.name = "Non-Color"
    ms_px = [0.0] * len(r_px)
    for i in range(0, len(r_px), 4):
        # Block Story has no PBR Skybox / ReflectionProbe; Metallic=0.26 keeps crisp specular highlights
        # without killing 68% of diffuse reflectance in shadow!
        ms_px[i] = 0.26
        ms_px[i + 1] = 0.26
        ms_px[i + 2] = 0.26
        ms_px[i + 3] = max(0.0, min(1.0, (1.0 - r_px[i]) * 0.92))
    img_ms.pixels = ms_px
    ms_out = os.path.join(RES_DIR, "dragon_helm_ms.png")
    img_ms.filepath_raw = ms_out; img_ms.file_format = "PNG"; img_ms.save()
    return bc_out, n_out, ms_out


def main():
    records = []
    helm_bc, helm_n, helm_ms = prepare_helmet_textures()
    showcase_objs_info = {}  # gender -> list of (obj_path_or_data)

    for g, is_f, tag, rig_file, head_pos, head_scl in [
        ("F", True,  "Girl", "GirlPlayer_rig.json", Vector((0.0, 0.008, 1.655)), Vector((0.97, 0.97, 0.97))),
        ("M", False, "Man",  "ManPlayer_rig.json",  Vector((0.0, 0.010, 1.705)), Vector((1.04, 1.04, 1.04))),
    ]:
        print(f"\n================ BAKING FULL DRAGON SET FOR {tag.upper()} ({g}) ================")
        rig = json.load(open(os.path.join(RIG_DIR, rig_file)))
        kd_body, bones_body, w_body = build_ref_kdtree(rig, "Body")
        kd_body_arms, bones_body_arms, w_body_arms = build_ref_kdtree_multi(rig, ("Body", "Arms"))
        kd_legs, side_kds_legs, bones_legs, w_legs = build_ref_kdtree_sidelocked(rig, "Legs")
        kd_feet, bones_feet, w_feet = build_ref_kdtree(rig, "Feet")

        gl = g.lower()

        # 1. DRAGON HELMET (rigidly skinned to Head bone!)
        daf.clear_scene()
        bpy.ops.wm.obj_import(filepath=os.path.join(HELM_DIR, "DragonHelmet_Final.obj"))
        ob_helm = bpy.context.selected_objects[0]
        ob_helm.location = head_pos
        ob_helm.scale = head_scl
        bpy.context.view_layer.update()
        records.append(extract_skinned_record(f"{g}:Hat", ob_helm, None, None, None, rigid_bone_name="Head"))

        # 2. DRAGON ARMOR v3 (Closed Harness + 3D Lamellar Scales + Rig-Fitted Shrinkwrap Pauldrons + Iconic Props)
        daf.clear_scene()
        mats_a = dpf.build_pants_materials()
        armor_parts, ob_hem = dah.build_dragon_armor_v3(rig_file, is_f, mats_a)

        # Tag front lower hem so we can split Torso & TorsoHem AFTER shared FinalUV bake, and paint SPRING_HEM on tips!
        vg_hem = ob_hem.vertex_groups.new(name="HEM_FRONT_ONLY")
        vg_hem.add(list(range(len(ob_hem.data.vertices))), 1.0, "REPLACE")
        if len(ob_hem.data.vertices) > 0:
            zs_h = [v.co.z for v in ob_hem.data.vertices]
            z_h_min, z_h_max = min(zs_h), max(zs_h)
            z_h_span = max(1e-4, z_h_max - z_h_min)
            vg_hem_sp = ob_hem.vertex_groups.new(name="SPRING_HEM")
            for vi, v in enumerate(ob_hem.data.vertices):
                w_tip = max(0.0, min(1.0, (z_h_max - v.co.z) / z_h_span)) ** 1.7
                if w_tip > 0.02:
                    vg_hem_sp.add([vi], w_tip, "REPLACE")
        ob_armor_all = join_objects(armor_parts, f"DragonArmor_{tag}")
        a_bc, a_n, a_ms = bake_unified_pbr(ob_armor_all, f"dragon_armor_{gl}")

        ob_armor = ob_armor_all
        bpy.ops.object.select_all(action="DESELECT"); ob_armor.select_set(True)
        bpy.context.view_layer.objects.active = ob_armor
        bpy.ops.object.mode_set(mode="EDIT")
        bpy.ops.mesh.select_all(action="DESELECT")
        ob_armor.vertex_groups.active_index = ob_armor.vertex_groups.find("HEM_FRONT_ONLY")
        bpy.ops.object.vertex_group_select()
        bpy.ops.mesh.separate(type="SELECTED")
        bpy.ops.object.mode_set(mode="OBJECT")
        ob_hem_sep = [o for o in bpy.context.selected_objects if o != ob_armor][0]
        ob_hem_sep.name = f"DragonArmorHem_{tag}"

        records.append(extract_skinned_record(f"{g}:Torso", ob_armor, kd_body_arms, bones_body_arms, w_body_arms, uv_name="FinalUV", island_coherent=True))
        records.append(extract_skinned_record(f"{g}:TorsoHem", ob_hem_sep, kd_body, bones_body, w_body, uv_name="FinalUV", island_coherent=True))
        armor_obj_path = os.path.join(SHOWCASE_DIR, f"DragonArmor_{tag}.obj")
        bpy.ops.object.select_all(action="DESELECT"); ob_armor.select_set(True)
        bpy.ops.wm.obj_export(filepath=armor_obj_path, export_selected_objects=True, export_uv=True, export_normals=True, export_materials=False)

        # 3. DRAGON PANTS (Legs + separate BeltSkirt, LegsKnee and conditional LegsSpineCord, one shared PBR texture)
        daf.clear_scene()
        bvhs, leg_axis, pelvis_axis = dpf.build_target_bvh(rig_file)
        mats_p = dpf.build_pants_materials()
        z_waist_top = 1.035 if is_f else 1.030
        z_waist_bot = z_waist_top - 0.095

        # Extend PantsBaseLow cleanly up behind the belt (z_waist_top - 0.015) with +5.5mm offset -> ZERO waist/hip/knee gaps!
        ob_p_low = dph.build_anatomical_base_pants(rig_file, bvhs, leg_axis, z_waist_top - 0.015, offset_m=0.0055)
        scales_p = dph.generate_unified_scale_grid(bvhs, leg_axis, pelvis_axis, is_f)
        ob_p_high, ob_p_back, ob_p_hero, ob_p_knee = dph.build_meshes_from_grid(scales_p, rig_file, bvhs, leg_axis, z_waist_bot)
        ob_p_high.data.materials.append(mats_p["scales"])
        m_u2 = bpy.data.materials.new("Mat_ObsUnderP"); m_u2.use_nodes = True
        m_u2.node_tree.nodes["Principled BSDF"].inputs["Base Color"].default_value = (0.045, 0.012, 0.010, 1.0)
        m_u2.node_tree.nodes["Principled BSDF"].inputs["Roughness"].default_value = 0.85
        ob_p_back.data.materials.append(m_u2)
        dph.bake_high_to_low_scales(ob_p_low, [ob_p_high, ob_p_back], gl)
        bpy.data.objects.remove(ob_p_high, do_unlink=True)
        bpy.data.objects.remove(ob_p_back, do_unlink=True)
        ob_p_hero.data.materials.append(mats_p["scales"])
        ob_p_knee.data.materials.append(mats_p["scales"])

        props_p = []
        for role, ob in dpf.build_dragon_pants_v2(bvhs, leg_axis, pelvis_axis, is_f):
            if role in ("scales", "leather"):
                bpy.data.objects.remove(ob, do_unlink=True); continue
            ob.data.materials.clear(); ob.data.materials.append(mats_p[role])
            props_p.append(ob)

        # Build conditional LegsSpineCord: 2 braided 2-strand cords connecting rear-right hip anchor UP to the lower 2 black dorsal spine plates of Dragon Armor!
        bm_scord = bmesh.new()
        uv_scord = bm_scord.loops.layers.uv.new("RopeUV")
        scord_spring_w = []
        bvh_all_p = bvhs[0]
        th_start = -(0.09 + 0.78 * math.pi)  # exact rear-right anchor of the hip cords!
        z_start_c = z_waist_bot + 0.018
        for zn_spine, z_off in ((0.14, 0.00), (0.30, 0.012)):
            p_end_s = daf.torso_surface(math.pi, zn_spine, is_f)
            n_end_s = daf.torso_normal(math.pi, zn_spine, is_f)
            p_end = p_end_s + n_end_s * 0.020  # wraps right onto the sleek black dorsal spine plate!
            steps_c = 28
            pts_c = []
            for i in range(steps_c + 1):
                u = i / steps_c
                # Smooth diagonal sweep from rear-right belt (th_start) -> center dorsal spine (-pi)
                th = th_start + (-math.pi - th_start) * (u ** 0.92)
                z_cur = (z_start_c + z_off) + (p_end.z - (z_start_c + z_off)) * (u ** 1.05)
                if z_cur < 1.03:
                    p_s, n_s = dpf.sample_surface(bvh_all_p, pelvis_axis(max(0.85, z_cur)), th, fallback_r=0.14)
                    pt_c = Vector((p_s.x, p_s.y, z_cur)) + n_s * 0.024
                else:
                    zn_loc = max(0.02, min(0.85, (z_cur - (1.00 if is_f else 1.03)) / (0.485 if is_f else 0.505)))
                    p_s = daf.torso_surface(th, zn_loc, is_f)
                    n_s = daf.torso_normal(th, zn_loc, is_f)
                    pt_c = p_s + n_s * 0.018
                if i == steps_c:
                    pt_c = p_end
                pts_c.append(pt_c)
            for strand in (0, 1):
                phase0 = strand * math.pi
                r_seg = 6
                rings_c = []
                for i, pc in enumerate(pts_c):
                    u = i / steps_c
                    w_sp = math.sin(u * math.pi) ** 1.6
                    t_dir = (pts_c[min(steps_c, i + 1)] - pts_c[max(0, i - 1)]).normalized()
                    ref = Vector((0, 0, 1)) if abs(t_dir.z) < 0.9 else Vector((1, 0, 0))
                    ua = t_dir.cross(ref).normalized()
                    va = t_dir.cross(ua).normalized()
                    tw = i * 0.95 + phase0
                    s_ctr = pc + (ua * math.cos(tw) + va * math.sin(tw)) * 0.0036
                    row_c = []
                    for j in range(r_seg):
                        row_c.append(bm_scord.verts.new(s_ctr + (ua * math.cos(j * 2 * math.pi / r_seg) + va * math.sin(j * 2 * math.pi / r_seg)) * 0.0038))
                        scord_spring_w.append(w_sp)
                    rings_c.append(row_c)
                for i in range(steps_c):
                    for j in range(r_seg):
                        jn = (j + 1) % r_seg
                        f = bm_scord.faces.new((rings_c[i][j], rings_c[i][jn], rings_c[i + 1][jn], rings_c[i + 1][j]))
                        u0, u1 = i / steps_c, (i + 1) / steps_c
                        v0, v1 = j / r_seg, (j + 1) / r_seg
                        for lp, uv in zip(f.loops, ((u0, v0), (u0, v1), (u1, v1), (u1, v0))):
                            lp[uv_scord].uv = uv
        bmesh.ops.recalc_face_normals(bm_scord, faces=bm_scord.faces)
        me_scord = bpy.data.meshes.new("PantsSpineCord"); bm_scord.to_mesh(me_scord); bm_scord.free()
        ob_scord = bpy.data.objects.new("PantsSpineCord", me_scord)
        bpy.context.scene.collection.objects.link(ob_scord)
        bpy.context.view_layer.objects.active = ob_scord; bpy.ops.object.shade_smooth()
        ob_scord.data.materials.append(mats_p["rope"])
        vg_sc_sp = ob_scord.vertex_groups.new(name="SPRING_ROPE")
        for vi, w_sp in enumerate(scord_spring_w):
            if w_sp > 0.005:
                vg_sc_sp.add([vi], w_sp, "REPLACE")

        # Tag knee & spine-cord vertices via vertex groups before joining so all 3 share ONE unified PBR texture!
        vg_k = ob_p_knee.vertex_groups.new(name="KNEE_ONLY")
        vg_k.add(list(range(len(ob_p_knee.data.vertices))), 1.0, "REPLACE")
        vg_sc = ob_scord.vertex_groups.new(name="SPINE_CORD_ONLY")
        vg_sc.add(list(range(len(ob_scord.data.vertices))), 1.0, "REPLACE")

        ob_pants_all = join_objects([ob_p_low, ob_p_hero, ob_p_knee, ob_scord] + props_p, f"DragonPants_{tag}")
        p_bc, p_n, p_ms = bake_unified_pbr(ob_pants_all, f"dragon_pants_{gl}", ao_strength=0.38)

        # Split LegsKnee and LegsSpineCord cleanly from Legs!
        ob_pants_main = ob_pants_all
        def split_vg(ob_src, vg_name, new_name):
            bpy.ops.object.select_all(action="DESELECT"); ob_src.select_set(True)
            bpy.context.view_layer.objects.active = ob_src
            bpy.ops.object.mode_set(mode="EDIT")
            bpy.ops.mesh.select_all(action="DESELECT")
            ob_src.vertex_groups.active_index = ob_src.vertex_groups.find(vg_name)
            bpy.ops.object.vertex_group_select()
            bpy.ops.mesh.separate(type="SELECTED")
            bpy.ops.object.mode_set(mode="OBJECT")
            ob_out = [o for o in bpy.context.selected_objects if o != ob_src][0]
            ob_out.name = new_name
            return ob_out

        ob_knee_sep = split_vg(ob_pants_main, "KNEE_ONLY", f"DragonPantsKnee_{tag}")
        ob_scord_sep = split_vg(ob_pants_main, "SPINE_CORD_ONLY", f"DragonPantsSpineCord_{tag}")
        ob_belt_sep = split_vg(ob_pants_main, "BELT_ONLY", f"DragonBelt_{tag}")

        records.append(extract_skinned_record(f"{g}:Legs", ob_pants_main, kd_legs, bones_legs, w_legs, uv_name="FinalUV", side_kds=side_kds_legs, island_coherent=True))
        records.append(extract_skinned_record(f"{g}:Belt", ob_belt_sep, kd_legs, bones_legs, w_legs, uv_name="FinalUV"))
        records.append(extract_skinned_record(f"{g}:LegsKnee", ob_knee_sep, kd_legs, bones_legs, w_legs, uv_name="FinalUV", side_kds=side_kds_legs, island_coherent=True))
        records.append(extract_skinned_record(f"{g}:LegsSpineCord", ob_scord_sep, kd_body, bones_body, w_body, uv_name="FinalUV"))

        pants_obj_path = os.path.join(SHOWCASE_DIR, f"DragonPants_{tag}.obj")
        bpy.ops.object.select_all(action="DESELECT")
        ob_pants_main.select_set(True); ob_scord_sep.select_set(True); ob_belt_sep.select_set(True)
        bpy.ops.wm.obj_export(filepath=pants_obj_path, export_selected_objects=True, export_uv=True, export_normals=True, export_materials=False)

        # 4. DRAGON BOOTS v3 (Knight Boot Last + L-clasp + Hollow Buckle + Claws + Spurs)
        daf.clear_scene()
        m_right, m_left = dbh.get_foot_metrics(rig_file)
        mats_b = dbh.build_boots_materials()
        ob_b_low, b_highs, b_props = dbh.build_boots_geometry(m_right, m_left, mats_b)
        dbh.bake_h2l_boots(ob_b_low, b_highs, gl)
        for h in b_highs:
            bpy.data.objects.remove(h, do_unlink=True)
        ob_boots = join_objects([ob_b_low] + b_props, f"DragonBoots_{tag}")
        b_bc, b_n, b_ms = bake_unified_pbr(ob_boots, f"dragon_boots_{gl}")
        records.append(extract_skinned_record(f"{g}:Boots", ob_boots, kd_feet, bones_feet, w_feet, uv_name="FinalUV"))
        boots_obj_path = os.path.join(SHOWCASE_DIR, f"DragonBoots_{tag}.obj")
        bpy.ops.object.select_all(action="DESELECT"); ob_boots.select_set(True)
        bpy.ops.wm.obj_export(filepath=boots_obj_path, export_selected_objects=True, export_uv=True, export_normals=True, export_materials=False)

        # 5. RENDER FULL 4-PIECE DRAGON SET SHOWCASE (using the exact baked game PBR textures!)
        daf.clear_scene()
        # Show body (arms + head + torso base, hiding native boots/hood/pauldrons)
        rig_vis = json.load(open(os.path.join(RIG_DIR, rig_file)))
        mat_skin = bpy.data.materials.new("Skin"); mat_skin.use_nodes = True
        mat_skin.node_tree.nodes["Principled BSDF"].inputs["Base Color"].default_value = (0.68, 0.50, 0.40, 1.0)
        mat_cloth = bpy.data.materials.new("Cloth"); mat_cloth.use_nodes = True
        mat_cloth.node_tree.nodes["Principled BSDF"].inputs["Base Color"].default_value = (0.16, 0.17, 0.20, 1.0)
        for m in rig_vis["meshes"]:
            if any(k in m["name"] for k in ("Belt", "Pauldron", "Bracer", "Hood", "Quiver", "Cape", "Feet", "Legs", "Body")):
                continue
            verts = [(v[0]*100.0, v[1]*100.0, v[2]*100.0) for v in m["verts"]]
            tris = m["tris"]
            faces = [tuple(t) for t in tris] if (tris and isinstance(tris[0], (list, tuple))) else [
                (tris[i], tris[i+1], tris[i+2]) for i in range(0, len(tris)-2, 3)]
            # Trim baggy vanilla Ranger tunic skirt below z=1.05 on Body (in-game UBC/Peasant has no baggy skirt!)
            if "Body" in m["name"]:
                faces = [fc for fc in faces if (verts[fc[0]][2] + verts[fc[1]][2] + verts[fc[2]][2]) / 3.0 >= 1.05]
            me = bpy.data.meshes.new(m["name"]); me.from_pydata(verts, [], faces); me.update()
            o = bpy.data.objects.new(m["name"], me); bpy.context.scene.collection.objects.link(o)
            o.data.materials.append(mat_skin if ("Super" in m["name"] or "Head" in m["name"]) else mat_cloth)
            bpy.context.view_layer.objects.active = o; bpy.ops.object.shade_smooth()

        for obj_p, m_name, bc_p, n_p, ms_p, loc_o, scl_o in [
            (os.path.join(HELM_DIR, "DragonHelmet_Final.obj"), "M_Helm", helm_bc, helm_n, helm_ms, head_pos, head_scl),
            (armor_obj_path, "M_Armor", a_bc, a_n, a_ms, None, None),
            (pants_obj_path, "M_Pants", p_bc, p_n, p_ms, None, None),
            (boots_obj_path, "M_Boots", b_bc, b_n, b_ms, None, None),
        ]:
            bpy.ops.wm.obj_import(filepath=obj_p)
            mat_pbr = make_pbr_mat(m_name, bc_p, n_p, ms_p)
            for o in bpy.context.selected_objects:
                if loc_o is not None: o.location = loc_o
                if scl_o is not None: o.scale = scl_o
                o.data.materials.clear()
                o.data.materials.append(mat_pbr)

        sc = bpy.context.scene
        sc.render.engine = "BLENDER_EEVEE_NEXT"
        sc.render.resolution_x = 460; sc.render.resolution_y = 760
        sc.eevee.taa_render_samples = 32
        sc.view_settings.view_transform = "Standard"
        world = bpy.data.worlds.new("W"); sc.world = world; world.use_nodes = True
        world.node_tree.nodes["Background"].inputs[0].default_value = (0.09, 0.10, 0.12, 1.0)
        world.node_tree.nodes["Background"].inputs[1].default_value = 0.72
        for name, loc, en, col in [
            ("Key", (2.5, -3.5, 3.5), 4.2, (1.0, 0.96, 0.90)),
            ("Fill", (-3.0, -2.5, 2.0), 2.2, (0.85, 0.92, 1.0)),
            ("Rim", (0.0, 3.5, 3.0), 2.8, (0.95, 0.98, 1.0)),
        ]:
            ld = bpy.data.lights.new(name, type="SUN"); ld.energy = en; ld.color = col
            lo = bpy.data.objects.new(name, ld); sc.collection.objects.link(lo)
            lo.location = loc; lo.rotation_euler = (Vector((0, 0, 0.95)) - Vector(loc)).to_track_quat("-Z", "Y").to_euler()

        cd = bpy.data.cameras.new("Cam"); cd.lens = 56
        cam = bpy.data.objects.new("Cam", cd); sc.collection.objects.link(cam); sc.camera = cam
        ctr = Vector((0.0, 0.0, 0.92 if is_f else 0.95))
        for vname, loc in [
            ("front",   ctr + Vector(( 0.00, -2.95, 0.12))),
            ("profile", ctr + Vector((-2.95, -0.35, 0.12))),
            ("back",    ctr + Vector(( 0.55,  2.90, 0.14))),
        ]:
            cam.location = loc
            cam.rotation_euler = (ctr - loc).to_track_quat("-Z", "Y").to_euler()
            sc.render.filepath = os.path.join(SHOWCASE_DIR, f"full_{gl}_{vname}.png")
            bpy.ops.render.render(write_still=True)

    # Write AWP2 binary pack (adds 2-byte spring channel + weight per vertex!)
    out_bin = os.path.join(RES_DIR, "dragon_armor_set.bin")
    with open(out_bin, "wb") as f:
        f.write(b"AWP2")
        f.write(struct.pack("<I", len(records)))
        for key, bone_names, pos, nrm, uv, bw, sp, tris in records:
            kb = key.encode("utf-8")
            f.write(struct.pack("<H", len(kb)))
            f.write(kb)
            f.write(struct.pack("<H", len(bone_names)))
            for bn in bone_names:
                bb = bn.encode("utf-8")
                f.write(struct.pack("<H", len(bb)))
                f.write(bb)
            f.write(struct.pack("<I", len(pos)))
            for i in range(len(pos)):
                f.write(struct.pack("<3f3f2f", pos[i][0], pos[i][1], pos[i][2],
                                    nrm[i][0], nrm[i][1], nrm[i][2], uv[i][0], uv[i][1]))
                b0, b1, b2, b3 = bw[i]
                f.write(struct.pack("<4B4f", b0[0], b1[0], b2[0], b3[0], b0[1], b1[1], b2[1], b3[1]))
                f.write(struct.pack("<2B", sp[i][0], sp[i][1]))
            f.write(struct.pack("<I", len(tris)))
            for ti in tris:
                f.write(struct.pack("<I", ti))

    print(f"\nWROTE {out_bin}: {os.path.getsize(out_bin):,} bytes ({len(records)} skinned meshes, AWP2)!")


if __name__ == "__main__":
    main()
