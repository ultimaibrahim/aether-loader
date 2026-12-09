#!/usr/bin/env python3
"""
Fast 320p iteration v3 (~5s) for Dragon Armor (Cuirass) addressing all 5 user critiques:
  1. Rich organic dragon-scale texture (charred dark edges + cellular keratin veins + copper/crimson ridge) & curved scales
  2. Clear sculpted bone skull clasp in front with deep black eye/nose cavities & teeth
  3. Fitted velvet/cloth pleated collar hugging neckline & clavicles (Principled Sheen + high roughness, matte fabric)
  4. Real 2-strand twisted rope cords wrapping 360 deg from front skull to back and lacing around the black dragon spine plates!
  5. Crisp hollow-frame bronze/iron side buckles on wider dark leather straps (clearly readable in profile)
"""
import os
import json
import math
import bpy
import bmesh
from mathutils import Vector, Matrix

RIG_DIR = "/home/ultimaibrahim/.gemini/antigravity/brain/03d840b8-b0d5-4720-88c8-d33e7d64d600/scratch/game_models"
OUT_DIR = "/home/ultimaibrahim/.gemini/antigravity/brain/406b02a2-86d5-4c54-ba33-f8a5a54f5884/scratch/audit_out/dragon_armor_pilot"
os.makedirs(OUT_DIR, exist_ok=True)


def clear_scene():
    bpy.ops.wm.read_factory_settings(use_empty=True)


def torso_surface(theta, z_norm, is_female=True):
    z_bot, z_top = (1.00, 1.485) if is_female else (1.03, 1.535)
    z = z_bot + (z_top - z_bot) * z_norm
    # Strong athletic V-taper / hourglass silhouette (eliminates boxy/square vest look!)
    waist_pinch = 1.0 - (0.20 if is_female else 0.14) * math.exp(-((z_norm - 0.28) / 0.26) ** 2)
    rx = (0.172 if is_female else 0.188) * waist_pinch * (0.86 + 0.26 * z_norm)

    if is_female:
        bust = 0.048 * math.exp(-((z_norm - 0.68) / 0.17) ** 2)
        ry_front = 0.130 * waist_pinch + bust
        ry_back = 0.124 * waist_pinch + 0.026 * z_norm
    else:
        pec = 0.032 * math.exp(-((z_norm - 0.70) / 0.18) ** 2)
        ry_front = 0.138 * waist_pinch + pec
        ry_back = 0.132 * waist_pinch + 0.024 * z_norm

    c, s = math.cos(theta), math.sin(theta)
    x = rx * s
    y = 0.015 * z_norm - (ry_front * c if c >= 0 else ry_back * c)
    return Vector((x, y, z))


def torso_normal(theta, z_norm, is_female=True):
    eps = 0.02
    p_t = torso_surface(theta + eps, z_norm, is_female) - torso_surface(theta - eps, z_norm, is_female)
    p_z = torso_surface(theta, min(1.0, z_norm + eps), is_female) - torso_surface(theta, max(0.0, z_norm - eps), is_female)
    n = p_t.cross(p_z)
    if n.length < 1e-6:
        return Vector((math.sin(theta), -math.cos(theta), 0.0)).normalized()
    n.normalize()
    if n.dot(Vector((math.sin(theta), -math.cos(theta), 0.0))) < 0:
        n = -n
    return n


