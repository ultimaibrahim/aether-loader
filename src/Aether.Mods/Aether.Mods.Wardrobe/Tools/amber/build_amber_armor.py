"""
Amber Armor (Torso Cuirass + Collar/Gorget + Full Armored Arms & Gauntlets) — AAA v6
====================================================================================
1:1 sculptural fidelity to the approved Dream Targets (`Girl` Option A + 11 close-up
reference crops, and `Man` Dream Target v2), molded directly onto the REAL `GirlPlayer`
(`Female_Ranger_Body` + `Female_Ranger_Arms`) and `ManPlayer` (`Male_Ranger_Body` +
`Male_Ranger_Arms`) meshes via multi-ray `BVHTree` projection:

  - `Girl` (Option A — 1:1 to all 11 close-up crops):
      * Smooth one-piece mandarin leather collar with graceful teardrop/V front opening
        meeting the upper gold V-shield + fine topstitch seam (IMG 2).
      * Unified dark-carbon vest (`MAT_DARK_BRONZE`) with ONE crisp gold outer border:
          - Front "angry-owl" slanted upper brow (`\ /`) + upper V-apex gold shield (IMG 3)
          - Anatomical bust gems derived as exact inward offset of the vest perimeter
            (uniform carbon band, ZERO corner gaps, corner gold rivets!)
          - Elongated sternum diamond gem nestled in the lower V-point
          - Back trapezoid scapula plates strictly parallel to the back vest border +
            4 corner gold rivets per plate (IMG 6)
      * Hourglass abdominal & lumbar V-plastron seamlessly fused beneath the vest's lower V,
        with ONE clean outer gold frame, 2 delicate thin gold V-dividers & 12 gold rivets (IMG 4).
      * Real tailored leather details: shoulder leather straps with gold clasps (IMG 11),
        fine vertical corset seams (IMG 8), flared hip leather peplum with twin seams & hem
        stitching (IMG 9 — also seals waist cleanly in Solo AmberArmor!), and sleeve seam (IMG 10).
  - `Man` (Dream Target v2):
      * Standing Gothic gorget + broad pectorals + sternum diamond + split V-abdominal plates
        + back scapula/lumbar chevron + corner gold rivets across all plates.
  - Full Armored Arms on BOTH rigs (3-tier pauldrons with 2 gold rivets/tier, diamond elbow
    couters, 2-strap forearm vambraces, 5-finger leather gauntlets with dorsal amber shield
    & bronze knuckles) using 100% unified global strap colors (`MAT_GAMBESON` + `MAT_DARK_BRONZE`).
"""
import os
import json
import math
import bpy
import bmesh
from mathutils import Vector
from mathutils.bvhtree import BVHTree

from amber_materials import get_amber_armor_materials
from amber_geom import (
    RIG_DIR,
    RIG_ARMOR_CFG,
    add_rivet,
    add_buckle,
    set_smooth,
    sweep_stepped_plate,
    add_framed_amber_plate,
)

# Shared material slot indices (identical across ALL Amber pieces)
MAT_CRYSTAL = 0
MAT_BRONZE = 1
MAT_DARK_BRONZE = 2
MAT_LEATHER = 3
MAT_GAMBESON = 4

# Active BVHTree surface cache per rig (built from real `*_Ranger_Body`)
_BODY_BVH = {}

# Real T-pose arm profiles sampled from `GirlPlayer_rig.json` & `ManPlayer_rig.json`
ARM_PROFILES = {
    "girl": [
        (0.145, 0.052, 1.430, 0.056, 0.060),
        (0.180, 0.056, 1.424, 0.048, 0.050),
        (0.240, 0.054, 1.411, 0.045, 0.036),
        (0.300, 0.050, 1.410, 0.043, 0.036),
        (0.360, 0.049, 1.415, 0.042, 0.040),
        (0.420, 0.053, 1.413, 0.039, 0.044),
        (0.480, 0.053, 1.413, 0.037, 0.040),
        (0.540, 0.054, 1.417, 0.032, 0.029),
        (0.600, 0.053, 1.420, 0.032, 0.025),
        (0.648, 0.046, 1.414, 0.036, 0.028),
    ],
    "man": [
        (0.165, 0.052, 1.462, 0.082, 0.078),
        (0.200, 0.058, 1.458, 0.072, 0.068),
        (0.240, 0.069, 1.460, 0.063, 0.061),
        (0.300, 0.067, 1.453, 0.060, 0.048),
        (0.360, 0.067, 1.453, 0.059, 0.046),
        (0.420, 0.072, 1.454, 0.059, 0.050),
        (0.455, 0.075, 1.452, 0.054, 0.054),
        (0.500, 0.076, 1.448, 0.051, 0.052),
        (0.560, 0.073, 1.446, 0.048, 0.044),
        (0.620, 0.066, 1.450, 0.039, 0.035),
        (0.670, 0.064, 1.448, 0.038, 0.030),
        (0.700, 0.061, 1.442, 0.041, 0.032),
    ],
}

ARM_CFG = {
    "girl": {
        "rig_file": "GirlPlayer_rig.json",
        "body_mesh": "Female_Ranger_Body",
        "arm_mesh": "Female_Ranger_Arms",
        "x_sh_start": 0.145,
        "x_bicep_strap": 0.345,
        "x_elbow": 0.420,
        "x_vam_0": 0.458,
        "x_vam_1": 0.628,
        "x_wrist": 0.642,
        "x_hand_0": 0.654,
        "x_hand_1": 0.728,
        "y_hand_c": 0.036,
        "z_hand_top": 1.438,
    },
    "man": {
        "rig_file": "ManPlayer_rig.json",
        "body_mesh": "Male_Ranger_Body",
        "arm_mesh": "Male_Ranger_Arms",
        "x_sh_start": 0.165,
        "x_bicep_strap": 0.382,
        "x_elbow": 0.455,
        "x_vam_0": 0.498,
        "x_vam_1": 0.678,
        "x_wrist": 0.692,
        "x_hand_0": 0.706,
        "x_hand_1": 0.788,
        "y_hand_c": 0.055,
        "z_hand_top": 1.474,
    },
}


# ==============================================================================
# REAL RIG MESH LOADER + CONTINUOUS LEATHER UNDER-SUIT + BVHTREE PROJECTION
# ==============================================================================
def _load_real_mesh(rig_id, mesh_name):
    ac = ARM_CFG[rig_id]
    rig = json.load(open(os.path.join(RIG_DIR, ac["rig_file"]), "r", encoding="utf-8"))
    m = [x for x in rig["meshes"] if x["name"] == mesh_name][0]
    verts = [Vector((v[0] * 100.0, v[1] * 100.0, v[2] * 100.0)) for v in m["verts"]]
    tris_raw = m["tris"]
    tris = (
        [tuple(t) for t in tris_raw]
        if (tris_raw and isinstance(tris_raw[0], (list, tuple)))
        else [(tris_raw[i], tris_raw[i + 1], tris_raw[i + 2]) for i in range(0, len(tris_raw) - 2, 3)]
    )
    v_nrms = [Vector((0.0, 0.0, 0.0)) for _ in verts]
    for a, b, c in tris:
        fn = (verts[b] - verts[a]).cross(verts[c] - verts[a])
        v_nrms[a] += fn
        v_nrms[b] += fn
        v_nrms[c] += fn
    for i, n in enumerate(v_nrms):
        if n.length > 1e-8:
            v_nrms[i] = n.normalized()
    return verts, tris, v_nrms


