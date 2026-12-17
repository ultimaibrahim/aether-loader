"""
Procedural Armor Deformation Stress-Test (160 frames @ 30 fps) — Amber Armor Set
==============================================================================
Brand-new analytical procedural stress-test (distinct from Walk/Run/Jump clips)
to inspect real-time skinning & deformation of the watertight undersuit, armpits,
collar/gorget, shoulder straps, waist & tassets on BOTH `Girl` and `Man`:

  - Frame 0      : Exact Rest T-Pose (clean static sculpt check)
  - Frames 1-40  : Combat Guard + Torso Yaw Twist (±28° spine twist, head counter-turn)
  - Frames 41-80 : Overhead Heavy Cleave (arms raised +125° overhead -> downward slash;
                   ultimate stress test for armpits, shoulders, pauldrons & neck!)
  - Frames 81-120: Cross-Chest Forward Adduction (arms pulled across chest; stresses
                   bust/pectorals, shoulder straps & front armpit crease)
  - Frames 121-160: Athletic Crouch + Lateral Spine Lean (±18° side bend + knee/hip flex;
                    stresses waist, tucked under-tunic, belt & tassets)

Press Spacebar in Blender to play, or jump to Frame 0 for Rest Pose!
"""
import math
import bpy
import numpy as np
from mathutils import Quaternion, Vector

import preview_amber_physics as pap

_STRESS_CACHE = {}


def _smoothstep(t):
    t = max(0.0, min(1.0, t))
    return t * t * (3.0 - 2.0 * t)


def _qx(deg):
    return Quaternion((1.0, 0.0, 0.0), math.radians(deg))


def _qy(deg):
    return Quaternion((0.0, 1.0, 0.0), math.radians(deg))


def _qz(deg):
    return Quaternion((0.0, 0.0, 1.0), math.radians(deg))


def _eval_stress_pose(f):
    """Returns (bqs_dict, root_pos, arm_drop_deg) for frame f in [1..160]."""
    bqs = {}
    root_pos = Vector((0.0, 0.0, 0.0))
    arm_drop = 58.0  # Natural anatomical A-pose arm drop from T-pose

    if f <= 40:
        # 1. COMBAT GUARD + TORSO YAW TWIST (±28°)
        t = (f - 1) / 39.0
        yaw = 28.0 * math.sin(t * 2.0 * math.pi)
        bqs["spine_01"] = _qz(yaw * 0.30) @ _qx(-4.0)
        bqs["spine_02"] = _qz(yaw * 0.35)
        bqs["spine_03"] = _qz(yaw * 0.35)
        bqs["neck_01"] = _qz(-yaw * 0.35)
        bqs["head"] = _qz(-yaw * 0.45)
        # Guard arms slightly forward & elbows bent naturally
        bqs["upperarm_l"] = _qz(-24.0) @ _qx(-12.0)
        bqs["upperarm_r"] = _qz(+24.0) @ _qx(-12.0)
        bqs["lowerarm_l"] = _qz(-42.0)
        bqs["lowerarm_r"] = _qz(+42.0)
        bqs["thigh_l"] = _qx(-10.0)
        bqs["thigh_r"] = _qx(+8.0)
        bqs["calf_l"] = _qx(+14.0)
        bqs["calf_r"] = _qx(+10.0)
        root_pos.z = -0.02

    elif f <= 80:
        # 2. OVERHEAD HEAVY CLEAVE (arms sweep +115° overhead -> downward cleave!)
        t = (f - 41) / 39.0
        # 0..0.45 raise overhead, 0.45..0.70 hold/cleave down, 0.70..1.0 recover
        if t < 0.45:
            s = _smoothstep(t / 0.45)
            arm_drop = 58.0 - 120.0 * s  # goes from -58° (down) to +62° (high overhead!)
            pitch_sp = 12.0 * s
            fwd_arm = 22.0 * s
            elb = 25.0 + 18.0 * s
        elif t < 0.72:
            s = _smoothstep((t - 0.45) / 0.27)
            arm_drop = -62.0 + 115.0 * s  # fast downward slash to -53°
            pitch_sp = 12.0 - 28.0 * s
            fwd_arm = 22.0 + 25.0 * s
            elb = 43.0 - 20.0 * s
        else:
            s = _smoothstep((t - 0.72) / 0.28)
            arm_drop = 53.0 + 5.0 * s
            pitch_sp = -16.0 * (1.0 - s)
            fwd_arm = 47.0 * (1.0 - s) + 20.0 * s
            elb = 23.0 + 15.0 * s

        bqs["spine_01"] = _qx(pitch_sp * 0.35)
        bqs["spine_02"] = _qx(pitch_sp * 0.35)
        bqs["spine_03"] = _qx(pitch_sp * 0.30)
        bqs["neck_01"] = _qx(-pitch_sp * 0.25)
        bqs["upperarm_l"] = _qz(-fwd_arm)
        bqs["upperarm_r"] = _qz(+fwd_arm)
        bqs["lowerarm_l"] = _qz(-elb)
        bqs["lowerarm_r"] = _qz(+elb)
        root_pos.z = -0.03 * max(0.0, -pitch_sp / 16.0)

    elif f <= 120:
        # 3. CROSS-CHEST FORWARD ADDUCTION (stresses pectorals, bust & shoulder straps)
        t = (f - 81) / 39.0
        s = math.sin(t * math.pi)
        arm_drop = 58.0 - 26.0 * s
        bqs["spine_02"] = _qx(-8.0 * s)
        bqs["spine_03"] = _qx(-8.0 * s)
        bqs["upperarm_l"] = _qz(-58.0 * s - 16.0 * (1.0 - s))
        bqs["upperarm_r"] = _qz(+58.0 * s + 16.0 * (1.0 - s))
        bqs["lowerarm_l"] = _qz(-62.0 * s - 28.0 * (1.0 - s))
        bqs["lowerarm_r"] = _qz(+62.0 * s + 28.0 * (1.0 - s))

    else:
        # 4. ATHLETIC CROUCH + LATERAL SPINE LEAN (±18° side bend + deep knee/hip flex)
        t = (f - 121) / 39.0
        crouch = math.sin(t * math.pi)
        lean = 18.0 * math.sin(t * 2.0 * math.pi)
        bqs["spine_01"] = _qy(lean * 0.35) @ _qx(-10.0 * crouch)
        bqs["spine_02"] = _qy(lean * 0.35) @ _qx(-8.0 * crouch)
        bqs["spine_03"] = _qy(lean * 0.30)
        bqs["neck_01"] = _qy(-lean * 0.40) @ _qx(10.0 * crouch)
        bqs["thigh_l"] = _qx(-48.0 * crouch) @ _qy(-8.0 * crouch)
        bqs["thigh_r"] = _qx(-48.0 * crouch) @ _qy(+8.0 * crouch)
        bqs["calf_l"] = _qx(+76.0 * crouch)
        bqs["calf_r"] = _qx(+76.0 * crouch)
        bqs["foot_l"] = _qx(-24.0 * crouch)
        bqs["foot_r"] = _qx(-24.0 * crouch)
        bqs["upperarm_l"] = _qz(-20.0)
        bqs["upperarm_r"] = _qz(+20.0)
        bqs["lowerarm_l"] = _qz(-38.0)
        bqs["lowerarm_r"] = _qz(+38.0)
        root_pos.z = -0.22 * crouch

    return bqs, root_pos, arm_drop