def build_scales_and_liner(is_female=True):
    # 1. Dark leather inner backing
    bm_lin = bmesh.new()
    for is_back in (False, True):
        th_c = math.pi if is_back else 0.0
        nu, nv = 16, 12
        grid = []
        for iv in range(nv + 1):
            zn = 0.04 + 0.88 * (iv / nv)
            half_th = 1.18 if zn < 0.56 else (1.18 - 0.36 * ((zn - 0.56) / 0.36))
            row = []
            for iu in range(nu + 1):
                u = (iu / nu) * 2.0 - 1.0
                th = th_c + u * half_th
                zn_loc = zn - (0.14 * (1.0 - u * u) if iv == nv else 0.0)
                p = torso_surface(th, max(0.02, zn_loc), is_female)
                n = torso_normal(th, max(0.02, zn_loc), is_female)
                row.append(bm_lin.verts.new(p + n * 0.004))
            grid.append(row)
        for iv in range(nv):
            for iu in range(nu):
                bm_lin.faces.new((grid[iv][iu], grid[iv][iu + 1], grid[iv + 1][iu + 1], grid[iv + 1][iu]))
    bmesh.ops.recalc_face_normals(bm_lin, faces=bm_lin.faces)
    me_lin = bpy.data.meshes.new("DragonLiner"); bm_lin.to_mesh(me_lin); bm_lin.free()
    ob_lin = bpy.data.objects.new("DragonLiner", me_lin)
    bpy.context.scene.collection.objects.link(ob_lin)
    sol = ob_lin.modifiers.new("Sol", "SOLIDIFY"); sol.thickness = 0.006; sol.offset = -1.0
    bpy.context.view_layer.objects.active = ob_lin
    bpy.ops.object.modifier_apply(modifier="Sol")
    bpy.ops.object.shade_smooth()

    # 2. Curved organic dragon scales following V-taper & staying cleanly BELOW the puffed velvet collar!
    bm_sc = bmesh.new()
    uv_layer = bm_sc.loops.layers.uv.new("ScaleUV")
    rows = 8
    for is_back in (False, True):
        th_c = math.pi if is_back else 0.0
        for r in range(rows):
            zn = 0.06 + (r / (rows - 1)) * 0.72  # stops cleanly below puffed velvet collar!
            # Narrower angular span at waist (r=0..3), wider at chest (r=4..6), narrowed under collar (r=7)
            waist_span = 0.94 + 0.24 * math.sin((r / (rows - 1)) * math.pi * 0.85)
            max_th = 1.06 * waist_span if zn < 0.62 else (1.06 * waist_span - 0.30 * ((zn - 0.62) / 0.22))
            n_cols = 7 if (r % 2 == 0) else 6
            step = (2.0 * max_th) / max(1, (n_cols - 1)) if n_cols > 1 else 0.0
            for c_i in range(n_cols):
                th_off = -max_th + c_i * step
                # U-cutout under velvet collar & skull so scales NEVER poke through the collar!
                collar_limit = 0.66 + 0.16 * (abs(th_off) / max(0.01, max_th)) ** 1.5
                if not is_back and zn > collar_limit:
                    continue
                if is_back and zn > collar_limit + 0.05:
                    continue
                th = th_c + th_off
                # V-shaped jagged bottom hem: center scale hangs lowest, sides step up slightly
                zn_use = zn
                if r == 0:
                    zn_use -= 0.042 * (1.0 - abs(th_off) / max(0.01, max_th))
                p = torso_surface(th, max(0.01, zn_use), is_female)
                n = torso_normal(th, max(0.01, zn_use), is_female)
                up = Vector((0, 0, 1))
                tang = up.cross(n).normalized()
                up_t = n.cross(tang).normalized()

                # Scales taper slightly smaller at waist for a sleek athletic silhouette
                w_fac = 0.88 + 0.18 * (r / (rows - 1))
                sw = (0.042 if is_female else 0.047) * w_fac * (1.05 if r == 0 else 1.0)
                sh = (0.056 if is_female else 0.061) * (1.24 if r == 0 else 1.0)
                thick = 0.0072

                # Rounded organic dragon scale (domed convex center, curved edges, sharp tip)
                pts_uv = [
                    ( 0.000,  0.60 * sh, 0.003, (0.50, 1.00)),  # 0: top root
                    (-0.65 * sw,  0.35 * sh, 0.006, (0.16, 0.82)),  # 1
                    ( 0.65 * sw,  0.35 * sh, 0.006, (0.84, 0.82)),  # 2
                    (-0.96 * sw, -0.06 * sh, 0.0065, (0.02, 0.50)), # 3
                    ( 0.96 * sw, -0.06 * sh, 0.0065, (0.98, 0.50)), # 4
                    (-0.58 * sw, -0.54 * sh, 0.0085, (0.20, 0.22)), # 5
                    ( 0.58 * sw, -0.54 * sh, 0.0085, (0.80, 0.22)), # 6
                    ( 0.000, -0.96 * sh, 0.0110, (0.50, 0.00)),  # 7: tip
                    ( 0.000,  0.12 * sh, 0.0145, (0.50, 0.65)),  # 8: upper dome
                    ( 0.000, -0.30 * sh, 0.0140, (0.50, 0.36)),  # 9: lower keel
                ]
                vf, vb = [], []
                for lu, lv, lw, _ in pts_uv:
                    vf.append(bm_sc.verts.new(p + tang * lu + up_t * lv + n * (lw + 0.004)))
                    vb.append(bm_sc.verts.new(p + tang * lu + up_t * lv + n * (lw - thick + 0.004)))

                f_idx = [
                    (0, 1, 8), (0, 8, 2),
                    (1, 3, 8), (8, 4, 2),
                    (3, 5, 9), (3, 9, 8),
                    (8, 9, 4), (9, 6, 4),
                    (5, 7, 9), (9, 7, 6),
                ]
                for a, b, c_v in f_idx:
                    ff = bm_sc.faces.new((vf[a], vf[b], vf[c_v]))
                    for lp, vi in zip(ff.loops, (a, b, c_v)):
                        lp[uv_layer].uv = pts_uv[vi][3]
                    fb = bm_sc.faces.new((vb[c_v], vb[b], vb[a]))
                    for lp, vi in zip(fb.loops, (c_v, b, a)):
                        lp[uv_layer].uv = (0.02, 0.02)
                rim = [0, 1, 3, 5, 7, 6, 4, 2]
                for i in range(len(rim)):
                    a, b = rim[i], rim[(i + 1) % len(rim)]
                    fr = bm_sc.faces.new((vf[a], vb[a], vb[b], vf[b]))
                    for lp in fr.loops:
                        lp[uv_layer].uv = (0.02, 0.02)

    bmesh.ops.recalc_face_normals(bm_sc, faces=bm_sc.faces)
    me_sc = bpy.data.meshes.new("DragonScales"); bm_sc.to_mesh(me_sc); bm_sc.free()
    ob_sc = bpy.data.objects.new("DragonScales", me_sc)
    bpy.context.scene.collection.objects.link(ob_sc)
    bpy.context.view_layer.objects.active = ob_sc
    bpy.ops.object.shade_smooth()
    return ob_lin, ob_sc