def _build_real_undersuit_and_bvh(bm, cfg, rig_id="girl"):
    """
    Builds ONE single watertight, continuous, silky-smooth organic leather undersuit
    (torso + shoulders + armpits + sleeves up to wrist) directly from the real Block Story
    `*_Ranger_Body` + `*_Ranger_Arms` meshes via Solidify -> Voxel Remesh -> Smooth,
    eliminating ALL vanilla open-neck ledges, open armhole gaps, and ribcage steps!
    Keeps the real 5-finger hands (`|x| >= x_wrist - 0.008`) crisp and sharp.
    """
    ac = ARM_CFG[rig_id]
    z_cut = cfg["z_bot"] - 0.012
    z_neck_trim = 1.480 if rig_id == "girl" else 1.526
    x_arm_cut = ac["x_wrist"] + 0.014

    b_verts, b_tris, b_nrms = _load_real_mesh(rig_id, ac["body_mesh"])
    adj = [set() for _ in range(len(b_verts))]
    for a, b, c in b_tris:
        adj[a].add(b); adj[a].add(c)
        adj[b].add(a); adj[b].add(c)
        adj[c].add(a); adj[c].add(b)
    visited = [False] * len(b_verts)
    keep_verts = set()
    for i in range(len(b_verts)):
        if visited[i] or not adj[i]:
            continue
        comp = set()
        stack = [i]
        visited[i] = True
        while stack:
            cur = stack.pop()
            comp.add(cur)
            for nb in adj[cur]:
                if not visited[nb]:
                    visited[nb] = True
                    stack.append(nb)
        if len(comp) >= 120:
            keep_verts.update(comp)

    # 1. Add real `*_Ranger_Body` (major islands) into a clean bmesh, fill vanilla chest-lace eyelets,
    #    and trim off the jagged vanilla high collar above `z_neck_trim`!
    bm_body = bmesh.new()
    v_tmp = {}
    for a, b, c in b_tris:
        if a not in keep_verts or b not in keep_verts or c not in keep_verts:
            continue
        if max(b_verts[a].z, b_verts[b].z, b_verts[c].z) < z_cut - 0.03:
            continue
        if min(b_verts[a].z, b_verts[b].z, b_verts[c].z) > z_neck_trim + 0.012:
            continue
        f_vs = []
        for idx in (a, b, c):
            if idx not in v_tmp:
                p_exp = b_verts[idx] + b_nrms[idx] * 0.0036
                if p_exp.z > z_neck_trim:
                    p_exp = Vector((p_exp.x, p_exp.y, z_neck_trim))
                v_tmp[idx] = bm_body.verts.new(p_exp)
            f_vs.append(v_tmp[idx])
        try:
            bm_body.faces.new(tuple(f_vs))
        except ValueError:
            pass

    # Fill tiny vanilla chest-lace eyelet holes (<= 10 edges) BEFORE voxel remesh!
    bdy_edges = [e for e in bm_body.edges if e.is_boundary and e.verts[0].co.z > z_cut + 0.03 and e.verts[0].co.z < z_neck_trim - 0.015]
    if bdy_edges:
        bmesh.ops.holes_fill(bm_body, edges=bdy_edges, sides=10)
    bmesh.ops.triangulate(bm_body, faces=bm_body.faces)
    bm_body.verts.index_update()

    bm_raw = bmesh.new()
    b_map = [bm_raw.verts.new(v.co) for v in bm_body.verts]
    for f in bm_body.faces:
        if len(f.verts) == 3:
            try:
                bm_raw.faces.new((b_map[f.verts[0].index], b_map[f.verts[1].index], b_map[f.verts[2].index]))
            except ValueError:
                pass
    bm_body.free()

    # 2. Add real `*_Ranger_Arms` up to wrist (so shoulders/armpits/sleeves fuse into ONE continuous mesh!)
    a_verts, a_tris, a_nrms = _load_real_mesh(rig_id, ac["arm_mesh"])
    a_tmp = {}
    for a, b, c in a_tris:
        if min(abs(a_verts[a].x), abs(a_verts[b].x), abs(a_verts[c].x)) > x_arm_cut + 0.02:
            continue
        f_vs = []
        for idx in (a, b, c):
            if idx not in a_tmp:
                p_exp = a_verts[idx] + a_nrms[idx] * 0.0038
                a_tmp[idx] = bm_raw.verts.new(p_exp)
            f_vs.append(a_tmp[idx])
        try:
            bm_raw.faces.new(tuple(f_vs))
        except ValueError:
            pass

    # 3. Add solid internal shoulder/armpit fill tubes + full trapezius/neck-yoke dome so Voxel Remesh
    #    produces a 100% solid, smooth, anatomical slope from shoulders -> neck (ZERO hollow trough!)
    x_in = 0.085 if rig_id == "girl" else 0.100
    x_out = 0.215 if rig_id == "girl" else 0.245
    for sgn in (-1.0, 1.0):
        g_rings = []
        for ix in range(7):
            t = ix / 6.0
            ax = x_in + t * (x_out - x_in)
            cy, cz, ry, rz = _arm_sample(max(ac["x_sh_start"], ax), rig_id=rig_id)
            flare = (1.0 - t) ** 1.2
            ry_g = ry + 0.002 + 0.024 * flare
            rz_g = rz + 0.002 + 0.028 * flare
            row = [
                bm_raw.verts.new(Vector((sgn * ax, cy + ry_g * math.sin(th), cz + rz_g * math.cos(th))))
                for th in [(it / 20.0) * 2.0 * math.pi for it in range(20)]
            ]
            g_rings.append(row)
        for ix in range(6):
            for it in range(20):
                it2 = (it + 1) % 20
                q = (g_rings[ix][it], g_rings[ix][it2], g_rings[ix + 1][it2], g_rings[ix + 1][it])
                bm_raw.faces.new(q[::-1] if sgn < 0 else q)

    # Full closed anatomical trapezius/collarbone dome bridging real back (+Y=0.13), chest (-Y=-0.05),
    # and shoulders smoothly UPWARD into the real neck (`cy=+0.046/+0.048`) with ZERO shelf!
    yoke_slices = (
        [
            (z_neck_trim - 0.110, 0.168, 0.118, 0.028),
            (z_neck_trim - 0.060, 0.168, 0.106, 0.036),
            (z_neck_trim - 0.020, 0.158, 0.092, 0.042),
            (z_neck_trim + 0.004, 0.124, 0.074, 0.045),
            (z_neck_trim + 0.022, 0.076, 0.062, 0.046),
        ]
        if rig_id == "girl"
        else [
            (z_neck_trim - 0.120, 0.198, 0.132, 0.032),
            (z_neck_trim - 0.065, 0.196, 0.120, 0.040),
            (z_neck_trim - 0.022, 0.184, 0.102, 0.045),
            (z_neck_trim + 0.006, 0.144, 0.082, 0.048),
            (z_neck_trim + 0.024, 0.090, 0.062, 0.048),
        ]
    )
    n_rings = []
    for zc_n, rx_n, ry_n, cy_n in yoke_slices:
        row = [
            bm_raw.verts.new(Vector((rx_n * math.sin(ang), cy_n - ry_n * math.cos(ang), zc_n)))
            for ang in [-math.pi + (iu / 28.0) * 2.0 * math.pi for iu in range(28)]
        ]
        n_rings.append(row)
    for iz in range(len(n_rings) - 1):
        for iu in range(28):
            iu2 = (iu + 1) % 28
            bm_raw.faces.new((n_rings[iz][iu], n_rings[iz][iu2], n_rings[iz + 1][iu2], n_rings[iz + 1][iu]))
    bm_raw.faces.new(tuple(reversed(n_rings[0])))
    bm_raw.faces.new(tuple(n_rings[-1]))
    bmesh.ops.recalc_face_normals(bm_raw, faces=bm_raw.faces)

    # 4. Run Blender native Solidify -> Voxel Remesh -> Smooth to produce ONE watertight organic undersuit!
    me_tmp = bpy.data.meshes.new(f"_tmp_undersuit_{rig_id}")
    bm_raw.to_mesh(me_tmp)
    bm_raw.free()
    obj_tmp = bpy.data.objects.new(f"_tmp_undersuit_{rig_id}", me_tmp)
    bpy.context.scene.collection.objects.link(obj_tmp)

    m_sol = obj_tmp.modifiers.new("Sol", 'SOLIDIFY')
    m_sol.thickness = 0.016
    m_sol.offset = -1.0

    m_rem = obj_tmp.modifiers.new("Rem", 'REMESH')
    m_rem.mode = 'VOXEL'
    m_rem.voxel_size = 0.0085
    m_rem.use_smooth_shade = True

    m_sm = obj_tmp.modifiers.new("Sm", 'SMOOTH')
    m_sm.factor = 0.5
    m_sm.iterations = 10

    deps = bpy.context.evaluated_depsgraph_get()
    obj_eval = obj_tmp.evaluated_get(deps)
    me_eval = obj_eval.to_mesh()

    bm_clean = bmesh.new()
    bm_clean.from_mesh(me_eval)
    obj_eval.to_mesh_clear()
    bpy.data.objects.remove(obj_tmp, do_unlink=True)
    bpy.data.meshes.remove(me_tmp, do_unlink=True)

    # Keep ONLY the largest connected component (drops inner cavity wall from Solidify!)
    bm_clean.verts.index_update()
    n_cv = len(bm_clean.verts)
    c_adj = [set() for _ in range(n_cv)]
    for e in bm_clean.edges:
        i0, i1 = e.verts[0].index, e.verts[1].index
        c_adj[i0].add(i1); c_adj[i1].add(i0)
    c_vis = [False] * n_cv
    best_comp = set()
    for i in range(n_cv):
        if c_vis[i]:
            continue
        comp = set()
        st = [i]
        c_vis[i] = True
        while st:
            u = st.pop()
            comp.add(u)
            for nb in c_adj[u]:
                if not c_vis[nb]:
                    c_vis[nb] = True
                    st.append(nb)
        if len(comp) > len(best_comp):
            best_comp = comp

    # Delete inner cavity + trim below waist (`z_cut`) and past wrist (`x_arm_cut`)
    del_verts = [
        v for v in bm_clean.verts
        if (v.index not in best_comp) or (v.co.z < z_cut - 0.004) or (abs(v.co.x) > x_arm_cut)
    ]
    if del_verts:
        bmesh.ops.delete(bm_clean, geom=del_verts, context='VERTS')

    bmesh.ops.triangulate(bm_clean, faces=bm_clean.faces)
    bm_clean.verts.index_update()

    # Build `_BODY_BVH[rig_id]` from the silky-smooth watertight torso+shoulders!
    bvh_verts = [v.co.copy() for v in bm_clean.verts]
    bvh_tris = [tuple(v.index for v in f.verts) for f in bm_clean.faces if len(f.verts) == 3]
    _BODY_BVH[rig_id] = BVHTree.FromPolygons(bvh_verts, bvh_tris, all_triangles=True)

    # Transfer continuous watertight undersuit into master bmesh
    bm_map = [bm.verts.new(co) for co in bvh_verts]
    for a, b, c in bvh_tris:
        try:
            bm.faces.new((bm_map[a], bm_map[b], bm_map[c])).material_index = MAT_LEATHER
        except ValueError:
            pass
    bm_clean.free()

    # 5. Add crisp real 5-finger leather hands (`|x| >= x_wrist - 0.010`) from `*_Ranger_Arms`
    h_map = {}
    for a, b, c in a_tris:
        if max(abs(a_verts[a].x), abs(a_verts[b].x), abs(a_verts[c].x)) < ac["x_wrist"] - 0.010:
            continue
        f_vs = []
        for idx in (a, b, c):
            if idx not in h_map:
                h_map[idx] = bm.verts.new(a_verts[idx] + a_nrms[idx] * 0.0026)
            f_vs.append(h_map[idx])
        try:
            bm.faces.new(tuple(f_vs)).material_index = MAT_LEATHER
        except ValueError:
            pass


def _neck_point(ang, z, cfg, rig_id="girl", r_off=0.0):
    """
    Exact anatomical neck contour measured directly from `Superhero_Female` & `SuperHero_Male`
    (`cy = +0.046` on Girl, `+0.048` on Man!) so collars/gorgets hug the real neck with ZERO gap!
    """
    if rig_id == "girl":
        z_lo, z_hi = 1.490, 1.545
        t = max(0.0, min(1.0, (z - z_lo) / (z_hi - z_lo)))
        rx = 0.072 * (1.0 - t) + 0.056 * t
        ry = 0.056 * (1.0 - t) + 0.053 * t
        cy = 0.048 * (1.0 - t) + 0.042 * t
    else:
        z_lo, z_hi = 1.530, 1.585
        t = max(0.0, min(1.0, (z - z_lo) / (z_hi - z_lo)))
        rx = 0.084 * (1.0 - t) + 0.072 * t
        ry = 0.052 * (1.0 - t) + 0.050 * t
        cy = 0.050 * (1.0 - t) + 0.044 * t
    return Vector(((rx + r_off) * math.sin(ang), cy - (ry + r_off) * math.cos(ang), z))


def _project_surface(pt, fallback_nrm, rig_id="girl", r_off=0.005):
    """Project an arbitrary 3D point onto the nearest point on `_BODY_BVH[rig_id]` + `r_off`."""
    bvh = _BODY_BVH.get(rig_id)
    if bvh is not None:
        loc, nrm, _, _ = bvh.find_nearest(pt)
        if loc is not None:
            n = nrm.normalized() if nrm.length > 1e-6 else fallback_nrm.normalized()
            if n.dot(fallback_nrm) < 0.0:
                n = -n
            return loc + n * r_off, n
    return pt + fallback_nrm.normalized() * r_off, fallback_nrm.normalized()


# ==============================================================================
# REAL-BVH TORSO & ARM SURFACE EVALUATION
# ==============================================================================
def _torso_point(ang, z, cfg, rig_id="girl", r_off=0.0, use_bvh=True):
    """Smooth outer-envelope raycast onto real `_BODY_BVH` (preserves real bust/shoulders, bridges creases)."""
    z0 = cfg["z_bot"]
    zn = cfg["z_neck"]
    t_z = max(0.0, min(1.0, (z - z0) / max(1e-4, zn - z0)))
    cy = cfg["cy_waist"] * (1.0 - t_z) + cfg["cy_neck"] * t_z
    center = Vector((0.0, cy, z))
    dir_v = Vector((math.sin(ang), -math.cos(ang), 0.0)).normalized()

    bvh = _BODY_BVH.get(rig_id) if use_bvh else None
    if bvh is not None:
        best_r = -1.0
        best_n = dir_v
        for da, dz in ((0.0, 0.0), (-0.04, 0.0), (+0.04, 0.0), (0.0, -0.008), (0.0, +0.008)):
            a2 = ang + da
            dv2 = Vector((math.sin(a2), -math.cos(a2), 0.0)).normalized()
            orig = Vector((0.0, cy, z + dz)) + dv2 * 0.42
            hit, nrm, _, dist = bvh.ray_cast(orig, -dv2, 0.45)
            if hit is not None and dist < 0.40:
                r_cur = (hit - Vector((0.0, cy, z + dz))).dot(dv2)
                if r_cur > best_r:
                    best_r = r_cur
                    if da == 0.0 and dz == 0.0:
                        best_n = (nrm * 0.55 + dir_v * 0.45).normalized()
        if best_r > 0.04:
            if best_n.dot(dir_v) < 0.0:
                best_n = dir_v
            return center + dir_v * best_r + best_n * r_off

    rx = cfg["rx_neck"]
    ry = cfg["ryf_neck"] if math.cos(ang) >= 0.0 else cfg["ryb_neck"]
    return Vector(((rx + r_off) * math.sin(ang), cy - (ry + r_off) * math.cos(ang), z))


def _torso_normal(ang, z, cfg, rig_id="girl", use_bvh=True):
    p0 = _torso_point(ang, z, cfg, rig_id=rig_id, r_off=0.0, use_bvh=use_bvh)
    p1 = _torso_point(ang, z, cfg, rig_id=rig_id, r_off=0.012, use_bvh=use_bvh)
    d = p1 - p0
    return d.normalized() if d.length > 1e-6 else Vector((math.sin(ang), -math.cos(ang), 0.0)).normalized()


def _arm_sample(abs_x, rig_id="girl"):
    prof = ARM_PROFILES[rig_id]
    if abs_x <= prof[0][0]:
        return prof[0][1:]
    if abs_x >= prof[-1][0]:
        return prof[-1][1:]
    for i in range(len(prof) - 1):
        x0, cy0, cz0, ry0, rz0 = prof[i]
        x1, cy1, cz1, ry1, rz1 = prof[i + 1]
        if x0 <= abs_x <= x1:
            t = (abs_x - x0) / max(1e-5, x1 - x0)
            return (
                cy0 + t * (cy1 - cy0),
                cz0 + t * (cz1 - cz0),
                ry0 + t * (ry1 - ry0),
                rz0 + t * (rz1 - rz0),
            )
    return prof[-1][1:]


def _arm_pt(abs_x, theta, sgn, rig_id="girl", r_off=0.0):
    cy, cz, ry, rz = _arm_sample(abs_x, rig_id=rig_id)
    return Vector((sgn * abs_x, cy + (ry + r_off) * math.sin(theta), cz + (rz + r_off) * math.cos(theta)))


