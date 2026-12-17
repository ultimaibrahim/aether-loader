#!/usr/bin/env python3
"""
Master Baker & Packer for the Complete 4-Piece AAA Faceted Amber Armor Set
(AmberHelmet v23, AmberArmor v9.4, AmberPants + Tassets + Kneecaps, AmberBoots v17)
for BOTH GirlPlayer (F) & ManPlayer (M) in Aether.Mods.Wardrobe!

Outputs:
  - Resources/amber_armor_set.bin (GZip-compressed AWP2 skinned mesh pack: 10 meshes F/M: Hat, Torso, Legs, Belt, Boots)
  - Resources/amber_{helm|armor|pants|boots}_{f|m}_bc.jpg (1024x1024 Albedo x Contact AO, JPEG q=92)
  - Resources/amber_{helm|armor|pants|boots}_{f|m}_n.png  (512x512 Tangent Normal)
  - Resources/amber_{helm|armor|pants|boots}_{f|m}_ms.png (512x512 Unity Metallic<=0.28 + Smoothness)
  - Full 4-Piece Baked PBR Showcase renders in <artifact>/scratch/amber_v1_qa/
"""
import os
import sys
import gzip
import json
import math
import struct
import bpy
import bmesh
from mathutils import Vector
from mathutils.kdtree import KDTree

ARTIFACT_DIR = "/home/ultimaibrahim/.gemini/antigravity/brain/c37318f8-5588-46fd-95af-f973a9939713"
RIG_DIR = "/home/ultimaibrahim/.gemini/antigravity/brain/03d840b8-b0d5-4720-88c8-d33e7d64d600/scratch/game_models"
SHOWCASE_DIR = os.path.join(ARTIFACT_DIR, "scratch", "amber_v1_qa")
SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
AMBER_LIB_DIR = os.path.join(SCRIPT_DIR, "amber")
RES_DIR = os.path.normpath(os.path.join(SCRIPT_DIR, "..", "Resources"))
os.makedirs(RES_DIR, exist_ok=True)
os.makedirs(SHOWCASE_DIR, exist_ok=True)

sys.path.insert(0, AMBER_LIB_DIR)
import build_amber_helmet as bah
import build_amber_armor as baa
import build_amber_pants as bap
import build_amber_boots as bab


def clear_scene():
    bpy.ops.wm.read_factory_settings(use_empty=True)


def leaf_bone_name(path: str) -> str:
    return path.rsplit("/", 1)[-1]


def build_ref_kdtree_multi(rig_data, mesh_substrs, sidelocked=False):
    """Combine one or more rig meshes into a unified KDTree (optionally side-locked X<=0 / X>=0)."""
    targets = []
    for sub in mesh_substrs:
        for m in rig_data["meshes"]:
            if sub in m["name"] and "Belt" not in m["name"] and "Bracer" not in m["name"] and "Pauldron" not in m["name"]:
                targets.append(m)
                break
    if not targets:
        raise RuntimeError(f"Reference meshes {mesh_substrs} not found")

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

    kd_all = KDTree(len(verts))
    for i, co in enumerate(verts):
        kd_all.insert(co, i)
    kd_all.balance()

    if not sidelocked:
        return kd_all, None, bones, v_weights

    left_pts = [(i, co) for i, co in enumerate(verts) if co.x <= 0.004]
    right_pts = [(i, co) for i, co in enumerate(verts) if co.x >= -0.004]
    kd_left = KDTree(len(left_pts))
    kd_right = KDTree(len(right_pts))
    for i, co in left_pts:
        kd_left.insert(co, i)
    for i, co in right_pts:
        kd_right.insert(co, i)
    kd_left.balance()
    kd_right.balance()
    return kd_all, (kd_left, kd_right), bones, v_weights


