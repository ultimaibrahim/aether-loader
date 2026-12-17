"""
Live Blender 4.5 Full-Body Animation & Secondary Physics Preview Lab — Amber Armor Set
======================================================================================
Plays REAL Block Story `character_clips.json` animations in a seamless 240-frame loop
(Walk -> Run -> 3-Phase Jump/Airflow/Land -> 360° Turn Whip) on the **ENTIRE** Amber Armor Set
(Head + `AmberHelmet` + `AmberArmor` Torso/Arms/Gauntlets + `AmberPants` + `AmberTassets` +
`AmberKneecaps` + `AmberBoots`) for BOTH `Girl` (X=-1.0) and `Man` (X=+1.0)!

Full 18-bone kinematic chain:
  0: pelvis
  1: thigh_l,   2: thigh_r
  3: calf_l,    4: calf_r
  5: foot_l,    6: foot_r
  7: spine_01,  8: spine_02,  9: spine_03
 10: neck_01,  11: head
 12: upperarm_l, 13: upperarm_r
 14: lowerarm_l, 15: lowerarm_r
 16: hand_l,     17: hand_r

Press Spacebar (Play) in Blender's 3D Viewport to watch at 30+ fps! Frame 0 = exact Rest Pose.
"""
import json
import math
import bpy
import numpy as np
from mathutils import Matrix, Quaternion, Vector

from amber_geom import RIG_PANTS_CFG, RIG_ARMOR_CFG, get_amber_boot_cuff_bounds

ANIM_JSON = (
    "/home/ultimaibrahim/Documents/ bsmods/aether-loader/src/Aether.Mods/"
    "Aether.Mods.Kinesis/Resources/Animations/character_clips.json"
)

MAT_CRYSTAL = 0
MAT_BRONZE = 1
MAT_DARK_BRONZE = 2
MAT_LEATHER = 3
MAT_GAMBESON = 4

NUM_BONES = 18

# Persistent per-frame vertex cache: {obj_name: {"rest": np(N*3), "frames": {f: np(N*3, float32)}}}
_ANIM_CACHE = {}


def _unity_dq_to_blender_quat(dq_xyzw):
    """Exact Unity LH (+X right, +Y up, +Z fwd) -> Blender RH (-X right, +Z up, -Y fwd) delta."""
    qx, qy, qz, qw = dq_xyzw
    q = Quaternion((qw, qx, -qz, -qy))
    q.normalize()
    return q


def _load_clips():
    with open(ANIM_JSON, "r", encoding="utf-8") as f:
        data = json.load(f)
    return {c["name"]: c for c in data["clips"]}


def _sample_clip_bones(clip, u):
    times = clip["times"]
    n = len(times)
    u = max(0.0, min(1.0, u))
    fidx = u * (n - 1)
    i0 = int(math.floor(fidx))
    i1 = min(n - 1, i0 + 1)
    frac = fidx - i0

    out = {}
    for bn, qs in clip["bones"].items():
        q0 = _unity_dq_to_blender_quat(qs[i0])
        q1 = _unity_dq_to_blender_quat(qs[i1])
        out[bn.lower()] = q0.slerp(q1, frac)

    ppos = clip.get("pelvisPos")
    if ppos and len(ppos) == n:
        p0 = Vector(ppos[i0])
        p1 = Vector(ppos[i1])
        dp = p0.lerp(p1, frac)
        pel_off = Vector((-dp.x, -dp.z, dp.y))
    else:
        pel_off = Vector((0.0, 0.0, 0.0))
    return out, pel_off


def _slerp_pose(bqs_a, bqs_b, t):
    out = {}
    keys = set(bqs_a.keys()) | set(bqs_b.keys())
    q_id = Quaternion((1.0, 0.0, 0.0, 0.0))
    for k in keys:
        out[k] = bqs_a.get(k, q_id).slerp(bqs_b.get(k, q_id), t)
    return out


def _euler_x(deg):
    return Quaternion((1.0, 0.0, 0.0), math.radians(deg))


def _euler_y(deg):
    return Quaternion((0.0, 1.0, 0.0), math.radians(deg))