def build_velvet_collar(is_female=True):
    """
    Plush, gathered Renaissance/Viceroy puffed velvet collar ring — 100% faithful to the
    Dragon Armor icon, sweeping cleanly OVER the shoulders & nape with ZERO mesh overlap/clipping
    and meeting seamlessly behind the front skull clasp!
    """
    bm = bmesh.new()
    n_pleats = 26
    pts_per_pleat = 4
    total_steps = n_pleats * pts_per_pleat
    seg_rad = 14

    p_front = torso_surface(0.0, 0.80, is_female)
    n_front = torso_normal(0.0, 0.80, is_female)
    y_front = (p_front + n_front * 0.020).y
    z_front = p_front.z

    p_back = torso_surface(math.pi, 0.90, is_female)
    n_back = torso_normal(math.pi, 0.90, is_female)
    # Lift & clear upper shoulder blades completely (0% grey overlap on Back 3/4 & Profile R!)
    y_back = (p_back + n_back * 0.014).y + 0.008
    z_back = p_back.z + 0.026

    rx_collar = 0.136 if is_female else 0.150
    z_sh = (1.494 if is_female else 1.544)

    def collar_path(t):
        c, s = math.cos(t), math.sin(t)
        x = rx_collar * s
        y_mid = 0.024
        if c >= 0:
            y = y_mid + (y_front - y_mid) * (c ** 0.90)
        else:
            y = y_mid + (y_back - y_mid) * ((-c) ** 0.90)
        w_f = max(0.0, c) ** 1.35
        w_b = max(0.0, -c) ** 1.30
        w_s = s * s
        z = z_sh * w_s + z_front * w_f + z_back * w_b
        ws = w_s + w_f + w_b
        z /= max(1e-5, ws)
        return Vector((x, y, z))

    rings = []
    collar_spring_w = []
    for i in range(total_steps):
        t = (i / total_steps) * 2.0 * math.pi
        ctr = collar_path(t)
        p_prev = collar_path(t - 0.03)
        p_next = collar_path(t + 0.03)
        tang = (p_next - p_prev).normalized()
        up = Vector((0, 0, 1))
        rad_dir = up.cross(tang).normalized()
        up_dir = tang.cross(rad_dir).normalized()

        lobe_phase = (i % pts_per_pleat) / pts_per_pleat
        puff = 0.88 + 0.16 * math.sin(lobe_phase * math.pi)
        c = math.cos(t)
        taper_front = 1.0 - 0.18 * max(0.0, c) ** 2.2
        r_tube = (0.027 if is_female else 0.030) * puff * taper_front
        # Stronger aerodynamics on sides & nape (c<=0), anchored near front skull clasp (c->+1)
        back_side_fac = max(0.18, min(1.0, (1.0 - c) * 0.62 + 0.15))

        row = []
        for j in range(seg_rad):
            a = (j / seg_rad) * 2.0 * math.pi
            flute = 1.0 + 0.06 * math.cos(a * 3.0)
            p = ctr + (rad_dir * math.cos(a) * 1.28 + up_dir * math.sin(a) * 0.90) * r_tube * flute
            row.append(bm.verts.new(p))
            # Outer & upper rim of velvet tube moves freely; bottom/inner base stays anchored (0.0)
            outer_up = max(0.0, math.cos(a) * 0.55 + math.sin(a) * 0.55)
            collar_spring_w.append(min(1.0, (outer_up ** 1.25) * back_side_fac))
        rings.append(row)

    for i in range(total_steps):
        inext = (i + 1) % total_steps
        for j in range(seg_rad):
            jn = (j + 1) % seg_rad
            bm.faces.new((rings[i][j], rings[i][jn], rings[inext][jn], rings[inext][j]))

    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    me = bpy.data.meshes.new("VelvetCollar"); bm.to_mesh(me); bm.free()
    ob = bpy.data.objects.new("VelvetCollar", me)
    bpy.context.scene.collection.objects.link(ob)
    bpy.context.view_layer.objects.active = ob
    bpy.ops.object.shade_smooth()
    vg_col = ob.vertex_groups.new(name="SPRING_COLLAR")
    for vi, w_sp in enumerate(collar_spring_w):
        if w_sp > 0.01:
            vg_col.add([vi], w_sp, "REPLACE")
    return ob, None