def _arm_nrm(abs_x, theta, sgn, rig_id="girl"):
    p0 = _arm_pt(abs_x, theta, sgn, rig_id=rig_id, r_off=0.0)
    p1 = _arm_pt(abs_x, theta, sgn, rig_id=rig_id, r_off=0.010)
    d = p1 - p0
    return d.normalized() if d.length > 1e-6 else Vector((0.0, math.sin(theta), math.cos(theta))).normalized()


# ==============================================================================
# HELPER: SINGLE-BEZEL INLAID AMBER GEM + CORNER GOLD RIVETS (ZERO OVERLAPS!)
# ==============================================================================
def _add_vest_inlaid_amber_gem(
    bm, poly_uv, eval_pt, eval_nrm,
    r_base=0.009, crown=0.015, bezel_hw=0.0034,
    subdiv_per_edge=3, flip_winding=False, rivet_uvs=None,
):
    dense = []
    m_p = len(poly_uv)
    for i in range(m_p):
        p0 = poly_uv[i]
        p1 = poly_uv[(i + 1) % m_p]
        for s in range(subdiv_per_edge):
            t = s / float(subdiv_per_edge)
            dense.append((p0[0] + t * (p1[0] - p0[0]), p0[1] + t * (p1[1] - p0[1])))
    if flip_winding:
        dense = list(reversed(dense))
    n = len(dense)
    cu = sum(p[0] for p in dense) / n
    cv = sum(p[1] for p in dense) / n

    # Single sleek antique-gold bezel (`MAT_BRONZE`)
    pts_b, nrms_b, hws_b = [], [], []
    for u, v in dense:
        pts_b.append(eval_pt(u, v, r_base))
        nrms_b.append(eval_nrm(u, v))
        hws_b.append(bezel_hw)
    sweep_stepped_plate(
        bm, pts_b, nrms_b, hws_b, mat_index=MAT_BRONZE,
        thick_edge=0.0034, thick_groove=0.0030, thick_ridge=0.0048,
        closed=True, groove_mat=MAT_BRONZE, skirt_depth=-0.003,
    )

    # Concentric 95% faceted amber crystal dome
    gem_ring_0 = []
    gem_ring_1 = []
    for u, v in dense:
        u0 = cu + (u - cu) * 0.95
        v0 = cv + (v - cv) * 0.95
        u1 = cu + (u - cu) * 0.46
        v1 = cv + (v - cv) * 0.46
        gem_ring_0.append(bm.verts.new(eval_pt(u0, v0, r_base + 0.0022)))
        gem_ring_1.append(bm.verts.new(eval_pt(u1, v1, r_base + crown * 0.78)))
    v_apex = bm.verts.new(eval_pt(cu, cv, r_base + crown))

    for i in range(n):
        i2 = (i + 1) % n
        bm.faces.new((gem_ring_0[i], gem_ring_0[i2], gem_ring_1[i2], gem_ring_1[i])).material_index = MAT_CRYSTAL
        bm.faces.new((gem_ring_1[i], gem_ring_1[i2], v_apex)).material_index = MAT_CRYSTAL

    # Optional corner gold rivets seated cleanly inside the amber plate corners (IMG 3, 4, 6!)
    if rivet_uvs:
        for ru, rv in rivet_uvs:
            pr = eval_pt(ru, rv, r_base + crown * 0.36 + 0.0018)
            nr = eval_nrm(ru, rv)
            add_rivet(bm, pr, nr, radius=0.0025, height=0.0024, mat_index=MAT_BRONZE)


def _add_fine_leather_seam(bm, pts, nrms, hw=0.0016):
    """Delicate tailored double-stitched leather welt seam (matches IMG 8, 9, 10!)."""
    sweep_stepped_plate(
        bm, pts, nrms, [hw] * len(pts), mat_index=MAT_LEATHER,
        thick_edge=0.0012, thick_groove=0.0004, thick_ridge=0.0018,
        closed=False, groove_mat=MAT_GAMBESON,
    )