def bake_unified_pbr(ob, prefix, bc_size=1024, aux_size=512, samples=16, ao_strength=0.48, max_metallic=0.28):
    """
    AAA Unified PBR Baker for Block Story's no-IBL Unity Standard shader:
      - Smart UV Project -> `FinalUV` (NEVER apply TRIANGULATE modifier after Smart UV in Blender 4.5!)
      - Bakes BaseColor (Emit) x Contact AO -> {prefix}_bc.jpg (JPEG q=92)
      - Bakes Tangent Normal (OpenGL Y+) -> {prefix}_n.png
      - Bakes Metallic (scaled <= 0.28 for no-IBL readability!) + Smoothness (1-Roughness) -> {prefix}_ms.png
    """
    for mod in list(ob.modifiers):
        ob.modifiers.remove(mod)

    bpy.ops.object.select_all(action="DESELECT")
    ob.select_set(True)
    bpy.context.view_layer.objects.active = ob
    if "FinalUV" in ob.data.uv_layers:
        final_uv = ob.data.uv_layers["FinalUV"]
    else:
        final_uv = ob.data.uv_layers.new(name="FinalUV")
    ob.data.uv_layers.active = final_uv
    bpy.ops.object.mode_set(mode="EDIT")
    bpy.ops.mesh.select_all(action="SELECT")
    bpy.ops.uv.smart_project(angle_limit=math.radians(72), island_margin=0.003)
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
            tex = nt.nodes.new("ShaderNodeTexImage")
            tex.image = img
            uv_b = nt.nodes.new("ShaderNodeUVMap")
            uv_b.uv_map = "FinalUV"
            nt.links.new(uv_b.outputs["UV"], tex.inputs["Vector"])
            for n in nt.nodes:
                n.select = False
            tex.select = True
            nt.nodes.active = tex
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

    # Multiply Contact AO into BaseColor (keep warm amber luminous!)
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

    bc_path = os.path.join(RES_DIR, f"{prefix}_bc.jpg")
    n_path  = os.path.join(RES_DIR, f"{prefix}_n.png")
    ms_path = os.path.join(RES_DIR, f"{prefix}_ms.png")

    sc.render.image_settings.file_format = "JPEG"
    sc.render.image_settings.quality = 92
    img_bc.filepath_raw = bc_path
    img_bc.file_format = "JPEG"
    img_bc.save_render(bc_path) if False else img_bc.save()

    img_n.filepath_raw  = n_path;  img_n.file_format = "PNG"; img_n.save()

    # Pack Unity Standard _MetallicGlossMap (R=G=B=Metallic capped <= 0.28 for no-IBL, A=Smoothness=1-Roughness)
    m_px = list(img_m.pixels)
    r_px = list(img_r.pixels)
    img_ms = bpy.data.images.new(f"{prefix}_ms", width=aux_size, height=aux_size, alpha=True)
    img_ms.colorspace_settings.name = "Non-Color"
    ms_px = [0.0] * len(m_px)
    for i in range(0, len(m_px), 4):
        met = min(max_metallic, m_px[i] * (max_metallic / 0.88))
        smooth = max(0.0, min(1.0, (1.0 - r_px[i]) * 0.94))
        ms_px[i] = met
        ms_px[i + 1] = met
        ms_px[i + 2] = met
        ms_px[i + 3] = smooth
    img_ms.pixels = ms_px
    img_ms.filepath_raw = ms_path; img_ms.file_format = "PNG"; img_ms.save()

    for uv in list(ob.data.uv_layers):
        if uv.name != "FinalUV":
            ob.data.uv_layers.remove(uv)
    ob.data.uv_layers["FinalUV"].active = True
    ob.data.uv_layers["FinalUV"].active_render = True
    ob.data.update()
    print(f"  Baked unified PBR: {prefix} (BC={bc_size} JPEG, N/MS={aux_size} PNG)")
    return bc_path, n_path, ms_path


def join_objects(objs, name):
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
    bpy.ops.object.select_all(action="DESELECT")
    for o in objs:
        o.select_set(True)
    bpy.context.view_layer.objects.active = objs[0]
    bpy.ops.object.join()
    res = bpy.context.view_layer.objects.active
    res.name = name
    res.data.validate(verbose=False)
    return res


