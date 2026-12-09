#!/usr/bin/env python3
"""
AWP2 Extreme Stress-Pose QA Validator (for Dragon, Warrior, and all future Wardrobe sets)
=========================================================================================
Reads an AWP2 .bin pack and runs quantitative skinning & extreme-pose deformation gates:
  1. Cross-side bone contamination on Legs/LegsKnee (X < -0.015 with _r bone or X > +0.015 with _l bone) -> MUST BE 0
  2. Crotch/midline thigh mixing (|X| < 0.010 with both thigh_l and thigh_r) -> MUST BE 0
  3. Extreme Sprint/Stride (+60/-55 deg legs, +32 deg torso yaw) & High-Kick (+85 deg) LBS edge-stretch check
  4. Optional live visual dump into BlenderMCP if --show-blender is passed
"""
import sys
import os
import struct
import math
import json

RIG_DIR = "/home/ultimaibrahim/.gemini/antigravity/brain/03d840b8-b0d5-4720-88c8-d33e7d64d600/scratch/game_models"


def read_awp2(path):
    records = {}
    with open(path, "rb") as f:
        magic = f.read(4)
        assert magic == b"AWP2", f"Unexpected magic: {magic}"
        count = struct.unpack("<I", f.read(4))[0]
        for _ in range(count):
            klen = struct.unpack("<H", f.read(2))[0]
            key = f.read(klen).decode("utf-8")
            nb = struct.unpack("<H", f.read(2))[0]
            bones = []
            for _ in range(nb):
                bl = struct.unpack("<H", f.read(2))[0]
                bones.append(f.read(bl).decode("utf-8"))
            nv = struct.unpack("<I", f.read(4))[0]
            pos = []
            bw = []
            for _ in range(nv):
                px, py, pz, nx, ny, nz, u, v = struct.unpack("<3f3f2f", f.read(32))
                b0, b1, b2, b3, w0, w1, w2, w3 = struct.unpack("<4B4f", f.read(20))
                _sp = struct.unpack("<2B", f.read(2))
                # Convert Unity raw space (v * 0.01) back to meters
                pos.append((px * 100.0, py * 100.0, pz * 100.0))
                bw.append(((b0, w0), (b1, w1), (b2, w2), (b3, w3)))
            nt = struct.unpack("<I", f.read(4))[0]
            tris = struct.unpack(f"<{nt}I", f.read(4 * nt))
            records[key] = {"bones": bones, "pos": pos, "bw": bw, "tris": tris}
    return records


def rot_x(p, pivot, deg):
    r = math.radians(deg)
    c, s = math.cos(r), math.sin(r)
    x = p[0] - pivot[0]
    y = p[1] - pivot[1]
    z = p[2] - pivot[2]
    return (x + pivot[0], y * c - z * s + pivot[1], y * s + z * c + pivot[2])


def rot_z(p, pivot, deg):
    r = math.radians(deg)
    c, s = math.cos(r), math.sin(r)
    x = p[0] - pivot[0]
    y = p[1] - pivot[1]
    z = p[2] - pivot[2]
    return (x * c - y * s + pivot[0], x * s + y * c + pivot[1], z + pivot[2])


def eval_extreme_pose(rec, pose_name="sprint"):
    """Apply simplified real-pivot LBS rotation for Sprint (+60/-55 legs, +32 torso yaw) or HighKick (+85)."""
    bones = [b.lower() for b in rec["bones"]]
    pos = rec["pos"]
    bw = rec["bw"]
    tris = rec["tris"]

    # Approximate real pivots in meters (Girl/Man average hip Z~0.92, X~+-0.095, spine Z~1.12)
    piv_l = (-0.095, 0.0, 0.92)
    piv_r = ( 0.095, 0.0, 0.92)
    piv_s = ( 0.000, 0.0, 1.12)

    deformed = []
    for p, w4 in zip(pos, bw):
        dx = dy = dz = 0.0
        for bi, w in w4:
            if w <= 1e-5 or bi >= len(bones):
                continue
            bn = bones[bi]
            q = p
            if pose_name == "sprint":
                if any(k in bn for k in ("thigh_l", "calf_l", "foot_l", "ball_l", "toe_l")):
                    q = rot_x(p, piv_l, +60.0)
                elif any(k in bn for k in ("thigh_r", "calf_r", "foot_r", "ball_r", "toe_r")):
                    q = rot_x(p, piv_r, -55.0)
                elif any(k in bn for k in ("spine_02", "spine_03", "clavicle", "upperarm")):
                    q = rot_z(p, piv_s, +32.0)
            elif pose_name == "highkick":
                if any(k in bn for k in ("thigh_l", "calf_l", "foot_l", "ball_l", "toe_l")):
                    q = rot_x(p, piv_l, +85.0)
                elif any(k in bn for k in ("thigh_r", "calf_r", "foot_r", "ball_r", "toe_r")):
                    q = rot_x(p, piv_r, -25.0)
            dx += q[0] * w
            dy += q[1] * w
            dz += q[2] * w
        deformed.append((dx, dy, dz))

    # Measure edge stretch ratios across all triangles
    max_ratio = 1.0
    bad_edges = 0
    for i in range(0, len(tris) - 2, 3):
        a, b, c = tris[i], tris[i + 1], tris[i + 2]
        for u, v in ((a, b), (b, c), (c, a)):
            p0, p1 = pos[u], pos[v]
            d0 = math.dist(p0, p1)
            if d0 < 0.003:
                continue
            d1 = math.dist(deformed[u], deformed[v])
            ratio = d1 / d0
            if ratio > max_ratio:
                max_ratio = ratio
            if ratio > 3.0:
                bad_edges += 1
    return max_ratio, bad_edges


def audit_awp2(bin_path):
    recs = read_awp2(bin_path)
    print(f"=== EXTREME STRESS-POSE QA: {os.path.basename(bin_path)} ({len(recs)} meshes) ===")
    all_ok = True
    for key, rec in recs.items():
        bones = [b.lower() for b in rec["bones"]]
        cross_side = 0
        mid_mix = 0
        if "Legs" in key and "SpineCord" not in key:
            for p, w4 in zip(rec["pos"], rec["bw"]):
                has_l = any(w > 0.05 and ("_l" in bones[bi]) for bi, w in w4 if bi < len(bones))
                has_r = any(w > 0.05 and ("_r" in bones[bi]) for bi, w in w4 if bi < len(bones))
                if p[0] < -0.015 and has_r:
                    cross_side += 1
                elif p[0] > 0.015 and has_l:
                    cross_side += 1
                if abs(p[0]) <= 0.010 and has_l and has_r:
                    mid_mix += 1
        sp_max, sp_bad = eval_extreme_pose(rec, "sprint")
        hk_max, hk_bad = eval_extreme_pose(rec, "highkick")
        status = "PASS"
        if cross_side > 0 or mid_mix > 0 or sp_bad > 0 or hk_bad > 0:
            status = "FAIL"
            all_ok = False
        print(f"  {key:15s} | cross_side={cross_side:3d} mid_mix={mid_mix:3d} | sprint_max={sp_max:.2f}x (bad={sp_bad:3d}) | kick_max={hk_max:.2f}x (bad={hk_bad:3d}) | {status}")
    print(f"OVERALL STRESS-POSE QA: {'PASS' if all_ok else 'FAIL'}")
    return 0 if all_ok else 1


if __name__ == "__main__":
    p = sys.argv[1] if len(sys.argv) > 1 else "aether-loader/src/Aether.Mods/Aether.Mods.Wardrobe/Resources/dragon_armor_set.bin"
    sys.exit(audit_awp2(p))