# ==============================================================================
# PIECE 1: COLLAR / GORGET + SHOULDER STRAPS + CORSET SEAMS + PEPLUM + WAIST STRAPS
# ==============================================================================
def _build_collar_seams_and_straps(bm, cfg, rig_id="girl"):
    z0 = cfg["z_bot"]
    zc = cfg["z_chest"]
    zn = cfg["z_neck"]
    nu = 48

    if rig_id == "man":
        # MAN (Dream Target v2 — v9.1 1:1 REF 1 & REF 2 ANATOMICAL FLARED GORGET + V-SPLIT):
        #   1. Full 360° inner dark-leather collar liner (`MAT_LEATHER`) hugging real neck (`r_off=0.005`)
        #      so ZERO white skin is ever visible inside the front V-split!
        #   2. Flared truncated-cone amber gorget (`MAT_CRYSTAL`) whose base flares OUTWARD smoothly
        #      across clavicles & trapezius to meet the upper cuirass vest top edge (`_torso_point`)
        #      with ZERO gap front OR back!
        #   3. LEVEL top rim + crisp straight-sided front V-split (`|ang|`: 0.24 top -> 0.04 bot)
        #      framed by ONE continuous double bronze+dark-bronze rim!
        z_g1 = 1.586
        z_g0_front = 1.512
        z_g0_back = 1.520

        def _gorget_base_pt(ang):
            """Flared anatomical gorget base landing FLUSH onto upper vest front/back & trapezius sides."""
            ang_w = (ang + math.pi) % (2.0 * math.pi) - math.pi
            a = abs(ang_w)
            if a < 0.72:
                t = a / 0.72
                zb_cur = z_g0_front * (1.0 - t) + 1.528 * t
                return _torso_point(ang_w, zb_cur, cfg, rig_id=rig_id, r_off=0.0156)
            elif a > 2.40:
                t = (a - 2.40) / (math.pi - 2.40)
                zb_cur = 1.530 * (1.0 - t) + z_g0_back * t
                return _torso_point(ang_w, zb_cur, cfg, rig_id=rig_id, r_off=0.0156)
            else:
                # Smooth trapezius bridge along the shoulder top between front (0.72) & back (2.40)
                sgn_s = 1.0 if ang_w >= 0.0 else -1.0
                p_f = _torso_point(sgn_s * 0.72, 1.528, cfg, rig_id=rig_id, r_off=0.0156)
                p_b = _torso_point(sgn_s * 2.40, 1.530, cfg, rig_id=rig_id, r_off=0.0156)
                t = (a - 0.72) / (2.40 - 0.72)
                raw = p_f.lerp(p_b, t)
                raw.z += 0.030 * math.sin(t * math.pi)
                ps, _ = _project_surface(raw, Vector((sgn_s * 0.22, 0.0, 0.96)).normalized(), rig_id=rig_id, r_off=0.0055)
                return ps

        def _gorget_top_pt(ang, r_off=0.010):
            return _neck_point(ang, z_g1, cfg, rig_id=rig_id, r_off=r_off)

        # 1. FULL 360° INNER DARK-LEATHER COLLAR LINER (seals throat behind V-split — ZERO skin!)
        liner_rings = []
        for vt in (0.0, 0.35, 0.75, 1.0):
            row = []
            for iu in range(nu):
                ang = -math.pi + (iu / nu) * 2.0 * math.pi
                p_bot = _gorget_base_pt(ang)
                p_top = _gorget_top_pt(ang, r_off=0.0055)
                # Slightly inset inside the amber outer shell
                p = p_bot.lerp(p_top, vt)
                p.x = p.x * (0.93 + 0.05 * vt)
                p.y = 0.048 + (p.y - 0.048) * (0.92 + 0.06 * vt)
                if vt == 0.0:
                    p.z -= 0.018
                row.append(bm.verts.new(p))
            liner_rings.append(row)
        for iv in range(len(liner_rings) - 1):
            for iu in range(nu):
                iu2 = (iu + 1) % nu
                bm.faces.new((liner_rings[iv][iu], liner_rings[iv][iu2], liner_rings[iv + 1][iu2], liner_rings[iv + 1][iu])).material_index = MAT_LEATHER

        # Top rolled leather edge of the inner collar (visible inside V-split just like Ref 1!)
        pts_in, nrms_in = [], []
        for iu in range(nu):
            ang = -math.pi + (iu / nu) * 2.0 * math.pi
            pts_in.append(_gorget_top_pt(ang, r_off=0.0065))
            nrms_in.append(Vector((math.sin(ang), -math.cos(ang), 0.35)).normalized())
        sweep_stepped_plate(
            bm, pts_in, nrms_in, [0.0030] * nu, mat_index=MAT_LEATHER,
            thick_edge=0.0024, thick_groove=0.0024, thick_ridge=0.0032,
            closed=True, groove_mat=MAT_LEATHER,
        )

        # 2. OUTER FLARED FACETED AMBER GORGET WITH CRISP STRAIGHT FRONT V-SPLIT (Ref 1 & Ref 2!)
        nu_g = 44
        nv_g = 5
        g_out_rings = []
        for iv in range(nv_g):
            vt = iv / (nv_g - 1)
            # Linear V-split opening: narrow at bottom (0.04 rad) -> open at top (0.25 rad)
            ang_open = 0.04 + vt * (0.25 - 0.04)
            row = []
            for iu in range(nu_g):
                tu = iu / (nu_g - 1)
                ang = ang_open + tu * (2.0 * math.pi - 2.0 * ang_open)
                if ang > math.pi:
                    ang -= 2.0 * math.pi
                p_bot = _gorget_base_pt(ang)
                p_top = _gorget_top_pt(ang, r_off=0.0115)
                # Gentle concave anatomical flare (curves smoothly out onto clavicles/trapezius!)
                w_lin = vt ** 0.78
                p = p_bot.lerp(p_top, w_lin)
                p.z = p_bot.z + vt * (p_top.z - p_bot.z)
                row.append(bm.verts.new(p))
            g_out_rings.append(row)

        for iv in range(nv_g - 1):
            for iu in range(nu_g - 1):
                bm.faces.new((g_out_rings[iv][iu], g_out_rings[iv][iu + 1], g_out_rings[iv + 1][iu + 1], g_out_rings[iv + 1][iu])).material_index = MAT_CRYSTAL

        # 3. ONE CONTINUOUS CRISP BRONZE+DARK-BRONZE RIM:
        #    Right V-split edge (bot -> top) -> Level top rim (+0.25 -> pi -> -0.25) -> Left V-split edge (top -> bot)
        pts_rim, nrms_rim = [], []
        # Right V-split rising from bottom apex to top-right corner
        for iv in range(nv_g):
            vt = iv / (nv_g - 1)
            ang = 0.04 + vt * (0.25 - 0.04)
            p_bot = _gorget_base_pt(ang)
            p_top = _gorget_top_pt(ang, r_off=0.0120)
            p = p_bot.lerp(p_top, vt ** 0.78)
            p.z = p_bot.z + vt * (p_top.z - p_bot.z)
            pts_rim.append(p)
            nrms_rim.append(Vector((math.sin(ang), -math.cos(ang), 0.20)).normalized())
        # Level top rim wrapping around sides & back
        for iu in range(1, nu_g - 1):
            tu = iu / (nu_g - 1)
            ang = 0.25 + tu * (2.0 * math.pi - 0.50)
            if ang > math.pi:
                ang -= 2.0 * math.pi
            pts_rim.append(_gorget_top_pt(ang, r_off=0.0120))
            nrms_rim.append(Vector((math.sin(ang), -math.cos(ang), 0.20)).normalized())
        # Left V-split descending from top-left corner to bottom apex
        for iv in range(nv_g - 1, -1, -1):
            vt = iv / (nv_g - 1)
            ang = -(0.04 + vt * (0.25 - 0.04))
            p_bot = _gorget_base_pt(ang)
            p_top = _gorget_top_pt(ang, r_off=0.0120)
            p = p_bot.lerp(p_top, vt ** 0.78)
            p.z = p_bot.z + vt * (p_top.z - p_bot.z)
            pts_rim.append(p)
            nrms_rim.append(Vector((math.sin(ang), -math.cos(ang), 0.20)).normalized())

        sweep_stepped_plate(
            bm, pts_rim, nrms_rim, [0.0040] * len(pts_rim), mat_index=MAT_BRONZE,
            thick_edge=0.0032, thick_groove=0.0018, thick_ridge=0.0048,
            closed=False, groove_mat=MAT_DARK_BRONZE, skirt_depth=-0.003,
        )

        # Side trapezius base-seam rims tucked cleanly under shoulder straps (ZERO corner overlap!)
        for sgn_gb in (-1.0, 1.0):
            pts_gb, nrms_gb = [], []
            for k in range(13):
                t = k / 12.0
                ang = sgn_gb * (0.80 + t * (2.32 - 0.80))
                pts_gb.append(_gorget_base_pt(ang))
                nrms_gb.append(Vector((math.sin(ang), -math.cos(ang), 0.55)).normalized())
            sweep_stepped_plate(
                bm, pts_gb, nrms_gb, [0.0040] * len(pts_gb), mat_index=MAT_BRONZE,
                thick_edge=0.0030, thick_groove=0.0016, thick_ridge=0.0044,
                closed=False, groove_mat=MAT_DARK_BRONZE, skirt_depth=-0.003,
            )

        # 4. FLUSH ANATOMICAL SHOULDER LEATHER STRAPS clamping cleanly onto top vest border + gold rivets (Ref 1 & Ref 2!)
        for sgn in (-1.0, 1.0):
            pts_sh, nrms_sh = [], []
            p_f = _torso_point(sgn * 0.74, 1.524, cfg, rig_id=rig_id, r_off=0.0170)
            p_b = _torso_point(math.pi - sgn * 0.74, 1.526, cfg, rig_id=rig_id, r_off=0.0170)
            p_top = Vector((sgn * 0.130, 0.048, 1.564))
            for k in range(17):
                t = k / 16.0
                raw = ((1 - t) ** 2) * p_f + 2 * (1 - t) * t * p_top + (t ** 2) * p_b
                fb_n = Vector((sgn * 0.20, -0.75 * (1 - t) + 0.75 * t, 0.90)).normalized()
                # Flush on bare shoulder top (3.5 mm), meeting vest border smoothly at front/back (17.0 mm) with ZERO overlap!
                end_w = (2.0 * abs(t - 0.5)) ** 2.4
                r_strap = 0.0035 * (1.0 - end_w) + 0.0170 * end_w
                ps, ns = _project_surface(raw, fb_n, rig_id=rig_id, r_off=r_strap)
                pts_sh.append(ps)
                nrms_sh.append(ns)
            sweep_stepped_plate(
                bm, pts_sh, nrms_sh, [0.0145] * len(pts_sh), mat_index=MAT_LEATHER,
                thick_edge=0.0022, thick_groove=0.0018, thick_ridge=0.0032,
                closed=False, groove_mat=MAT_GAMBESON, skirt_depth=-0.0040,
            )
            add_rivet(bm, pts_sh[2] + nrms_sh[2] * 0.0036, nrms_sh[2], radius=0.0032, height=0.0028, mat_index=MAT_BRONZE)
            add_rivet(bm, pts_sh[-3] + nrms_sh[-3] * 0.0036, nrms_sh[-3], radius=0.0032, height=0.0028, mat_index=MAT_BRONZE)
    else:
        # ------------------------------------------------------------------
        # GIRL (IMG 2 + IMG 4 + IMG 6 FIX):
        #   Anatomical mandarin leather collar hugging real `Superhero_Female` neck (`cy=+0.046`!),
        #   flared base sunk seamlessly into trapezius/clavicles (ZERO rear slit!), graceful teardrop/V opening,
        #   and subtle antique-bronze top edge piping + side micro-rivets!
        # ------------------------------------------------------------------
        z_g0 = 1.464
        z_g1 = 1.542
        nu_open = 44
        ang_gap = 0.24
        g_prof = [
            (0.00, 0.022, MAT_LEATHER),   # Flared skirt sunk seamlessly into trapezius/clavicles (ZERO rear slit!)
            (0.14, 0.011, MAT_LEATHER),
            (0.32, 0.006, MAT_LEATHER),
            (0.90, 0.007, MAT_LEATHER),
            (1.00, 0.008, MAT_LEATHER),
            (1.00, 0.003, MAT_LEATHER),
            (0.86, 0.002, MAT_LEATHER),
            (0.10, -0.002, MAT_GAMBESON),
        ]
        g_rings = []
        for vt, ro, _ in g_prof:
            row = []
            for iu in range(nu_open):
                t = iu / (nu_open - 1)
                ang = ang_gap + t * (2.0 * math.pi - 2.0 * ang_gap)
                if ang > math.pi:
                    ang -= 2.0 * math.pi
                if vt == 0.0:
                    p = _neck_point(ang, z_g0 - 0.016, cfg, rig_id=rig_id, r_off=ro)
                else:
                    z_cur = z_g0 + vt * (z_g1 - z_g0)
                    p = _neck_point(ang, z_cur, cfg, rig_id=rig_id, r_off=ro)
                    flare = 0.003 * (vt ** 1.4)
                    p.x += math.sin(ang) * flare
                    p.y -= math.cos(ang) * flare
                row.append(bm.verts.new(p))
            g_rings.append(row)

        for lv in range(len(g_prof) - 1):
            m_idx = g_prof[lv][2]
            for iu in range(nu_open - 1):
                bm.faces.new((g_rings[lv][iu], g_rings[lv][iu + 1], g_rings[lv + 1][iu + 1], g_rings[lv + 1][iu])).material_index = m_idx

        # Subtle antique-bronze top trim piping on Girl's collar (refined feminine nod to Man's gorget!)
        pts_ct, nrms_ct = [], []
        for iu in range(nu_open):
            t = iu / (nu_open - 1)
            ang = ang_gap + t * (2.0 * math.pi - 2.0 * ang_gap)
            if ang > math.pi:
                ang -= 2.0 * math.pi
            p = _neck_point(ang, z_g1, cfg, rig_id=rig_id, r_off=0.0085)
            p.x += math.sin(ang) * 0.003
            p.y -= math.cos(ang) * 0.003
            pts_ct.append(p)
            nrms_ct.append(Vector((math.sin(ang), -math.cos(ang), 0.25)).normalized())
        sweep_stepped_plate(
            bm, pts_ct, nrms_ct, [0.0020] * len(pts_ct), mat_index=MAT_BRONZE,
            thick_edge=0.0018, thick_groove=0.0016, thick_ridge=0.0026,
            closed=False, groove_mat=MAT_DARK_BRONZE,
        )
        # Subtle micro-rivets on left/right collar sides
        for sgn_r in (-1.0, 1.0):
            pr = _neck_point(sgn_r * 1.15, 1.515, cfg, rig_id=rig_id, r_off=0.0085)
            add_rivet(bm, pr, Vector((sgn_r, -0.35, 0.05)).normalized(), radius=0.0022, height=0.0020, mat_index=MAT_BRONZE)

        # Smooth rolled ALL-LEATHER teardrop/V collar lapel blended continuously onto smooth chest BVH!
        z_apex = 1.374
        for sgn in (-1.0, 1.0):
            pts_v, nrms_v = [], []
            p_top_l = _neck_point(sgn * ang_gap, z_g1, cfg, rig_id=rig_id, r_off=0.0075)
            p_mid_l = _neck_point(sgn * ang_gap * 0.92, z_g0 + 0.012, cfg, rig_id=rig_id, r_off=0.0085)
            p_bot_l = _torso_point(sgn * 0.012, z_apex, cfg, rig_id=rig_id, r_off=0.0040)
            for k in range(18):
                t = k / 17.0
                # Quadratic Bezier curve through collar tip -> collar base -> chest apex (ZERO kink!)
                raw = ((1 - t) ** 2) * p_top_l + 2 * (1 - t) * t * p_mid_l + (t ** 2) * p_bot_l
                n_def = Vector((sgn * 0.20, -0.95, 0.18)).normalized()
                ps, ns = _project_surface(raw, n_def, rig_id=rig_id, r_off=0.0032)
                # Smoothly blend from free-standing collar tip (t=0..0.30) onto chest surface (t=0.50..1.0)
                w_proj = max(0.0, min(1.0, (t - 0.22) / 0.30))
                w_proj = w_proj * w_proj * (3.0 - 2.0 * w_proj)
                pts_v.append(raw.lerp(ps, w_proj))
                nrms_v.append(n_def.lerp(ns, w_proj).normalized())
            sweep_stepped_plate(
                bm, pts_v, nrms_v, [0.0044] * len(pts_v), mat_index=MAT_LEATHER,
                thick_edge=0.0022, thick_groove=0.0024, thick_ridge=0.0034,
                closed=False, groove_mat=MAT_LEATHER, skirt_depth=-0.0035,
            )

        # SHOULDER LEATHER STRAPS PROJECTED 1:1 ON REAL BVH (ZERO sinking/cut-off!)
        for sgn in (-1.0, 1.0):
            pts_sh, nrms_sh = [], []
            p_f = _torso_point(sgn * 0.72, 1.426, cfg, rig_id=rig_id, r_off=0.0072)
            p_b = _torso_point(math.pi - sgn * 0.68, 1.434, cfg, rig_id=rig_id, r_off=0.0072)
            p_top = Vector((sgn * 0.114, 0.044, 1.514))
            for k in range(17):
                t = k / 16.0
                raw = ((1 - t) ** 2) * p_f + 2 * (1 - t) * t * p_top + (t ** 2) * p_b
                fb_n = Vector((sgn * 0.18, -0.75 * (1 - t) + 0.75 * t, 0.88)).normalized()
                ps, ns = _project_surface(raw, fb_n, rig_id=rig_id, r_off=0.0068)
                pts_sh.append(ps)
                nrms_sh.append(ns)
            sweep_stepped_plate(
                bm, pts_sh, nrms_sh, [0.0125] * len(pts_sh), mat_index=MAT_LEATHER,
                thick_edge=0.0022, thick_groove=0.0018, thick_ridge=0.0030,
                closed=False, groove_mat=MAT_GAMBESON, skirt_depth=-0.0045,
            )
            # Front & Rear matching antique-gold clasps anchoring strap into vest border
            add_buckle(bm, p_f + Vector((0.0, -0.003, 0.003)), Vector((sgn * 0.3, -0.9, 0.3)).normalized(),
                       Vector((0.0, 0.2, 1.0)).normalized(), width=0.009, height=0.024, thick=0.0032,
                       mat_index=MAT_BRONZE, mat_dark=MAT_DARK_BRONZE)
            add_buckle(bm, p_b + Vector((0.0, +0.003, 0.003)), Vector((sgn * 0.3, +0.9, 0.3)).normalized(),
                       Vector((0.0, -0.2, 1.0)).normalized(), width=0.009, height=0.024, thick=0.0032,
                       mat_index=MAT_BRONZE, mat_dark=MAT_DARK_BRONZE)

        # TAILORED VERTICAL CORSET SEAMS (IMG 8)
        for sgn in (-1.0, 1.0):
            for ang_seam in (0.62, 1.18, 2.38):
                pts_sm, nrms_sm = [], []
                for k in range(10):
                    t = k / 9.0
                    z_s = (z0 - 0.008) + t * (1.250 - (z0 - 0.008))
                    pts_sm.append(_torso_point(sgn * ang_seam, z_s, cfg, rig_id=rig_id, r_off=0.0014))
                    nrms_sm.append(_torso_normal(sgn * ang_seam, z_s, cfg, rig_id=rig_id))
                _add_fine_leather_seam(bm, pts_sm, nrms_sm, hw=0.0015)

    # TUCKED LOWER WAIST UNDER-TUNIC EXTENSION (BOTH Girl & Man!):
    # Tucks cleanly INSIDE AmberPants belt (`r_off = -0.006` below `z0 - 0.010` down to `z0 - 0.090`),
    # so it NEVER clips AmberPants belt (IMG 5 FIX!) AND seals the waist 100% in Solo AmberArmor!
    z_p0 = z0 + 0.004
    z_p1 = z0 - 0.088
    nu_pep = 48
    nv_pep = 6
    pep_rings = []
    for iv in range(nv_pep):
        vt = iv / (nv_pep - 1)
        z_cur = z_p0 + vt * (z_p1 - z_p0)
        row = []
        for iu in range(nu_pep):
            ang = -math.pi + (iu / nu_pep) * 2.0 * math.pi
            # Tuck cleanly inward (-6 mm) below waist belt line so ZERO overlap with AmberPants belt!
            r_tuck = 0.001 * (1.0 - vt) - 0.006 * vt
            p = _torso_point(ang, max(z0 - 0.008, z_cur), cfg, rig_id=rig_id, r_off=r_tuck)
            p.z = z_cur
            row.append(bm.verts.new(p))
        pep_rings.append(row)
    for iv in range(nv_pep - 1):
        for iu in range(nu_pep):
            iu2 = (iu + 1) % nu_pep
            bm.faces.new((pep_rings[iv][iu], pep_rings[iv][iu2], pep_rings[iv + 1][iu2], pep_rings[iv + 1][iu])).material_index = MAT_LEATHER

    # UNIFIED GLOBAL SIDE WAIST STRAPS (`MAT_GAMBESON` + `MAT_DARK_BRONZE` + `MAT_BRONZE` buckles)
    strap_zs = [z0 + 0.036, z0 + 0.082] if rig_id == "girl" else [z0 + 0.056]
    ang_st_start = 0.34 if rig_id == "girl" else 0.54
    ang_st_span = 2.42 if rig_id == "girl" else 2.02
    for z_st in strap_zs:
        for sgn in (-1.0, 1.0):
            pts_st, nrms_st, hws_st = [], [], []
            for k in range(15):
                t = k / 14.0
                ang = sgn * (ang_st_start + t * ang_st_span)
                pts_st.append(_torso_point(ang, z_st, cfg, rig_id=rig_id, r_off=0.0042))
                nrms_st.append(_torso_normal(ang, z_st, cfg, rig_id=rig_id))
                hws_st.append(0.0085 if rig_id == "girl" else 0.0115)
            sweep_stepped_plate(
                bm, pts_st, nrms_st, hws_st, mat_index=MAT_GAMBESON,
                thick_edge=0.0028, thick_groove=0.0018, thick_ridge=0.0038,
                closed=False, groove_mat=MAT_DARK_BRONZE, skirt_depth=-0.002,
            )
            ang_bk = sgn * 0.92
            p_bk = _torso_point(ang_bk, z_st, cfg, rig_id=rig_id, r_off=0.0082)
            n_bk = _torso_normal(ang_bk, z_st, cfg, rig_id=rig_id)
            p_bk2 = _torso_point(ang_bk + sgn * 0.06, z_st, cfg, rig_id=rig_id, r_off=0.0082)
            t_bk = (p_bk2 - p_bk).normalized()
            add_buckle(bm, p_bk, n_bk, t_bk, width=0.014, height=0.020, thick=0.0036, mat_index=MAT_BRONZE, mat_dark=MAT_DARK_BRONZE)


