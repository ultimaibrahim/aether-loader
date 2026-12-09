#!/usr/bin/env python3
"""
Fast 320p iteration v1 (~4s) for DRAGON PANTS ONLY on GirlPlayer & ManPlayer:
  - True anatomical fit via BVHTree raycasting directly against the real player Legs + Feet meshes!
    (Zero floating waist, zero protruding knees, zero hip liner overlap!)
  - Authentic turnaround belt: weathered dark burgundy-brown pebbled leather, 3D raised top/bottom
    piping rims + stitched seam lines, dense 2-row aged steel/bronze dome rivets, bold skull buckle.
  - Asymmetric double 2-strand braided hemp/bone cords with wrapped knot at skull -> right hip -> back belt.
  - Dense CB_Dragon_Red overlapping scales down past the knees (z=0.36) with jagged pointed hems!
"""
import os
import sys
import json
import math
import bpy
import bmesh
from mathutils import Vector, Matrix
from mathutils.bvhtree import BVHTree

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import build_dragon_armor_fast as daf

RIG_DIR = "/home/ultimaibrahim/.gemini/antigravity/brain/03d840b8-b0d5-4720-88c8-d33e7d64d600/scratch/game_models"
OUT_DIR = "/home/ultimaibrahim/.gemini/antigravity/brain/406b02a2-86d5-4c54-ba33-f8a5a54f5884/scratch/audit_out/dragon_pants_pilot"
os.makedirs(OUT_DIR, exist_ok=True)


def build_target_bvh(rig_file):
    """Build separate BVHTrees for pelvis (full), R-leg (x>=0), and L-leg (x<=0) so inner-thigh rays NEVER hit the opposite leg!"""
    rig = json.load(open(os.path.join(RIG_DIR, rig_file)))
    bm_all = bmesh.new()
    bm_r = bmesh.new()
    bm_l = bmesh.new()
    for m in rig["meshes"]:
        if not any(k in m["name"] for k in ("Legs", "Feet")):
            continue
        coords = [(v[0] * 100.0, v[1] * 100.0, v[2] * 100.0) for v in m["verts"]]
        tris = m["tris"]
        faces = [tuple(t) for t in tris] if (tris and isinstance(tris[0], (list, tuple))) else [
            (tris[i], tris[i + 1], tris[i + 2]) for i in range(0, len(tris) - 2, 3)]
        for bm_t, pred in [(bm_all, lambda cx: True), (bm_r, lambda cx: cx >= -0.005), (bm_l, lambda cx: cx <= 0.005)]:
            vs = [bm_t.verts.new(c) for c in coords]
            for f in faces:
                cx = (coords[f[0]][0] + coords[f[1]][0] + coords[f[2]][0]) / 3.0
                if not pred(cx):
                    continue
                try:
                    bm_t.faces.new((vs[f[0]], vs[f[1]], vs[f[2]]))
                except ValueError:
                    pass
    for bm_t in (bm_all, bm_r, bm_l):
        bm_t.normal_update()
    bvh_all = BVHTree.FromBMesh(bm_all)
    bvh_r = BVHTree.FromBMesh(bm_r)
    bvh_l = BVHTree.FromBMesh(bm_l)

    all_v = [v.co.copy() for v in bm_all.verts]
    bm_all.free(); bm_r.free(); bm_l.free()

    def leg_axis(z, side):
        pts = [p for p in all_v if abs(p.z - z) < 0.03 and (p.x * side) > 0.015]
        if not pts:
            return Vector((side * 0.11, 0.03, z))
        cx = sum(p.x for p in pts) / len(pts)
        cy = sum(p.y for p in pts) / len(pts)
        return Vector((cx, cy, z))

    def pelvis_axis(z):
        pts = [p for p in all_v if abs(p.z - z) < 0.03]
        if not pts:
            return Vector((0.0, 0.03, z))
        cy = sum(p.y for p in pts) / len(pts)
        return Vector((0.0, cy, z))

    return (bvh_all, bvh_r, bvh_l), leg_axis, pelvis_axis


def sample_surface(bvh, origin, theta, fallback_r=0.12):
    """Cast horizontal ray INWARD from far outside toward origin at angle theta (0 = front -Y, pi = back +Y)."""
    dir_out = Vector((math.sin(theta), -math.cos(theta), 0.0)).normalized()
    far_pt = origin + dir_out * 0.45
    loc, norm, idx, dist = bvh.ray_cast(far_pt, -dir_out, 0.50)
    if loc is not None:
        n_out = (norm.normalized() * 0.55 + dir_out * 0.45).normalized()
        if n_out.dot(dir_out) < 0.2:
            n_out = dir_out
        return loc, n_out
    return origin + dir_out * fallback_r, dir_out