def _build_full_skeleton(rig_id):
    """Exact 18-bone anatomical pivots matching GirlPlayer / ManPlayer in Blender (-Y fwd, +Z up)."""
    pcfg = RIG_PANTS_CFG[rig_id]
    acfg = RIG_ARMOR_CFG[rig_id]
    cuff = get_amber_boot_cuff_bounds(rig_id)

    z_pel = pcfg["z_split"] + 0.045
    z_hip = pcfg["z_split"] + 0.015
    z_knee = pcfg["z_knee"]
    z_ank = 0.115
    cx_hip = pcfg["cx_thigh"]
    cx_knee = 0.5 * (pcfg["cx_thigh"] + cuff["cx"])
    cx_ank = cuff["cx"]
    cy_hip = pcfg["cy_thigh"]
    cy_knee = 0.5 * (pcfg["cy_thigh"] + cuff["cy"])
    cy_ank = cuff["cy"] + 0.015

    # Upper body spine / neck / head
    z_sp1 = acfg["z_bot"] - 0.010
    z_sp2 = 0.5 * (acfg["z_bot"] + acfg["z_chest"])
    z_sp3 = acfg["z_chest"] + 0.030
    z_neck = acfg["z_neck"] - 0.005
    z_head = acfg["z_neck"] + 0.045

    # Real T-Pose arm pivots sampled from `GirlPlayer_rig.json` & `ManPlayer_rig.json`
    if rig_id == "girl":
        x_ua, x_la, x_ha = 0.175, 0.420, 0.645
        y_arm, z_arm = 0.052, 1.415
    else:
        x_ua, x_la, x_ha = 0.205, 0.455, 0.695
        y_arm, z_arm = 0.068, 1.452

    return {
        "pelvis":     Vector((0.0, pcfg["cy_pelvis"], z_pel)),
        "thigh_l":    Vector((+cx_hip, cy_hip, z_hip)),
        "thigh_r":    Vector((-cx_hip, cy_hip, z_hip)),
        "calf_l":     Vector((+cx_knee, cy_knee, z_knee)),
        "calf_r":     Vector((-cx_knee, cy_knee, z_knee)),
        "foot_l":     Vector((+cx_ank, cy_ank, z_ank)),
        "foot_r":     Vector((-cx_ank, cy_ank, z_ank)),
        "spine_01":   Vector((0.0, acfg["cy_waist"], z_sp1)),
        "spine_02":   Vector((0.0, acfg["cy_chest"], z_sp2)),
        "spine_03":   Vector((0.0, acfg["cy_chest"], z_sp3)),
        "neck_01":    Vector((0.0, acfg["cy_neck"], z_neck)),
        "head":       Vector((0.0, acfg["cy_neck"], z_head)),
        "upperarm_l": Vector((+x_ua, y_arm, z_arm)),
        "upperarm_r": Vector((-x_ua, y_arm, z_arm)),
        "lowerarm_l": Vector((+x_la, y_arm, z_arm)),
        "lowerarm_r": Vector((-x_la, y_arm, z_arm)),
        "hand_l":     Vector((+x_ha, y_arm - 0.006, z_arm - 0.004)),
        "hand_r":     Vector((-x_ha, y_arm - 0.006, z_arm - 0.004)),
    }