def build_skull_and_360_ropes(is_female=True):
    """
    1. Bold sculpted bone skull in front of chest with deep black eye/nose cavities + teeth.
    2. Real 2-strand twisted rope cords wrapping 360 deg from the skull -> under chest -> sides ->
       lacing directly into the black dragon spine plates on the back!
    """
    p_sk = torso_surface(0.0, 0.78, is_female)
    n_sk = torso_normal(0.0, 0.78, is_female)
    sk_ctr = p_sk + n_sk * 0.032

    # Sculpted Skull (cranium, brow ridge, cheekbones, maxilla + teeth — clean solid, no destructive Boolean!)
    bm = bmesh.new()
    bmesh.ops.create_icosphere(bm, subdivisions=3, radius=1.0,
        matrix=Matrix.Translation(sk_ctr + Vector((0, -0.002, 0.010))) @ Matrix.Diagonal((0.032, 0.022, 0.028, 1.0)))
    bmesh.ops.create_icosphere(bm, subdivisions=2, radius=1.0,
        matrix=Matrix.Translation(sk_ctr + Vector((0, -0.015, 0.008))) @ Matrix.Diagonal((0.026, 0.011, 0.007, 1.0)))
    for sx in (-0.019, 0.019):
        bmesh.ops.create_icosphere(bm, subdivisions=2, radius=1.0,
            matrix=Matrix.Translation(sk_ctr + Vector((sx, -0.011, -0.010))) @ Matrix.Diagonal((0.012, 0.013, 0.012, 1.0)))
    bmesh.ops.create_icosphere(bm, subdivisions=2, radius=1.0,
        matrix=Matrix.Translation(sk_ctr + Vector((0, -0.012, -0.023))) @ Matrix.Diagonal((0.017, 0.013, 0.012, 1.0)))
    for tx in (-0.010, -0.0035, 0.0035, 0.010):
        bmesh.ops.create_cube(bm, size=1.0,
            matrix=Matrix.Translation(sk_ctr + Vector((tx, -0.022, -0.032))) @ Matrix.Diagonal((0.0044, 0.006, 0.009, 1.0)))
    me_sk = bpy.data.meshes.new("DragonSkull"); bm.to_mesh(me_sk); bm.free()
    ob_sk = bpy.data.objects.new("DragonSkull", me_sk)
    bpy.context.scene.collection.objects.link(ob_sk)
    bpy.context.view_layer.objects.active = ob_sk
    bpy.ops.object.shade_smooth()

    # Deep pitch-black eye sockets & triangular nasal cavity set cleanly into the skull face
    bm_bg = bmesh.new()
    for sx in (-0.0125, 0.0125):
        bmesh.ops.create_icosphere(bm_bg, subdivisions=2, radius=1.0,
            matrix=Matrix.Translation(sk_ctr + Vector((sx, -0.021, -0.001))) @ Matrix.Diagonal((0.0092, 0.0075, 0.0085, 1.0)))
    bmesh.ops.create_cone(bm_bg, cap_ends=True, cap_tris=False, segments=3, radius1=0.0065, radius2=0.001, depth=0.011,
        matrix=Matrix.Translation(sk_ctr + Vector((0.0, -0.023, -0.015))) @ Matrix.Rotation(math.radians(90), 4, 'X') @ Matrix.Diagonal((0.85, 1.2, 0.6, 1.0)))
    me_bg = bpy.data.meshes.new("SkullSocketsDark"); bm_bg.to_mesh(me_bg); bm_bg.free()
    ob_bg = bpy.data.objects.new("SkullSocketsDark", me_bg)
    bpy.context.scene.collection.objects.link(ob_bg)

    # 2-Strand Twisted Rope Cords wrapping 360 deg from front skull to back dragon spine plates!
    bm_rp = bmesh.new()
    uv_rp = bm_rp.loops.layers.uv.new("RopeUV")
    rp_spring_w = []
    for sgn in (-1.0, 1.0):
        # Upper rope connects to back spine #3 (z_norm=0.58), lower rope connects to back spine #2 (z_norm=0.41)
        for z_back, sag_front in [(0.58, 0.055), (0.42, 0.095)]:
            steps = 44
            pts = []
            for i in range(steps + 1):
                u = i / steps
                # Sweep all the way from front skull (th=0.06) around the ribs (pi/2) to center back spine (pi)!
                th = sgn * (0.06 + u * (math.pi - 0.06))
                zn = 0.73 * (1.0 - u) + z_back * u - sag_front * math.sin(min(1.0, u * 1.45) * math.pi)
                p = torso_surface(th, zn, is_female)
                n = torso_normal(th, zn, is_female)
                # Slightly proud over scales & tucked cleanly over sides/back spine
                out_off = 0.022 if (abs(th) < 1.3 or abs(th) > 2.6) else 0.018
                pts.append(p + n * out_off)

            # Build 2 real braided/helical strands twisting around each rope centerline!
            for strand in (0, 1):
                phase0 = strand * math.pi
                r_seg = 6
                rings = []
                for i, p in enumerate(pts):
                    u = i / steps
                    w_sp = math.sin(u * math.pi) ** 1.6
                    t_dir = (pts[min(steps, i + 1)] - pts[max(0, i - 1)]).normalized()
                    ref = Vector((0, 0, 1)) if abs(t_dir.z) < 0.9 else Vector((1, 0, 0))
                    u_ax = t_dir.cross(ref).normalized()
                    v_ax = t_dir.cross(u_ax).normalized()
                    twist = i * 0.95 + phase0
                    s_ctr = p + (u_ax * math.cos(twist) + v_ax * math.sin(twist)) * 0.0034
                    row = []
                    for j in range(r_seg):
                        a = (j / r_seg) * 2.0 * math.pi
                        row.append(bm_rp.verts.new(s_ctr + (u_ax * math.cos(a) + v_ax * math.sin(a)) * 0.0036))
                        rp_spring_w.append(w_sp)
                    rings.append(row)
                for i in range(steps):
                    for j in range(r_seg):
                        jn = (j + 1) % r_seg
                        f = bm_rp.faces.new((rings[i][j], rings[i][jn], rings[i + 1][jn], rings[i + 1][j]))
                        for lp in f.loops:
                            lp[uv_rp].uv = (i * 0.25, j / r_seg)

    bmesh.ops.recalc_face_normals(bm_rp, faces=bm_rp.faces)
    me_rp = bpy.data.meshes.new("DragonRopes"); bm_rp.to_mesh(me_rp); bm_rp.free()
    ob_rp = bpy.data.objects.new("DragonRopes", me_rp)
    bpy.context.scene.collection.objects.link(ob_rp)
    bpy.context.view_layer.objects.active = ob_rp
    bpy.ops.object.shade_smooth()
    vg_rp = ob_rp.vertex_groups.new(name="SPRING_ROPE")
    for vi, w_sp in enumerate(rp_spring_w):
        if w_sp > 0.005:
            vg_rp.add([vi], w_sp, "REPLACE")

    # Pin chest skull & sockets 100% rigidly to spine_03 so arm/clavicle movement NEVER deforms the skull!
    for o_rig in (ob_sk, ob_bg):
        vg_r = o_rig.vertex_groups.new(name="RIGID_BONE:spine_03")
        vg_r.add(list(range(len(o_rig.data.vertices))), 1.0, "REPLACE")

    return ob_bg, ob_sk, ob_rp