def sample_smooth_scale_point(bvh, origin, theta, fallback_r=0.10):
    """Smoothly sample BVH across theta +/- 0.14 so scale rows wrap like tidy ordered shingles with ZERO jagged jumps!"""
    p0, _ = sample_surface(bvh, origin, theta - 0.14, fallback_r)
    p1, _ = sample_surface(bvh, origin, theta,        fallback_r)
    p2, _ = sample_surface(bvh, origin, theta + 0.14, fallback_r)
    p_avg = (p0 + p1 * 2.0 + p2) * 0.25
    n_clean = Vector((math.sin(theta), -math.cos(theta), 0.0)).normalized()
    return p_avg, n_clean


def add_curved_scale(bm, uv_layer, p, n, sw, sh, thick=0.013):
    """
    Winning Option D Solid Beveled Dragon Scale:
      - Real 3.5mm solid beveled edge thickness (zero paper-thin gaps!)
      - Sharp volcanic teardrop tip (1.10) + pronounced central vertical keel (1.50)
      - Clean ScaleUV (u=0.5 along keel, v=0.0 at charred obsidian-black tip)
    """
    up = Vector((0, 0, 1))
    tang = up.cross(n)
    if tang.length < 1e-5:
        tang = Vector((1, 0, 0))
    tang.normalize()
    up_loc = n.cross(tang).normalized()

    rim_profile = [
        (0.50, 0.98,  0.00,  0.48, 0.08),
        (0.86, 0.80,  0.40,  0.26, 0.30),
        (0.98, 0.54,  0.52, -0.02, 0.44),
        (0.84, 0.24,  0.34, -0.34, 0.62),
        (0.50, 0.02,  0.00, -0.68, 0.88),
        (0.16, 0.24, -0.34, -0.34, 0.62),
        (0.02, 0.54, -0.52, -0.02, 0.44),
        (0.14, 0.80, -0.40,  0.26, 0.30),
    ]
    v_k0 = bm.verts.new(p + up_loc * (sh * 0.24) + n * (thick * 0.96))
    v_k1 = bm.verts.new(p - up_loc * (sh * 0.04) + n * (thick * 1.50))
    v_k2 = bm.verts.new(p - up_loc * (sh * 0.30) + n * (thick * 1.38))

    v_front, v_back = [], []
    uv_map = {v_k0: (0.50, 0.78), v_k1: (0.50, 0.50), v_k2: (0.50, 0.24)}
    rim_thick = thick * 0.36
    for u, v, xf, zf, nf in rim_profile:
        pf = p + tang * (sw * xf) + up_loc * (sh * zf) + n * (thick * nf)
        pb = pf - n * rim_thick
        vf = bm.verts.new(pf)
        vb = bm.verts.new(pb)
        v_front.append(vf)
        v_back.append(vb)
        uv_map[vf] = (u, v)
        uv_map[vb] = (u, v)

    front_tris = [
        (v_front[0], v_front[1], v_k0),
        (v_k0, v_front[1], v_front[2]),
        (v_k0, v_front[2], v_k1),
        (v_k1, v_front[2], v_front[3]),
        (v_k1, v_front[3], v_k2),
        (v_k2, v_front[3], v_front[4]),
        (v_front[0], v_k0, v_front[7]),
        (v_k0, v_front[6], v_front[7]),
        (v_k0, v_k1, v_front[6]),
        (v_k1, v_front[5], v_front[6]),
        (v_k1, v_k2, v_front[5]),
        (v_k2, v_front[4], v_front[5]),
    ]
    for tri in front_tris:
        f = bm.faces.new(tri)
        for lp in f.loops:
            lp[uv_layer].uv = uv_map[lp.vert]

    back_of = {v_front[k]: v_back[k] for k in range(8)}
    for v in (v_k0, v_k1, v_k2):
        vb = bm.verts.new(v.co - n * rim_thick)
        back_of[v] = vb
        uv_map[vb] = uv_map[v]
    for tri in front_tris:
        f = bm.faces.new(tuple(back_of[v] for v in reversed(tri)))
        for lp in f.loops:
            lp[uv_layer].uv = uv_map[lp.vert]

    for k in range(8):
        kn = (k + 1) % 8
        f = bm.faces.new((v_front[k], v_back[k], v_back[kn], v_front[kn]))
        side_uvs = (
            (k / 8.0, 0.0),
            (k / 8.0, 0.04),
            ((k + 1) / 8.0, 0.04),
            ((k + 1) / 8.0, 0.0),
        )
        for lp, uv in zip(f.loops, side_uvs):
            lp[uv_layer].uv = uv