def extract_skinned_record(
    key, ob, kd, bones, v_weights,
    rigid_bone_name=None, uv_name="FinalUV", side_kds=None,
    crotch_smooth=False, full_arm_torso_cfg=None, tasset_cfg=None,
):
    """
    Extract indexed triangulated mesh in exact Block Story Unity space (v * 0.01) with 65-bone weights:
      - full_arm_torso_cfg: central cuirass/gorget blocks arm-bone bleed; pauldron zone blends clavicle<->upperarm;
        elbow/forearm/wrist/5-finger gauntlets skin 1:1 from real `*_Ranger_Arms` KDTree!
      - crotch_smooth: AAA asymmetric glute gradient + Pelvic Saddle U-gusset (0 splits/spikes).
      - tasset_cfg: belt 100% rigid pelvis, tasset skirts smooth pelvis->thigh blend + SPRING_HEM!
    """
    src_rigid_bone = {}
    src_spring = {}
    vg_by_idx = {vg.index: vg.name for vg in ob.vertex_groups}
    bone_idx_map = {bn.lower(): bi for bi, bn in enumerate(bones)} if bones else {}

    def find_bone(*cands):
        for c in cands:
            cl = c.lower()
            if cl in bone_idx_map:
                return bone_idx_map[cl]
            for bn_l, bi in bone_idx_map.items():
                if cl in bn_l:
                    return bi
        return None

    pelvis_idx = find_bone("pelvis")
    spine3_idx = find_bone("spine_03", "spine_02", "spine")
    clav_l = find_bone("clavicle_l")
    clav_r = find_bone("clavicle_r")
    uarm_l = find_bone("upperarm_l")
    uarm_r = find_bone("upperarm_r")
    thigh_l = find_bone("thigh_l")
    thigh_r = find_bone("thigh_r")

    arm_bone_set = set()
    if bones:
        for bi, bn in enumerate(bones):
            bnl = bn.lower()
            if any(k in bnl for k in ("upperarm", "lowerarm", "hand", "clavicle", "thumb", "index", "middle", "ring", "pinky")):
                arm_bone_set.add(bi)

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

    def smooth_knn_weights(kd_tree, co, k=6, pelvis_blend=0.0, block_bones=None):
        acc = {}
        for _, idx_r, dist in kd_tree.find_n(co, k):
            w_inv = 1.0 / ((dist + 0.012) ** 2)
            for bi, bw_v in v_weights[idx_r]:
                if bw_v > 1e-5:
                    if block_bones and bi in block_bones:
                        continue
                    acc[bi] = acc.get(bi, 0.0) + bw_v * w_inv
        tot = sum(acc.values())
        if tot <= 1e-8:
            fallback_b = spine3_idx if (block_bones and spine3_idx is not None) else 0
            acc = {fallback_b: 1.0}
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

    def _ss(a, b, val):
        t = max(0.0, min(1.0, (val - a) / max(1e-6, b - a)))
        return t * t * (3.0 - 2.0 * t)

    def _norm_top4(acc, fallback_bi=0):
        top4 = sorted(acc.items(), key=lambda kv: -kv[1])[:4]
        s4 = sum(w for _, w in top4)
        out4 = [(bi, w / s4) for bi, w in top4] if s4 > 1e-8 else [(fallback_bi, 1.0)]
        while len(out4) < 4:
            out4.append((0, 0.0))
        return out4

    def blend_sidelocked_knn(co):
        if abs(co.x) < 0.030 and co.z > 0.815:
            s_lr = _ss(-0.030, 0.030, co.x)
            bw_l = smooth_knn_weights(side_kds[0], co, k=6, pelvis_blend=0.0)
            bw_r = smooth_knn_weights(side_kds[1], co, k=6, pelvis_blend=0.0)
            acc = {}
            for bi, w in bw_l:
                if w > 1e-5:
                    acc[bi] = acc.get(bi, 0.0) + w * (1.0 - s_lr)
            for bi, w in bw_r:
                if w > 1e-5:
                    acc[bi] = acc.get(bi, 0.0) + w * s_lr
            return _norm_top4(acc, pelvis_idx if pelvis_idx is not None else 0)
        kd_use = side_kds[0] if co.x < 0.0 else side_kds[1]
        return smooth_knn_weights(kd_use, co, k=6, pelvis_blend=0.0)

    def apply_aaa_glute_gradient(co, base_bw):
        if not crotch_smooth or pelvis_idx is None or thigh_l is None or thigh_r is None:
            return base_bw
        if co.z < 0.830 or co.z > 1.065 or co.y <= 0.015:
            return base_bw
        back_fac = _ss(0.015, 0.080, co.y) * (1.0 - _ss(1.025, 1.065, co.z))
        if back_fac <= 1e-4:
            return base_bw
        w_pel_back = _ss(0.835, 1.035, co.z) ** 0.85
        w_med = math.exp(-((abs(co.x) / 0.052) ** 2))
        w_pel_target = min(0.95, w_pel_back + 0.30 * w_med * _ss(0.860, 0.960, co.z))
        w_th_target = 1.0 - w_pel_target
        s_lr = _ss(-0.030, 0.030, co.x)
        acc = {}
        for bi, bw_v in base_bw:
            if bw_v > 1e-5:
                acc[bi] = acc.get(bi, 0.0) + bw_v * (1.0 - back_fac)
        acc[pelvis_idx] = acc.get(pelvis_idx, 0.0) + w_pel_target * back_fac
        if w_th_target > 1e-5:
            if (1.0 - s_lr) > 1e-4:
                acc[thigh_l] = acc.get(thigh_l, 0.0) + w_th_target * (1.0 - s_lr) * back_fac
            if s_lr > 1e-4:
                acc[thigh_r] = acc.get(thigh_r, 0.0) + w_th_target * s_lr * back_fac
        if abs(co.x) >= 0.030:
            th_b = thigh_l if co.x < 0.0 else thigh_r
            other_th = thigh_r if co.x < 0.0 else thigh_l
            if other_th in acc:
                acc[th_b] = acc.get(th_b, 0.0) + acc.pop(other_th)
        return _norm_top4(acc, pelvis_idx)

    def apply_pelvic_saddle_weights(co, cur_bw):
        if not crotch_smooth or pelvis_idx is None or thigh_l is None or thigh_r is None:
            return cur_bw
        if abs(co.x) >= 0.052 or co.z <= 0.835 or co.z >= 0.945:
            return cur_bw
        tx = _ss(0.052, 0.000, abs(co.x))
        tz = _ss(0.835, 0.865, co.z) * (1.0 - _ss(0.915, 0.945, co.z))
        saddle_w = tx * tz
        if saddle_w <= 1e-4:
            return cur_bw
        w_pel_min = 0.78 * saddle_w
        s_lr = _ss(-0.030, 0.030, co.x)
        acc = {}
        for bi, w in cur_bw:
            if w > 1e-5:
                acc[bi] = acc.get(bi, 0.0) + w
        cur_pel = acc.get(pelvis_idx, 0.0)
        if cur_pel < w_pel_min:
            scale_other = (1.0 - w_pel_min) / max(1e-6, 1.0 - cur_pel)
            for bi in list(acc.keys()):
                if bi != pelvis_idx:
                    acc[bi] *= scale_other
            acc[pelvis_idx] = w_pel_min
        if abs(co.x) < 0.015:
            th_tot = acc.pop(thigh_l, 0.0) + acc.pop(thigh_r, 0.0)
            if th_tot > 1e-5:
                acc[thigh_l] = th_tot * (1.0 - s_lr)
                acc[thigh_r] = th_tot * s_lr
        return _norm_top4(acc, pelvis_idx)

    def compute_full_arm_torso_bw(co):
        shx = full_arm_torso_cfg["shldr_x"]
        bz = full_arm_torso_cfg["bicep_z"]
        x_el = full_arm_torso_cfg["x_elbow"]
        ax = abs(co.x)

        # 1. Elbow + Forearm + Wrist + 5-Finger Gauntlets -> 1:1 from real Body+Arms KDTree!
        if ax >= (x_el - 0.065):
            return smooth_knn_weights(kd, co, k=6, pelvis_blend=0.0)

        # 2. Pauldron + Upper-Arm Shoulder zone -> clean clavicle <-> upperarm rigid-plate blend!
        if ax >= (shx - 0.016) and co.z >= (bz - 0.078):
            is_pos_x = co.x >= 0.0
            u_b = uarm_r if (full_arm_torso_cfg.get("pos_x_is_right", False) == is_pos_x) else uarm_l
            c_b = clav_r if (full_arm_torso_cfg.get("pos_x_is_right", False) == is_pos_x) else clav_l
            if u_b is not None and c_b is not None:
                t_out = _ss(shx - 0.016, shx + 0.060, ax)
                w_u = 0.45 + 0.55 * t_out
                w_c = 1.0 - w_u
                if w_c < 0.02:
                    return [(u_b, 1.0), (0, 0.0), (0, 0.0), (0, 0.0)]
                return [(u_b, w_u), (c_b, w_c), (0, 0.0), (0, 0.0)]

        # 3. Central Cuirass + Flared Gorget + Lower Plastron -> ZERO arm-bone bleed!
        return smooth_knn_weights(kd, co, k=6, pelvis_blend=0.0, block_bones=arm_bone_set)

    def compute_tasset_bw(co):
        z_belt_bot = tasset_cfg["z_belt_bot"]
        z_skirt_bot = tasset_cfg["z_skirt_bot"]
        if pelvis_idx is None:
            return smooth_knn_weights(kd, co, k=6)
        if co.z >= z_belt_bot:
            return [(pelvis_idx, 1.0), (0, 0.0), (0, 0.0), (0, 0.0)]
        t_down = max(0.0, min(1.0, (z_belt_bot - co.z) / max(0.05, z_belt_bot - z_skirt_bot)))
        is_pos_x = co.x >= 0.0
        th_b = thigh_r if (tasset_cfg.get("pos_x_is_right", False) == is_pos_x) else thigh_l
        if th_b is not None and abs(co.x) > 0.025:
            w_th = 0.42 * (t_down ** 1.25)
            return [(pelvis_idx, 1.0 - w_th), (th_b, w_th), (0, 0.0), (0, 0.0)]
        return [(pelvis_idx, 1.0), (0, 0.0), (0, 0.0), (0, 0.0)]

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

    uv_layer = tmp_me.uv_layers[uv_name].data if (uv_name and uv_name in tmp_me.uv_layers) else (
        tmp_me.uv_layers.active.data if tmp_me.uv_layers.active else None
    )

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
                elif full_arm_torso_cfg is not None:
                    out_bw.append(compute_full_arm_torso_bw(v.co))
                elif tasset_cfg is not None:
                    out_bw.append(compute_tasset_bw(v.co))
                elif side_kds is not None:
                    bw_leg = blend_sidelocked_knn(v.co)
                    bw_leg = apply_aaa_glute_gradient(v.co, bw_leg)
                    bw_leg = apply_pelvic_saddle_weights(v.co, bw_leg)
                    out_bw.append(bw_leg)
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