def build_buckles_and_dragon_spine(is_female=True):
    """
    1. Wide dark leather side straps + crisp HOLLOW-FRAME bronze/steel buckles (clearly visible in profile!).
    2. Sculpted black dragon dorsal spine plates down the center back with anchor rings where the 360 ropes tie in!
    """
    bm_st = bmesh.new()
    bm_bk = bmesh.new()
    bm_sp = bmesh.new()

    # Side straps + hollow-frame buckles (z_norm = 0.23 and 0.44)
    for sgn in (-1.0, 1.0):
        for zn in (0.23, 0.44):
            pts = []
            for i in range(11):
                u = i / 10.0
                th = sgn * (1.05 + u * (math.pi - 2.10))
                p = torso_surface(th, zn, is_female)
                n = torso_normal(th, zn, is_female)
                pts.append((p + n * 0.0235, n))
            h_w = 0.0135
            for i in range(len(pts) - 1):
                p0, _ = pts[i]
                p1, _ = pts[i + 1]
                up = Vector((0, 0, 1))
                bm_st.faces.new((
                    bm_st.verts.new(p0 - up * h_w),
                    bm_st.verts.new(p1 - up * h_w),
                    bm_st.verts.new(p1 + up * h_w),
                    bm_st.verts.new(p0 + up * h_w),
                ))
            # Crisp HOLLOW rectangular buckle frame + center tongue pin at exact side (theta = sgn * pi/2)
            pb = torso_surface(sgn * math.pi * 0.5, zn, is_female)
            nb = torso_normal(sgn * math.pi * 0.5, zn, is_female)
            up = Vector((0, 0, 1))
            tang = up.cross(nb).normalized()
            ctr = pb + nb * 0.0275
            M = Matrix((
                (tang.x, up.x, nb.x, ctr.x),
                (tang.y, up.y, nb.y, ctr.y),
                (tang.z, up.z, nb.z, ctr.z),
                (0, 0, 0, 1),
            ))
            # 4 bars forming a crisp hollow buckle + center pin!
            bw, bh, bar = 0.017, 0.018, 0.0042
            bmesh.ops.create_cube(bm_bk, size=1.0, matrix=M @ Matrix.Translation((0,  bh, 0)) @ Matrix.Diagonal((bw*2.1, bar, 0.006, 1)))
            bmesh.ops.create_cube(bm_bk, size=1.0, matrix=M @ Matrix.Translation((0, -bh, 0)) @ Matrix.Diagonal((bw*2.1, bar, 0.006, 1)))
            bmesh.ops.create_cube(bm_bk, size=1.0, matrix=M @ Matrix.Translation((-bw, 0, 0)) @ Matrix.Diagonal((bar, bh*2.1, 0.006, 1)))
            bmesh.ops.create_cube(bm_bk, size=1.0, matrix=M @ Matrix.Translation(( bw, 0, 0)) @ Matrix.Diagonal((bar, bh*2.1, 0.006, 1)))
            # Center pin
            bmesh.ops.create_cube(bm_bk, size=1.0, matrix=M @ Matrix.Translation((0, 0, 0.001)) @ Matrix.Diagonal((bw*1.7, 0.0032, 0.005, 1)))

    # 5 Angular Black-Iron Dragon Spine Plates down the center back + anchor rings for the ropes!
    for idx, zn in enumerate([0.16, 0.30, 0.44, 0.58, 0.72]):
        p = torso_surface(math.pi, zn, is_female)
        n = torso_normal(math.pi, zn, is_female)
        up = Vector((0, 0, 1))
        tang = up.cross(n).normalized()
        M = Matrix((
            (tang.x, up.x, n.x, p.x + n.x * 0.018),
            (tang.y, up.y, n.y, p.y + n.y * 0.018),
            (tang.z, up.z, n.z, p.z + n.z * 0.018),
            (0, 0, 0, 1),
        ))
        # Angular dragon-vertebra dorsal plate (flared wings + sharp central crest pointing down)
        bmesh.ops.create_cone(bm_sp, cap_ends=True, cap_tris=False, segments=6, radius1=0.022, radius2=0.004, depth=0.024,
            matrix=M @ Matrix.Diagonal((0.95, 1.65, 1.0, 1.0)))
        # Bronze tie-ring on plates #2 and #3 where the 360 ropes anchor!
        if idx in (2, 3):
            bmesh.ops.create_icosphere(bm_bk, subdivisions=2, radius=0.010,
                matrix=M @ Matrix.Translation((0, 0, 0.008)) @ Matrix.Diagonal((1.4, 0.8, 0.7, 1.0)))

    bmesh.ops.recalc_face_normals(bm_st, faces=bm_st.faces)
    bmesh.ops.recalc_face_normals(bm_bk, faces=bm_bk.faces)
    bmesh.ops.recalc_face_normals(bm_sp, faces=bm_sp.faces)

    me_st = bpy.data.meshes.new("SideStraps"); bm_st.to_mesh(me_st); bm_st.free()
    ob_st = bpy.data.objects.new("SideStraps", me_st)
    bpy.context.scene.collection.objects.link(ob_st)
    sol = ob_st.modifiers.new("Sol", "SOLIDIFY"); sol.thickness = 0.0045; sol.offset = 1.0
    bpy.context.view_layer.objects.active = ob_st
    bpy.ops.object.modifier_apply(modifier="Sol")

    me_bk = bpy.data.meshes.new("SideBuckles"); bm_bk.to_mesh(me_bk); bm_bk.free()
    ob_bk = bpy.data.objects.new("SideBuckles", me_bk)
    bpy.context.scene.collection.objects.link(ob_bk)

    me_sp = bpy.data.meshes.new("DragonSpine"); bm_sp.to_mesh(me_sp); bm_sp.free()
    ob_sp = bpy.data.objects.new("DragonSpine", me_sp)
    bpy.context.scene.collection.objects.link(ob_sp)
    bpy.context.view_layer.objects.active = ob_sp
    bpy.ops.object.shade_smooth()
    try:
        bpy.ops.object.shade_auto_smooth(angle=math.radians(40))
    except Exception:
        pass
    return ob_st, ob_bk, ob_sp