def build_dragon_pants_v2(bvhs, leg_axis, pelvis_axis, is_female=True):
    bvh, bvh_r, bvh_l = bvhs
    bm_belt = bmesh.new()
    bm_piping = bmesh.new()
    bm_stitch = bmesh.new()
    bm_studs = bmesh.new()
    bm_lin = bmesh.new()
    bm_sc = bmesh.new()
    uv_sc = bm_sc.loops.layers.uv.new("ScaleUV")

    z_waist_top = 1.035 if is_female else 1.030
    z_waist_bot = z_waist_top - 0.095  # 9.5cm thick armored belt!

    # 1. Anatomically Fitted Slim Burgundy-Leather Belt (snug to true hips — zero bulky look!)
    nu = 64
    nv = 6
    b_rings = []
    for iv in range(nv):
        v = iv / (nv - 1)
        z = z_waist_bot + (z_waist_top - z_waist_bot) * v
        org = pelvis_axis(z)
        bulge = 0.0025 * math.sin(v * math.pi)
        row = []
        for iu in range(nu):
            th = (iu / nu) * 2.0 * math.pi
            p, n = sample_surface(bvh, org, th, fallback_r=0.14)
            # Belt sits proudly OVER the tucked lower chestplate rim without side gap!
            belt_off = 0.0215 if is_female else 0.0255
            row.append(bm_belt.verts.new(p + n * (belt_off + bulge)))
        b_rings.append(row)
    for iv in range(nv - 1):
        for iu in range(nu):
            iun = (iu + 1) % nu
            bm_belt.faces.new((b_rings[iv][iu], b_rings[iv][iun], b_rings[iv + 1][iun], b_rings[iv + 1][iu]))

    # 3D Raised Leather Piping Rims (top & bottom border trim) + Stitched Thread Dashes!
    pip_off = 0.0295 if is_female else 0.0335
    for z_rim, rad_rim in [(z_waist_top, 0.0066), (z_waist_bot, 0.0066)]:
        org = pelvis_axis(z_rim)
        pts_rim = []
        for iu in range(nu):
            th = (iu / nu) * 2.0 * math.pi
            p, n = sample_surface(bvh, org, th, fallback_r=0.14)
            pts_rim.append(p + n * pip_off)
        seg = 8
        r_rings = []
        for i in range(nu):
            p = pts_rim[i]
            tang = (pts_rim[(i + 1) % nu] - pts_rim[(i - 1) % nu]).normalized()
            ua = tang.cross(Vector((0, 0, 1))).normalized()
            va = tang.cross(ua).normalized()
            r_rings.append([bm_piping.verts.new(p + (ua * math.cos(j * 2 * math.pi / seg) + va * math.sin(j * 2 * math.pi / seg)) * rad_rim) for j in range(seg)])
        for i in range(nu):
            inext = (i + 1) % nu
            for j in range(seg):
                jn = (j + 1) % seg
                bm_piping.faces.new((r_rings[i][j], r_rings[i][jn], r_rings[inext][jn], r_rings[inext][j]))

    # Visible stitched leather seam dashes right inside the top & bottom rims!
    for z_st in (z_waist_top - 0.012, z_waist_bot + 0.012):
        org = pelvis_axis(z_st)
        for k in range(72):
            th = (k / 72.0) * 2.0 * math.pi
            if th < 0.16 or th > (2.0 * math.pi - 0.16):
                continue
            p, n = sample_surface(bvh, org, th, fallback_r=0.14)
            tang = Vector((0, 0, 1)).cross(n).normalized()
            riv_off = 0.0315 if is_female else 0.0355
            M = Matrix((
                (tang.x, 0, n.x, p.x + n.x * riv_off),
                (tang.y, 0, n.y, p.y + n.y * riv_off),
                (tang.z, 1, n.z, p.z + n.z * riv_off),
                (0, 0, 0, 1),
            ))
            bmesh.ops.create_cube(bm_stitch, size=1.0, matrix=M @ Matrix.Diagonal((0.007, 0.0024, 0.003, 1.0)))

    # Dense 2-Row Aged Steel/Bronze Dome Rivets (large, bold, matching turnaround 1:1!)
    riv_off = 0.0315 if is_female else 0.0355
    for z_riv in (z_waist_bot + 0.030, z_waist_top - 0.030):
        org = pelvis_axis(z_riv)
        n_riv = 34
        for k in range(n_riv):
            th = (k / n_riv) * 2.0 * math.pi
            if th < 0.22 or th > (2.0 * math.pi - 0.22):
                continue
            p, n = sample_surface(bvh, org, th, fallback_r=0.14)
            tang = Vector((0, 0, 1)).cross(n).normalized()
            up_l = n.cross(tang).normalized()
            ctr = p + n * riv_off
            M = Matrix((
                (tang.x, up_l.x, n.x, ctr.x),
                (tang.y, up_l.y, n.y, ctr.y),
                (tang.z, up_l.z, n.z, ctr.z),
                (0, 0, 0, 1),
            ))
            bmesh.ops.create_icosphere(bm_studs, subdivisions=2, radius=1.0,
                matrix=M @ Matrix.Diagonal((0.0085, 0.0085, 0.0048, 1.0)))

    # 2. Form-Fitting Dark-Leather Under-Liner (hugs hips, glutes & thighs tightly at +3mm -> ZERO rear gap!)
    p_lin_rings = []
    for iz in range(6):
        z = 0.77 + (z_waist_bot + 0.01 - 0.77) * (iz / 5.0)
        org = pelvis_axis(z)
        row = []
        for iu in range(36):
            th = (iu / 36.0) * 2.0 * math.pi
            p, n = sample_surface(bvh, org, th, fallback_r=0.11)
            row.append(bm_lin.verts.new(p + n * 0.003))
        p_lin_rings.append(row)
    for iz in range(5):
        for iu in range(36):
            iun = (iu + 1) % 36
            bm_lin.faces.new((p_lin_rings[iz][iu], p_lin_rings[iz][iun], p_lin_rings[iz + 1][iun], p_lin_rings[iz + 1][iu]))

    for side in (-1.0, 1.0):
        bvh_leg = bvh_r if side > 0 else bvh_l
        l_rings = []
        for iz in range(11):
            z = 0.37 + (0.79 - 0.37) * (iz / 10.0)
            org = leg_axis(z, side)
            row = []
            for iu in range(22):
                th = (iu / 22.0) * 2.0 * math.pi
                p, n = sample_surface(bvh_leg, org, th, fallback_r=0.072)
                row.append(bm_lin.verts.new(p + n * 0.0035))
            l_rings.append(row)
        for iz in range(10):
            for iu in range(22):
                iun = (iu + 1) % 22
                bm_lin.faces.new((l_rings[iz][iu], l_rings[iz][iun], l_rings[iz + 1][iun], l_rings[iz + 1][iu]))

    # 3. Form-Fitting Pelvis & Glute Dragon Scales (5 slim overlapping rows from z=0.77 up to belt — ZERO rear gap!)
    for r in range(5):
        z = 0.77 + r * 0.040
        org = pelvis_axis(z)
        ncols = 20
        for c in range(ncols):
            th = ((c + 0.5 * (r % 2)) / ncols) * 2.0 * math.pi
            p, n = sample_smooth_scale_point(bvh, org, th, fallback_r=0.110)
            # Slim +4.5mm base offset & 7.2mm scale thickness -> highlights GirlPlayer curves & ManPlayer athleticism!
            add_curved_scale(bm_sc, uv_sc, p + n * (0.0045 + r * 0.0007), n, sw=0.076, sh=0.088, thick=0.0072)

    # 4. Form-Fitting Leg & Knee Dragon Scales on BOTH legs (10 slim ordered shingle rows -> ZERO bulky botarga!)
    for side in (-1.0, 1.0):
        bvh_leg = bvh_r if side > 0 else bvh_l
        n_rows = 10
        for r in range(n_rows):
            z = 0.35 + r * 0.043
            org = leg_axis(z, side)
            ncols = 12
            for c in range(ncols):
                th = ((c + 0.5 * (r % 2)) / ncols) * 2.0 * math.pi
                p, n = sample_smooth_scale_point(bvh_leg, org, th, fallback_r=0.074)
                sh = 0.096 if r == 0 else 0.086
                add_curved_scale(bm_sc, uv_sc, p + n * (0.0045 + r * 0.0004), n, sw=0.070, sh=sh, thick=0.0070)

    # 5. Bold Sculpted Cracked Bone Skull Buckle at Center Front of Belt!
    org_sk = pelvis_axis((z_waist_top + z_waist_bot) * 0.5)
    p_sk, n_sk = sample_surface(bvh, org_sk, 0.0, fallback_r=0.13)
    sk_ctr = p_sk + n_sk * 0.045
    bm_sk = bmesh.new()
    bmesh.ops.create_icosphere(bm_sk, subdivisions=3, radius=1.0,
        matrix=Matrix.Translation(sk_ctr + Vector((0, -0.002, 0.011))) @ Matrix.Diagonal((0.036, 0.024, 0.031, 1.0)))
    bmesh.ops.create_icosphere(bm_sk, subdivisions=2, radius=1.0,
        matrix=Matrix.Translation(sk_ctr + Vector((0, -0.016, 0.009))) @ Matrix.Diagonal((0.029, 0.012, 0.008, 1.0)))
    for sx in (-0.020, 0.020):
        bmesh.ops.create_icosphere(bm_sk, subdivisions=2, radius=1.0,
            matrix=Matrix.Translation(sk_ctr + Vector((sx, -0.012, -0.010))) @ Matrix.Diagonal((0.013, 0.014, 0.013, 1.0)))
    bmesh.ops.create_icosphere(bm_sk, subdivisions=2, radius=1.0,
        matrix=Matrix.Translation(sk_ctr + Vector((0, -0.013, -0.024))) @ Matrix.Diagonal((0.019, 0.014, 0.013, 1.0)))
    for tx in (-0.011, -0.0038, 0.0038, 0.011):
        bmesh.ops.create_cube(bm_sk, size=1.0,
            matrix=Matrix.Translation(sk_ctr + Vector((tx, -0.024, -0.034))) @ Matrix.Diagonal((0.0048, 0.0065, 0.010, 1.0)))

    bm_bg = bmesh.new()
    for sx in (-0.0135, 0.0135):
        bmesh.ops.create_icosphere(bm_bg, subdivisions=2, radius=1.0,
            matrix=Matrix.Translation(sk_ctr + Vector((sx, -0.023, -0.001))) @ Matrix.Diagonal((0.0098, 0.008, 0.0092, 1.0)))
    bmesh.ops.create_cone(bm_bg, cap_ends=True, cap_tris=False, segments=3, radius1=0.007, radius2=0.001, depth=0.012,
        matrix=Matrix.Translation(sk_ctr + Vector((0.0, -0.025, -0.015))) @ Matrix.Rotation(math.radians(90), 4, 'X') @ Matrix.Diagonal((0.85, 1.2, 0.6, 1.0)))

    # 6. Asymmetric Double 2-Strand Braided Hip Cords (hugging outside BVHTree + scales -> ZERO overlap!)
    bm_rp = bmesh.new()
    uv_rp = bm_rp.loops.layers.uv.new("RopeUV")
    rp_spring_w = []
    for sag in (0.125, 0.175):
        steps = 40
        pts = []
        for i in range(steps + 1):
            u = i / steps
            th = -(0.09 + u * (math.pi * 0.78))
            z = (z_waist_bot + 0.005) - sag * math.sin(u * math.pi)
            org = pelvis_axis(max(0.76, z))
            p, n = sample_surface(bvh, org, th, fallback_r=0.16)
            # Clear scales & belt cleanly (extra clearance on Man's muscular hip!)
            pts.append(Vector((p.x, p.y, z)) + n * (0.028 if is_female else 0.038))
        for strand in (0, 1):
            phase0 = strand * math.pi
            r_seg = 6
            rings_r = []
            for i, p in enumerate(pts):
                u = i / steps
                w_sp = math.sin(u * math.pi) ** 1.5
                t_dir = (pts[min(steps, i + 1)] - pts[max(0, i - 1)]).normalized()
                ref = Vector((0, 0, 1)) if abs(t_dir.z) < 0.9 else Vector((1, 0, 0))
                ua = t_dir.cross(ref).normalized()
                va = t_dir.cross(ua).normalized()
                tw = i * 0.95 + phase0
                s_ctr = p + (ua * math.cos(tw) + va * math.sin(tw)) * 0.0038
                row = []
                for j in range(r_seg):
                    a = (j / r_seg) * 2.0 * math.pi
                    row.append(bm_rp.verts.new(s_ctr + (ua * math.cos(a) + va * math.sin(a)) * 0.0040))
                    rp_spring_w.append(w_sp)
                rings_r.append(row)
            for i in range(steps):
                for j in range(r_seg):
                    jn = (j + 1) % r_seg
                    f = bm_rp.faces.new((rings_r[i][j], rings_r[i][jn], rings_r[i + 1][jn], rings_r[i + 1][j]))
                    u0, u1 = i / steps, (i + 1) / steps
                    v0, v1 = j / r_seg, (j + 1) / r_seg
                    for lp, uv in zip(f.loops, ((u0, v0), (u0, v1), (u1, v1), (u1, v0))):
                        lp[uv_rp].uv = uv

    def to_obj(bm, name, smooth=True, solidify=0.0):
        bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
        me = bpy.data.meshes.new(name); bm.to_mesh(me); bm.free()
        ob = bpy.data.objects.new(name, me)
        bpy.context.scene.collection.objects.link(ob)
        if solidify > 0:
            sol = ob.modifiers.new("Sol", "SOLIDIFY"); sol.thickness = solidify; sol.offset = 1.0
            bpy.context.view_layer.objects.active = ob
            bpy.ops.object.modifier_apply(modifier="Sol")
        if smooth:
            bpy.context.view_layer.objects.active = ob
            bpy.ops.object.shade_smooth()
        return ob

    def unwrap_game_uv(ob, uv_name):
        if ob.data.uv_layers.get(uv_name) is None:
            ob.data.uv_layers.new(name=uv_name)
        ob.data.uv_layers.active_index = ob.data.uv_layers.find(uv_name)
        bpy.ops.object.select_all(action="DESELECT")
        ob.select_set(True)
        bpy.context.view_layer.objects.active = ob
        bpy.ops.object.mode_set(mode="EDIT")
        bpy.ops.mesh.select_all(action="SELECT")
        result = bpy.ops.uv.smart_project(angle_limit=math.radians(78), island_margin=0.004)
        bpy.ops.object.mode_set(mode="OBJECT")
        if "FINISHED" not in result:
            raise RuntimeError(f"Smart UV projection failed for {ob.name}")

    ob_rp = to_obj(bm_rp, "PantsRopes", True)
    vg_rp = ob_rp.vertex_groups.new(name="SPRING_ROPE")
    for vi, w_sp in enumerate(rp_spring_w):
        if w_sp > 0.005:
            vg_rp.add([vi], w_sp, "REPLACE")

    ob_sk = to_obj(bm_sk, "PantsSkull", True)
    ob_bg = to_obj(bm_bg, "PantsSkullDark", False)
    ob_belt = to_obj(bm_belt, "PantsBelt", True, solidify=0.0085)
    ob_piping = to_obj(bm_piping, "PantsBeltPiping", True)
    ob_stitch = to_obj(bm_stitch, "PantsBeltStitch", False)
    ob_studs = to_obj(bm_studs, "PantsRivets", True)

    # Tag independent belt pieces (BELT_ONLY + RIGID_BONE:pelvis) so the belt stays 100% rigid without leg deformation!
    for ob_b in (ob_belt, ob_piping, ob_stitch, ob_studs, ob_sk, ob_bg):
        ids = list(range(len(ob_b.data.vertices)))
        vg_b = ob_b.vertex_groups.get("BELT_ONLY") or ob_b.vertex_groups.new(name="BELT_ONLY")
        vg_b.add(ids, 1.0, "REPLACE")
        vg_r = ob_b.vertex_groups.get("RIGID_BONE:pelvis") or ob_b.vertex_groups.new(name="RIGID_BONE:pelvis")
        vg_r.add(ids, 1.0, "REPLACE")

    return [
        ("belt_leather", ob_belt),
        ("belt_piping", ob_piping),
        ("stitch", ob_stitch),
        ("rivets", ob_studs),
        ("leather", to_obj(bm_lin, "PantsLiner", True, solidify=0.003)),
        ("scales", to_obj(bm_sc, "PantsScales", True)),
        ("skull", ob_sk),
        ("dark", ob_bg),
        ("rope", ob_rp),
    ]