def detect_pos_x_is_right(rig_data):
    for m in rig_data["meshes"]:
        if "Arms" in m["name"]:
            bones = [leaf_bone_name(b).lower() for b in m["bones"]]
            for i, v in enumerate(m["verts"]):
                if v[0] * 100.0 > 0.25:
                    b0 = bones[int(m["indices"][i][0])]
                    if "_r" in b0:
                        return True
                    if "_l" in b0:
                        return False
    return False


def main():
    records = []

    for g, rig_id, tag, rig_file in [
        ("F", "girl", "Girl", "GirlPlayer_rig.json"),
        ("M", "man",  "Man",  "ManPlayer_rig.json"),
    ]:
        print(f"\n================ BAKING FULL AMBER SET FOR {tag.upper()} ({g}) ================")
        rig = json.load(open(os.path.join(RIG_DIR, rig_file)))
        pos_x_is_right = detect_pos_x_is_right(rig)
        print(f"  Rig handedness: +X is {'RIGHT (_r)' if pos_x_is_right else 'LEFT (_l)'}")

        kd_body_arms, _, bones_body_arms, w_body_arms = build_ref_kdtree_multi(rig, ("Body", "Arms"), sidelocked=False)
        kd_legs, side_kds_legs, bones_legs, w_legs = build_ref_kdtree_multi(rig, ("Legs",), sidelocked=True)
        kd_feet, side_kds_feet, bones_feet, w_feet = build_ref_kdtree_multi(rig, ("Feet", "Legs"), sidelocked=True)
        gl = g.lower()

        # 1. AMBER HELMET v23 (RIGID Head!)
        clear_scene()
        ob_helm = bah.build_amber_helmet(rig_id=rig_id, offset_x=0.0, bake_mode=True)
        bake_unified_pbr(ob_helm, f"amber_helm_{gl}", bc_size=1024, aux_size=512, samples=16, ao_strength=0.46)
        records.append(extract_skinned_record(f"{g}:Hat", ob_helm, None, None, None, rigid_bone_name="Head", uv_name="FinalUV"))

        # 2. AMBER ARMOR v9.4 (Watertight Undersuit + Cuirass + Flared Gorget + Full Armored Arms & 5-Finger Gauntlets!)
        clear_scene()
        ob_armor = baa.build_amber_armor(rig_id=rig_id, offset_x=0.0, bake_mode=True)
        bake_unified_pbr(ob_armor, f"amber_armor_{gl}", bc_size=1024, aux_size=512, samples=16, ao_strength=0.48)
        cfg_a = baa.RIG_ARMOR_CFG[rig_id]
        ac_a = baa.ARM_CFG[rig_id]
        fa_cfg = {
            "shldr_x": cfg_a["shldr_x"],
            "bicep_z": cfg_a["bicep_z"],
            "x_elbow": ac_a["x_elbow"],
            "pos_x_is_right": pos_x_is_right,
        }
        records.append(extract_skinned_record(
            f"{g}:Torso", ob_armor, kd_body_arms, bones_body_arms, w_body_arms,
            uv_name="FinalUV", full_arm_torso_cfg=fa_cfg,
        ))

        # 3. AMBER PANTS + TASSETS + KNEECAPS (Shared unified PBR texture, split into Legs [+Kneecaps] + Belt [Tassets]!)
        clear_scene()
        ob_pants, ob_tassets, ob_knees = bap.build_amber_pants(rig_id=rig_id, offset_x=0.0, bake_mode=True)
        vg_tas = ob_tassets.vertex_groups.new(name="TASSET_SPLIT")
        vg_tas.add(list(range(len(ob_tassets.data.vertices))), 1.0, "REPLACE")
        zs_t = [v.co.z for v in ob_tassets.data.vertices]
        z_t_min, z_t_max = min(zs_t), max(zs_t)
        z_belt_bot = z_t_max - 0.045
        if "SPRING_HEM" not in ob_tassets.vertex_groups:
            vg_tsp = ob_tassets.vertex_groups.new(name="SPRING_HEM")
            for vi, v in enumerate(ob_tassets.data.vertices):
                if v.co.z < z_belt_bot:
                    w_sp = max(0.0, min(1.0, (z_belt_bot - v.co.z) / max(0.05, z_belt_bot - z_t_min))) ** 1.5
                    if w_sp > 0.02:
                        vg_tsp.add([vi], w_sp * 0.55, "REPLACE")

        ob_pants_all = join_objects([ob_pants, ob_knees, ob_tassets], f"AmberPantsAll_{tag}")
        bake_unified_pbr(ob_pants_all, f"amber_pants_{gl}", bc_size=1024, aux_size=512, samples=16, ao_strength=0.44)

        bpy.ops.object.select_all(action="DESELECT")
        ob_pants_all.select_set(True)
        bpy.context.view_layer.objects.active = ob_pants_all
        bpy.ops.object.mode_set(mode="EDIT")
        bpy.ops.mesh.select_all(action="DESELECT")
        ob_pants_all.vertex_groups.active_index = ob_pants_all.vertex_groups.find("TASSET_SPLIT")
        bpy.ops.object.vertex_group_select()
        bpy.ops.mesh.separate(type="SELECTED")
        bpy.ops.object.mode_set(mode="OBJECT")
        ob_tassets_sep = [o for o in bpy.context.selected_objects if o != ob_pants_all][0]
        ob_tassets_sep.name = f"AmberTassets_{tag}"

        records.append(extract_skinned_record(
            f"{g}:Legs", ob_pants_all, kd_legs, bones_legs, w_legs,
            uv_name="FinalUV", side_kds=side_kds_legs, crotch_smooth=True,
        ))
        records.append(extract_skinned_record(
            f"{g}:Belt", ob_tassets_sep, kd_legs, bones_legs, w_legs,
            uv_name="FinalUV",
            tasset_cfg={"z_belt_bot": z_belt_bot, "z_skirt_bot": z_t_min, "pos_x_is_right": pos_x_is_right},
        ))

        # 4. AMBER BOOTS v17
        clear_scene()
        ob_boots = bab.build_amber_boots(rig_id=rig_id, offset_x=0.0, bake_mode=True)
        bake_unified_pbr(ob_boots, f"amber_boots_{gl}", bc_size=1024, aux_size=512, samples=16, ao_strength=0.50)
        records.append(extract_skinned_record(
            f"{g}:Boots", ob_boots, kd_feet, bones_feet, w_feet,
            uv_name="FinalUV", side_kds=side_kds_feet,
        ))

    # Write GZip-compressed AWP2 binary pack (transparently decompressed by AmberArmorController)
    out_bin = os.path.join(RES_DIR, "amber_armor_set.bin")
    with gzip.open(out_bin, "wb", compresslevel=9) as f:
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