# ==============================================================================
# PIECE 2: COHESIVE CUIRASS PLATES ON REAL BVH (1:1 DREAM TARGETS — ZERO GAPS!)
# ==============================================================================
def _build_amber_cuirass_plates(bm, cfg, rig_id="girl"):
    z0 = cfg["z_bot"]
    zc = cfg["z_chest"]
    zn = cfg["z_neck"]
    zs = zn - 0.072

    if rig_id == "girl":
        # ------------------------------------------------------------------
        # GIRL (Option A — 1:1 IMG 3, 4, 6):
        #   Shared `_vest_z_bounds(ang)` drives BOTH the carbon vest backing AND
        #   the inward-offset bust & scapula gems -> UNIFORM carbon band, ZERO corner gaps,
        #   exact "angry-owl" front brow (`\ /`), parallel back trapezoid scapula!
        # ------------------------------------------------------------------
        def _vest_z_bounds(ang):
            # Wrap angle cleanly into [-pi, +pi] so back-left & back-right are 100% mirror-symmetrical!
            ang_w = (ang + math.pi) % (2.0 * math.pi) - math.pi
            a = abs(ang_w)
            # TOP EDGE:
            #   Front (0 -> 0.72): sharp "angry-owl" diagonal rising from cleavage V (1.372) -> peak (1.428)!
            #   Side (0.72 -> 1.15 -> 2.02): sweeps cleanly under armpit (1.318)
            #   Back (2.02 -> 2.46 -> pi): rises to scapula outer corner (1.434), gentle V-dip to spine (1.404)!
            if a < 0.72:
                t = a / 0.72
                zt = 1.372 * (1.0 - t) + 1.428 * t
            elif a < 1.15:
                t = (a - 0.72) / (1.15 - 0.72)
                zt = 1.428 * (1.0 - t) + 1.318 * t
            elif a < 2.02:
                zt = 1.318
            elif a < 2.46:
                t = (a - 2.02) / (2.46 - 2.02)
                zt = 1.318 * (1.0 - t) + 1.434 * t
            else:
                t = (a - 2.46) / (math.pi - 2.46)
                zt = 1.434 * (1.0 - t) + 1.404 * t

            # BOTTOM EDGE:
            #   Front (0 -> 0.34 -> 0.76 -> 1.15): sharp V-point around elongated diamond (1.214),
            #     rises to inverted-V junction (1.258) where abdomen plastron fuses cleanly,
            #     curves softly under bust (1.248) -> under-arm band (1.262)
            #   Back (2.05 -> 2.48 -> pi): drops along scapula bottom (1.252) -> rises to spine V (1.280) (IMG 6!)
            if a < 0.34:
                t = a / 0.34
                zb = 1.214 * (1.0 - t) + 1.258 * t
            elif a < 0.76:
                t = (a - 0.34) / (0.76 - 0.34)
                zb = 1.258 * (1.0 - t) + 1.248 * t
            elif a < 2.05:
                t = (a - 0.76) / (2.05 - 0.76)
                zb = 1.248 + 0.014 * math.sin(t * math.pi)
            elif a < 2.48:
                t = (a - 2.05) / (2.48 - 2.05)
                zb = 1.262 * (1.0 - t) + 1.252 * t
            else:
                t = (a - 2.48) / (math.pi - 2.48)
                zb = 1.252 * (1.0 - t) + 1.280 * t
            return zb, zt

        # 1. SOLID 360° DARK-CARBON VEST BACKING (`MAT_DARK_BRONZE`)
        nu_v = 72
        nv_v = 10
        v_top_rings, v_bot_rings = [], []
        for iv in range(nv_v):
            vt = iv / (nv_v - 1)
            r_top, r_bot = [], []
            for iu in range(nu_v):
                ang = -math.pi + (iu / nu_v) * 2.0 * math.pi
                zb, zt = _vest_z_bounds(ang)
                z_cur = zb + vt * (zt - zb)
                r_top.append(bm.verts.new(_torso_point(ang, z_cur, cfg, rig_id=rig_id, r_off=0.0062)))
                r_bot.append(bm.verts.new(_torso_point(ang, z_cur, cfg, rig_id=rig_id, r_off=0.0010)))
            v_top_rings.append(r_top)
            v_bot_rings.append(r_bot)

        for iv in range(nv_v - 1):
            for iu in range(nu_v):
                iu2 = (iu + 1) % nu_v
                bm.faces.new((v_top_rings[iv][iu], v_top_rings[iv][iu2], v_top_rings[iv + 1][iu2], v_top_rings[iv + 1][iu])).material_index = MAT_DARK_BRONZE
                bm.faces.new((v_bot_rings[iv][iu], v_bot_rings[iv + 1][iu], v_bot_rings[iv + 1][iu2], v_bot_rings[iv][iu2])).material_index = MAT_DARK_BRONZE
        for iu in range(nu_v):
            iu2 = (iu + 1) % nu_v
            bm.faces.new((v_bot_rings[0][iu], v_bot_rings[0][iu2], v_top_rings[0][iu2], v_top_rings[0][iu])).material_index = MAT_DARK_BRONZE
            bm.faces.new((v_top_rings[-1][iu], v_top_rings[-1][iu2], v_bot_rings[-1][iu2], v_bot_rings[-1][iu])).material_index = MAT_DARK_BRONZE

        # 2. ONE CRISP ANTIQUE-GOLD OUTER BORDER framing Top & Bottom of the carbon vest
        for is_top in (True, False):
            pts_b, nrms_b = [], []
            for iu in range(nu_v):
                ang = -math.pi + (iu / nu_v) * 2.0 * math.pi
                zb, zt = _vest_z_bounds(ang)
                z_cur = zt if is_top else zb
                pts_b.append(_torso_point(ang, z_cur, cfg, rig_id=rig_id, r_off=0.0068))
                nrms_b.append(_torso_normal(ang, z_cur, cfg, rig_id=rig_id))
            sweep_stepped_plate(
                bm, pts_b, nrms_b, [0.0040] * nu_v, mat_index=MAT_BRONZE,
                thick_edge=0.0034, thick_groove=0.0030, thick_ridge=0.0048,
                closed=True, groove_mat=MAT_BRONZE,
            )

        # Forged-gold V-shield emblem at the upper front cleavage apex (IMG 3!)
        sh_pts = [
            _torso_point(0.0, 1.374, cfg, rig_id=rig_id, r_off=0.0105),
            _torso_point(+0.11, 1.383, cfg, rig_id=rig_id, r_off=0.0102),
            _torso_point(0.0, 1.344, cfg, rig_id=rig_id, r_off=0.0116),
            _torso_point(-0.11, 1.383, cfg, rig_id=rig_id, r_off=0.0102),
        ]
        bm.faces.new(tuple(bm.verts.new(p) for p in sh_pts)).material_index = MAT_BRONZE

        # 3. TWIN "ANGRY-OWL" BUST AMBER PLATES derived STRICTLY inside `_vest_z_bounds(ang)` (IMG 3!)
        #    Exact uniform carbon border all around -> ZERO corner gaps!
        for sgn in (-1.0, 1.0):
            # Parameterize u in [0..1] -> ang in [0.10..0.96], v in [0..1] -> z strictly inside [zb+11mm .. zt-11mm]
            bust_uv = [
                (0.00, 0.48),  # inner medial point next to central carbon X
                (0.28, 0.94),  # slanted angry-owl inner brow
                (0.72, 1.00),  # sharp angry-owl outer peak (matches vest peak at ang=0.72!)
                (1.00, 0.62),  # outer sweep
                (0.92, 0.16),  # lower outer round cup
                (0.56, 0.00),  # lower cup base
                (0.18, 0.14),  # lower medial curve
            ]

            def _bust_pt(u, v, r, _sgn=sgn):
                ang = _sgn * (0.10 + u * 0.86)
                zb, zt = _vest_z_bounds(ang)
                z = (zb + 0.011) + v * max(0.02, (zt - 0.011) - (zb + 0.011))
                return _torso_point(ang, z, cfg, rig_id=rig_id, r_off=r)

            def _bust_nrm(u, v, _sgn=sgn):
                ang = _sgn * (0.10 + u * 0.86)
                zb, zt = _vest_z_bounds(ang)
                z = (zb + 0.011) + v * max(0.02, (zt - 0.011) - (zb + 0.011))
                return _torso_normal(ang, z, cfg, rig_id=rig_id)

            _add_vest_inlaid_amber_gem(
                bm, bust_uv, eval_pt=_bust_pt, eval_nrm=_bust_nrm,
                r_base=0.0124, crown=0.0175, bezel_hw=0.0034,
                subdiv_per_edge=3, flip_winding=(sgn < 0),
                rivet_uvs=[(0.70, 0.86), (0.86, 0.24)],  # Gold corner rivets (IMG 3!)
            )

        # 4. ELONGATED CENTRAL STERNUM DIAMOND GEM (IMG 3 & IMG 4!)
        stern_poly = [(0.0, 1.0), (0.66, 0.0), (0.0, -1.0), (-0.66, 0.0)]
        _add_vest_inlaid_amber_gem(
            bm, stern_poly,
            eval_pt=lambda u, v, r: _torso_point(u * 0.115, 1.280 + v * 0.048, cfg, rig_id=rig_id, r_off=r),
            eval_nrm=lambda u, v: _torso_normal(u * 0.115, 1.280 + v * 0.048, cfg, rig_id=rig_id),
            r_base=0.0124, crown=0.0125, bezel_hw=0.0032,
            subdiv_per_edge=2,
        )

        # 5. TWIN BACK SCAPULA TRAPEZOID PLATES strictly parallel to back vest border + 4 corner rivets (IMG 6!)
        for sgn in (-1.0, 1.0):
            scap_uv = [
                (0.00, 0.96),  # inner spine top
                (0.66, 1.00),  # outer shoulder top
                (1.00, 0.56),  # outer mid
                (0.84, 0.04),  # outer bottom
                (0.00, 0.00),  # inner spine bottom
            ]

            def _scap_pt(u, v, r, _sgn=sgn):
                ang = math.pi - _sgn * (0.09 + u * 0.86)
                zb, zt = _vest_z_bounds(ang)
                z = (zb + 0.011) + v * max(0.02, (zt - 0.011) - (zb + 0.011))
                return _torso_point(ang, z, cfg, rig_id=rig_id, r_off=r)

            def _scap_nrm(u, v, _sgn=sgn):
                ang = math.pi - _sgn * (0.09 + u * 0.86)
                zb, zt = _vest_z_bounds(ang)
                z = (zb + 0.011) + v * max(0.02, (zt - 0.011) - (zb + 0.011))
                return _torso_normal(ang, z, cfg, rig_id=rig_id)

            _add_vest_inlaid_amber_gem(
                bm, scap_uv, eval_pt=_scap_pt, eval_nrm=_scap_nrm,
                r_base=0.0102, crown=0.0125, bezel_hw=0.0034,
                subdiv_per_edge=3, flip_winding=(sgn > 0),
                rivet_uvs=[(0.12, 0.88), (0.64, 0.88), (0.76, 0.14), (0.12, 0.12)],  # 4 corner rivets (IMG 6!)
            )

        # 6. HOURGLASS ABDOMINAL & LUMBAR V-PLASTRON SEAMLESSLY FUSED UNDER VEST + 12 GOLD RIVETS (IMG 4!)
        z_ab_bot = z0 - 0.014
        # Hourglass width curve: wider at top (0.42), cinched at waist mid (0.31), slight flare lower (0.34), V-tip bottom
        ab_uv = [
            (-1.00, 1.00), (0.00, 1.00), (1.00, 1.00),
            (0.84, 0.34), (0.78, -0.05), (0.86, -0.58),
            (0.00, -1.00),
            (-0.86, -0.58), (-0.78, -0.05), (-0.84, 0.34),
        ]
        for is_back in (False, True):
            ang_off = math.pi if is_back else 0.0
            aw_max = 0.36 if is_back else 0.35
            cr_ab = 0.0095 if is_back else 0.0110

            def _ab_pt(u, v, r, _ao=ang_off, _aw=aw_max):
                # Map top edge (`v = +1`) directly flush onto the lower edge of the vest (`zb - 0.001`)!
                ang = _ao + u * _aw
                zb_vest, _ = _vest_z_bounds(ang)
                z_top_u = zb_vest - 0.004
                tv = 0.5 * (v + 1.0)  # 0 at bottom tip -> 1 at vest junction
                z_cur = z_ab_bot + tv * (z_top_u - z_ab_bot)
                return _torso_point(ang, z_cur, cfg, rig_id=rig_id, r_off=r)

            def _ab_nrm(u, v, _ao=ang_off, _aw=aw_max):
                ang = _ao + u * _aw
                zb_vest, _ = _vest_z_bounds(ang)
                z_top_u = zb_vest - 0.004
                tv = 0.5 * (v + 1.0)
                z_cur = z_ab_bot + tv * (z_top_u - z_ab_bot)
                return _torso_normal(ang, z_cur, cfg, rig_id=rig_id)

            # 12 symmetrical gold rivets along the 3 chevron edges (6 per side — exact IMG 4!)
            ab_rivets = []
            for rv in (0.76, 0.42, 0.16, -0.18, -0.36, -0.66):
                ru_edge = 0.72 if abs(rv) < 0.3 else 0.80
                ab_rivets.append((-ru_edge, rv))
                ab_rivets.append((+ru_edge, rv))

            _add_vest_inlaid_amber_gem(
                bm, ab_uv, eval_pt=_ab_pt, eval_nrm=_ab_nrm,
                r_base=0.0056, crown=cr_ab, bezel_hw=0.0044,
                subdiv_per_edge=2, flip_winding=False,
                rivet_uvs=ab_rivets,
            )

            # 2 delicate thin pure-gold V-seam dividers cleanly inside the hourglass plastron (IMG 4!)
            for v_div in (0.28, -0.22):
                pts_d, nrms_d = [], []
                u_lim = 0.78
                for k in range(11):
                    u = -u_lim + 2.0 * u_lim * (k / 10.0)
                    v_cur = v_div - 0.24 * (1.0 - abs(u) / u_lim)
                    r_d = 0.0056 + cr_ab * (0.96 - 0.48 * (abs(u) / u_lim)) + 0.0016
                    pts_d.append(_ab_pt(u, v_cur, r_d))
                    nrms_d.append(_ab_nrm(u, v_cur))
                sweep_stepped_plate(
                    bm, pts_d, nrms_d, [0.0018] * len(pts_d), mat_index=MAT_BRONZE,
                    thick_edge=0.0014, thick_groove=0.0014, thick_ridge=0.0022,
                    closed=False, groove_mat=MAT_BRONZE,
                )
    else:
        # ------------------------------------------------------------------
        # MAN (Dream Target v2 — v9.0 2-LAYER UNIFIED ARCHITECTURE, 1:1 CROPS 1–4!):
        #   LAYER 1 (Outer Upper Cuirass Vest, `r_outer = 0.0150`, `r_inner = 0.0098`):
        #     - ONE continuous 360° dark-bronze vest shell connecting Gorget + Pectorals +
        #       Sternum Diamond + Side Rib Flanks + Dorsal Scapulae with ZERO neck gap!
        #     - Continuous overhanging lower chevron edge (`^` front & back center, dipping
        #       at outer pectorals/scapulae, wrapping smoothly around the ribs with side buckles).
        #   LAYER 2 (Inner Lower Plastron, `r_base = 0.0052` — tucked 9 mm UNDER Layer 1!):
        #     - Front: Wide hourglass split abdominal plates emerging visibly from UNDERNEATH
        #       the overhanging pectoral chevron (dark V-recess at center + 3 rivets/side).
        #     - Back: Wide hourglass lumbar shield with DOWNWARD-V (`\ /`) top edge tucked
        #       UNDERNEATH the overhanging dorsal `^` arch (exact dark central diamond cutout!).
        # ------------------------------------------------------------------
        def _man_vest_z_bounds(ang):
            ang_w = (ang + math.pi) % (2.0 * math.pi) - math.pi
            a = abs(ang_w)
            # TOP EDGE: rises FLUSH into the gorget base front (1.514..1.528) & back (1.522..1.530)!
            if a < 0.36:
                t = a / 0.36
                zt = 1.512 * (1.0 - t) + 1.528 * t
            elif a < 0.78:
                zt = 1.528
            elif a < 1.15:
                t = (a - 0.78) / (1.15 - 0.78)
                zt = 1.528 * (1.0 - t) + 1.388 * t
            elif a < 2.00:
                t = (a - 1.15) / (2.00 - 1.15)
                zt = 1.388 - 0.012 * math.sin(t * math.pi)
            elif a < 2.38:
                t = (a - 2.00) / (2.38 - 2.00)
                zt = 1.388 * (1.0 - t) + 1.530 * t
            else:
                t = (a - 2.38) / (math.pi - 2.38)
                zt = 1.530 * (1.0 - t) + 1.520 * t

            # BOTTOM EDGE: bold overhanging chevron (`^` front center, V-dip under pectorals,
            # continuous lower rib band, V-dip under scapulae, `^` back center!)
            if a < 0.56:
                t = a / 0.56
                zb = 1.336 * (1.0 - t) + 1.290 * t
            elif a < 1.05:
                t = (a - 0.56) / (1.05 - 0.56)
                zb = 1.290 * (1.0 - t) + 1.266 * t
            elif a < 2.08:
                zb = 1.266
            elif a < 2.54:
                t = (a - 2.08) / (2.54 - 2.08)
                zb = 1.266 * (1.0 - t) + 1.284 * t
            else:
                t = (a - 2.54) / (math.pi - 2.54)
                zb = 1.284 * (1.0 - t) + 1.328 * t
            return zb, zt

        # 1. LAYER 1 — SOLID 360° DARK-CARBON UPPER CUIRASS VEST (`r_outer=0.0146`, `r_inner=0.0102`)
        nu_v = 72
        nv_v = 10
        v_top_rings, v_bot_rings = [], []
        for iv in range(nv_v):
            vt = iv / (nv_v - 1)
            r_top, r_bot = [], []
            for iu in range(nu_v):
                ang = -math.pi + (iu / nu_v) * 2.0 * math.pi
                zb, zt = _man_vest_z_bounds(ang)
                z_cur = zb + vt * (zt - zb)
                r_top.append(bm.verts.new(_torso_point(ang, z_cur, cfg, rig_id=rig_id, r_off=0.0146)))
                r_bot.append(bm.verts.new(_torso_point(ang, z_cur, cfg, rig_id=rig_id, r_off=0.0102)))
            v_top_rings.append(r_top)
            v_bot_rings.append(r_bot)

        for iv in range(nv_v - 1):
            for iu in range(nu_v):
                iu2 = (iu + 1) % nu_v
                bm.faces.new((v_top_rings[iv][iu], v_top_rings[iv][iu2], v_top_rings[iv + 1][iu2], v_top_rings[iv + 1][iu])).material_index = MAT_DARK_BRONZE
                bm.faces.new((v_bot_rings[iv][iu], v_bot_rings[iv + 1][iu], v_bot_rings[iv + 1][iu2], v_bot_rings[iv][iu2])).material_index = MAT_DARK_BRONZE
        for iu in range(nu_v):
            iu2 = (iu + 1) % nu_v
            bm.faces.new((v_bot_rings[0][iu], v_bot_rings[0][iu2], v_top_rings[0][iu2], v_top_rings[0][iu])).material_index = MAT_DARK_BRONZE
            bm.faces.new((v_top_rings[-1][iu], v_top_rings[-1][iu2], v_bot_rings[-1][iu2], v_bot_rings[-1][iu])).material_index = MAT_DARK_BRONZE

        # 2. CONTINUOUS ANTIQUE-GOLD OUTER RIM framing Top (gorget junction) & Bottom (overhanging chevron)
        for is_top in (True, False):
            pts_b, nrms_b = [], []
            for iu in range(nu_v):
                ang = -math.pi + (iu / nu_v) * 2.0 * math.pi
                zb, zt = _man_vest_z_bounds(ang)
                z_cur = zt if is_top else zb
                pts_b.append(_torso_point(ang, z_cur, cfg, rig_id=rig_id, r_off=0.0156))
                nrms_b.append(_torso_normal(ang, z_cur, cfg, rig_id=rig_id))
            sweep_stepped_plate(
                bm, pts_b, nrms_b, [0.0048] * nu_v, mat_index=MAT_BRONZE,
                thick_edge=0.0038, thick_groove=0.0032, thick_ridge=0.0054,
                closed=True, groove_mat=MAT_BRONZE,
            )

        # 3. FRONT PECTORALS + BACK SCAPULAE + CONTINUOUS SIDE FLANKS inlaid ON Layer 1 (`r_base=0.0168`)
        for sgn in (-1.0, 1.0):
            # 3a. FRONT PECTORAL strictly inside `_man_vest_z_bounds` with snug diamond cutout (Crop 1!)
            pec_uv = [
                (0.00, 0.96),  # inner-top right next to gorget V-crest
                (0.74, 1.00),  # outer-top shoulder edge
                (1.00, 0.68),  # outer shoulder drop
                (0.98, 0.14),  # outer-bottom corner meeting rib flank
                (0.56, 0.00),  # lower pectoral chevron point
                (0.00, 0.04),  # inner-bottom V-point below sternum diamond
                (0.22, 0.50),  # snug angled inner cutout hugging sternum diamond (Crop 1!)
            ]

            def _mpec_pt(u, v, r, _sgn=sgn):
                ang = _sgn * (0.09 + u * 0.90)
                zb, zt = _man_vest_z_bounds(ang)
                z = (zb + 0.012) + v * max(0.02, (zt - 0.012) - (zb + 0.012))
                return _torso_point(ang, z, cfg, rig_id=rig_id, r_off=r)

            def _mpec_nrm(u, v, _sgn=sgn):
                ang = _sgn * (0.09 + u * 0.90)
                zb, zt = _man_vest_z_bounds(ang)
                z = (zb + 0.012) + v * max(0.02, (zt - 0.012) - (zb + 0.012))
                return _torso_normal(ang, z, cfg, rig_id=rig_id)

            _add_vest_inlaid_amber_gem(
                bm, pec_uv, eval_pt=_mpec_pt, eval_nrm=_mpec_nrm,
                r_base=0.0168, crown=0.0165, bezel_hw=0.0038,
                subdiv_per_edge=3, flip_winding=(sgn < 0),
                rivet_uvs=[(0.12, 0.88), (0.82, 0.82), (0.84, 0.18), (0.14, 0.14)],
            )

            # 3b. CONTINUOUS SIDE RIBCAGE FLANK INLAY seamlessly integrated into Layer 1 (Crops 3 & 4!)
            flank_uv = [
                (0.00, 0.92),
                (0.50, 1.00),
                (1.00, 0.92),
                (0.96, 0.04),
                (0.50, 0.00),
                (0.04, 0.04),
            ]

            def _mflank_pt(u, v, r, _sgn=sgn):
                ang = _sgn * (1.06 + u * 1.02)
                zb, zt = _man_vest_z_bounds(ang)
                z = (zb + 0.012) + v * max(0.02, (zt - 0.012) - (zb + 0.012))
                return _torso_point(ang, z, cfg, rig_id=rig_id, r_off=r)

            def _mflank_nrm(u, v, _sgn=sgn):
                ang = _sgn * (1.06 + u * 1.02)
                zb, zt = _man_vest_z_bounds(ang)
                z = (zb + 0.012) + v * max(0.02, (zt - 0.012) - (zb + 0.012))
                return _torso_normal(ang, z, cfg, rig_id=rig_id)

            _add_vest_inlaid_amber_gem(
                bm, flank_uv, eval_pt=_mflank_pt, eval_nrm=_mflank_nrm,
                r_base=0.0164, crown=0.0095, bezel_hw=0.0036,
                subdiv_per_edge=2, flip_winding=(sgn < 0),
                rivet_uvs=[(0.14, 0.18), (0.86, 0.18)],
            )

            # 3c. LARGE TALL BACK DORSAL / SCAPULA PLATES rising FLUSH to gorget base (Crop 2!)
            scap_uv = [
                (0.00, 0.98),  # inner spine top right under gorget!
                (0.74, 1.00),  # outer shoulder top
                (1.00, 0.64),  # outer shoulder drop
                (0.96, 0.08),  # outer-bottom corner meeting rib flank
                (0.56, 0.00),  # diagonal lower-outer point
                (0.00, 0.04),  # inner-bottom spine point forming inverted-V `^` arch!
            ]

            def _mscap_pt(u, v, r, _sgn=sgn):
                ang = math.pi - _sgn * (0.08 + u * 0.90)
                zb, zt = _man_vest_z_bounds(ang)
                z = (zb + 0.012) + v * max(0.02, (zt - 0.012) - (zb + 0.012))
                return _torso_point(ang, z, cfg, rig_id=rig_id, r_off=r)

            def _mscap_nrm(u, v, _sgn=sgn):
                ang = math.pi - _sgn * (0.08 + u * 0.90)
                zb, zt = _man_vest_z_bounds(ang)
                z = (zb + 0.012) + v * max(0.02, (zt - 0.012) - (zb + 0.012))
                return _torso_normal(ang, z, cfg, rig_id=rig_id)

            _add_vest_inlaid_amber_gem(
                bm, scap_uv, eval_pt=_mscap_pt, eval_nrm=_mscap_nrm,
                r_base=0.0192, crown=0.0145, bezel_hw=0.0038,
                subdiv_per_edge=4, flip_winding=(sgn > 0),
                rivet_uvs=[(0.12, 0.88), (0.78, 0.86), (0.58, 0.14), (0.12, 0.14)],
            )

        # 3d. TALL CENTRAL STERNUM DIAMOND inlaid in Layer 1 + CENTRAL BACK GOLD SPINE BAR (Crops 1 & 2!)
        stern_poly = [(0.0, 1.0), (0.78, 0.0), (0.0, -1.0), (-0.78, 0.0)]
        _add_vest_inlaid_amber_gem(
            bm, stern_poly,
            eval_pt=lambda u, v, r: _torso_point(u * 0.21, 1.422 + v * 0.066, cfg, rig_id=rig_id, r_off=r),
            eval_nrm=lambda u, v: _torso_normal(u * 0.21, 1.422 + v * 0.066, cfg, rig_id=rig_id),
            r_base=0.0176, crown=0.0145, bezel_hw=0.0038,
            subdiv_per_edge=2,
        )
        # Central vertical gold ridge along back spine between the two dorsal plates (Crop 2!)
        pts_sp, nrms_sp = [], []
        for k in range(10):
            t = k / 9.0
            z_sp = 1.334 + t * (1.516 - 1.334)
            pts_sp.append(_torso_point(math.pi, z_sp, cfg, rig_id=rig_id, r_off=0.0194))
            nrms_sp.append(_torso_normal(math.pi, z_sp, cfg, rig_id=rig_id))
        sweep_stepped_plate(
            bm, pts_sp, nrms_sp, [0.0046] * len(pts_sp), mat_index=MAT_BRONZE,
            thick_edge=0.0036, thick_groove=0.0030, thick_ridge=0.0052,
            closed=False, groove_mat=MAT_BRONZE,
        )

        # ------------------------------------------------------------------
        # LAYER 2 — INNER LOWER PLASTRON (`r_base = 0.0056`, tucked 9 mm UNDER Layer 1!)
        # ------------------------------------------------------------------
        # 4. FRONT WIDE SPLIT HOURGLASS ABDOMINAL PLATES tucked UNDER pectoral chevron (Crop 3!)
        for sgn in (-1.0, 1.0):
            ab_az = [
                (0.055, 1.288),  # inner-top V-recess below pectoral `^` arch (leaves dark V-window!)
                (0.42,  1.326),  # upper-mid tucked UNDERNEATH overhanging pectoral edge!
                (0.78,  1.306),  # wide outer-top tucked UNDERNEATH lower pectoral/flank overhang!
                (0.56,  1.228),  # hourglass waist cinch
                (0.56,  1.174),  # lower-outer corner cleanly above AmberPants belt!
                (0.055, 1.132),  # sharp central V-tip with ZERO belt clip!
            ]
            add_framed_amber_plate(
                bm, ab_az,
                eval_pt=lambda u, v, r, _s=sgn: _torso_point(_s * u, v, cfg, rig_id=rig_id, r_off=r),
                eval_nrm=lambda u, v, _s=sgn: _torso_normal(_s * u, v, cfg, rig_id=rig_id),
                r_base_fn=0.0056, crown=0.0102, frame_hw=0.0056,
                thick_edge=0.0034, thick_groove=0.0018, thick_ridge=0.0054,
                back_depth=0.0040, subdiv_per_edge=3, flip_winding=(sgn < 0),
                mat_crystal=MAT_CRYSTAL, mat_bronze=MAT_BRONZE, mat_dark=MAT_DARK_BRONZE,
            )
            # 3 crisp gold corner rivets per abdominal half (1 upper-outer + 2 bottom — exact Crop 3!)
            for ra, rz in ((0.64, 1.278), (0.46, 1.180), (0.14, 1.150)):
                add_rivet(bm, _torso_point(sgn * ra, rz, cfg, rig_id=rig_id, r_off=0.0112),
                          _torso_normal(sgn * ra, rz, cfg, rig_id=rig_id), radius=0.0026, height=0.0024, mat_index=MAT_BRONZE)

        # 5. BACK WIDE HOURGLASS LUMBAR SHIELD with DOWNWARD-V (`\ /`) TOP EDGE tucked UNDER dorsals (Crop 4!)
        lumb_az = [
            (-0.78, 1.304),  # wide top-left tucked UNDERNEATH overhanging dorsal/flank edge!
            (-0.40, 1.298),  # top-left diagonal slope tucked under dorsal
            (0.00,  1.262),  # DOWNWARD-V (`\ /`) center apex forming dark diamond cutout!
            (+0.40, 1.298),  # top-right diagonal slope tucked under dorsal
            (+0.78, 1.304),  # wide top-right tucked UNDERNEATH overhanging dorsal/flank edge!
            (+0.56, 1.226),  # hourglass waist cinch
            (+0.56, 1.174),  # lower-right corner cleanly above AmberPants belt!
            (0.00,  1.132),  # sharp bottom V-tip with ZERO belt clip!
            (-0.56, 1.174),  # lower-left corner
            (-0.56, 1.226),  # hourglass waist cinch
        ]
        add_framed_amber_plate(
            bm, lumb_az,
            eval_pt=lambda u, v, r: _torso_point(math.pi + u, v, cfg, rig_id=rig_id, r_off=r),
            eval_nrm=lambda u, v: _torso_normal(math.pi + u, v, cfg, rig_id=rig_id),
            r_base_fn=0.0056, crown=0.0102, frame_hw=0.0058,
            thick_edge=0.0034, thick_groove=0.0018, thick_ridge=0.0054,
            back_depth=0.0040, subdiv_per_edge=3,
            mat_crystal=MAT_CRYSTAL, mat_bronze=MAT_BRONZE, mat_dark=MAT_DARK_BRONZE,
        )
        # 4 crisp gold corner rivets on lumbar shield (2 upper-outer + 2 lower-outer — exact Crop 4!)
        for sgn_l in (-1.0, 1.0):
            for ra, rz in ((0.58, 1.274), (0.46, 1.180)):
                add_rivet(bm, _torso_point(math.pi + sgn_l * ra, rz, cfg, rig_id=rig_id, r_off=0.0112),
                          _torso_normal(math.pi + sgn_l * ra, rz, cfg, rig_id=rig_id), radius=0.0026, height=0.0024, mat_index=MAT_BRONZE)