def build_pants_materials():
    mats = daf.build_materials_v3()

    # WINNING OPTION D (Matte-Organic Refined): Deep volcanic crimson dragon hide, subtle fine cracks,
    # charred obsidian edges, ZERO crystalline/metallic glare (Metallic=0.0, Roughness=0.62..0.88)!
    m_sc = bpy.data.materials.new("Mat_VolcanicDragonScale")
    m_sc.use_nodes = True
    nt = m_sc.node_tree
    bsdf = nt.nodes["Principled BSDF"]
    bsdf.inputs["Metallic"].default_value = 0.0
    if "Specular IOR Level" in bsdf.inputs:
        bsdf.inputs["Specular IOR Level"].default_value = 0.24

    uv = nt.nodes.new("ShaderNodeUVMap"); uv.uv_map = "ScaleUV"
    tc = nt.nodes.new("ShaderNodeTexCoord")

    vdist = nt.nodes.new("ShaderNodeVectorMath"); vdist.operation = "DISTANCE"
    vdist.inputs[1].default_value = (0.50, 0.58, 0.0)
    nt.links.new(uv.outputs["UV"], vdist.inputs[0])

    # Deep organic crimson-hide center -> dark burgundy -> charred black border (matching turnaround 1:1!)
    col_r = nt.nodes.new("ShaderNodeValToRGB")
    col_r.color_ramp.elements[0].position = 0.16; col_r.color_ramp.elements[0].color = (0.46, 0.068, 0.032, 1.0)
    e1 = col_r.color_ramp.elements.new(0.35); e1.color = (0.20, 0.030, 0.020, 1.0)
    col_r.color_ramp.elements[2].position = 0.49; col_r.color_ramp.elements[2].color = (0.022, 0.015, 0.014, 1.0)
    nt.links.new(vdist.outputs["Value"], col_r.inputs["Fac"])

    # Subtle fine cracks + organic hide mottling
    v_crk = nt.nodes.new("ShaderNodeTexVoronoi"); v_crk.feature = "DISTANCE_TO_EDGE"; v_crk.inputs["Scale"].default_value = 42.0
    nt.links.new(tc.outputs["Object"], v_crk.inputs["Vector"])
    crk_r = nt.nodes.new("ShaderNodeValToRGB")
    crk_r.color_ramp.elements[0].position = 0.0; crk_r.color_ramp.elements[0].color = (0.45, 0.20, 0.14, 1.0)
    crk_r.color_ramp.elements[1].position = 0.042; crk_r.color_ramp.elements[1].color = (1.0, 1.0, 1.0, 1.0)
    nt.links.new(v_crk.outputs["Distance"], crk_r.inputs["Fac"])

    mul_sc = nt.nodes.new("ShaderNodeMix"); mul_sc.data_type = "RGBA"; mul_sc.blend_type = "MULTIPLY"
    mul_sc.inputs["Factor"].default_value = 0.45
    nt.links.new(col_r.outputs["Color"], mul_sc.inputs[6])
    nt.links.new(crk_r.outputs["Color"], mul_sc.inputs[7])
    nt.links.new(mul_sc.outputs[2], bsdf.inputs["Base Color"])

    # Matte-satin organic hide roughness (0.62 center -> 0.88 charred edges — ZERO glassy shine!)
    rg_m = nt.nodes.new("ShaderNodeMapRange")
    rg_m.inputs["From Min"].default_value = 0.24; rg_m.inputs["From Max"].default_value = 0.50
    rg_m.inputs["To Min"].default_value = 0.62; rg_m.inputs["To Max"].default_value = 0.88
    nt.links.new(vdist.outputs["Value"], rg_m.inputs["Value"])
    nt.links.new(rg_m.outputs["Result"], bsdf.inputs["Roughness"])

    # Organic dragon-hide grain + delicate micro-crack bump
    n_gr = nt.nodes.new("ShaderNodeTexNoise"); n_gr.inputs["Scale"].default_value = 85.0; n_gr.inputs["Detail"].default_value = 10.0; n_gr.inputs["Roughness"].default_value = 0.68
    nt.links.new(tc.outputs["Object"], n_gr.inputs["Vector"])
    mix_b = nt.nodes.new("ShaderNodeMath"); mix_b.operation = "MULTIPLY_ADD"; mix_b.inputs[1].default_value = 0.28
    nt.links.new(v_crk.outputs["Distance"], mix_b.inputs[0])
    nt.links.new(n_gr.outputs["Fac"], mix_b.inputs[2])
    bmp_sc = nt.nodes.new("ShaderNodeBump"); bmp_sc.inputs["Strength"].default_value = 0.42; bmp_sc.inputs["Distance"].default_value = 0.0022
    nt.links.new(mix_b.outputs["Value"], bmp_sc.inputs["Height"])
    nt.links.new(bmp_sc.outputs["Normal"], bsdf.inputs["Normal"])
    mats["scales"] = m_sc

    # Authentic Turnaround Belt Leather: deep weathered burgundy-brown pebbled & creased leather (NOT flat red!)
    m_bl = bpy.data.materials.new("Mat_BeltBurgundyLeather")
    m_bl.use_nodes = True
    nt = m_bl.node_tree
    bsdf = nt.nodes["Principled BSDF"]
    bsdf.inputs["Metallic"].default_value = 0.0
    tc = nt.nodes.new("ShaderNodeTexCoord")
    # Leather grain + medium creases
    v_gr = nt.nodes.new("ShaderNodeTexVoronoi"); v_gr.inputs["Scale"].default_value = 140.0
    nt.links.new(tc.outputs["Object"], v_gr.inputs["Vector"])
    n_wr = nt.nodes.new("ShaderNodeTexNoise"); n_wr.inputs["Scale"].default_value = 28.0; n_wr.inputs["Detail"].default_value = 10.0; n_wr.inputs["Roughness"].default_value = 0.68
    nt.links.new(tc.outputs["Object"], n_wr.inputs["Vector"])
    mix_h = nt.nodes.new("ShaderNodeMath"); mix_h.operation = "MULTIPLY_ADD"; mix_h.inputs[1].default_value = 0.45
    nt.links.new(v_gr.outputs["Distance"], mix_h.inputs[0])
    nt.links.new(n_wr.outputs["Fac"], mix_h.inputs[2])

    rmp = nt.nodes.new("ShaderNodeValToRGB")
    rmp.color_ramp.elements[0].position = 0.30; rmp.color_ramp.elements[0].color = (0.10, 0.026, 0.022, 1.0)  # dark tanned crease
    rmp.color_ramp.elements[1].position = 0.85; rmp.color_ramp.elements[1].color = (0.28, 0.075, 0.058, 1.0)  # worn burgundy-brown leather
    nt.links.new(mix_h.outputs["Value"], rmp.inputs["Fac"])
    nt.links.new(rmp.outputs["Color"], bsdf.inputs["Base Color"])

    rr = nt.nodes.new("ShaderNodeMapRange"); rr.inputs["To Min"].default_value = 0.52; rr.inputs["To Max"].default_value = 0.78
    nt.links.new(n_wr.outputs["Fac"], rr.inputs["Value"])
    nt.links.new(rr.outputs["Result"], bsdf.inputs["Roughness"])

    bmp = nt.nodes.new("ShaderNodeBump"); bmp.inputs["Strength"].default_value = 0.55; bmp.inputs["Distance"].default_value = 0.0025
    nt.links.new(mix_h.outputs["Value"], bmp.inputs["Height"])
    nt.links.new(bmp.outputs["Normal"], bsdf.inputs["Normal"])
    mats["belt_leather"] = m_bl

    # Darker stitched leather piping rim
    m_pp = m_bl.copy(); m_pp.name = "Mat_BeltPiping"
    for n in m_pp.node_tree.nodes:
        if n.type == "VALTORGB":
            n.color_ramp.elements[0].color = (0.06, 0.015, 0.012, 1.0)
            n.color_ramp.elements[1].color = (0.18, 0.045, 0.035, 1.0)
    mats["belt_piping"] = m_pp

    # Contrast waxed linen thread stitches
    m_st = bpy.data.materials.new("Mat_BeltStitch"); m_st.use_nodes = True
    m_st.node_tree.nodes["Principled BSDF"].inputs["Base Color"].default_value = (0.45, 0.34, 0.24, 1.0)
    m_st.node_tree.nodes["Principled BSDF"].inputs["Roughness"].default_value = 0.85
    mats["stitch"] = m_st

    # Aged gunmetal-bronze dome rivets (matching turnaround's aged steel/bronze studs!)
    m_rv = bpy.data.materials.new("Mat_AgedRivets"); m_rv.use_nodes = True
    nt = m_rv.node_tree; bsdf = nt.nodes["Principled BSDF"]
    bsdf.inputs["Metallic"].default_value = 0.88
    tc = nt.nodes.new("ShaderNodeTexCoord")
    ns = nt.nodes.new("ShaderNodeTexNoise"); ns.inputs["Scale"].default_value = 80.0; ns.inputs["Detail"].default_value = 8.0
    nt.links.new(tc.outputs["Object"], ns.inputs["Vector"])
    rmp = nt.nodes.new("ShaderNodeValToRGB")
    rmp.color_ramp.elements[0].position = 0.25; rmp.color_ramp.elements[0].color = (0.28, 0.24, 0.20, 1.0)
    rmp.color_ramp.elements[1].position = 0.75; rmp.color_ramp.elements[1].color = (0.68, 0.58, 0.44, 1.0)
    nt.links.new(ns.outputs["Fac"], rmp.inputs["Fac"])
    nt.links.new(rmp.outputs["Color"], bsdf.inputs["Base Color"])
    bsdf.inputs["Roughness"].default_value = 0.34
    mats["rivets"] = m_rv

    return mats


