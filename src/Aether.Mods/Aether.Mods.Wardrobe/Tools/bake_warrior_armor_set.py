#!/usr/bin/env python3
"""
Master Baker & Packer for the Complete 4-Piece AAA Forged Gothic Warrior Armor Set
(Warrior Helmet v2, Warrior Armor v10c, Warrior Pants + Tassets v2, Warrior Boots v4)
for BOTH GirlPlayer (F) & ManPlayer (M) in Aether.Mods.Wardrobe!

Outputs:
  - Resources/warrior_armor_set.bin (AWP2 skinned mesh pack: Positions, Normals, UVs, 65-bone weights, spring channels, uint32 tris)
  - Resources/warrior_{helm|armor|pants|boots}_{f|m}_bc.png (1024x1024 Albedo x Contact AO)
  - Resources/warrior_{helm|armor|pants|boots}_{f|m}_n.png  (512x512 Tangent Normal)
  - Resources/warrior_{helm|armor|pants|boots}_{f|m}_ms.png (512x512 Unity Metallic<=0.28 + Smoothness)
  - Full 4-Piece Baked PBR Showcase renders in <artifact>/scratch/warrior_v1_qa/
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

ARTIFACT_DIR = "/home/ultimaibrahim/.gemini/antigravity/brain/097a4821-96e2-4128-a66e-46e06dac470d"
RIG_DIR = "/home/ultimaibrahim/.gemini/antigravity/brain/03d840b8-b0d5-4720-88c8-d33e7d64d600/scratch/game_models"
SHOWCASE_DIR = os.path.join(ARTIFACT_DIR, "scratch", "warrior_v1_qa")
SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
WARRIOR_LIB_DIR = os.path.join(SCRIPT_DIR, "warrior")
RES_DIR = os.path.normpath(os.path.join(SCRIPT_DIR, "..", "Resources"))
os.makedirs(RES_DIR, exist_ok=True)
os.makedirs(SHOWCASE_DIR, exist_ok=True)

sys.path.insert(0, WARRIOR_LIB_DIR)
import build_warrior_helmet as bwh
import build_warrior_armor as bwa
import build_warrior_pants as bwp
import build_warrior_boots as bwb


def clear_scene():
    bpy.ops.wm.read_factory_settings(use_empty=True)


def leaf_bone_name(path: str) -> str:
    return path.rsplit("/", 1)[-1]


def spawn_rig_mesh_for_bvh(rig_data, mesh_substr, obj_name):
    """Spawn a real rig mesh (e.g., Arms) in Z-up meter space so BVHTree raycasts work identically headless."""
    for m in rig_data["meshes"]:
        if mesh_substr in m["name"] and "Belt" not in m["name"] and "Bracer" not in m["name"] and "Pauldron" not in m["name"]:
            verts = [(v[0] * 100.0, v[1] * 100.0, v[2] * 100.0) for v in m["verts"]]
            tris = m["tris"]
            faces = [tuple(t) for t in tris] if (tris and isinstance(tris[0], (list, tuple))) else [
                (tris[i], tris[i + 1], tris[i + 2]) for i in range(0, len(tris) - 2, 3)
            ]
            me = bpy.data.meshes.new(obj_name)
            me.from_pydata(verts, [], faces)
            me.update()
            ob = bpy.data.objects.new(obj_name, me)
            bpy.context.scene.collection.objects.link(ob)
            return ob
    return None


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


def bake_unified_pbr(ob, prefix, bc_size=1024, aux_size=512, samples=16, ao_strength=0.60, max_metallic=0.28):
    """
    AAA Unified PBR Baker for Block Story's no-IBL Unity Standard shader:
      - Smart UV Project -> `FinalUV` (NEVER apply TRIANGULATE modifier after Smart UV in Blender 4.5!)
      - Bakes BaseColor (Emit) x Contact AO -> {prefix}_bc.png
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

    # Multiply Contact AO into BaseColor + subtle lift for no-IBL readability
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

    # Pack Unity Standard _MetallicGlossMap (R=G=B=Metallic capped <= 0.28 for no-IBL, A=Smoothness=1-Roughness)
    m_px = list(img_m.pixels)
    r_px = list(img_r.pixels)
    img_ms = bpy.data.images.new(f"{prefix}_ms", width=aux_size, height=aux_size, alpha=True)
    img_ms.colorspace_settings.name = "Non-Color"
    ms_px = [0.0] * len(m_px)
    for i in range(0, len(m_px), 4):
        met = min(max_metallic, m_px[i] * (max_metallic / 0.88))
        smooth = max(0.0, min(1.0, (1.0 - r_px[i]) * 0.92))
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
    print(f"  Baked unified PBR: {prefix} (BC={bc_size}, N/MS={aux_size})")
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
    crotch_smooth=False, torso_pauldron_cfg=None, tasset_cfg=None,
):
    """
    Extract indexed triangulated mesh in exact Block Story Unity space (v * 0.01) with 65-bone weights
    incorporating all QA_Poses skinning findings:
      - torso_pauldron_cfg: locks central breastplate to spine_03 (ZERO upperarm bleed!), and gives pauldrons
        + arm lames + bicep strap clean clavicle/upperarm rigid-plate blending!
      - crotch_smooth: blends crotch bridge (|x| < 0.068, z > 0.68) smoothly to pelvis so 114° splits have ZERO spikes!
      - tasset_cfg: belt 100% rigid pelvis, tasset skirts smooth pelvis->thigh blend + subtle SPRING_HEM!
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

    # Identify all upperarm/arm bone indices to block them from bleeding into rigid cuirass torso
    arm_bone_set = set()
    if bones:
        for bi, bn in enumerate(bones):
            bnl = bn.lower()
            if any(k in bnl for k in ("upperarm", "lowerarm", "hand", "clavicle")):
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
        """
        Eliminates binary `co.x < 0.0` floating-point flipping across x=0!
        For |x| < 0.030 and z > 0.815, smoothly blends Left & Right KDTrees via s_lr = ss(-0.030, +0.030, x)
        so x=0 ALWAYS gets exact 50/50 thigh_l == thigh_r symmetry!
        """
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
        """
        NieR / Genshin / Stellar Blade asymmetric antero-posterior hip/glute skinning:
        Overrides vanilla Legs' broken 85%-thigh glute weights on the BACK (y > 0.015, z in 0.83..1.06)
        with a smooth Pelvis-to-Thigh gradient AND continuous L/R blend across |x| < 0.030!
        """
        if not crotch_smooth or pelvis_idx is None or thigh_l is None or thigh_r is None:
            return base_bw
        if co.z < 0.830 or co.z > 1.065 or co.y <= 0.015:
            return base_bw

        back_fac = _ss(0.015, 0.080, co.y) * (1.0 - _ss(1.025, 1.065, co.z))
        if back_fac <= 1e-4:
            return base_bw

        # Vertical pelvis gradient on back: z=0.84 -> 8%, z=0.944 (hip pivot) -> 52%, z=1.02 -> 86%
        w_pel_back = _ss(0.835, 1.035, co.z) ** 0.85
        # Medial sacral reinforcement (smooth C-infinity Gaussian, ZERO hard seam step at |x|=0.015!)
        w_med = math.exp(-((abs(co.x) / 0.052) ** 2))
        w_pel_target = min(0.95, w_pel_back + 0.30 * w_med * _ss(0.860, 0.960, co.z))
        w_th_target = 1.0 - w_pel_target

        # Continuous L/R split in |x| < 0.030 (ZERO binary flip on x = +-0.000000!)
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

        # Enforce zero cross-thigh contamination outside the smooth midline zone (|x| >= 0.030)
        if abs(co.x) >= 0.030:
            th_b = thigh_l if co.x < 0.0 else thigh_r
            other_th = thigh_r if co.x < 0.0 else thigh_l
            if other_th in acc:
                acc[th_b] = acc.get(th_b, 0.0) + acc.pop(other_th)

        return _norm_top4(acc, pelvis_idx)

    def apply_pelvic_saddle_weights(co, cur_bw):
        """
        FINAL PASS (runs AFTER apply_aaa_glute_gradient so it is NEVER overwritten!):
        Anchors the anatomical U-gusset saddle (|x| < 0.052, z in 0.835..0.945) symmetrically to pelvis
        (78% pelvis / 11% thigh_l / 11% thigh_r at x=0) so wide jump/squat abduction NEVER tears a flat membrane!
        Leaves inner thigh (z < 0.835 or |x| >= 0.052) 100% untouched!
        """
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
        # Guarantee symmetric L/R thigh split right at midline (|x| < 0.015)
        if abs(co.x) < 0.015:
            th_tot = acc.pop(thigh_l, 0.0) + acc.pop(thigh_r, 0.0)
            if th_tot > 1e-5:
                acc[thigh_l] = th_tot * (1.0 - s_lr)
                acc[thigh_r] = th_tot * s_lr
        return _norm_top4(acc, pelvis_idx)

    def compute_torso_pauldron_bw(co):
        shx = torso_pauldron_cfg["shldr_x"]
        bz = torso_pauldron_cfg["bicep_z"]
        ax = abs(co.x)
        # Pauldrons + arm lames + bicep strap live outside shoulder line (and above armpit)
        if ax >= (shx - 0.018) and co.z >= (bz - 0.075):
            # In Block Story Unity/Blender Z-up space: +X is character's LEFT (`_l`), -X is character's RIGHT (`_r`)
            # Verify via bone orientation: check actual side from kd_tree nearest upperarm!
            is_pos_x = co.x >= 0.0
            u_b = uarm_l if is_pos_x else uarm_r
            c_b = clav_l if is_pos_x else clav_r
            if torso_pauldron_cfg.get("pos_x_is_right", False):
                u_b = uarm_r if is_pos_x else uarm_l
                c_b = clav_r if is_pos_x else clav_l
            if u_b is not None and c_b is not None:
                # Smooth rigid-plate transition: inner Tier 1 edge blends 55% clavicle / 45% upperarm;
                # outer Tier 2/3, arm lames & bicep strap follow upperarm 92-100%!
                t_out = max(0.0, min(1.0, (ax - (shx - 0.018)) / 0.075))
                t_out = t_out * t_out * (3.0 - 2.0 * t_out)
                w_u = 0.48 + 0.52 * t_out
                w_c = 1.0 - w_u
                if w_c < 0.02:
                    return [(u_b, 1.0), (0, 0.0), (0, 0.0), (0, 0.0)]
                return [(u_b, w_u), (c_b, w_c), (0, 0.0), (0, 0.0)]
        # Central cuirass & gorget collar: ZERO arm-bone bleed!
        return smooth_knn_weights(kd, co, k=6, pelvis_blend=0.0, block_bones=arm_bone_set)

    def compute_tasset_bw(co):
        z_belt_bot = tasset_cfg["z_belt_bot"]
        z_skirt_bot = tasset_cfg["z_skirt_bot"]
        if pelvis_idx is None:
            return smooth_knn_weights(kd, co, k=6)
        if co.z >= z_belt_bot:
            return [(pelvis_idx, 1.0), (0, 0.0), (0, 0.0), (0, 0.0)]
        # Tasset panels: mostly pelvis at top, gently following respective thigh near bottom hem
        t_down = max(0.0, min(1.0, (z_belt_bot - co.z) / max(0.05, z_belt_bot - z_skirt_bot)))
        is_pos_x = co.x >= 0.0
        th_b = thigh_l if is_pos_x else thigh_r
        if tasset_cfg.get("pos_x_is_right", False):
            th_b = thigh_r if is_pos_x else thigh_l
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
                elif torso_pauldron_cfg is not None:
                    out_bw.append(compute_torso_pauldron_bw(v.co))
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
    """Detect whether +X in rig vertex coordinates corresponds to `_r` or `_l` bones."""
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


def make_pbr_mat(name, bc_path, n_path, ms_path):
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    nt = m.node_tree
    bsdf = nt.nodes["Principled BSDF"]
    t_bc = nt.nodes.new("ShaderNodeTexImage"); t_bc.image = bpy.data.images.load(bc_path)
    nt.links.new(t_bc.outputs["Color"], bsdf.inputs["Base Color"])
    t_ms = nt.nodes.new("ShaderNodeTexImage"); t_ms.image = bpy.data.images.load(ms_path); t_ms.image.colorspace_settings.name = "Non-Color"
    nt.links.new(t_ms.outputs["Color"], bsdf.inputs["Metallic"])
    inv = nt.nodes.new("ShaderNodeMath"); inv.operation = "SUBTRACT"; inv.inputs[0].default_value = 1.0
    nt.links.new(t_ms.outputs["Alpha"], inv.inputs[1])
    nt.links.new(inv.outputs["Value"], bsdf.inputs["Roughness"])
    t_n = nt.nodes.new("ShaderNodeTexImage"); t_n.image = bpy.data.images.load(n_path); t_n.image.colorspace_settings.name = "Non-Color"
    nm = nt.nodes.new("ShaderNodeNormalMap"); nm.inputs["Strength"].default_value = 1.0
    nt.links.new(t_n.outputs["Color"], nm.inputs["Color"])
    nt.links.new(nm.outputs["Normal"], bsdf.inputs["Normal"])
    return m


def main():
    records = []

    for g, rig_id, tag, rig_file in [
        ("F", "girl", "Girl", "GirlPlayer_rig.json"),
        ("M", "man",  "Man",  "ManPlayer_rig.json"),
    ]:
        print(f"\n================ BAKING FULL WARRIOR SET FOR {tag.upper()} ({g}) ================")
        rig = json.load(open(os.path.join(RIG_DIR, rig_file)))
        pos_x_is_right = detect_pos_x_is_right(rig)
        print(f"  Rig handedness: +X is {'RIGHT (_r)' if pos_x_is_right else 'LEFT (_l)'}")

        kd_body_arms, _, bones_body_arms, w_body_arms = build_ref_kdtree_multi(rig, ("Body", "Arms"), sidelocked=False)
        kd_legs, side_kds_legs, bones_legs, w_legs = build_ref_kdtree_multi(rig, ("Legs",), sidelocked=True)
        kd_feet, side_kds_feet, bones_feet, w_feet = build_ref_kdtree_multi(rig, ("Feet", "Legs"), sidelocked=True)

        gl = g.lower()

        # 1. WARRIOR HELMET v2 (Dark Steel + Silver Filigree + Bone Horns + 3-Lame Nape Guard -> RIGID Head!)
        clear_scene()
        ob_helm = bwh.build_warrior_helmet(rig_id, offset_x=0.0)
        h_bc, h_n, h_ms = bake_unified_pbr(ob_helm, f"warrior_helm_{gl}", bc_size=1024, aux_size=512, samples=16, ao_strength=0.58)
        records.append(extract_skinned_record(f"{g}:Hat", ob_helm, None, None, None, rigid_bone_name="Head", uv_name="FinalUV"))
        helm_obj_path = os.path.join(SHOWCASE_DIR, f"WarriorHelmet_{tag}.obj")
        bpy.ops.object.select_all(action="DESELECT"); ob_helm.select_set(True)
        bpy.ops.wm.obj_export(filepath=helm_obj_path, export_selected_objects=True, export_uv=True, export_normals=True, export_materials=False)

        # 2. WARRIOR ARMOR v10c (Cuirass + Pauldrons + Tight BVHTree Bicep Strap!)
        clear_scene()
        # Spawn real Arms mesh temporarily so BVHTree bicep strap wraps 360° identically headless!
        ob_ref_arms = spawn_rig_mesh_for_bvh(rig, "Arms", f"{tag}_Female_Ranger_Arms" if rig_id == "girl" else f"{tag}_Male_Ranger_Arms")
        ob_armor = bwa.build_warrior_armor(rig_id, offset_x=0.0)
        if ob_ref_arms is not None:
            bpy.data.objects.remove(ob_ref_arms, do_unlink=True)
        # Tag hanging lower-hem leather straps with subtle SPRING_HEM
        cfg_a = bwa.RIG_ARMOR_CFG[rig_id]
        vg_sp = ob_armor.vertex_groups.new(name="SPRING_HEM")
        for vi, v in enumerate(ob_armor.data.vertices):
            if v.co.z < cfg_a["z_bot"] - 0.002:
                w_sp = max(0.0, min(1.0, (cfg_a["z_bot"] - v.co.z) / 0.056)) ** 1.4
                if w_sp > 0.02:
                    vg_sp.add([vi], w_sp, "REPLACE")
        a_bc, a_n, a_ms = bake_unified_pbr(ob_armor, f"warrior_armor_{gl}", bc_size=1024, aux_size=512, samples=16, ao_strength=0.62)
        tp_cfg = {
            "shldr_x": cfg_a["shldr_x"],
            "bicep_z": cfg_a["bicep_z"],
            "pos_x_is_right": pos_x_is_right,
        }
        records.append(extract_skinned_record(
            f"{g}:Torso", ob_armor, kd_body_arms, bones_body_arms, w_body_arms,
            uv_name="FinalUV", torso_pauldron_cfg=tp_cfg,
        ))
        armor_obj_path = os.path.join(SHOWCASE_DIR, f"WarriorArmor_{tag}.obj")
        bpy.ops.object.select_all(action="DESELECT"); ob_armor.select_set(True)
        bpy.ops.wm.obj_export(filepath=armor_obj_path, export_selected_objects=True, export_uv=True, export_normals=True, export_materials=False)

        # 3. WARRIOR PANTS + TASSETS v2 (Shared unified PBR texture, split into Legs + Belt!)
        clear_scene()
        res_p = bwp.build_warrior_pants(rig_id, offset_x=0.0)
        if isinstance(res_p, tuple):
            ob_pants, ob_tassets = res_p[0], res_p[1]
        else:
            ob_pants = res_p
            ob_tassets = bwp.build_warrior_tassets(rig_id, offset_x=0.0)
        vg_belt = ob_tassets.vertex_groups.new(name="BELT_ONLY")
        vg_belt.add(list(range(len(ob_tassets.data.vertices))), 1.0, "REPLACE")
        zs_t = [v.co.z for v in ob_tassets.data.vertices]
        z_t_min, z_t_max = min(zs_t), max(zs_t)
        z_belt_bot = z_t_max - 0.075
        vg_tsp = ob_tassets.vertex_groups.new(name="SPRING_HEM")
        for vi, v in enumerate(ob_tassets.data.vertices):
            if v.co.z < z_belt_bot:
                w_sp = max(0.0, min(1.0, (z_belt_bot - v.co.z) / max(0.05, z_belt_bot - z_t_min))) ** 1.6
                if w_sp > 0.02:
                    vg_tsp.add([vi], w_sp * 0.55, "REPLACE")

        ob_pants_all = join_objects([ob_pants, ob_tassets], f"WarriorPantsAll_{tag}")
        p_bc, p_n, p_ms = bake_unified_pbr(ob_pants_all, f"warrior_pants_{gl}", bc_size=1024, aux_size=512, samples=16, ao_strength=0.45)

        bpy.ops.object.select_all(action="DESELECT"); ob_pants_all.select_set(True)
        bpy.context.view_layer.objects.active = ob_pants_all
        bpy.ops.object.mode_set(mode="EDIT")
        bpy.ops.mesh.select_all(action="DESELECT")
        ob_pants_all.vertex_groups.active_index = ob_pants_all.vertex_groups.find("BELT_ONLY")
        bpy.ops.object.vertex_group_select()
        bpy.ops.mesh.separate(type="SELECTED")
        bpy.ops.object.mode_set(mode="OBJECT")
        ob_belt_sep = [o for o in bpy.context.selected_objects if o != ob_pants_all][0]
        ob_belt_sep.name = f"WarriorTassets_{tag}"

        records.append(extract_skinned_record(
            f"{g}:Legs", ob_pants_all, kd_legs, bones_legs, w_legs,
            uv_name="FinalUV", side_kds=side_kds_legs, crotch_smooth=True,
        ))
        records.append(extract_skinned_record(
            f"{g}:Belt", ob_belt_sep, kd_legs, bones_legs, w_legs,
            uv_name="FinalUV",
            tasset_cfg={"z_belt_bot": z_belt_bot, "z_skirt_bot": z_t_min, "pos_x_is_right": pos_x_is_right},
        ))
        pants_obj_path = os.path.join(SHOWCASE_DIR, f"WarriorPants_{tag}.obj")
        bpy.ops.object.select_all(action="DESELECT")
        ob_pants_all.select_set(True); ob_belt_sep.select_set(True)
        bpy.ops.wm.obj_export(filepath=pants_obj_path, export_selected_objects=True, export_uv=True, export_normals=True, export_materials=False)

        # 4. WARRIOR BOOTS v4 (Forged 3D Beveled Ribs + Continuous Crimson Backing + Dark Steel Shin Shield!)
        clear_scene()
        ob_boots = bwb.build_warrior_boots(rig_id, offset_x=0.0)
        b_bc, b_n, b_ms = bake_unified_pbr(ob_boots, f"warrior_boots_{gl}", bc_size=1024, aux_size=512, samples=16, ao_strength=0.60)
        records.append(extract_skinned_record(
            f"{g}:Boots", ob_boots, kd_feet, bones_feet, w_feet,
            uv_name="FinalUV", side_kds=side_kds_feet,
        ))
        boots_obj_path = os.path.join(SHOWCASE_DIR, f"WarriorBoots_{tag}.obj")
        bpy.ops.object.select_all(action="DESELECT"); ob_boots.select_set(True)
        bpy.ops.wm.obj_export(filepath=boots_obj_path, export_selected_objects=True, export_uv=True, export_normals=True, export_materials=False)

        # 5. RENDER FULL 4-PIECE BAKED PBR SHOWCASE (verifies baked textures look crisp!)
        clear_scene()
        mat_skin = bpy.data.materials.new("Skin"); mat_skin.use_nodes = True
        mat_skin.node_tree.nodes["Principled BSDF"].inputs["Base Color"].default_value = (0.68, 0.50, 0.40, 1.0)
        mat_cloth = bpy.data.materials.new("Cloth"); mat_cloth.use_nodes = True
        mat_cloth.node_tree.nodes["Principled BSDF"].inputs["Base Color"].default_value = (0.16, 0.17, 0.20, 1.0)
        for m in rig["meshes"]:
            if any(k in m["name"] for k in ("Belt", "Pauldron", "Bracer", "Hood", "Quiver", "Cape", "Feet", "Legs", "Body")):
                continue
            verts = [(v[0] * 100.0, v[1] * 100.0, v[2] * 100.0) for v in m["verts"]]
            tris = m["tris"]
            faces = [tuple(t) for t in tris] if (tris and isinstance(tris[0], (list, tuple))) else [
                (tris[i], tris[i + 1], tris[i + 2]) for i in range(0, len(tris) - 2, 3)
            ]
            me = bpy.data.meshes.new(m["name"]); me.from_pydata(verts, [], faces); me.update()
            o = bpy.data.objects.new(m["name"], me); bpy.context.scene.collection.objects.link(o)
            o.data.materials.append(mat_skin if ("Super" in m["name"] or "Head" in m["name"]) else mat_cloth)
            bpy.context.view_layer.objects.active = o; bpy.ops.object.shade_smooth()

        for obj_p, m_name, bc_p, n_p, ms_p in [
            (helm_obj_path,  "M_Helm",  h_bc, h_n, h_ms),
            (armor_obj_path, "M_Armor", a_bc, a_n, a_ms),
            (pants_obj_path, "M_Pants", p_bc, p_n, p_ms),
            (boots_obj_path, "M_Boots", b_bc, b_n, b_ms),
        ]:
            bpy.ops.wm.obj_import(filepath=obj_p)
            mat_pbr = make_pbr_mat(m_name, bc_p, n_p, ms_p)
            for o in bpy.context.selected_objects:
                o.data.materials.clear()
                o.data.materials.append(mat_pbr)

        sc = bpy.context.scene
        sc.render.engine = "BLENDER_EEVEE_NEXT"
        sc.render.resolution_x = 480; sc.render.resolution_y = 780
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
        ctr = Vector((0.0, 0.0, 0.92 if rig_id == "girl" else 0.95))
        for vname, loc in [
            ("front",   ctr + Vector(( 0.00, -2.95, 0.12))),
            ("profile", ctr + Vector((-2.95, -0.35, 0.12))),
            ("back",    ctr + Vector(( 0.55,  2.90, 0.14))),
        ]:
            cam.location = loc
            cam.rotation_euler = (ctr - loc).to_track_quat("-Z", "Y").to_euler()
            sc.render.filepath = os.path.join(SHOWCASE_DIR, f"warrior_baked_{gl}_{vname}.png")
            bpy.ops.render.render(write_still=True)

    # Write GZip-compressed AWP2 binary pack (transparently decompressed by WarriorArmorController)
    out_bin = os.path.join(RES_DIR, "warrior_armor_set.bin")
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