def _stress_frame_handler(scene):
    f = scene.frame_current
    for obj_name, entry in _STRESS_CACHE.items():
        obj = bpy.data.objects.get(obj_name)
        if obj is None or obj.type != 'MESH':
            continue
        arr = entry["rest"] if f == 0 else entry["frames"].get(f)
        if arr is not None and len(arr) == len(obj.data.vertices) * 3:
            obj.data.vertices.foreach_set("co", arr)
            obj.data.update()


def install_amber_stress_test(total_frames=160, fps=30):
    global _STRESS_CACHE
    # Remove any prior Amber animation handlers
    bpy.app.handlers.frame_change_post[:] = [
        h for h in bpy.app.handlers.frame_change_post
        if h.__name__ not in ("_amber_physics_frame_handler", "_stress_frame_handler")
    ]
    _STRESS_CACHE = {}

    for rig_id, suffix, head_name in (
        ("girl", "Girl", "PlayerRef_Girl_Superhero_Female"),
        ("man", "Man", "PlayerRef_Man_SuperHero_Male"),
    ):
        cfg = pap.RIG_PANTS_CFG[rig_id]
        z_hinge = cfg["z_waist"] - 0.095
        pivots = pap._build_full_skeleton(rig_id)
        pieces = []
        for obj_name, role in (
            (head_name, "head"),
            (f"AmberHelmet_{suffix}", "head"),
            (f"AmberArmor_{suffix}", "armor"),
            (f"AmberPants_{suffix}", "pants"),
            (f"AmberTassets_{suffix}", "tassets"),
            (f"AmberKneecaps_{suffix}", "kneecaps"),
            (f"AmberBoots_{suffix}", "boots"),
        ):
            obj = bpy.data.objects.get(obj_name)
            if obj is None or obj.type != 'MESH':
                continue
            P, W, w_hem, w_glute = pap._compute_skin_weights(obj, rig_id, role)
            _STRESS_CACHE[obj_name] = {"rest": P.reshape(-1).copy(), "frames": {}}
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

        for f in range(1, total_frames + 1):
            bqs, root_pos, arm_drop = _eval_stress_pose(f)
            mats = pap._solve_frame_bone_matrices(pivots, bqs, root_pos, 0.0, arm_drop_deg=arm_drop)

            q_th_l = bqs.get("thigh_l", Quaternion((1, 0, 0, 0)))
            q_th_r = bqs.get("thigh_r", Quaternion((1, 0, 0, 0)))
            lift_l = max(0.0, -(q_th_l @ Vector((0, 0, -1))).y)
            lift_r = max(0.0, -(q_th_r @ Vector((0, 0, -1))).y)
            ang_l = min(0.85, 0.05 + 0.85 * lift_l)
            ang_r = min(0.85, 0.05 + 0.85 * lift_r)

            for obj_name, role, P, W, w_hem, w_glute, extra in pieces:
                if role == "tassets":
                    P_h = P.copy()
                    pap._rotate_subset_about_hinge(P_h, extra["mask_l"], extra["piv_l"], Quaternion((0, 1, 0), -ang_l))
                    pap._rotate_subset_about_hinge(P_h, extra["mask_r"], extra["piv_r"], Quaternion((0, 1, 0), +ang_r))
                    P_def = pap._apply_lbs_numpy(P_h, W, mats)
                else:
                    P_def = pap._apply_lbs_numpy(P, W, mats)
                _STRESS_CACHE[obj_name]["frames"][f] = P_def.reshape(-1).astype(np.float32)

    bpy.app.handlers.frame_change_post.append(_stress_frame_handler)
    scene = bpy.context.scene
    scene.render.fps = fps
    scene.frame_start = 0
    scene.frame_end = total_frames
    scene.frame_set(0)
    print(f"STRESS-TEST READY: {len(_STRESS_CACHE)} meshes, {total_frames} frames @ {fps}fps (F0=Rest, 1-40 Twist, 41-80 Overhead Cleave, 81-120 Cross-Chest, 121-160 Crouch+Lean)")