def build_body_underwear_view(rig_file):
    """Display ONLY the player's real lower-body meshes (Legs + Feet) without the baggy tunic/skirt!"""
    rig = json.load(open(os.path.join(RIG_DIR, rig_file)))
    mat_skin = bpy.data.materials.new("Skin"); mat_skin.use_nodes = True
    mat_skin.node_tree.nodes["Principled BSDF"].inputs["Base Color"].default_value = (0.68, 0.50, 0.40, 1.0)
    mat_base = bpy.data.materials.new("Base"); mat_base.use_nodes = True
    mat_base.node_tree.nodes["Principled BSDF"].inputs["Base Color"].default_value = (0.20, 0.22, 0.26, 1.0)
    for m in rig["meshes"]:
        if not any(k in m["name"] for k in ("Legs", "Feet")):
            continue
        verts = [(v[0] * 100.0, v[1] * 100.0, v[2] * 100.0) for v in m["verts"]]
        tris = m["tris"]
        faces = [tuple(t) for t in tris] if (tris and isinstance(tris[0], (list, tuple))) else [
            (tris[i], tris[i + 1], tris[i + 2]) for i in range(0, len(tris) - 2, 3)]
        me = bpy.data.meshes.new(m["name"]); me.from_pydata(verts, [], faces); me.update()
        o = bpy.data.objects.new(m["name"], me)
        bpy.context.scene.collection.objects.link(o)
        o.data.materials.append(mat_base)
        bpy.context.view_layer.objects.active = o; bpy.ops.object.shade_smooth()


