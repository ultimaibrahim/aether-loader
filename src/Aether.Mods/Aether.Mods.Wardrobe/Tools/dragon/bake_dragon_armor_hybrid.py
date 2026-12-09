#!/usr/bin/env python3
"""
Dragon Armor v3 (Option B — Sculpted 3D Lamellar Dragon Scale Cuirass + Rig-Fitted Shrinkwrap Pauldrons)
for BOTH GirlPlayer & ManPlayer:
  - Closed 360-deg dark burgundy-obsidian leather harness shell with 5.5mm inward Solidify
    (ZERO single-sided transparency, ZERO vanilla grey shirt gaps in profile!).
  - Full 3D manifold beveled lamellar dragon scales (closed backs -> ZERO backface transparency!)
    with front bottom row (r=0) cleanly split into hideable TorsoHem (HEM_FRONT_ONLY + SPRING_HEM).
  - Organic wrap-around layered dragon-scale pauldrons + obsidian crest spikes fitted directly
    to Body + Arms via BVHTree ray-cast + Shrinkwrap(OUTSIDE_SURFACE) -> Smooth -> Shrinkwrap(OUTSIDE_SURFACE).
  - Preserves all iconic props: puffed velvet collar (SPRING_COLLAR), rigid bone skull (RIGID_BONE:spine_03),
    lifted 2-strand braided ropes (SPRING_ROPE), bronze side buckles, and raised obsidian dorsal spine!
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
import build_dragon_pants_fast as dpf

RIG_DIR = "/home/ultimaibrahim/.gemini/antigravity/brain/03d840b8-b0d5-4720-88c8-d33e7d64d600/scratch/game_models"


def add_sleek_armor_scale(bm, uv_layer, p, n, sw, sh, thick=0.0085, tilt_down=0.14, up_override=None):
    """
    Manifold closed-back beveled lamellar dragon scale (32 tris, 0 boundary edges, 0 backface culling!).
    """
    if up_override is not None:
        up_loc = up_override.normalized()
        tang = n.cross(up_loc)
        if tang.length < 1e-5:
            tang = Vector((0, 1, 0))
        tang.normalize()
    else:
        up = Vector((0, 0, 1))
        tang = up.cross(n)
        if tang.length < 1e-5:
            tang = Vector((1, 0, 0))
        tang.normalize()
        up_loc = n.cross(tang).normalized()

    n_tilt = (n - up_loc * tilt_down).normalized()
    up_t = n_tilt.cross(tang).normalized()
    if up_t.dot(up_loc) < 0:
        up_t = -up_t

    rim_profile = [
        (0.50, 0.98,  0.00,  0.48, 0.05),
        (0.86, 0.80,  0.40,  0.25, 0.22),
        (0.98, 0.54,  0.50, -0.04, 0.34),
        (0.84, 0.24,  0.32, -0.36, 0.52),
        (0.50, 0.02,  0.00, -0.70, 0.72),
        (0.16, 0.24, -0.32, -0.36, 0.52),
        (0.02, 0.54, -0.50, -0.04, 0.34),
        (0.14, 0.80, -0.40,  0.25, 0.22),
    ]
    v_k0 = bm.verts.new(p + up_t * (sh * 0.24) + n_tilt * (thick * 0.70))
    v_k1 = bm.verts.new(p - up_t * (sh * 0.04) + n_tilt * (thick * 1.12))
    v_k2 = bm.verts.new(p - up_t * (sh * 0.32) + n_tilt * (thick * 1.05))

    v_front, v_back = [], []
    uv_map = {v_k0: (0.50, 0.78), v_k1: (0.50, 0.50), v_k2: (0.50, 0.24)}
    rim_thick = thick * 0.40
    for u, v, xf, zf, nf in rim_profile:
        pf = p + tang * (sw * xf) + up_t * (sh * zf) + n_tilt * (thick * nf)
        pb = pf - n_tilt * rim_thick
        vf = bm.verts.new(pf)
        vb = bm.verts.new(pb)
        v_front.append(vf)
        v_back.append(vb)
        uv_map[vf] = (u, v)
        uv_map[vb] = (u, v)

    front_tris = [
        (v_front[0], v_front[1], v_k0), (v_k0, v_front[1], v_front[2]), (v_k0, v_front[2], v_k1),
        (v_k1, v_front[2], v_front[3]), (v_k1, v_front[3], v_k2), (v_k2, v_front[3], v_front[4]),
        (v_front[0], v_k0, v_front[7]), (v_k0, v_front[6], v_front[7]), (v_k0, v_k1, v_front[6]),
        (v_k1, v_front[5], v_front[6]), (v_k1, v_k2, v_front[5]), (v_k2, v_front[4], v_front[5]),
    ]
    for tri in front_tris:
        f = bm.faces.new(tri)
        for lp in f.loops:
            lp[uv_layer].uv = uv_map[lp.vert]

    back_of = {v_front[k]: v_back[k] for k in range(8)}
    for v in (v_k0, v_k1, v_k2):
        vb = bm.verts.new(v.co - n_tilt * rim_thick)
        back_of[v] = vb
        uv_map[vb] = uv_map[v]
    for tri in front_tris:
        f = bm.faces.new(tuple(back_of[v] for v in reversed(tri)))
        for lp in f.loops:
            lp[uv_layer].uv = uv_map[lp.vert]

    for k in range(8):
        kn = (k + 1) % 8
        f = bm.faces.new((v_front[k], v_back[k], v_back[kn], v_front[kn]))
        for lp, uv in zip(f.loops, ((k / 8.0, 0.0), (k / 8.0, 0.04), ((k + 1) / 8.0, 0.04), ((k + 1) / 8.0, 0.0))):
            lp[uv_layer].uv = uv


def build_rig_collision_mesh(rig_file):
    """Build combined Body+Arms collision mesh + BVHTree + exact shoulder axis helper."""
    rig = json.load(open(os.path.join(RIG_DIR, rig_file)))
    bm = bmesh.new()
    arm_pts = []
    for m in rig["meshes"]:
        mn = m["name"]
        if not any(k in mn for k in ("Body", "Arms")):
            continue
        coords = [(v[0] * 100.0, v[1] * 100.0, v[2] * 100.0) for v in m["verts"]]
        tris = m["tris"]
        faces = [tuple(t) for t in tris] if (tris and isinstance(tris[0], (list, tuple))) else [
            (tris[i], tris[i + 1], tris[i + 2]) for i in range(0, len(tris) - 2, 3)
        ]
        vs = [bm.verts.new(c) for c in coords]
        for f in faces:
            try:
                bm.faces.new((vs[f[0]], vs[f[1]], vs[f[2]]))
            except ValueError:
                pass
        if "Arms" in mn:
            arm_pts.extend(Vector(c) for c in coords)

    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    bm.normal_update()
    bvh = BVHTree.FromBMesh(bm)

    me = bpy.data.meshes.new("RigCollisionTmp")
    bm.to_mesh(me)
    bm.free()
    ob = bpy.data.objects.new("RigCollisionTmp", me)
    bpy.context.scene.collection.objects.link(ob)

    def arm_axis(x_abs, sgn):
        pts = [p for p in arm_pts if abs(p.x - sgn * x_abs) < 0.035]
        if not pts:
            return Vector((sgn * x_abs, 0.045, 1.41))
        return Vector((sgn * x_abs, sum(p.y for p in pts) / len(pts), sum(p.z for p in pts) / len(pts)))

    return ob, bvh, arm_axis


def build_closed_harness_shell(is_female):
    """Closed 360-deg dark leather/obsidian under-cuirass with real 5.5mm inward thickness."""
    bm = bmesh.new()
    uv_l = bm.loops.layers.uv.new("ShellUV")
    nu, nv = 48, 16
    grid = []
    for iv in range(nv + 1):
        v = iv / nv
        row = []
        for iu in range(nu):
            th = (iu / nu) * math.tau
            c = math.cos(th)
            s = math.sin(th)
            front = max(0.0, c)
            back = max(0.0, -c)
            side = abs(s)
            z_start = 0.015 if front > 0.3 else 0.005
            z_top = min(0.99, max(0.62, 0.94 * front + 0.99 * back + 0.64 * (side ** 1.4)))
            zn = z_start + (z_top - z_start) * v
            if iv == nv and front > 0.4:
                zn -= 0.05 * (front ** 2)
            p = daf.torso_surface(th, max(0.01, min(0.99, zn)), is_female)
            n = daf.torso_normal(th, max(0.01, min(0.99, zn)), is_female)
            # Sleek athletic fit (vanilla Body is hidden via Modular Mesh Replacement -> ZERO mascot bulk!)
            waist_tuck = -0.007 * front * ((1.0 - min(1.0, v / 0.30)) ** 1.6)
            armored_pad = 0.0045 + waist_tuck + 0.0025 * (front * math.sin(v * math.pi)) + 0.0020 * (back * v)
            row.append(bm.verts.new(p + n * armored_pad))
        grid.append(row)

    for iv in range(nv):
        for iu in range(nu):
            iun = (iu + 1) % nu
            f = bm.faces.new((grid[iv][iu], grid[iv][iun], grid[iv + 1][iun], grid[iv + 1][iu]))
            for lp, uv in zip(f.loops, ((iu / nu, iv / nv), ((iu + 1) / nu, iv / nv), ((iu + 1) / nu, (iv + 1) / nv), (iu / nu, (iv + 1) / nv))):
                lp[uv_l].uv = uv

    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    me = bpy.data.meshes.new("DragonHarnessShell"); bm.to_mesh(me); bm.free()
    ob = bpy.data.objects.new("DragonHarnessShell", me)
    bpy.context.scene.collection.objects.link(ob)
    bpy.context.view_layer.objects.active = ob
    sol = ob.modifiers.new("Sol", "SOLIDIFY")
    sol.thickness = 0.0055
    sol.offset = -1.0
    bpy.ops.object.modifier_apply(modifier="Sol")
    bpy.ops.object.shade_smooth()
    return ob


def build_3d_scale_cuirass_and_hem(is_female):
    """Build full 3D lamellar dragon scales, splitting front bottom row (r=0) into ob_hem for Mix & Match!"""
    bm_main = bmesh.new(); uv_main = bm_main.loops.layers.uv.new("ScaleUV")
    bm_hem  = bmesh.new(); uv_hem  = bm_hem.loops.layers.uv.new("ScaleUV")

    for is_back in (False, True):
        th_c = math.pi if is_back else 0.0
        rows = 9 if is_back else 8
        for r in range(rows):
            zn = 0.060 + (r / (rows - 1)) * (0.86 if is_back else 0.69)
            span_curve = 0.92 + 0.16 * math.sin((r / (rows - 1)) * math.pi * 0.85)
            max_th = 0.98 * span_curve if zn < 0.60 else max(0.65, 0.98 * span_curve - 0.28 * ((zn - 0.60) / 0.28))
            n_cols = 7 if (r % 2 == 0) else 6
            step = (2.0 * max_th) / max(1, (n_cols - 1))
            for ci in range(n_cols):
                th_off = -max_th + ci * step
                collar_lim = 0.72 + 0.13 * (abs(th_off) / max(0.01, max_th)) ** 1.4
                if not is_back and zn > collar_lim:
                    continue
                if is_back and zn > 0.93:
                    continue
                th = th_c + th_off
                zn_use = zn
                if r == 0:
                    zn_use -= 0.038 * (1.0 - abs(th_off) / max(0.01, max_th))
                p = daf.torso_surface(th, max(0.015, min(0.98, zn_use)), is_female)
                n = daf.torso_normal(th, max(0.015, min(0.98, zn_use)), is_female)

                # Sleek low-profile lamellar scale offset & thickness (no bloated mascot silhouette!)
                waist_tuck = (-0.006 if not is_back else 0.001) * ((1.0 - min(1.0, r / 2.2)) ** 1.6)
                chest_lift = 0.003 * math.sin(min(1.0, r / 6.5) * math.pi)
                out_off = 0.0060 + waist_tuck + chest_lift + r * 0.0005
                pt = p + n * out_off

                w_fac = 0.88 + 0.16 * (r / (rows - 1))
                sw = (0.080 if is_female else 0.088) * w_fac
                sh = (0.084 if is_female else 0.091) * (1.14 if r == 0 else 1.0)
                if (not is_back) and r == 0:
                    add_sleek_armor_scale(bm_hem, uv_hem, pt, n, sw=sw, sh=sh, thick=0.0052, tilt_down=0.11)
                else:
                    add_sleek_armor_scale(bm_main, uv_main, pt, n, sw=sw, sh=sh, thick=0.0055, tilt_down=0.11)

    def mk(bm, name):
        bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
        me = bpy.data.meshes.new(name); bm.to_mesh(me); bm.free()
        ob = bpy.data.objects.new(name, me)
        bpy.context.scene.collection.objects.link(ob)
        bpy.context.view_layer.objects.active = ob
        bpy.ops.object.shade_smooth()
        return ob

    return mk(bm_main, "DragonScalesMain3D"), mk(bm_hem, "DragonScalesHemFront3D")


def build_rig_fitted_pauldrons(ob_col, bvh_col, arm_axis, is_female):
    """Rig-driven Shrinkwrap(OUTSIDE_SURFACE) pauldrons + 3 shingled scale rows + obsidian crown crests."""
    bm_sc = bmesh.new(); uv_sc = bm_sc.loops.layers.uv.new("ScaleUV")
    bm_obs = bmesh.new()

    x_in  = 0.092 if is_female else 0.108
    x_out = 0.258 if is_female else 0.292
    nu, nv = 14, 8
    sw_off = 0.0175 if is_female else 0.0155  # +2mm extra clearance on Girl to cover 100% of vanilla shoulder flap!

    side_objs = []
    for sgn in (-1.0, 1.0):
        bm_s = bmesh.new(); uv_s = bm_s.loops.layers.uv.new("BaseUV")
        grid = []
        for iv in range(nv + 1):
            v = iv / nv
            x_abs = x_in + (x_out - x_in) * v
            ctr = arm_axis(max(0.145, x_abs), sgn)
            ctr_use = Vector((sgn * x_abs, ctr.y, ctr.z + 0.014 * (1.0 - v)))
            row = []
            for iu in range(nu + 1):
                u = (iu / nu) * 2.0 - 1.0
                ang = u * math.radians(104.0 if v > 0.25 else 92.0)
                dir_out = Vector((sgn * (0.18 * v), math.sin(ang), math.cos(ang))).normalized()
                far_pt = ctr_use + dir_out * 0.35
                loc, _, _, _ = bvh_col.ray_cast(far_pt, -dir_out, 0.38)
                if loc is not None:
                    off = 0.015 + 0.005 * math.sin(v * math.pi)
                    pt = loc + dir_out * off
                else:
                    pt = ctr_use + dir_out * (0.070 if is_female else 0.078)
                row.append(bm_s.verts.new(pt))
            grid.append(row)

        for iv in range(nv):
            for iu in range(nu):
                f = bm_s.faces.new((grid[iv][iu], grid[iv][iu + 1], grid[iv + 1][iu + 1], grid[iv + 1][iu]))
                for lp in f.loops:
                    lp[uv_s].uv = (iu / nu, iv / nv)

        bmesh.ops.recalc_face_normals(bm_s, faces=bm_s.faces)
        me_s = bpy.data.meshes.new(f"PauldronSide_{'R' if sgn > 0 else 'L'}")
        bm_s.to_mesh(me_s); bm_s.free()
        ob_s = bpy.data.objects.new(me_s.name, me_s)
        bpy.context.scene.collection.objects.link(ob_s)
        bpy.context.view_layer.objects.active = ob_s

        sw1 = ob_s.modifiers.new("SW1", "SHRINKWRAP")
        sw1.target = ob_col; sw1.wrap_method = "NEAREST_SURFACEPOINT"; sw1.wrap_mode = "OUTSIDE_SURFACE"; sw1.offset = sw_off + 0.001
        bpy.ops.object.modifier_apply(modifier="SW1")

        sm = ob_s.modifiers.new("SM", "SMOOTH")
        sm.factor = 0.55; sm.iterations = 3
        bpy.ops.object.modifier_apply(modifier="SM")

        sw2 = ob_s.modifiers.new("SW2", "SHRINKWRAP")
        sw2.target = ob_col; sw2.wrap_method = "NEAREST_SURFACEPOINT"; sw2.wrap_mode = "OUTSIDE_SURFACE"; sw2.offset = sw_off
        bpy.ops.object.modifier_apply(modifier="SW2")

        me_s.update()
        verts_s = [v.co.copy() for v in me_s.vertices]

        def g_pt(iu_f, iv_f):
            i0 = max(0, min(nu - 1, int(math.floor(iu_f))))
            j0 = max(0, min(nv - 1, int(math.floor(iv_f))))
            fu = max(0.0, min(1.0, iu_f - i0))
            fv = max(0.0, min(1.0, iv_f - j0))
            p00 = verts_s[j0 * (nu + 1) + i0]
            p10 = verts_s[j0 * (nu + 1) + i0 + 1]
            p01 = verts_s[(j0 + 1) * (nu + 1) + i0]
            p11 = verts_s[(j0 + 1) * (nu + 1) + i0 + 1]
            return p00.lerp(p10, fu).lerp(p01.lerp(p11, fu), fv)

        def g_nrm(iu_f, iv_f):
            du = g_pt(min(nu, iu_f + 0.25), iv_f) - g_pt(max(0.0, iu_f - 0.25), iv_f)
            dv = g_pt(iu_f, min(nv, iv_f + 0.25)) - g_pt(iu_f, max(0.0, iv_f - 0.25))
            n = du.cross(dv)
            if n.length < 1e-6:
                return Vector((sgn * 0.5, 0.0, 0.85)).normalized()
            n.normalize()
            u_norm = (iu_f / nu) * 2.0 - 1.0
            ref = Vector((sgn * 0.25, math.sin(u_norm * 1.4), math.cos(u_norm * 1.4))).normalized()
            if n.dot(ref) < 0:
                n = -n
            return n

        tiers = [
            (0.26 * nv, 5, 0.80, 0.056, 0.062, 0.0080),
            (0.56 * nv, 5, 0.86, 0.056, 0.064, 0.0082),
            (0.86 * nv, 5, 0.88, 0.054, 0.064, 0.0080),
        ]
        scl_g = 1.0 if is_female else 1.10
        for ti, (iv_f, n_sc, u_span, sw_s, sh_s, thk) in enumerate(tiers):
            for k in range(n_sc):
                u_norm = ((k / max(1, n_sc - 1)) * 2.0 - 1.0) * u_span
                iu_f = (u_norm * 0.5 + 0.5) * nu
                pt = g_pt(iu_f, iv_f)
                n  = g_nrm(iu_f, iv_f)
                arm_out = (g_pt(iu_f, min(nv, iv_f + 0.4)) - g_pt(iu_f, max(0.0, iv_f - 0.4))).normalized()
                add_sleek_armor_scale(
                    bm_sc, uv_sc, pt + n * (0.0025 + ti * 0.0005), n,
                    sw=sw_s * scl_g, sh=sh_s * scl_g, thick=thk, tilt_down=0.12, up_override=-arm_out
                )

        for u_sp, v_sp, scl in [(0.0, 0.24 * nv, 0.90), (0.0, 0.44 * nv, 1.12), (0.0, 0.64 * nv, 0.88)]:
            iu_f = (u_sp * 0.5 + 0.5) * nu
            pt = g_pt(iu_f, v_sp)
            n  = g_nrm(iu_f, v_sp)
            rot_q = n.to_track_quat('Z', 'Y')
            mat_sp = (
                Matrix.Translation(pt + n * 0.013)
                @ rot_q.to_matrix().to_4x4()
                @ Matrix.Diagonal((0.011 * scl, 0.020 * scl, 0.022 * scl, 1.0))
            )
            bmesh.ops.create_cone(bm_obs, cap_ends=True, cap_tris=False, segments=4, radius1=1.0, radius2=0.14, depth=1.5, matrix=mat_sp)

        sol = ob_s.modifiers.new("Sol", "SOLIDIFY"); sol.thickness = 0.006; sol.offset = -1.0
        bpy.ops.object.modifier_apply(modifier="Sol")
        bpy.ops.object.shade_smooth()
        side_objs.append(ob_s)

    bpy.ops.object.select_all(action="DESELECT")
    for o in side_objs:
        o.select_set(True)
    bpy.context.view_layer.objects.active = side_objs[0]
    bpy.ops.object.join()
    ob_base = bpy.context.active_object
    ob_base.name = "PauldronBase"

    bmesh.ops.recalc_face_normals(bm_sc, faces=bm_sc.faces)
    me_sc = bpy.data.meshes.new("DragonPauldrons"); bm_sc.to_mesh(me_sc); bm_sc.free()
    ob_sc = bpy.data.objects.new("DragonPauldrons", me_sc)
    bpy.context.scene.collection.objects.link(ob_sc)
    bpy.context.view_layer.objects.active = ob_sc
    bpy.ops.object.shade_smooth()

    bmesh.ops.recalc_face_normals(bm_obs, faces=bm_obs.faces)
    me_o = bpy.data.meshes.new("PauldronSpines"); bm_obs.to_mesh(me_o); bm_obs.free()
    ob_obs = bpy.data.objects.new("PauldronSpines", me_o)
    bpy.context.scene.collection.objects.link(ob_obs)
    return ob_base, ob_sc, ob_obs


def build_lifted_ropes_with_spring(is_female):
    """2-strand braided ropes riding cleanly OVER the 3D dragon scales with SPRING_ROPE weights!"""
    bm_rp = bmesh.new()
    uv_rp = bm_rp.loops.layers.uv.new("RopeUV")
    rp_spring_w = []
    for sgn in (-1.0, 1.0):
        for z_back, sag_front in [(0.58, 0.065), (0.42, 0.110)]:
            steps = 44
            pts = []
            for i in range(steps + 1):
                u = i / steps
                th = sgn * (0.06 + u * (math.pi - 0.06))
                zn = 0.74 * (1.0 - u) + z_back * u - sag_front * math.sin(min(1.0, u * 1.45) * math.pi)
                p = daf.torso_surface(th, zn, is_female)
                n = daf.torso_normal(th, zn, is_female)
                is_side = 1.05 < abs(th) < 2.05
                is_front = abs(th) <= 1.05
                if is_side:
                    out_off = 0.012
                elif is_front:
                    out_off = 0.022 if is_female else 0.020
                else:
                    out_off = 0.019
                pts.append(p + n * out_off)
            for strand in (0, 1):
                phase0 = strand * math.pi
                r_seg = 6
                rings = []
                for i, pt in enumerate(pts):
                    u = i / steps
                    w_sp = math.sin(u * math.pi) ** 1.6
                    t_dir = (pts[min(steps, i + 1)] - pts[max(0, i - 1)]).normalized()
                    ref = Vector((0, 0, 1)) if abs(t_dir.z) < 0.9 else Vector((1, 0, 0))
                    u_ax = t_dir.cross(ref).normalized()
                    v_ax = t_dir.cross(u_ax).normalized()
                    twist = i * 0.95 + phase0
                    s_ctr = pt + (u_ax * math.cos(twist) + v_ax * math.sin(twist)) * 0.0036
                    row = []
                    for j in range(r_seg):
                        a = (j / r_seg) * math.tau
                        row.append(bm_rp.verts.new(s_ctr + (u_ax * math.cos(a) + v_ax * math.sin(a)) * 0.0038))
                        rp_spring_w.append(w_sp)
                    rings.append(row)
                for i in range(steps):
                    for j in range(r_seg):
                        jn = (j + 1) % r_seg
                        f = bm_rp.faces.new((rings[i][j], rings[i][jn], rings[i + 1][jn], rings[i + 1][j]))
                        for lp in f.loops:
                            lp[uv_rp].uv = (i / steps, j / r_seg)

    bmesh.ops.recalc_face_normals(bm_rp, faces=bm_rp.faces)
    me = bpy.data.meshes.new("DragonRopesLifted"); bm_rp.to_mesh(me); bm_rp.free()
    ob = bpy.data.objects.new("DragonRopesLifted", me)
    bpy.context.scene.collection.objects.link(ob)
    bpy.context.view_layer.objects.active = ob
    bpy.ops.object.shade_smooth()
    vg_rp = ob.vertex_groups.new(name="SPRING_ROPE")
    for vi, w_sp in enumerate(rp_spring_w):
        if w_sp > 0.005:
            vg_rp.add([vi], w_sp, "REPLACE")
    return ob


def build_dragon_armor_v3(rig_file, is_female, mats_a):
    """
    Build all Dragon Armor v3 parts (Option B — Rig-Fitted Shrinkwrap Pauldrons + Closed Harness + 3D Lamellar Scales).
    Returns (parts_list, ob_hem) ready for bake_unified_pbr() and HEM_FRONT_ONLY splitting.
    """
    ob_col, bvh_col, arm_axis = build_rig_collision_mesh(rig_file)

    ob_shell = build_closed_harness_shell(is_female)
    ob_shell.data.materials.append(mats_a["belt_piping"])

    ob_sc_main, ob_hem = build_3d_scale_cuirass_and_hem(is_female)
    ob_sc_main.data.materials.append(mats_a["scales"])
    ob_hem.data.materials.append(mats_a["scales"])

    ob_pbase, ob_pauld, ob_psp = build_rig_fitted_pauldrons(ob_col, bvh_col, arm_axis, is_female)
    ob_pbase.data.materials.append(mats_a["belt_piping"])
    ob_pauld.data.materials.append(mats_a["scales"])
    ob_psp.data.materials.append(mats_a["spine"])

    # Clean up temporary collision object before baking
    bpy.data.objects.remove(ob_col, do_unlink=True)

    ob_vel, _ = daf.build_velvet_collar(is_female)
    ob_bg, ob_sk, ob_rp_old = daf.build_skull_and_360_ropes(is_female)
    bpy.data.objects.remove(ob_rp_old, do_unlink=True)
    ob_rp = build_lifted_ropes_with_spring(is_female)

    ob_st, ob_bk, ob_sp = daf.build_buckles_and_dragon_spine(is_female)
    # Apply dorsal spine offset directly into mesh vertices so join_objects keeps exact world coords!
    for v in ob_sp.data.vertices:
        v.co.y += 0.003
    ob_sp.data.update()

    for role, ob in [("velvet", ob_vel), ("dark", ob_bg), ("skull", ob_sk), ("rope", ob_rp),
                     ("leather", ob_st), ("buckle", ob_bk), ("spine", ob_sp)]:
        ob.data.materials.clear()
        ob.data.materials.append(mats_a[role])

    parts = [ob_shell, ob_sc_main, ob_hem, ob_pbase, ob_pauld, ob_psp, ob_vel, ob_bg, ob_sk, ob_rp, ob_st, ob_bk, ob_sp]
    return parts, ob_hem