def _compute_skin_weights(obj, rig_id, role):
    """Compute 18-bone skin weights with Rigid Plate Weighting across the full set."""
    pcfg = RIG_PANTS_CFG[rig_id]
    acfg = RIG_ARMOR_CFG[rig_id]
    z_k = pcfg["z_knee"]
    z_s = pcfg["z_split"]
    z_w = pcfg["z_waist"]

    mesh = obj.data
    verts = mesh.vertices
    nv = len(verts)
    coords = np.empty(nv * 3, dtype=np.float32)
    verts.foreach_get("co", coords)
    P = coords.reshape((nv, 3))
    W = np.zeros((nv, NUM_BONES), dtype=np.float32)

    vg_map = {vg.name: vg.index for vg in obj.vertex_groups}

    def _get_vg_weights(name):
        arr = np.zeros(nv, dtype=np.float32)
        if name not in vg_map:
            return arr
        idx = vg_map[name]
        for i, v in enumerate(verts):
            for g in v.groups:
                if g.group == idx:
                    arr[i] = g.weight
                    break
        return arr

    w_belt = _get_vg_weights("BELT_ONLY")
    w_hem = _get_vg_weights("SPRING_HEM")
    w_glute = _get_vg_weights("SPRING_GLUTE")

    if role == "head":
        W[:, 11] = 1.0  # 100% rigid head
    elif role == "tassets":
        W[:, 0] = 1.0
    elif role == "kneecaps":
        is_l = P[:, 0] >= 0.0
        W[is_l, 1] = 0.55
        W[is_l, 3] = 0.45
        W[~is_l, 2] = 0.55
        W[~is_l, 4] = 0.45
    elif role == "boots":
        is_l = P[:, 0] >= 0.0
        z = P[:, 2]
        t_foot = np.clip((0.20 - z) / 0.10, 0.0, 1.0)
        t_foot = t_foot * t_foot * (3.0 - 2.0 * t_foot)
        W[is_l, 3] = 1.0 - t_foot[is_l]
        W[is_l, 5] = t_foot[is_l]
        W[~is_l, 4] = 1.0 - t_foot[~is_l]
        W[~is_l, 6] = t_foot[~is_l]
    elif role == "armor":
        x = P[:, 0]
        z = P[:, 2]
        ax = np.abs(x)
        is_l = x >= 0.0

        # Real arm X thresholds for Girl vs Man
        if rig_id == "girl":
            x_sh0, x_sh1, x_el, x_wr = 0.145, 0.215, 0.420, 0.642
        else:
            x_sh0, x_sh1, x_el, x_wr = 0.168, 0.245, 0.455, 0.692

        # 1. Torso spine gradient (`pelvis` -> `spine_01` -> `spine_02` -> `spine_03` -> `neck_01`)
        z0 = acfg["z_bot"]
        zc = acfg["z_chest"]
        zn = acfg["z_neck"]

        t_sp1 = np.clip((z - (z0 - 0.02)) / 0.075, 0.0, 1.0)
        t_sp2 = np.clip((z - (z0 + 0.05)) / max(0.05, (zc - z0 - 0.05)), 0.0, 1.0)
        t_sp3 = np.clip((z - (zc - 0.01)) / 0.095, 0.0, 1.0)
        t_nk = np.clip((z - (zn - 0.018)) / 0.045, 0.0, 1.0)

        w_pel = 1.0 - t_sp1
        w_s1 = t_sp1 * (1.0 - t_sp2)
        w_s2 = t_sp2 * (1.0 - t_sp3)
        w_s3 = t_sp3 * (1.0 - t_nk)
        w_nk = t_nk

        # 2. Smooth shoulder -> upperarm -> lowerarm -> hand blend for vertices outside torso (`ax > x_sh0`)
        t_arm = np.clip((ax - x_sh0) / max(0.02, (x_sh1 - x_sh0)), 0.0, 1.0)
        t_arm = t_arm * t_arm * (3.0 - 2.0 * t_arm)
        # Keep lower torso (`z < zc - 0.02`) 100% on spine even if bust/hip flares wide
        t_arm *= np.clip((z - (zc - 0.04)) / 0.06, 0.0, 1.0)

        # Elbow transition (`x_el - 0.04 .. x_el + 0.04`)
        t_la = np.clip((ax - (x_el - 0.038)) / 0.076, 0.0, 1.0)
        t_la = t_la * t_la * (3.0 - 2.0 * t_la)

        # Wrist transition (`x_wr - 0.025 .. x_wr + 0.025`)
        t_ha = np.clip((ax - (x_wr - 0.022)) / 0.044, 0.0, 1.0)
        t_ha = t_ha * t_ha * (3.0 - 2.0 * t_ha)

        w_ua = t_arm * (1.0 - t_la)
        w_la = t_arm * t_la * (1.0 - t_ha)
        w_ha = t_arm * t_la * t_ha
        w_torso = 1.0 - t_arm

        W[:, 0] = w_torso * w_pel
        W[:, 7] = w_torso * w_s1
        W[:, 8] = w_torso * w_s2
        W[:, 9] = w_torso * w_s3
        W[:, 10] = w_torso * w_nk

        W[is_l, 12] = w_ua[is_l]
        W[~is_l, 13] = w_ua[~is_l]
        W[is_l, 14] = w_la[is_l]
        W[~is_l, 15] = w_la[~is_l]
        W[is_l, 16] = w_ha[is_l]
        W[~is_l, 17] = w_ha[~is_l]
    else:
        # Pants + Rigid Plate Weighting
        is_armor_vert = np.zeros(nv, dtype=bool)
        for poly in mesh.polygons:
            if poly.material_index in (MAT_CRYSTAL, MAT_BRONZE, MAT_DARK_BRONZE):
                for vi in poly.vertices:
                    is_armor_vert[vi] = True

        x = P[:, 0]
        y = P[:, 1]
        z = P[:, 2]
        ax = np.abs(x)
        is_l = x >= 0.0

        mid_pel = np.exp(-((ax / 0.042) ** 2)) * np.clip((z - (z_s - 0.12)) / 0.10, 0.0, 1.0)
        t_pel = np.clip((z - (z_s - 0.065)) / 0.130, 0.0, 1.0)
        t_pel = t_pel * t_pel * (3.0 - 2.0 * t_pel)
        t_pel = np.clip(np.maximum(t_pel, mid_pel * 0.96), 0.0, 1.0)
        t_pel = np.maximum(t_pel, (w_belt > 0.5).astype(np.float32))

        t_calf = np.clip(((z_k + 0.050) - z) / 0.105, 0.0, 1.0)
        t_calf = t_calf * t_calf * (3.0 - 2.0 * t_calf)

        w_leg = 1.0 - t_pel
        W[:, 0] = t_pel
        W[is_l, 1] = w_leg[is_l] * (1.0 - t_calf[is_l])
        W[is_l, 3] = w_leg[is_l] * t_calf[is_l]
        W[~is_l, 2] = w_leg[~is_l] * (1.0 - t_calf[~is_l])
        W[~is_l, 4] = w_leg[~is_l] * t_calf[~is_l]

        is_groin = (z > z_s - 0.025) & (y < -0.03) & (ax < 0.085)
        is_belt_armor = (z > z_w - 0.135) | (w_belt > 0.5)
        is_rigid_thigh_plate = is_armor_vert & (~is_belt_armor) & (~is_groin) & (z > z_k + 0.025)

        W[is_rigid_thigh_plate, :] = 0.0
        W[is_rigid_thigh_plate & is_l, 1] = 1.0
        W[is_rigid_thigh_plate & (~is_l), 2] = 1.0

        is_rigid_groin = is_armor_vert & is_groin
        W[is_rigid_groin, :] = 0.0
        W[is_rigid_groin, 0] = 1.0

    # Normalize non-zero rows
    row_sum = W.sum(axis=1, keepdims=True)
    nz = row_sum[:, 0] > 1e-6
    W[nz] /= row_sum[nz]
    return P, W, w_hem, w_glute