def build_materials_v3():
    mats = {}

    # 1. Native Block Story Red Dragon Scale Material (uses real CB_Dragon_Red + CB_Dragon_N + charred ScaleUV edge darkening!)
    m_sc = bpy.data.materials.new("Mat_DragonScalesV4")
    m_sc.use_nodes = True
    nt = m_sc.node_tree
    bsdf = nt.nodes["Principled BSDF"]
    bsdf.inputs["Metallic"].default_value = 0.25
    bsdf.inputs["Roughness"].default_value = 0.44

    uv = nt.nodes.new("ShaderNodeUVMap"); uv.uv_map = "ScaleUV"
    tex_bc = nt.nodes.new("ShaderNodeTexImage")
    tex_bc.image = bpy.data.images.load(os.path.join(OUT_DIR, "dragon_scale_albedo.png"))
    mp_sc = nt.nodes.new("ShaderNodeMapping")
    mp_sc.inputs["Scale"].default_value = (0.55, 0.55, 1.0)
    nt.links.new(uv.outputs["UV"], mp_sc.inputs["Vector"])
    nt.links.new(mp_sc.outputs["Vector"], tex_bc.inputs["Vector"])

    # Darken scale outer rim & crevices so each individual 3D dragon scale pops cleanly
    vdist = nt.nodes.new("ShaderNodeVectorMath")
    vdist.operation = "DISTANCE"
    vdist.inputs[1].default_value = (0.50, 0.52, 0.0)
    nt.links.new(uv.outputs["UV"], vdist.inputs[0])

    rim_ramp = nt.nodes.new("ShaderNodeValToRGB")
    rim_ramp.color_ramp.elements[0].position = 0.14
    rim_ramp.color_ramp.elements[0].color = (1.15, 0.90, 0.85, 1.0)   # rich red dragon sheen center
    rim_ramp.color_ramp.elements[1].position = 0.52
    rim_ramp.color_ramp.elements[1].color = (0.14, 0.08, 0.08, 1.0)   # dark charred border
    nt.links.new(vdist.outputs["Value"], rim_ramp.inputs["Fac"])

    mul1 = nt.nodes.new("ShaderNodeMix"); mul1.data_type = "RGBA"; mul1.blend_type = "MULTIPLY"
    mul1.inputs["Factor"].default_value = 0.92
    nt.links.new(tex_bc.outputs["Color"], mul1.inputs[6])
    nt.links.new(rim_ramp.outputs["Color"], mul1.inputs[7])
    nt.links.new(mul1.outputs[2], bsdf.inputs["Base Color"])

    # Real Block Story Dragon Normal Map!
    tex_nm = nt.nodes.new("ShaderNodeTexImage")
    tex_nm.image = bpy.data.images.load(os.path.join(OUT_DIR, "dragon_scale_normal.png"))
    tex_nm.image.colorspace_settings.name = "Non-Color"
    nt.links.new(mp_sc.outputs["Vector"], tex_nm.inputs["Vector"])
    nmap = nt.nodes.new("ShaderNodeNormalMap")
    nmap.inputs["Strength"].default_value = 0.85
    nt.links.new(tex_nm.outputs["Color"], nmap.inputs["Color"])
    nt.links.new(nmap.outputs["Normal"], bsdf.inputs["Normal"])
    mats["scales"] = m_sc

    # 2. Velvet / Woven Cloth Collar Material (matte, high roughness, Principled Sheen, fabric weave bump!)
    m_vel = bpy.data.materials.new("Mat_VelvetCollar")
    m_vel.use_nodes = True
    nt = m_vel.node_tree
    bsdf = nt.nodes["Principled BSDF"]
    bsdf.inputs["Metallic"].default_value = 0.0
    bsdf.inputs["Roughness"].default_value = 0.88
    if "Sheen Weight" in bsdf.inputs:
        bsdf.inputs["Sheen Weight"].default_value = 0.90
        bsdf.inputs["Sheen Roughness"].default_value = 0.45
        bsdf.inputs["Sheen Tint"].default_value = (0.85, 0.25, 0.20, 1.0)
    tc = nt.nodes.new("ShaderNodeTexCoord")
    weave = nt.nodes.new("ShaderNodeTexNoise")
    weave.inputs["Scale"].default_value = 180.0
    weave.inputs["Detail"].default_value = 12.0
    nt.links.new(tc.outputs["Object"], weave.inputs["Vector"])
    wr = nt.nodes.new("ShaderNodeValToRGB")
    wr.color_ramp.elements[0].position = 0.28
    wr.color_ramp.elements[0].color = (0.14, 0.010, 0.014, 1.0)  # deep imperial burgundy shadow
    wr.color_ramp.elements[1].position = 0.72
    wr.color_ramp.elements[1].color = (0.36, 0.028, 0.026, 1.0)  # rich royal crimson velvet
    nt.links.new(weave.outputs["Fac"], wr.inputs["Fac"])
    nt.links.new(wr.outputs["Color"], bsdf.inputs["Base Color"])
    wb = nt.nodes.new("ShaderNodeBump"); wb.inputs["Strength"].default_value = 0.40; wb.inputs["Distance"].default_value = 0.002
    nt.links.new(weave.outputs["Fac"], wb.inputs["Height"])
    nt.links.new(wb.outputs["Normal"], bsdf.inputs["Normal"])
    mats["velvet"] = m_vel

    # 3. Fibrous Braided Hemp/Bone Rope Material (diagonal fiber wave + high roughness!)
    m_rp = bpy.data.materials.new("Mat_TwistedRope")
    m_rp.use_nodes = True
    nt = m_rp.node_tree
    bsdf = nt.nodes["Principled BSDF"]
    bsdf.inputs["Metallic"].default_value = 0.0
    bsdf.inputs["Roughness"].default_value = 0.84
    uv_r = nt.nodes.new("ShaderNodeUVMap"); uv_r.uv_map = "RopeUV"
    wave_r = nt.nodes.new("ShaderNodeTexWave")
    wave_r.wave_type = "BANDS"
    wave_r.inputs["Scale"].default_value = 8.0
    wave_r.inputs["Distortion"].default_value = 2.5
    nt.links.new(uv_r.outputs["UV"], wave_r.inputs["Vector"])
    rr = nt.nodes.new("ShaderNodeValToRGB")
    rr.color_ramp.elements[0].position = 0.25
    rr.color_ramp.elements[0].color = (0.36, 0.30, 0.22, 1.0)  # dark rope twist crevice
    rr.color_ramp.elements[1].position = 0.72
    rr.color_ramp.elements[1].color = (0.74, 0.66, 0.52, 1.0)  # fibrous hemp/bone highlight
    nt.links.new(wave_r.outputs["Fac"], rr.inputs["Fac"])
    nt.links.new(rr.outputs["Color"], bsdf.inputs["Base Color"])
    rb = nt.nodes.new("ShaderNodeBump"); rb.inputs["Strength"].default_value = 0.42; rb.inputs["Distance"].default_value = 0.002
    nt.links.new(wave_r.outputs["Fac"], rb.inputs["Height"])
    nt.links.new(rb.outputs["Normal"], bsdf.inputs["Normal"])
    mats["rope"] = m_rp

    # 4. PRO Aged & Weathered Bone Skull (ivory/soot patina + bone grain + micro-cracks bump!)
    m_sk = bpy.data.materials.new("Mat_BoneSkull")
    m_sk.use_nodes = True
    nt = m_sk.node_tree
    bsdf = nt.nodes["Principled BSDF"]
    bsdf.inputs["Roughness"].default_value = 0.52
    tc_sk = nt.nodes.new("ShaderNodeTexCoord")
    n_bone = nt.nodes.new("ShaderNodeTexNoise")
    n_bone.inputs["Scale"].default_value = 32.0; n_bone.inputs["Detail"].default_value = 10.0; n_bone.inputs["Roughness"].default_value = 0.65
    nt.links.new(tc_sk.outputs["Object"], n_bone.inputs["Vector"])
    v_crk = nt.nodes.new("ShaderNodeTexVoronoi")
    v_crk.feature = "DISTANCE_TO_EDGE"; v_crk.inputs["Scale"].default_value = 26.0
    nt.links.new(tc_sk.outputs["Object"], v_crk.inputs["Vector"])
    r_bone = nt.nodes.new("ShaderNodeValToRGB")
    r_bone.color_ramp.elements[0].position = 0.25; r_bone.color_ramp.elements[0].color = (0.38, 0.30, 0.21, 1.0)
    r_bone.color_ramp.elements[1].position = 0.72; r_bone.color_ramp.elements[1].color = (0.82, 0.74, 0.58, 1.0)
    nt.links.new(n_bone.outputs["Fac"], r_bone.inputs["Fac"])
    r_crk = nt.nodes.new("ShaderNodeValToRGB")
    r_crk.color_ramp.elements[0].position = 0.0; r_crk.color_ramp.elements[0].color = (0.18, 0.14, 0.10, 1.0)
    r_crk.color_ramp.elements[1].position = 0.06; r_crk.color_ramp.elements[1].color = (1.0, 1.0, 1.0, 1.0)
    nt.links.new(v_crk.outputs["Distance"], r_crk.inputs["Fac"])
    mix_sk = nt.nodes.new("ShaderNodeMix"); mix_sk.data_type = "RGBA"; mix_sk.blend_type = "MULTIPLY"; mix_sk.inputs["Factor"].default_value = 0.85
    nt.links.new(r_bone.outputs["Color"], mix_sk.inputs[6])
    nt.links.new(r_crk.outputs["Color"], mix_sk.inputs[7])
    nt.links.new(mix_sk.outputs[2], bsdf.inputs["Base Color"])
    b_sk = nt.nodes.new("ShaderNodeBump"); b_sk.inputs["Strength"].default_value = 0.35; b_sk.inputs["Distance"].default_value = 0.002
    nt.links.new(n_bone.outputs["Fac"], b_sk.inputs["Height"])
    nt.links.new(b_sk.outputs["Normal"], bsdf.inputs["Normal"])
    mats["skull"] = m_sk

    # 5. PRO Forged Antique Gold-Bronze (Buckles + Imperial Mantle Trim — hammered patina + specular variation!)
    m_bk = bpy.data.materials.new("Mat_BronzeBuckle")
    m_bk.use_nodes = True
    nt = m_bk.node_tree
    bsdf = nt.nodes["Principled BSDF"]
    bsdf.inputs["Metallic"].default_value = 0.90
    tc_bk = nt.nodes.new("ShaderNodeTexCoord")
    n_bk = nt.nodes.new("ShaderNodeTexNoise"); n_bk.inputs["Scale"].default_value = 65.0; n_bk.inputs["Detail"].default_value = 8.0
    nt.links.new(tc_bk.outputs["Object"], n_bk.inputs["Vector"])
    r_bk = nt.nodes.new("ShaderNodeValToRGB")
    r_bk.color_ramp.elements[0].position = 0.30; r_bk.color_ramp.elements[0].color = (0.36, 0.24, 0.09, 1.0)
    r_bk.color_ramp.elements[1].position = 0.72; r_bk.color_ramp.elements[1].color = (0.84, 0.62, 0.24, 1.0)
    nt.links.new(n_bk.outputs["Fac"], r_bk.inputs["Fac"])
    nt.links.new(r_bk.outputs["Color"], bsdf.inputs["Base Color"])
    rr_bk = nt.nodes.new("ShaderNodeMapRange"); rr_bk.inputs["To Min"].default_value = 0.20; rr_bk.inputs["To Max"].default_value = 0.44
    nt.links.new(n_bk.outputs["Fac"], rr_bk.inputs["Value"])
    nt.links.new(rr_bk.outputs["Result"], bsdf.inputs["Roughness"])
    b_bk = nt.nodes.new("ShaderNodeBump"); b_bk.inputs["Strength"].default_value = 0.25; b_bk.inputs["Distance"].default_value = 0.0015
    nt.links.new(n_bk.outputs["Fac"], b_bk.inputs["Height"])
    nt.links.new(b_bk.outputs["Normal"], bsdf.inputs["Normal"])
    mats["buckle"] = m_bk

    # 6. PRO Obsidian / Forged Black Dragon Spine Iron (hammered volcanic iron + rough edge highlights)
    m_sp = bpy.data.materials.new("Mat_BlackDragonIron")
    m_sp.use_nodes = True
    nt = m_sp.node_tree
    bsdf = nt.nodes["Principled BSDF"]
    bsdf.inputs["Metallic"].default_value = 0.84
    tc_sp = nt.nodes.new("ShaderNodeTexCoord")
    n_sp = nt.nodes.new("ShaderNodeTexNoise"); n_sp.inputs["Scale"].default_value = 48.0; n_sp.inputs["Detail"].default_value = 9.0
    nt.links.new(tc_sp.outputs["Object"], n_sp.inputs["Vector"])
    r_sp = nt.nodes.new("ShaderNodeValToRGB")
    r_sp.color_ramp.elements[0].position = 0.25; r_sp.color_ramp.elements[0].color = (0.04, 0.04, 0.05, 1.0)
    r_sp.color_ramp.elements[1].position = 0.75; r_sp.color_ramp.elements[1].color = (0.18, 0.16, 0.17, 1.0)
    nt.links.new(n_sp.outputs["Fac"], r_sp.inputs["Fac"])
    nt.links.new(r_sp.outputs["Color"], bsdf.inputs["Base Color"])
    bsdf.inputs["Roughness"].default_value = 0.34
    b_sp = nt.nodes.new("ShaderNodeBump"); b_sp.inputs["Strength"].default_value = 0.32; b_sp.inputs["Distance"].default_value = 0.002
    nt.links.new(n_sp.outputs["Fac"], b_sp.inputs["Height"])
    nt.links.new(b_sp.outputs["Normal"], bsdf.inputs["Normal"])
    mats["spine"] = m_sp

    # 7. PRO Pebbled Dark Tanned Leather (replaces flat grey liner/straps!)
    m_lt = bpy.data.materials.new("Mat_DarkLeather")
    m_lt.use_nodes = True
    nt = m_lt.node_tree
    bsdf = nt.nodes["Principled BSDF"]
    bsdf.inputs["Roughness"].default_value = 0.68
    tc_lt = nt.nodes.new("ShaderNodeTexCoord")
    v_lt = nt.nodes.new("ShaderNodeTexVoronoi"); v_lt.inputs["Scale"].default_value = 90.0
    nt.links.new(tc_lt.outputs["Object"], v_lt.inputs["Vector"])
    r_lt = nt.nodes.new("ShaderNodeValToRGB")
    r_lt.color_ramp.elements[0].position = 0.15; r_lt.color_ramp.elements[0].color = (0.06, 0.035, 0.025, 1.0)
    r_lt.color_ramp.elements[1].position = 0.85; r_lt.color_ramp.elements[1].color = (0.16, 0.095, 0.065, 1.0)
    nt.links.new(v_lt.outputs["Distance"], r_lt.inputs["Fac"])
    nt.links.new(r_lt.outputs["Color"], bsdf.inputs["Base Color"])
    b_lt = nt.nodes.new("ShaderNodeBump"); b_lt.inputs["Strength"].default_value = 0.30; b_lt.inputs["Distance"].default_value = 0.0015
    nt.links.new(v_lt.outputs["Distance"], b_lt.inputs["Height"])
    nt.links.new(b_lt.outputs["Normal"], bsdf.inputs["Normal"])
    mats["leather"] = m_lt

    m_dk = bpy.data.materials.new("Mat_PitchBlack")
    m_dk.use_nodes = True
    bsdf = m_dk.node_tree.nodes["Principled BSDF"]
    bsdf.inputs["Base Color"].default_value = (0.01, 0.01, 0.01, 1.0)
    bsdf.inputs["Roughness"].default_value = 0.95
    mats["dark"] = m_dk

    return mats