# ==============================================================================
# PIECE 3: ARMOR PLATES ON REAL CONTINUOUS ARMS + SLEEVE SEAMS + GOLD RIVETS
# ==============================================================================
def _add_arm_strap(bm, abs_x, sgn, rig_id="girl", r_off=0.0052, hw=0.0085, buckle_theta=-math.pi * 0.5):
    pts, nrms, hws = [], [], []
    segs = 20
    for i in range(segs):
        th = (i / segs) * 2.0 * math.pi
        pts.append(_arm_pt(abs_x, th, sgn, rig_id=rig_id, r_off=r_off))
        nrms.append(_arm_nrm(abs_x, th, sgn, rig_id=rig_id))
        hws.append(hw)
    sweep_stepped_plate(
        bm, pts, nrms, hws, mat_index=MAT_GAMBESON,
        thick_edge=0.0028, thick_groove=0.0018, thick_ridge=0.0038,
        closed=True, groove_mat=MAT_DARK_BRONZE, skirt_depth=-0.002,
    )
    p_bk = _arm_pt(abs_x, buckle_theta, sgn, rig_id=rig_id, r_off=r_off + 0.0038)
    n_bk = _arm_nrm(abs_x, buckle_theta, sgn, rig_id=rig_id)
    p_bk2 = _arm_pt(abs_x, buckle_theta + 0.14, sgn, rig_id=rig_id, r_off=r_off + 0.0038)
    t_bk = (p_bk2 - p_bk).normalized()
    add_buckle(bm, p_bk, n_bk, t_bk, width=0.014, height=hw * 2.2, thick=0.0034, mat_index=MAT_BRONZE, mat_dark=MAT_DARK_BRONZE)