def _solve_frame_bone_matrices(pivots, bone_qs, root_pos, root_yaw, arm_drop_deg=64.0):
    """Build 18 world-space 4x4 delta-skinning matrices (T-pose bind -> posed) for full body."""
    q_root = Quaternion((0.0, 0.0, 1.0), root_yaw)
    m_root = Matrix.Translation(root_pos) @ q_root.to_matrix().to_4x4()

    def _q(name):
        return bone_qs.get(name, Quaternion((1.0, 0.0, 0.0, 0.0)))

    def _chain(M_parent, piv_name, q_rot):
        p = pivots[piv_name]
        return M_parent @ Matrix.Translation(p) @ q_rot.to_matrix().to_4x4() @ Matrix.Translation(-p)

    # 0. Pelvis
    M_pel = _chain(m_root, "pelvis", _q("pelvis"))

    # 1..6. Legs
    M_th_l = _chain(M_pel, "thigh_l", _q("thigh_l"))
    M_ca_l = _chain(M_th_l, "calf_l", _q("calf_l"))
    M_ft_l = _chain(M_ca_l, "foot_l", _q("foot_l"))

    M_th_r = _chain(M_pel, "thigh_r", _q("thigh_r"))
    M_ca_r = _chain(M_th_r, "calf_r", _q("calf_r"))
    M_ft_r = _chain(M_ca_r, "foot_r", _q("foot_r"))

    # 7..11. Spine -> Neck -> Head
    M_sp1 = _chain(M_pel, "spine_01", _q("spine_01"))
    M_sp2 = _chain(M_sp1, "spine_02", _q("spine_02"))
    M_sp3 = _chain(M_sp2, "spine_03", _q("spine_03"))
    M_nk = _chain(M_sp3, "neck_01", _q("neck_01"))
    M_hd = _chain(M_nk, "head", _q("head"))

    # 12..17. Arms: drop T-pose horizontal arms down to natural A-pose FIRST, then apply clip delta!
    # In Blender RH (-Y fwd, +Z up, +X left): +Y rotation lowers +X arm toward -Z; -Y lowers -X arm toward -Z!
    q_drop_l = _euler_y(+arm_drop_deg)
    q_drop_r = _euler_y(-arm_drop_deg)

    # Combine clavicle + upperarm delta cleanly in character space after the T->A drop
    q_ua_l = _q("upperarm_l") @ q_drop_l
    q_ua_r = _q("upperarm_r") @ q_drop_r

    # Conjugate child character-space deltas by `q_drop` so elbow & wrist bend in true A-pose space!
    q_la_l = q_drop_l.inverted() @ _q("lowerarm_l") @ q_drop_l
    q_ha_l = q_drop_l.inverted() @ _q("hand_l") @ q_drop_l
    q_la_r = q_drop_r.inverted() @ _q("lowerarm_r") @ q_drop_r
    q_ha_r = q_drop_r.inverted() @ _q("hand_r") @ q_drop_r

    M_ua_l = _chain(M_sp3, "upperarm_l", q_ua_l)
    M_la_l = _chain(M_ua_l, "lowerarm_l", q_la_l)
    M_ha_l = _chain(M_la_l, "hand_l", q_ha_l)

    M_ua_r = _chain(M_sp3, "upperarm_r", q_ua_r)
    M_la_r = _chain(M_ua_r, "lowerarm_r", q_la_r)
    M_ha_r = _chain(M_la_r, "hand_r", q_ha_r)

    return [
        M_pel,
        M_th_l, M_th_r, M_ca_l, M_ca_r, M_ft_l, M_ft_r,
        M_sp1, M_sp2, M_sp3, M_nk, M_hd,
        M_ua_l, M_ua_r, M_la_l, M_la_r, M_ha_l, M_ha_r,
    ]