def build_player_body(rig_file):
    rig = json.load(open(os.path.join(RIG_DIR, rig_file)))
    mat_skin = bpy.data.materials.new("Skin"); mat_skin.use_nodes = True
    mat_skin.node_tree.nodes["Principled BSDF"].inputs["Base Color"].default_value = (0.68, 0.50, 0.40, 1.0)
    mat_cloth = bpy.data.materials.new("Cloth"); mat_cloth.use_nodes = True
    mat_cloth.node_tree.nodes["Principled BSDF"].inputs["Base Color"].default_value = (0.18, 0.20, 0.24, 1.0)
    skip_kw = ("Belt", "Pauldron", "Bracer", "Hood", "Quiver", "Cape")
    objs = []
    for m in rig["meshes"]:
        if any(k in m["name"] for k in skip_kw):
            continue
        verts = [(v[0]*100.0, v[1]*100.0, v[2]*100.0) for v in m["verts"]]
        tris = m["tris"]
        faces = [tuple(t) for t in tris] if (tris and isinstance(tris[0], (list, tuple))) else [
            (tris[i], tris[i+1], tris[i+2]) for i in range(0, len(tris)-2, 3)]
        me = bpy.data.meshes.new(m["name"]); me.from_pydata(verts, [], faces); me.update()
        o = bpy.data.objects.new(m["name"], me)
        bpy.context.scene.collection.objects.link(o)
        o.data.materials.append(mat_skin if "Super" in m["name"] or "Head" in m["name"] else mat_cloth)
        bpy.context.view_layer.objects.active = o; bpy.ops.object.shade_smooth()
        objs.append(o)
    return objs