def _build_arm_armor_plates(bm, cfg, rig_id="girl"):
    ac = ARM_CFG[rig_id]

    for sgn in (-1.0, 1.0):
        # Fine tailored leather sleeve seam running along inner/ventral sleeve (IMG 10!)
        pts_sl, nrms_sl = [], []
        for k in range(16):
            t = k / 15.0
            ax = ac["x_sh_start"] + 0.05 + t * (ac["x_wrist"] - (ac["x_sh_start"] + 0.05))
            pts_sl.append(_arm_pt(ax, -1.65, sgn, rig_id=rig_id, r_off=0.0040))
            nrms_sl.append(_arm_nrm(ax, -1.65, sgn, rig_id=rig_id))
        _add_fine_leather_seam(bm, pts_sl, nrms_sl, hw=0.0016)

        # 1. 3-TIER CASCADING GOTHIC AMBER PAULDRONS + 2 GOLD RIVETS PER TIER (IMG 10 & 11!)
        x_sh = ac["x_sh_start"] + (0.042 if rig_id == "girl" else 0.048)
        if rig_id == "girl":
            lame_specs = [
                (x_sh + 0.072, x_sh + 0.145, 1.02, 0.011, 0.016, 0.0075, 0.022),
                (x_sh + 0.030, x_sh + 0.106, 1.18, 0.021, 0.027, 0.0095, 0.026),
                (x_sh - 0.032, x_sh + 0.070, 1.32, 0.030, 0.039, 0.0140, 0.022),
            ]
        else:
            lame_specs = [
                (x_sh + 0.088, x_sh + 0.172, 1.06, 0.012, 0.018, 0.0090, 0.026),
                (x_sh + 0.040, x_sh + 0.128, 1.22, 0.023, 0.030, 0.0110, 0.030),
                (x_sh - 0.036, x_sh + 0.086, 1.36, 0.033, 0.044, 0.0165, 0.026),
            ]

        for xin, xout, th_hw, r_in, r_out, cr, tip_ext in lame_specs:
            poly = [(-1.0, 1.0), (0.0, 1.0), (1.0, 1.0), (1.0, 0.18), (0.0, 0.0), (-1.0, 0.18)]

            def _pl_pt(u, v, r, _xi=xin, _xo=xout, _thw=th_hw, _te=tip_ext):
                th = u * _thw * (1.04 - 0.12 * v)
                x_top = _xi + 0.008 * (u * u)
                x_bot = _xo + _te * (1.0 - (abs(u) ** 1.2))
                ax = x_bot + v * (x_top - x_bot)
                return _arm_pt(max(ac["x_sh_start"] - 0.02, ax), th, sgn, rig_id=rig_id, r_off=r)

            def _pl_nrm(u, v, _xi=xin, _xo=xout, _thw=th_hw, _te=tip_ext):
                th = u * _thw * (1.04 - 0.12 * v)
                x_top = _xi + 0.008 * (u * u)
                x_bot = _xo + _te * (1.0 - (abs(u) ** 1.2))
                ax = x_bot + v * (x_top - x_bot)
                return _arm_nrm(max(ac["x_sh_start"] - 0.02, ax), th, sgn, rig_id=rig_id)

            add_framed_amber_plate(
                bm, poly,
                eval_pt=_pl_pt, eval_nrm=_pl_nrm,
                r_base_fn=lambda u, v, _ri=r_in, _ro=r_out: _ro * (1.0 - v) + _ri * v,
                crown=cr, frame_hw=0.0062 if rig_id == "girl" else 0.0070,
                thick_edge=0.0044, thick_groove=0.0020, thick_ridge=0.0068,
                back_depth=0.0050, subdiv_per_edge=3, flip_winding=(sgn < 0),
                mat_crystal=MAT_CRYSTAL, mat_bronze=MAT_BRONZE, mat_dark=MAT_DARK_BRONZE,
            )
            # 2 crisp corner gold rivets on each pauldron lame (IMG 10 & IMG 11!)
            for ur in (-0.82, 0.82):
                rr = r_out * 0.72 + r_in * 0.28 + cr * 0.35 + 0.002
                add_rivet(bm, _pl_pt(ur, 0.28, rr), _pl_nrm(ur, 0.28), radius=0.0026, height=0.0026, mat_index=MAT_BRONZE)

        # Clean Gothic haute-piece flange hugging Tier 1 inner rim
        pts_hp, nrms_hp, hws_hp = [], [], []
        for k in range(13):
            u = -1.0 + 2.0 * (k / 12.0)
            th = u * (1.15 if rig_id == "girl" else 1.22)
            ax = (x_sh - (0.032 if rig_id == "girl" else 0.036)) + 0.008 * (u * u)
            peak = math.exp(-((u / 0.55) ** 2))
            p = _arm_pt(ax, th, sgn, rig_id=rig_id, r_off=(0.032 if rig_id == "girl" else 0.036) + 0.010 * peak)
            pts_hp.append(p)
            nrms_hp.append((_arm_nrm(ax, th, sgn, rig_id=rig_id) + Vector((-sgn * 0.45, 0.0, 0.45))).normalized())
            hws_hp.append((0.0082 if rig_id == "girl" else 0.0098) * (0.65 + 0.40 * peak))
        sweep_stepped_plate(
            bm, pts_hp, nrms_hp, hws_hp, mat_index=MAT_BRONZE,
            thick_edge=0.0040, thick_groove=0.0020, thick_ridge=0.0070,
            closed=False, groove_mat=MAT_DARK_BRONZE,
        )

        _add_arm_strap(bm, ac["x_bicep_strap"], sgn, rig_id=rig_id, r_off=0.0054, hw=0.0082, buckle_theta=-1.15)

        # 2. DIAMOND ELBOW COUTER + STRAP + RIVETS
        x_el = ac["x_elbow"]
        el_len = 0.044 if rig_id == "girl" else 0.052
        el_th_c = 0.72
        el_th_hw = 0.62
        el_poly = [(0.0, 1.0), (0.88, 0.35), (1.0, -0.15), (0.0, -1.0), (-1.0, -0.15), (-0.88, 0.35)]
        add_framed_amber_plate(
            bm, el_poly,
            eval_pt=lambda u, v, r, _xe=x_el, _el=el_len: _arm_pt(_xe + v * _el, el_th_c + u * el_th_hw, sgn, rig_id=rig_id, r_off=r),
            eval_nrm=lambda u, v, _xe=x_el, _el=el_len: _arm_nrm(_xe + v * _el, el_th_c + u * el_th_hw, sgn, rig_id=rig_id),
            r_base_fn=0.0075, crown=0.0120, frame_hw=0.0050,
            thick_edge=0.0040, thick_groove=0.0018, thick_ridge=0.0062,
            back_depth=0.0040, subdiv_per_edge=2, flip_winding=(sgn > 0),
            mat_crystal=MAT_CRYSTAL, mat_bronze=MAT_BRONZE, mat_dark=MAT_DARK_BRONZE,
        )
        _add_arm_strap(bm, x_el, sgn, rig_id=rig_id, r_off=0.0050, hw=0.0074, buckle_theta=-1.35)

        # 3. FOREARM VAMBRACE + 2 STRAPS + CORNER RIVETS
        xv0, xv1 = ac["x_vam_0"], ac["x_vam_1"]
        xvm = 0.5 * (xv0 + xv1)
        xvh = 0.5 * (xv1 - xv0)
        vam_poly = [
            (-0.78, -0.78), (0.0, -1.00), (0.78, -0.78),
            (1.00, 0.10), (0.86, 0.96), (0.0, 1.00), (-0.86, 0.96), (-1.00, 0.10),
        ]
        add_framed_amber_plate(
            bm, vam_poly,
            eval_pt=lambda u, v, r, _xm=xvm, _xh=xvh: _arm_pt(_xm + v * _xh, 0.18 + u * 1.02 * (1.0 - 0.14 * max(0.0, v)), sgn, rig_id=rig_id, r_off=r),
            eval_nrm=lambda u, v, _xm=xvm, _xh=xvh: _arm_nrm(_xm + v * _xh, 0.18 + u * 1.02 * (1.0 - 0.14 * max(0.0, v)), sgn, rig_id=rig_id),
            r_base_fn=0.0075, crown=0.0108, frame_hw=0.0054,
            thick_edge=0.0040, thick_groove=0.0020, thick_ridge=0.0064,
            back_depth=0.0040, subdiv_per_edge=3, flip_winding=(sgn > 0),
            mat_crystal=MAT_CRYSTAL, mat_bronze=MAT_BRONZE, mat_dark=MAT_DARK_BRONZE,
        )
        for ur, vr in ((-0.72, -0.60), (0.72, -0.60), (-0.72, 0.78), (0.72, 0.78)):
            th_r = 0.18 + ur * 1.02 * (1.0 - 0.14 * max(0.0, vr))
            add_rivet(bm, _arm_pt(xvm + vr * xvh, th_r, sgn, rig_id=rig_id, r_off=0.013),
                      _arm_nrm(xvm + vr * xvh, th_r, sgn, rig_id=rig_id), radius=0.0024, height=0.0024, mat_index=MAT_BRONZE)
        _add_arm_strap(bm, xv0 + 0.30 * (xv1 - xv0), sgn, rig_id=rig_id, r_off=0.0054, hw=0.0074, buckle_theta=-1.45)
        _add_arm_strap(bm, xv0 + 0.74 * (xv1 - xv0), sgn, rig_id=rig_id, r_off=0.0054, hw=0.0074, buckle_theta=-1.45)

        # 4. GAUNTLET WRIST CUFF + DORSAL AMBER SHIELD + 4 BRONZE KNUCKLE STUDS
        pts_wc, nrms_wc, hws_wc = [], [], []
        for i in range(20):
            th = (i / 20.0) * 2.0 * math.pi
            pts_wc.append(_arm_pt(ac["x_wrist"], th, sgn, rig_id=rig_id, r_off=0.0068))
            nrms_wc.append(_arm_nrm(ac["x_wrist"], th, sgn, rig_id=rig_id))
            hws_wc.append(0.0060)
        sweep_stepped_plate(
            bm, pts_wc, nrms_wc, hws_wc, mat_index=MAT_BRONZE,
            thick_edge=0.0036, thick_groove=0.0018, thick_ridge=0.0054,
            closed=True, groove_mat=MAT_DARK_BRONZE,
        )

        xh0, xh1 = ac["x_hand_0"], ac["x_hand_1"]
        xhm = 0.5 * (xh0 + xh1)
        xhh = 0.5 * (xh1 - xh0)
        yhc = ac["y_hand_c"]
        yhh = 0.032 if rig_id == "girl" else 0.038
        zht = ac["z_hand_top"]
        hand_poly = [
            (-0.78, -0.92), (0.0, -1.00), (0.78, -0.92),
            (1.00, 0.40), (0.82, 1.00), (-0.82, 1.00), (-1.00, 0.40),
        ]

        def _hand_pt(u, v, r, _sgn=sgn, _xm=xhm, _xh=xhh, _yc=yhc, _yh=yhh, _zt=zht):
            ax = _xm + v * _xh
            y = _yc + u * _yh * (0.88 + 0.14 * max(0.0, v))
            z = _zt - 0.0055 * (u * u) - 0.0035 * (v * v) + r
            return Vector((_sgn * ax, y, z))

        add_framed_amber_plate(
            bm, hand_poly,
            eval_pt=_hand_pt,
            eval_nrm=lambda u, v: Vector((0.0, 0.18 * u, 1.0)).normalized(),
            r_base_fn=0.0035, crown=0.0075, frame_hw=0.0042,
            thick_edge=0.0032, thick_groove=0.0015, thick_ridge=0.0050,
            back_depth=0.0035, subdiv_per_edge=2, flip_winding=(sgn < 0),
            mat_crystal=MAT_CRYSTAL, mat_bronze=MAT_BRONZE, mat_dark=MAT_DARK_BRONZE,
        )

        for k in range(4):
            uk = -0.78 + 2.0 * 0.78 * (k / 3.0)
            pk = _hand_pt(uk, 1.08, 0.0055)
            add_rivet(bm, pk, Vector((0.0, 0.0, 1.0)), radius=0.0046 if rig_id == "girl" else 0.0054, height=0.0048, mat_index=MAT_BRONZE)