def _apply_lbs_numpy(P, W, mats_4x4):
    nv = P.shape[0]
    Ph = np.ones((nv, 4), dtype=np.float32)
    Ph[:, :3] = P
    out = np.zeros((nv, 3), dtype=np.float32)
    for bi in range(NUM_BONES):
        wb = W[:, bi]
        if not np.any(wb > 1e-5):
            continue
        M = np.array(mats_4x4[bi], dtype=np.float32)
        out += (Ph @ M[:3, :].T) * wb[:, None]
    return out


def _step_spring(offset, vel, target_force, stiffness, damping, max_disp, dt):
    acc = target_force - stiffness * offset - damping * vel
    vel = vel + acc * dt
    offset = offset + vel * dt
    mag = offset.length
    if mag > max_disp:
        offset *= (max_disp / mag)
        vel *= 0.65
    return offset, vel


def _rotate_subset_about_hinge(P_arr, mask, pivot, q_rot):
    if not np.any(mask):
        return
    R = np.array(q_rot.to_matrix(), dtype=np.float32)
    piv = np.array([pivot.x, pivot.y, pivot.z], dtype=np.float32)
    pts = P_arr[mask] - piv
    P_arr[mask] = (pts @ R.T) + piv


def _amber_physics_frame_handler(scene, depsgraph=None):
    frame = scene.frame_current
    for obj_name, entry in _ANIM_CACHE.items():
        ob = bpy.data.objects.get(obj_name)
        if ob is None or ob.type != "MESH":
            continue
        if frame <= 0 or frame not in entry["frames"]:
            ob.data.vertices.foreach_set("co", entry["rest"])
        else:
            ob.data.vertices.foreach_set("co", entry["frames"][frame])
        ob.data.update()