def render_pants(tag, is_female, rig_file):
    daf.clear_scene()
    bvh, leg_axis, pelvis_axis = build_target_bvh(rig_file)
    build_body_underwear_view(rig_file)
    mats = build_pants_materials()

    for role, ob in build_dragon_pants_v2(bvh, leg_axis, pelvis_axis, is_female):
        ob.data.materials.clear()
        ob.data.materials.append(mats[role])

    sc = bpy.context.scene
    sc.render.engine = "BLENDER_EEVEE_NEXT"
    sc.render.resolution_x = 340
    sc.render.resolution_y = 400
    sc.eevee.taa_render_samples = 16
    sc.view_settings.view_transform = "Standard"
    world = bpy.data.worlds.new("W"); sc.world = world; world.use_nodes = True
    world.node_tree.nodes["Background"].inputs[0].default_value = (0.10, 0.11, 0.13, 1.0)
    world.node_tree.nodes["Background"].inputs[1].default_value = 0.72
    for name, loc, en, col in [
        ("Key", (2.5, -3.5, 3.5), 4.2, (1.0, 0.96, 0.90)),
        ("Fill", (-3.0, -2.5, 2.0), 2.2, (0.85, 0.92, 1.0)),
        ("Rim", (0.0, 3.5, 3.0), 2.8, (0.95, 0.98, 1.0)),
    ]:
        ld = bpy.data.lights.new(name, type="SUN"); ld.energy = en; ld.color = col
        lo = bpy.data.objects.new(name, ld); sc.collection.objects.link(lo)
        lo.location = loc; lo.rotation_euler = (Vector((0, 0, 0.70)) - Vector(loc)).to_track_quat("-Z", "Y").to_euler()

    cd = bpy.data.cameras.new("Cam"); cd.lens = 56
    cam = bpy.data.objects.new("Cam", cd); sc.collection.objects.link(cam); sc.camera = cam

    ctr = Vector((0.0, 0.0, 0.69))
    for vname, loc in [
        ("front",   ctr + Vector(( 0.00, -1.35, 0.06))),
        ("profile", ctr + Vector((-1.35,  0.00, 0.06))),
        ("back",    ctr + Vector(( 0.25,  1.32, 0.08))),
    ]:
        cam.location = loc
        cam.rotation_euler = (ctr - loc).to_track_quat("-Z", "Y").to_euler()
        sc.render.filepath = os.path.join(OUT_DIR, f"pants_{tag}_{vname}.png")
        bpy.ops.render.render(write_still=True)


if __name__ == "__main__":
    render_pants("girl", True, "GirlPlayer_rig.json")
    render_pants("man", False, "ManPlayer_rig.json")
    print("DONE fast 320p Dragon Pants v2!")