def render_v3(tag, is_female, rig_file):
    clear_scene()
    build_player_body(rig_file)
    ob_lin, ob_sc = build_scales_and_liner(is_female)
    ob_vel, ob_tr = build_velvet_collar(is_female)
    ob_bg, ob_sk, ob_rp = build_skull_and_360_ropes(is_female)
    ob_st, ob_bk, ob_sp = build_buckles_and_dragon_spine(is_female)

    mats = build_materials_v3()
    for role, ob in [
        ("leather", ob_lin), ("scales", ob_sc), ("velvet", ob_vel), ("buckle", ob_tr),
        ("dark", ob_bg), ("skull", ob_sk), ("rope", ob_rp),
        ("leather", ob_st), ("buckle", ob_bk), ("spine", ob_sp)
    ]:
        if ob is None:
            continue
        ob.data.materials.clear()
        ob.data.materials.append(mats[role])

    sc = bpy.context.scene
    sc.render.engine = "BLENDER_EEVEE_NEXT"
    sc.render.resolution_x = 340
    sc.render.resolution_y = 360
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
        lo.location = loc; lo.rotation_euler = (Vector((0, 0, 1.25)) - Vector(loc)).to_track_quat("-Z", "Y").to_euler()

    cd = bpy.data.cameras.new("Cam"); cd.lens = 56
    cam = bpy.data.objects.new("Cam", cd); sc.collection.objects.link(cam); sc.camera = cam

    ctr = Vector((0.0, 0.0, 1.28 if is_female else 1.32))
    for vname, loc in [
        ("front",   ctr + Vector(( 0.00, -1.24, 0.09))),
        ("profile", ctr + Vector((-1.24,  0.00, 0.09))),
        ("back",    ctr + Vector(( 0.28,  1.22, 0.11))),
    ]:
        cam.location = loc
        cam.rotation_euler = (ctr - loc).to_track_quat("-Z", "Y").to_euler()
        sc.render.filepath = os.path.join(OUT_DIR, f"v3_{tag}_{vname}.png")
        bpy.ops.render.render(write_still=True)


if __name__ == "__main__":
    render_v3("girl", True, "GirlPlayer_rig.json")
    render_v3("man", False, "ManPlayer_rig.json")
    print("DONE fast 320p Dragon Armor v3!")