def setup_live_physics_loop(total_frames=240, fps=30):
    """
    Pre-bake 240 frames of REAL Kinesis FULL-BODY animations + 1:1 `ArmorSpringPhysics`
    (Helmet + Head + Torso/Arms/Gauntlets + Pants + Hinged Tassets + Kneecaps + Boots)
    for BOTH Girl & Man!
    """
    bpy.context.scene.frame_set(0)
    clips = _load_clips()
    dt = 1.0 / float(fps)

    _ANIM_CACHE.clear()
    for h in list(bpy.app.handlers.frame_change_post):
        if getattr(h, "__name__", "") == "_amber_physics_frame_handler":
            bpy.app.handlers.frame_change_post.remove(h)

    # Full-body 3-phase jump poses (including upper-body lean & athletic arm raise!)
    pose_takeoff = {
        "pelvis": _euler_x(10.0), "spine_02": _euler_x(8.0),
        "upperarm_l": _euler_x(-25.0), "lowerarm_l": _euler_x(-35.0),
        "upperarm_r": _euler_x(-20.0), "lowerarm_r": _euler_x(-30.0),
        "thigh_l": _euler_x(-22.0), "calf_l": _euler_x(38.0), "foot_l": _euler_x(-16.0),
        "thigh_r": _euler_x(-18.0), "calf_r": _euler_x(32.0), "foot_r": _euler_x(-14.0),
    }
    pose_apex = {
        "pelvis": _euler_x(6.0), "spine_02": _euler_x(6.0),
        "upperarm_l": _euler_x(-55.0) @ _euler_y(-20.0), "lowerarm_l": _euler_x(-45.0),
        "upperarm_r": _euler_x(25.0) @ _euler_y(18.0),   "lowerarm_r": _euler_x(-55.0),
        "thigh_l": _euler_x(-44.0), "calf_l": _euler_x(72.0), "foot_l": _euler_x(18.0),
        "thigh_r": _euler_x(10.0),  "calf_r": _euler_x(48.0), "foot_r": _euler_x(24.0),
    }
    pose_fall = {
        "pelvis": _euler_x(4.0), "spine_02": _euler_x(4.0),
        "upperarm_l": _euler_y(-32.0), "lowerarm_l": _euler_x(-28.0),
        "upperarm_r": _euler_y(+32.0), "lowerarm_r": _euler_x(-28.0),
        "thigh_l": _euler_x(-18.0), "calf_l": _euler_x(24.0), "foot_l": _euler_x(14.0),
        "thigh_r": _euler_x(-10.0), "calf_r": _euler_x(20.0), "foot_r": _euler_x(14.0),
    }

    for rig_id, cap, head_ref in (
        ("girl", "Girl", "PlayerRef_Girl_Superhero_Female"),
        ("man", "Man", "PlayerRef_Man_SuperHero_Male"),
    ):
        cfg = RIG_PANTS_CFG[rig_id]
        z_hinge = cfg["z_waist"] - 0.095
        pivots = _build_full_skeleton(rig_id)
        walk_clip = clips["Kinesis_Char_Walk_Female" if rig_id == "girl" else "Kinesis_Char_Walk_Male"]
        run_clip = clips["Kinesis_Char_Run_Female" if rig_id == "girl" else "Kinesis_Char_Run_Male"]
        land_clip = clips["Kinesis_Char_Land_Soft"]
        turn_clip = clips["Kinesis_Char_Turn_Twist180"]

        piece_specs = [
            (f"AmberHelmet_{cap}", "head"),
            (head_ref, "head"),
            (f"AmberArmor_{cap}", "armor"),
            (f"AmberPants_{cap}", "pants"),
            (f"AmberTassets_{cap}", "tassets"),
            (f"AmberKneecaps_{cap}", "kneecaps"),
            (f"AmberBoots_{cap}", "boots"),
        ]
        pieces = []
        for obj_name, role in piece_specs:
            ob = bpy.data.objects.get(obj_name)
            if ob is None:
                continue
            P, W, w_hem, w_glute = _compute_skin_weights(ob, rig_id, role)
            _ANIM_CACHE[obj_name] = {
                "rest": P.reshape(-1).copy(),
                "frames": {},
            }
            extra = {}
            if role == "tassets":
                ang = np.arctan2(P[:, 0], -P[:, 1])
                extra["mask_l"] = (ang > 0.55) & (ang < 2.25)
                extra["mask_r"] = (ang < -0.55) & (ang > -2.25)
                extra["mask_b"] = np.abs(ang) >= 2.25
                extra["piv_l"] = Vector((+cfg["rx_pelvis"] * 0.92, 0.01, z_hinge))
                extra["piv_r"] = Vector((-cfg["rx_pelvis"] * 0.92, 0.01, z_hinge))
                extra["piv_b"] = Vector((0.0, cfg["cy_pelvis"] + cfg["ry_pelvis_b"] * 0.95, z_hinge))
            pieces.append((obj_name, role, P, W, w_hem, w_glute, extra))

        glute_off = Vector((0.0, 0.0, 0.0))
        glute_vel = Vector((0.0, 0.0, 0.0))
        ang_l = ang_l_v = 0.0
        ang_r = ang_r_v = 0.0
        ang_b = ang_b_v = 0.0

        prev_root_pos = Vector((0.0, 0.0, 0.0))
        prev_root_vel = Vector((0.0, 0.0, 0.0))
        prev_yaw = 0.0

        for f in range(1, total_frames + 1):
            t_time = f * dt
            root_pos = Vector((0.0, 0.0, 0.0))
            root_yaw = 0.0
            airborne = False

            if f <= 60:
                u = ((f - 1) / 30.0) % 1.0
                bqs, poff = _sample_clip_bones(walk_clip, u)
                root_pos.z = poff.z * 0.65 + 0.014 * abs(math.sin(u * 2.0 * math.pi))
                sim_fwd_speed = 1.6
            elif f <= 120:
                u = ((f - 61) / 24.0) % 1.0
                bqs, poff = _sample_clip_bones(run_clip, u)
                root_pos.z = poff.z * 0.85 + 0.032 * abs(math.sin(u * 2.0 * math.pi))
                sim_fwd_speed = 4.2
            elif f <= 180:
                f_loc = f - 121
                if f_loc < 9:
                    u = f_loc / 8.0
                    bqs = _slerp_pose(pose_takeoff, pose_apex, u * 0.35)
                    root_pos.z = -0.05 * math.sin(u * math.pi)
                    sim_fwd_speed = 2.2
                elif f_loc < 36:
                    airborne = True
                    u_air = (f_loc - 9) / 27.0
                    if u_air < 0.50:
                        bqs = _slerp_pose(pose_takeoff, pose_apex, u_air / 0.50)
                    else:
                        bqs = _slerp_pose(pose_apex, pose_fall, (u_air - 0.50) / 0.50)
                    root_pos.z = 0.42 * math.sin(u_air * math.pi)
                    sim_fwd_speed = 2.8
                else:
                    u_land = (f_loc - 36) / 23.0
                    bqs, poff = _sample_clip_bones(land_clip, u_land)
                    root_pos.z = poff.z * 0.75 - 0.050 * math.exp(-u_land * 5.0) * math.sin(u_land * math.pi)
                    sim_fwd_speed = 0.4
            else:
                t_seg = (f - 181) / 59.0
                bqs, poff = _sample_clip_bones(turn_clip, t_seg)
                s_ease = t_seg * t_seg * (3.0 - 2.0 * t_seg)
                root_yaw = s_ease * 2.0 * math.pi
                root_pos.z = poff.z * 0.5
                sim_fwd_speed = 0.6

            root_vel = (root_pos - prev_root_pos) / dt if f > 1 else Vector((0.0, 0.0, 0.0))
            root_acc = (root_vel - prev_root_vel) / dt if f > 2 else Vector((0.0, 0.0, 0.0))
            yaw_vel = (root_yaw - prev_yaw) / dt if f > 1 else 0.0
            prev_root_pos = root_pos.copy()
            prev_root_vel = root_vel.copy()
            prev_yaw = root_yaw

            if root_acc.length > 22.0:
                root_acc.normalize()
                root_acc *= 22.0

            air_lift = max(0.0, -root_vel.z) * 0.16 if airborne else 0.0
            air_flutter = (0.045 * math.sin(t_time * 28.0) + 0.025 * math.sin(t_time * 47.0)) * (1.0 if airborne else 0.0)

            q_th_l = bqs.get("thigh_l", Quaternion((1, 0, 0, 0)))
            q_th_r = bqs.get("thigh_r", Quaternion((1, 0, 0, 0)))
            v_th_l = q_th_l @ Vector((0.0, 0.0, -1.0))
            v_th_r = q_th_r @ Vector((0.0, 0.0, -1.0))
            lift_l = max(0.0, -v_th_l.y)
            lift_r = max(0.0, -v_th_r.y)
            abd_l = max(0.0, v_th_l.x)
            abd_r = max(0.0, -v_th_r.x)

            spin_lift = min(0.32, abs(yaw_vel) * 0.065)
            tgt_l = min(0.88, 0.04 + 0.85 * lift_l + 0.55 * abd_l + spin_lift + air_lift + air_flutter)
            tgt_r = min(0.88, 0.04 + 0.85 * lift_r + 0.55 * abd_r + spin_lift + air_lift - air_flutter)
            tgt_b = min(0.75, 0.03 + sim_fwd_speed * 0.045 + spin_lift * 1.15 + air_lift * 1.35 + air_flutter * 1.2)

            for name in ("l", "r", "b"):
                if name == "l":
                    acc = 110.0 * (tgt_l - ang_l) - 14.0 * ang_l_v
                    ang_l_v += acc * dt
                    ang_l = max(tgt_l * 0.82, ang_l + ang_l_v * dt)
                elif name == "r":
                    acc = 110.0 * (tgt_r - ang_r) - 14.0 * ang_r_v
                    ang_r_v += acc * dt
                    ang_r = max(tgt_r * 0.82, ang_r + ang_r_v * dt)
                else:
                    acc = 85.0 * (tgt_b - ang_b) - 10.5 * ang_b_v
                    ang_b_v += acc * dt
                    ang_b = max(-0.08, min(0.85, ang_b + ang_b_v * dt))

            glute_force = Vector((0.0, abs(root_acc.z) * 0.035, -root_acc.z * 0.11))
            glute_off, glute_vel = _step_spring(
                glute_off, glute_vel, glute_force,
                stiffness=135.0, damping=13.5, max_disp=0.0085, dt=dt
            )

            mats = _solve_frame_bone_matrices(pivots, bqs, root_pos, root_yaw, arm_drop_deg=64.0)
            q_root_m = Quaternion((0.0, 0.0, 1.0), root_yaw).to_matrix()

            for obj_name, role, P, W, w_hem, w_glute, extra in pieces:
                if role == "tassets":
                    P_hinged = P.copy()
                    q_hinge_l = Quaternion((0.0, 1.0, 0.0), -ang_l) @ Quaternion((1.0, 0.0, 0.0), -0.25 * lift_l)
                    q_hinge_r = Quaternion((0.0, 1.0, 0.0), +ang_r) @ Quaternion((1.0, 0.0, 0.0), -0.25 * lift_r)
                    q_hinge_b = Quaternion((1.0, 0.0, 0.0), +ang_b) @ Quaternion((0.0, 0.0, 1.0), -yaw_vel * 0.04)

                    _rotate_subset_about_hinge(P_hinged, extra["mask_l"], extra["piv_l"], q_hinge_l)
                    _rotate_subset_about_hinge(P_hinged, extra["mask_r"], extra["piv_r"], q_hinge_r)
                    _rotate_subset_about_hinge(P_hinged, extra["mask_b"], extra["piv_b"], q_hinge_b)
                    P_def = _apply_lbs_numpy(P_hinged, W, mats)
                else:
                    P_def = _apply_lbs_numpy(P, W, mats)
                    if role == "pants" and rig_id == "girl" and np.any(w_glute > 0.01):
                        disp_loc = np.zeros_like(P_def)
                        disp_loc[:, 1] = glute_off.y
                        disp_loc[:, 2] = glute_off.z
                        disp_world = (disp_loc @ np.array(q_root_m, dtype=np.float32).T) * w_glute[:, None]
                        P_def += disp_world

                _ANIM_CACHE[obj_name]["frames"][f] = P_def.reshape(-1).astype(np.float32)

    bpy.app.handlers.frame_change_post.append(_amber_physics_frame_handler)
    scene = bpy.context.scene
    scene.render.fps = fps
    scene.frame_start = 1
    scene.frame_end = total_frames
    scene.frame_set(1)
    print(
        f"FULL-BODY LIVE PHYSICS LOOP READY: {len(_ANIM_CACHE)} meshes, {total_frames} frames @ {fps}fps "
        f"(1-60 Walk, 61-120 Run, 121-180 3-Phase Jump/Airflow/Land, 181-240 360° Turn Whip)."
    )