# ==============================================================================
# MASTER AMBER ARMOR ASSEMBLY (`AmberArmor_{Girl|Man}`)
# ==============================================================================
def build_amber_armor(rig_id="girl", offset_x=0.0, collection=None, bake_mode=False):
    cfg = RIG_ARMOR_CFG[rig_id]
    col = collection or bpy.context.scene.collection
    mats = get_amber_armor_materials(bake_mode=bake_mode)
    mat_list = [
        mats["amber_crystal"],
        mats["bronze"],
        mats["dark_bronze"],
        mats["leather"],
        mats["gambeson"],
    ]

    obj_name = f"AmberArmor_{rig_id.capitalize()}"
    old = bpy.data.objects.get(obj_name)
    if old:
        bpy.data.objects.remove(old, do_unlink=True)

    bm = bmesh.new()
    _build_real_undersuit_and_bvh(bm, cfg, rig_id=rig_id)
    _build_collar_seams_and_straps(bm, cfg, rig_id=rig_id)
    _build_amber_cuirass_plates(bm, cfg, rig_id=rig_id)
    _build_arm_armor_plates(bm, cfg, rig_id=rig_id)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)

    bm.verts.index_update()
    crystal_verts = {v.index for f in bm.faces if f.material_index == MAT_CRYSTAL for v in f.verts}

    mesh = bpy.data.meshes.new(obj_name)
    bm.normal_update()
    bm.to_mesh(mesh)
    bm.free()

    obj = bpy.data.objects.new(obj_name, mesh)
    col.objects.link(obj)
    for m in mat_list:
        obj.data.materials.append(m)

    set_smooth(obj, angle_deg=38.0)
    for poly in obj.data.polygons:
        if poly.material_index == MAT_CRYSTAL:
            poly.use_smooth = False
    obj.data.update()
    obj.location.x = offset_x

    vg_glow = obj.vertex_groups.new(name="CRYSTAL_GLOW")
    if crystal_verts:
        vg_glow.add(sorted(crystal_verts), 1.0, "REPLACE")

    return obj
