"""
Amber Pants + 360° Amber Belt + 2-Tier Spring Tassets + Articulated Kneecaps — AAA v1
=====================================================================================
1:1 sculptural build matching Dream Target (`media_1797353099276_236760c7.jpg`) with
85–90% diamond-faceted Amber Crystal + two-tone forged antique bronze moldings
(`MAT_BRONZE` bright raised outer lips/crest + `MAT_DARK_BRONZE` recessed inner groove)
and 10–15% dark oiled medieval leather strictly at flexible movement joints.

Modular motion-ready architecture (GirlPlayer at X=-1.0, ManPlayer at X=+1.0):
  1. `AmberPants_{Girl|Man}`:
       - Continuous 1-mesh dark leather trousers (4-column Pelvic Saddle U-Gusset,
         C2 teardrop glutes, lower shins tucked cleanly inside `AmberBoots`, NO external
         leather boot cuff below the knees).
       - 360° War-Belt (`BELT_ONLY` + `RIGID_BONE:pelvis`): central shield-cut amber
         buckle, flanking beveled amber belt plates, crossed front X-straps, and pointed
         faceted amber groin shield.
       - Independent Bipartite Front/Outer Thigh Cuisses & Rear Hamstring Amber Plates
         (each with sharp vertical gothic bronze spine, heraldic upper peak, closed
         two-tone bronze frame & rivets, and rear leather buckle straps).
  2. `AmberTassets_{Girl|Man}` (SEPARATE physics object — `SPRING_HEM` + `RIGID_BONE:pelvis`):
       - 2-Tier overlapping gothic faceted-amber side hip tassets (L & R) with leather
         suspension straps & buckles.
       - 2-Tier overlapping gothic chevron faceted-amber rear glute fauld plates.
  3. `AmberKneecaps_{Girl|Man}` (SEPARATE articulated object — `KNEE_ONLY`):
       - Sculpted diamond-faceted amber kneecaps centered on `z_knee` with two-tone
         bronze frame and rear leather flex-strap + buckle, bending anatomically with
         the knee rig bone (and auto-hideable when `AmberBoots` is equipped).
"""
import math
import os
import bpy
import bmesh
from mathutils import Vector
from mathutils.bvhtree import BVHTree

_ASSETS_DIR = os.path.normpath(
    os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "assets")
)
_GIRL_AAA_BASE_BLEND = os.path.join(_ASSETS_DIR, "girl_aaa_base_legs.blend")
_MAN_AAA_BASE_BLEND = os.path.join(_ASSETS_DIR, "man_aaa_base_legs.blend")

# Active BVHTree surface cache per rig so ALL plates, belts, straps & kneecaps mold 1:1 onto the real anatomy!
_ACTIVE_SURF = {}

from amber_materials import get_amber_armor_materials
from amber_geom import (
    RIG_PANTS_CFG,
    get_amber_boot_cuff_bounds,
    ss,
    add_rivet,
    set_smooth,
    subdivide_polyline as _subdivide_polyline,
    sweep_stepped_plate as _sweep_stepped_plate,
    add_solid_patch as _add_solid_patch,
    add_buckle as _add_buckle,
    add_framed_amber_plate,
)

# Material slot indices (identical across AmberPants, AmberTassets, AmberKneecaps)
MAT_CRYSTAL = 0
MAT_BRONZE = 1
MAT_DARK_BRONZE = 2
MAT_LEATHER = 3
MAT_GAMBESON = 4

# Shared front anatomical alignment axis so Thigh Cuisse spine & Kneecap diamond are 100% aligned!
TH_FRONT_AXIS = 0.06


# ==============================================================================
# ANATOMICAL SURFACE PARAMETERIZATION (PELVIS + THIGHS + C2 GLUTES)
# ==============================================================================
def _leg_point(theta, z, cfg, boot_cuff, side=1.0, rig_id="girl", r_off=0.0):
    """
    Leg surface parameterization — projects 1:1 via BVHTree onto the real AAA
    anatomical leg mesh when active (so straps, cuisses & kneecaps NEVER float!),
    falling back to analytical parameterization otherwise:
      theta = 0      -> Front (-Y)
      theta = +pi/2  -> Outer side (+side * X)
      theta = pi     -> Back (+Y)
      theta = -pi/2  -> Inner thigh (-side * X)
    """
    t = max(0.0, min(1.0, (z - cfg["z_bot"]) / (cfg["z_split"] - cfg["z_bot"])))

    cx_bot = boot_cuff["cx"]
    cy_bot = boot_cuff["cy"]
    cx = side * (cx_bot * (1.0 - t) + cfg["cx_thigh"] * t)
    cy = cy_bot * (1.0 - t) + cfg["cy_thigh"] * t

    surf = _ACTIVE_SURF.get(rig_id)
    if surf is not None:
        bvh_leg = surf["bvh_R"] if side > 0 else surf["bvh_L"]
        d_rad = Vector((side * math.sin(theta), -math.cos(theta), 0.0)).normalized()
        z_clamped = max(cfg["z_bot"] + 0.005, min(cfg["z_waist"] - 0.005, z))
        origin = Vector((cx, cy, z_clamped)) + d_rad * 0.28
        hit_loc, hit_nrm, _, _ = bvh_leg.ray_cast(origin, -d_rad, 0.34)
        if hit_loc is not None:
            # Pure horizontal radial offset along `d_rad` guarantees laser-straight vertical spines (ZERO S-curve jitter!)
            r_eff = r_off + (0.0055 if (rig_id == "man" and r_off > 0.0045) else 0.0)
            return Vector((hit_loc.x + d_rad.x * r_eff, hit_loc.y + d_rad.y * r_eff, z))

    rx_bot = boot_cuff["rx_inner"] - 0.005
    ry_bot = boot_cuff["ry_inner"] - 0.005

    c = math.cos(theta)
    s = math.sin(theta)
    thigh_bell = math.sin(t * math.pi)
    upper_blend = max(0.0, (t - 0.62) / 0.38) ** 1.4

    if rig_id == "girl":
        outer_curve = 0.012 * max(0.0, s) * (t ** 1.15)
        quad_curve = 0.008 * max(0.0, c) * thigh_bell
        # Smooth upper-hamstring transition meeting the sculpted under-glute curve (ZERO flat shelf!)
        glute_blend = (max(0.0, (t - 0.56) / 0.44) ** 1.45) * (max(0.0, -c) ** 1.15)
        ham_curve = 0.010 * max(0.0, -c) * thigh_bell + 0.044 * glute_blend
        rx = rx_bot * (1.0 - t) + cfg["rx_thigh"] * t + 0.007 * thigh_bell + outer_curve
        ry = ry_bot * (1.0 - t) + cfg["ry_thigh"] * t + 0.007 * thigh_bell + quad_curve + ham_curve
    else:
        quad_bulge = 0.012 * math.exp(-(((theta - 0.30) / 0.65) ** 2)) * math.sin(max(0.0, (t - 0.15) / 0.85) * math.pi)
        outer_sweep = 0.010 * max(0.0, s) * math.sin(t * math.pi)
        ham_bulge = 0.008 * max(0.0, -c) * thigh_bell + 0.006 * max(0.0, -c) * upper_blend
        rx = rx_bot * (1.0 - t) + cfg["rx_thigh"] * t + 0.007 * thigh_bell + outer_sweep
        ry = ry_bot * (1.0 - t) + cfg["ry_thigh"] * t + 0.006 * thigh_bell + quad_bulge + ham_bulge

    inner_w = max(0.0, -s)
    v_curve = (max(0.0, (t - 0.22) / 0.78)) ** 1.25
    v_pull = inner_w * v_curve * (0.032 if rig_id == "girl" else 0.028)

    x_raw = cx + side * ((rx + r_off) * s - v_pull)
    if r_off <= 0.0:
        x_raw = max(0.009, x_raw) if side > 0 else min(-0.009, x_raw)
    y_raw = cy - (ry + r_off) * c
    return Vector((x_raw, y_raw, z))


def _leg_normal(theta, z, cfg, boot_cuff, side=1.0, rig_id="girl"):
    p0 = _leg_point(theta, z, cfg, boot_cuff, side=side, rig_id=rig_id, r_off=0.0)
    p1 = _leg_point(theta, z, cfg, boot_cuff, side=side, rig_id=rig_id, r_off=0.010)
    d = p1 - p0
    return d.normalized() if d.length > 1e-6 else Vector((side * math.sin(theta), -math.cos(theta), 0.0)).normalized()


def _pelvis_point(ang, z, cfg, rig_id="girl", r_off=0.0, use_bvh=True):
    """
    Pelvis / waist anatomical surface (`z_split - 0.025 .. z_waist`) — projects 1:1
    via BVHTree onto the real AAA anatomical pelvis mesh when active so the 360° belt,
    groin shield, X-straps, sacral crest & tassets hug the real body contour flush!
      ang = 0      -> Front (-Y)
      ang = +pi/2  -> Right (+X)
      ang = pi     -> Back (+Y)
      ang = -pi/2  -> Left (-X)
    """
    z_s = cfg["z_split"]
    t = max(0.0, min(1.0, (z - z_s) / (cfg["z_waist"] - z_s)))
    cy = cfg["cy_pelvis"] * (1.0 - t) + cfg["cy_waist"] * t

    surf = _ACTIVE_SURF.get(rig_id) if use_bvh else None
    if surf is not None:
        bvh_full = surf["bvh_full"]
        d_rad = Vector((math.sin(ang), -math.cos(ang), 0.0)).normalized()
        # Clamp raycast Z above z_split + 18 mm so hanging rear faulds / groin shields NEVER shoot through the thigh gap!
        z_clamped = max(z_s + 0.018, min(cfg["z_waist"] - 0.004, z))
        origin = Vector((0.0, cy, z_clamped)) + d_rad * 0.38
        hit_loc, hit_nrm, _, _ = bvh_full.ray_cast(origin, -d_rad, 0.45)
        if hit_loc is not None:
            # Pure horizontal radial offset along `d_rad` prevents lateral wobble on frames & straps!
            r_eff = r_off + (0.0045 if (rig_id == "man" and r_off > 0.0045) else 0.0)
            return Vector((hit_loc.x + d_rad.x * r_eff, hit_loc.y + d_rad.y * r_eff, z))

    c = math.cos(ang)
    s = math.sin(ang)

    hip_bell = math.sin(min(1.0, t * 1.15) * math.pi)
    if rig_id == "girl":
        # Hourglass waist taper + lush lateral trochanter/hip curve (Stellar Blade / NieR 2B silhouette!)
        hip_full = 0.024 * math.exp(-(((t - 0.20) / 0.30) ** 2))
        rx = cfg["rx_pelvis"] * (1.0 - t) + cfg["rx_waist"] * t + hip_full
        ry_f = cfg["ry_pelvis_f"] * (1.0 - t) + cfg["ry_waist_f"] * t
        ry_b = cfg["ry_pelvis_b"] * (1.0 - t) + cfg["ry_waist_b"] * t

        # Marked lumbar lordosis (inward lower-back arch amplifying upper glute shelf!)
        back_w = max(0.0, -c)
        lumbar_in = -0.016 * math.exp(-(((t - 0.78) / 0.19) ** 2)) * (back_w ** 1.3)

        # Dual C2 heart/teardrop glute hemispheres in anatomical (x, z) space
        x_est = rx * s
        ax = abs(x_est)
        gz = z_s + 0.030
        dz = z - gz
        rz_eff = 0.138 if dz >= 0.0 else 0.098
        gx = 0.072 + 0.010 * max(0.0, -dz)
        rx_s = 0.112

        def _cheek_field(x_q):
            d2 = ((x_q - gx) / rx_s) ** 2 + (dz / rz_eff) ** 2
            core = (max(0.0, 1.0 - d2) ** 0.68) if d2 < 1.0 else 0.0
            tail = 0.36 * math.exp(-d2 * 1.35)
            return min(1.0, core + tail)

        g_l = _cheek_field(-x_est)
        g_r = _cheek_field( x_est)
        teardrop = min(1.0, g_l + g_r - 0.52 * g_l * g_r)
        waist_fade = 1.0 - ss(0.72, 0.96, t)

        # Lush, prominent, round teardrop posterior projection (+74 mm) curving organically into upper hamstring!
        bot_round = ss(z_s - 0.044, z_s + 0.014, z) ** 0.65
        glute_proj = 0.074 * teardrop * (back_w ** 1.08) * waist_fade * (0.28 + 0.72 * bot_round)
        rx += 0.022 * teardrop * (back_w ** 0.75) * waist_fade

        # Deep, crisp intergluteal cleft (-26 mm) sculpting two unmistakable rounded hemispheres!
        cleft_z = math.exp(-(((z - (z_s + 0.046)) / 0.092) ** 2))
        cleft = -0.026 * math.exp(-((ax / 0.022) ** 2)) * cleft_z * (back_w ** 1.35)

        # Defined oblique infragluteal fold (-12 mm) curving softly upward toward outer hip
        fold_z = (z_s - 0.018) + 0.026 * min(1.0, (ax / 0.120) ** 1.45)
        fold_x = math.exp(-(((ax - 0.068) / 0.052) ** 2)) * (1.0 - 0.60 * math.exp(-((ax / 0.018) ** 2)))
        fold = -0.012 * math.exp(-(((z - fold_z) / 0.020) ** 2)) * fold_x * (back_w ** 1.25)

        # Tuck very bottom edge smoothly into the upper hamstring so ZERO horizontal ledge ever appears!
        ry_b_base = ry_b + lumbar_in + glute_proj + cleft + fold
        ry_b = ry_b_base * (0.82 + 0.18 * bot_round)
    else:
        rx = cfg["rx_pelvis"] * (1.0 - t) + cfg["rx_waist"] * t + 0.006 * hip_bell * (1.0 - t)
        ry_f = cfg["ry_pelvis_f"] * (1.0 - t) + cfg["ry_waist_f"] * t
        ry_b = cfg["ry_pelvis_b"] * (1.0 - t) + cfg["ry_waist_b"] * t
        glute_v = math.exp(-(((t - 0.36) / 0.34) ** 2))
        ry_b += 0.012 * glute_v * (max(0.0, -c) ** 1.4)

    cy = cfg["cy_pelvis"] * (1.0 - t) + cfg["cy_waist"] * t
    ry = ry_f if c >= 0.0 else ry_b
    x = (rx + r_off) * s
    y = cy - (ry + r_off) * c
    return Vector((x, y, z))


def _pelvis_normal(ang, z, cfg, rig_id="girl", use_bvh=True):
    p0 = _pelvis_point(ang, z, cfg, rig_id=rig_id, r_off=0.0, use_bvh=use_bvh)
    p1 = _pelvis_point(ang, z, cfg, rig_id=rig_id, r_off=0.010, use_bvh=use_bvh)
    d = p1 - p0
    return d.normalized() if d.length > 1e-6 else Vector((math.sin(ang), -math.cos(ang), 0.0)).normalized()


# ==============================================================================
# PIECE A: CONTINUOUS OILED DARK LEATHER TROUSERS (4-COLUMN U-GUSSET + C2 GLUTES)
# ==============================================================================
def _build_aaa_trousers(bm, cfg, boot_cuff, rig_id="girl"):
    """
    Single continuous AAA anatomical trouser mesh built from the official Blender Studio CC0
    `GEO-body_{female|male}_realistic` C-loop topology (`{girl|man}_aaa_base_legs.blend`),
    aligned 1:1 to `GirlPlayer` / `ManPlayer` (`z_bot`, `z_knee`, `z_split`, `z_waist`, `boot_cuff`).
    Also builds and caches `_ACTIVE_SURF[rig_id]` (`BVHTree` full + L/R legs) so every belt plate,
    cuisse, strap, kneecap & tasset molds 1:1 onto the real anatomical figure!
    """
    blend_path = _GIRL_AAA_BASE_BLEND if rig_id == "girl" else _MAN_AAA_BASE_BLEND
    with bpy.data.libraries.load(blend_path, link=False) as (df, dt):
        dt.meshes = list(df.meshes)
    src_me = dt.meshes[0]

    bm_sub = bmesh.new()
    bm_sub.from_mesh(src_me)
    bpy.data.meshes.remove(src_me)

    zb, zk, zs, zw = cfg["z_bot"], cfg["z_knee"], cfg["z_split"], cfg["z_waist"]

    if rig_id == "girl":
        z_src = (0.30, 0.46, 0.762, 1.03)
        cy_src_pts = (0.036, 0.003, -0.003, -0.050)
        cx_src_low_base = 0.115
    else:
        z_src = (0.32, 0.48, 0.688, 1.08)
        cy_src_pts = (0.052, 0.003, -0.016, -0.033)
        cx_src_low_base = 0.156

    def _remap_z(z_s):
        z0, z1, z2, z3 = z_src
        if z_s <= z1:
            t = (z_s - z0) / (z1 - z0)
            return zb + t * (zk - zb)
        elif z_s <= z2:
            t = (z_s - z1) / (z2 - z1)
            return zk + t * (zs - zk)
        else:
            t = (z_s - z2) / (z3 - z2)
            return zs + t * (zw - zs)

    def _src_cy(z_s):
        z0, z1, z2, z3 = z_src
        c0, c1, c2, c3 = cy_src_pts
        if z_s <= z1:
            t = max(0.0, min(1.0, (z_s - z0) / (z1 - z0)))
            return c0 * (1.0 - t) + c1 * t
        elif z_s <= z2:
            t = (z_s - z1) / (z2 - z1)
            return c1 * (1.0 - t) + c2 * t
        else:
            t = min(1.0, (z_s - z2) / (z3 - z2))
            return c2 * (1.0 - t) + c3 * t

    for v in bm_sub.verts:
        x0, y0, z0 = v.co.x, v.co.y, v.co.z
        z_t = _remap_z(z0)
        cy_s = _src_cy(z0)
        if z_t <= zs:
            t_leg = max(0.0, min(1.0, (z_t - zb) / (zs - zb)))
            cy_t = boot_cuff["cy"] * (1.0 - t_leg) + cfg["cy_thigh"] * t_leg
        else:
            t_pel = max(0.0, min(1.0, (z_t - zs) / (zw - zs)))
            cy_t = cfg["cy_pelvis"] * (1.0 - t_pel) + cfg["cy_waist"] * t_pel

        y_rel = y0 - cy_s

        if rig_id == "girl":
            x_new = x0 * (1.04 + 0.06 * ss(zs - 0.10, zs + 0.05, z_t) * (1.0 - 0.35 * ss(zs + 0.06, zw, z_t)))
            y_new = cy_t + y_rel * 1.06

            if z_t < zs + 0.02:
                sgn = 1.0 if x_new >= 0 else -1.0
                t_l = max(0.0, min(1.0, (z_t - zb) / (zs - zb)))
                # Straighten the source mesh's natural `\ /` knee bend into a clean straight leg axis!
                # Source leg centerline: z_bot->0.121, z_knee->0.104, z_split->0.094 (scaled by 1.04)
                if z_t <= zk:
                    u_k = max(0.0, min(1.0, (z_t - zb) / (zk - zb)))
                    cx_src_cur = (0.121 * (1.0 - u_k) + 0.104 * u_k) * 1.04
                else:
                    u_k = max(0.0, min(1.0, (z_t - zk) / (zs - zk)))
                    cx_src_cur = (0.104 * (1.0 - u_k) + 0.094 * u_k) * 1.04
                # Straight target axis: linear from thigh down to boot_cuff (zero knee kink!)
                cx_axis = boot_cuff["cx"] * (1.0 - t_l) + cfg["cx_thigh"] * t_l
                shift_x = (cx_axis - cx_src_cur) * (1.0 - ss(zs - 0.05, zs + 0.02, z_t)) * ss(0.012, 0.042, abs(x_new))
                x_new += sgn * shift_x

                # Feminine tapered leg: soft upper thigh fullness -> slender feminine knee -> clean fill ONLY inside boot cuff!
                w_thigh = math.sin(max(0.0, min(1.0, (z_t - zk) / (zs - zk))) * math.pi)
                w_cuff = 1.0 - ss(zb, zb + 0.095, z_t)
                dx_l = abs(x_new) - cx_axis
                dy_l = y_new - cy_t
                sx_leg = 1.0 + 0.08 * w_thigh + 0.18 * w_cuff
                sy_leg = 1.0 + 0.07 * w_thigh + 0.24 * w_cuff
                x_new = sgn * (cx_axis + dx_l * sx_leg)
                y_new = cy_t + dy_l * sy_leg

            # NieR: Automata (2B) + Stellar Blade (Eve) smooth sculpt on real C-loops (UNTOUCHED!)
            ax = abs(x_new)
            if y_rel > -0.02:
                back_w = ss(-0.01, 0.055, y_rel)
                u_z = (z_t - (zs + 0.038)) / 0.088
                u_x = (ax - 0.072) / 0.085
                glute_bell = math.exp(-(u_z * u_z + 0.85 * u_x * u_x))
                u_z_low = (z_t - (zs + 0.008)) / 0.055
                low_full = math.exp(-(u_z_low * u_z_low + u_x * u_x))

                y_new += (0.032 * glute_bell + 0.010 * low_full) * back_w
                x_new += (1.0 if x_new >= 0 else -1.0) * (0.014 * glute_bell) * ss(0.02, 0.08, ax)

                # Intergluteal cleft & oblique infragluteal fold accents
                cleft_z = math.exp(-(((z_t - (zs + 0.035)) / 0.075) ** 2))
                y_new -= 0.007 * math.exp(-((ax / 0.020) ** 2)) * cleft_z * back_w

                fold_z = (zs - 0.016) + 0.020 * min(1.0, (ax / 0.11) ** 1.4)
                fold_x = math.exp(-(((ax - 0.068) / 0.045) ** 2)) * ss(0.015, 0.035, ax)
                y_new -= 0.0045 * math.exp(-(((z_t - fold_z) / 0.016) ** 2)) * fold_x * back_w

                # Lumbar lordosis (lower-back curve)
                lumb_z = math.exp(-(((z_t - (zw - 0.048)) / 0.042) ** 2))
                y_new -= 0.009 * lumb_z * back_w

            w_waist = ss(zs + 0.10, zw, z_t)
            x_new *= (1.0 - 0.045 * w_waist)
        else:
            # Sturdy padded medieval warrior trousers for `man`: thickened & snug so ZERO floating gaps occur!
            w_waist = ss(zs - 0.02, zw, z_t)
            x_scale_m = 1.02 + 0.03 * w_waist
            x_new = x0 * x_scale_m
            y_new = cy_t + y_rel * (1.02 - 0.02 * w_waist)

            if z_t < zs + 0.02:
                sgn = 1.0 if x_new >= 0 else -1.0
                t_l = max(0.0, min(1.0, (z_t - zb) / (zs - zb)))
                # Straighten the source mesh's natural `\ /` knee bend into a crisp straight warrior leg!
                if z_t <= zk:
                    u_k = max(0.0, min(1.0, (z_t - zb) / (zk - zb)))
                    cx_src_cur = (0.156 * (1.0 - u_k) + 0.129 * u_k) * x_scale_m
                else:
                    u_k = max(0.0, min(1.0, (z_t - zk) / (zs - zk)))
                    cx_src_cur = (0.129 * (1.0 - u_k) + 0.102 * u_k) * x_scale_m
                cx_tgt_est = boot_cuff["cx"] * (1.0 - t_l) + cfg["cx_thigh"] * t_l
                shift_x = (cx_tgt_est - cx_src_cur) * (1.0 - ss(zs - 0.05, zs + 0.02, z_t)) * ss(0.014, 0.046, abs(x_new))
                x_new += sgn * shift_x

                # Loose-fit tubular medieval warrior trousers: blend 58% toward a sturdy cylinder
                # (eliminates skin-tight knee pinch & muscle cling while keeping natural warrior proportions!)
                w_cuff = 1.0 - ss(zb, zk + 0.12, z_t)
                dx_l = abs(x_new) - cx_tgt_est
                dy_l = y_new - cy_t
                sx_leg = 1.06 + 0.06 * (1.0 - t_l) + 0.10 * w_cuff
                sy_leg = 1.06 + 0.06 * (1.0 - t_l) + 0.16 * w_cuff
                dx_scaled = dx_l * sx_leg
                dy_scaled = dy_l * sy_leg

                # Tubular loose-trouser target radius (gently tapers from sturdy thigh down to boot cuff, ZERO knee pinch!)
                ang_l = math.atan2(dy_scaled, dx_scaled)
                r_tube_x = boot_cuff["rx_inner"] * (1.0 - t_l) + (cfg["rx_thigh"] + 0.003) * t_l
                r_tube_y = boot_cuff["ry_inner"] * (1.0 - t_l) + (cfg["ry_thigh"] + 0.003) * t_l
                tube_w = 0.58 * (1.0 - ss(zs - 0.10, zs + 0.01, z_t)) * ss(0.014, 0.042, abs(x_new))
                dx_final = dx_scaled * (1.0 - tube_w) + (math.cos(ang_l) * r_tube_x) * tube_w
                dy_final = dy_scaled * (1.0 - tube_w) + (math.sin(ang_l) * r_tube_y) * tube_w
                x_new = sgn * (cx_tgt_est + dx_final)
                y_new = cy_t + dy_final

        if v.is_boundary:
            if z_t > zw - 0.035:
                z_t = zw
            elif z_t < zb + 0.035:
                z_t = zb

        v.co = Vector((x_new, y_new, z_t))

    # On `man`, smooth the pelvis/glute area 6 passes so it reads as thick padded medieval trousers
    # (no weird bare-skin glute dimples!) while keeping the continuous seamless crotch topology!
    if rig_id == "man":
        pel_verts = [v for v in bm_sub.verts if not v.is_boundary and v.co.z > zs - 0.06]
        for _ in range(6):
            bmesh.ops.smooth_vert(bm_sub, verts=pel_verts, factor=0.55, use_axis_x=True, use_axis_y=True, use_axis_z=False)

    # Build smoothed BVHTree caches for BOTH `girl` and `man` BEFORE adding the inward gambeson waist rim
    # so EVERY strap, buckle, cuisse, kneecap, belt & tasset hugs the real trousers with ZERO floating gaps!
    bmesh.ops.recalc_face_normals(bm_sub, faces=bm_sub.faces)
    bm_surf = bm_sub.copy()
    smooth_passes = 3 if rig_id == "girl" else 6
    for _ in range(smooth_passes):
        bmesh.ops.smooth_vert(bm_surf, verts=[v for v in bm_surf.verts if not v.is_boundary], factor=0.50, use_axis_x=True, use_axis_y=True, use_axis_z=False)
    mid_verts = [v for v in bm_surf.verts if not v.is_boundary and abs(v.co.x) < 0.048 and v.co.z > zs - 0.03]
    for _ in range(10):
        bmesh.ops.smooth_vert(bm_surf, verts=mid_verts, factor=0.65, use_axis_x=False, use_axis_y=True, use_axis_z=False)
    bm_surf.normal_update()
    bvh_full = BVHTree.FromBMesh(bm_surf)

    bm_r = bm_surf.copy()
    bmesh.ops.delete(bm_r, geom=[v for v in bm_r.verts if v.co.x < -0.008], context='VERTS')
    bvh_r = BVHTree.FromBMesh(bm_r)
    bm_r.free()

    bm_l = bm_surf.copy()
    bmesh.ops.delete(bm_l, geom=[v for v in bm_l.verts if v.co.x > 0.008], context='VERTS')
    bvh_l = BVHTree.FromBMesh(bm_l)
    bm_l.free()
    bm_surf.free()

    _ACTIVE_SURF[rig_id] = {"bvh_full": bvh_full, "bvh_R": bvh_r, "bvh_L": bvh_l}

    # Add clean inward gambeson rim on top waist boundary so the top edge has solid thickness
    top_edges = [e for e in bm_sub.edges if e.is_boundary and e.verts[0].co.z > zw - 0.02]
    if top_edges:
        ret = bmesh.ops.extrude_edge_only(bm_sub, edges=top_edges)
        new_verts = [g for g in ret["geom"] if isinstance(g, bmesh.types.BMVert)]
        new_faces = [g for g in ret["geom"] if isinstance(g, bmesh.types.BMFace)]
        for nv in new_verts:
            nv.co.x *= 0.90
            nv.co.y = cfg["cy_waist"] + (nv.co.y - cfg["cy_waist"]) * 0.90
            nv.co.z -= 0.008
        for nf in new_faces:
            nf.material_index = MAT_GAMBESON

    for f in bm_sub.faces:
        if f.material_index != MAT_GAMBESON:
            f.material_index = MAT_LEATHER

    bmesh.ops.recalc_face_normals(bm_sub, faces=bm_sub.faces)

    # Merge bm_sub into target bm
    vmap = {v: bm.verts.new(v.co) for v in bm_sub.verts}
    for f in bm_sub.faces:
        try:
            nf = bm.faces.new([vmap[v] for v in f.verts])
            nf.material_index = f.material_index
        except ValueError:
            pass
    bm_sub.free()


def _build_leather_trousers(bm, cfg, boot_cuff, rig_id="girl"):
    """
    Single continuous anatomical dark medieval leather trouser mesh:
      - On `girl`: uses the CC0 Blender Studio C-loop base mesh (`_build_aaa_trousers`)
        with NieR 2B / Stellar Blade glutes & straight tapered legs + BVHTree plate fit.
      - On `man`: robust loose-fit medieval padded procedural trousers (straight heroic legs,
        sturdy non-skin-tight silhouette & heavy-armor clearance).
    """
    blend_path = _GIRL_AAA_BASE_BLEND if rig_id == "girl" else _MAN_AAA_BASE_BLEND
    if os.path.exists(blend_path):
        _build_aaa_trousers(bm, cfg, boot_cuff, rig_id=rig_id)
        return
    _ACTIVE_SURF.pop(rig_id, None)
    nu_leg = 28
    nv_leg = 18
    leg_rings_side = {}

    for side in (-1.0, 1.0):
        rings = []
        for iv in range(nv_leg):
            t = iv / (nv_leg - 1)
            z = cfg["z_bot"] + t * (cfg["z_split"] - cfg["z_bot"])
            row = []
            for iu in range(nu_leg):
                th = -math.pi + (iu / nu_leg) * 2.0 * math.pi
                p = _leg_point(th, z, cfg, boot_cuff, side=side, rig_id=rig_id, r_off=-0.0010)
                # Subtle organic leather knee-back flex creases
                if abs(z - cfg["z_knee"]) < 0.055 and math.cos(th) < -0.25:
                    w_cr = math.exp(-(((z - cfg["z_knee"]) / 0.035) ** 2)) * max(0.0, -math.cos(th))
                    p.y += 0.0022 * math.sin((z - cfg["z_knee"]) * 165.0) * w_cr
                row.append(bm.verts.new(p))
            rings.append(row)
        leg_rings_side[side] = rings

        for iv in range(nv_leg - 1):
            for iu in range(nu_leg):
                iu2 = (iu + 1) % nu_leg
                q = (rings[iv][iu], rings[iv][iu2], rings[iv + 1][iu2], rings[iv + 1][iu])
                if side < 0:
                    q = q[::-1]
                bm.faces.new(q).material_index = MAT_LEATHER

        # Cap bottom hem cleanly inside boot cuff
        bm.faces.new(rings[0][::-1] if side > 0 else rings[0]).material_index = MAT_GAMBESON

    # Pelvis body (`z_split - 0.042 .. z_waist` on girl) — Stellar Blade high-res density on `girl` (92 x 28)!
    nu_p = 92 if rig_id == "girl" else 44
    nv_p = 28 if rig_id == "girl" else 14
    z_p0 = (cfg["z_split"] - 0.042) if rig_id == "girl" else (cfg["z_split"] - 0.022)
    z_p1 = cfg["z_waist"]
    # Non-uniform Z distribution on `girl` concentrating 3+ tight edge loops across the infragluteal fold!
    if rig_id == "girl":
        z_levels = []
        for iv in range(nv_p):
            u = iv / (nv_p - 1)
            u_curved = u ** 1.22
            z_levels.append(z_p0 + u_curved * (z_p1 - z_p0))
    else:
        z_levels = [z_p0 + (iv / (nv_p - 1)) * (z_p1 - z_p0) for iv in range(nv_p)]

    p_rings = []
    for iv, z in enumerate(z_levels):
        row = []
        bot_w = max(0.0, 1.0 - iv / 6.0) ** 1.4
        for iu in range(nu_p):
            ang = -math.pi + (iu / nu_p) * 2.0 * math.pi
            z_eff = z
            if rig_id == "girl" and bot_w > 0.0:
                # Arch bottom contour UP at center crotch & sides, DOWN softly under each glute cheek!
                c_mid = math.exp(-((abs(math.sin(ang)) / 0.28) ** 2))
                c_front = max(0.0, math.cos(ang))
                z_eff += bot_w * (0.028 * c_mid + 0.022 * c_front)
            p = _pelvis_point(ang, z_eff, cfg, rig_id=rig_id, r_off=-0.0005)
            # 4-column U-gusset gentle saddle tuck at very bottom center (`iv == 0`)
            if iv == 0 and rig_id != "girl":
                c_w = math.exp(-((abs(math.sin(ang)) / 0.24) ** 2))
                p.z -= 0.020 * c_w
            row.append(bm.verts.new(p))
        p_rings.append(row)

    for iv in range(nv_p - 1):
        for iu in range(nu_p):
            iu2 = (iu + 1) % nu_p
            bm.faces.new((p_rings[iv][iu], p_rings[iv][iu2], p_rings[iv + 1][iu2], p_rings[iv + 1][iu])).material_index = MAT_LEATHER

    # Close bottom of pelvis saddle across L <-> R (4-column U-Gusset, ZERO hole between thighs!)
    half_p = nu_p // 2
    for i in range(1, half_p - 1):
        bm.faces.new((p_rings[0][i], p_rings[0][nu_p - i], p_rings[0][nu_p - (i + 1)], p_rings[0][i + 1])).material_index = MAT_LEATHER

    # Close top waist rim slightly inward for clean silhouette
    top_inner = []
    for iu in range(nu_p):
        ang = -math.pi + (iu / nu_p) * 2.0 * math.pi
        p = _pelvis_point(ang, cfg["z_waist"] - 0.006, cfg, rig_id=rig_id, r_off=-0.012)
        top_inner.append(bm.verts.new(p))
    for iu in range(nu_p):
        iu2 = (iu + 1) % nu_p
        bm.faces.new((p_rings[-1][iu], p_rings[-1][iu2], top_inner[iu2], top_inner[iu])).material_index = MAT_GAMBESON


# ==============================================================================
# PIECE B: 360° AMBER WAR-BELT + SHIELD BUCKLE + X-STRAPS + GROIN SHIELD
# ==============================================================================
def _build_amber_belt_and_groin(bm, cfg, rig_id="girl"):
    """
    1:1 Dream Target Waist Belt & Groin Armor (`BELT_ONLY` + `RIGID_BONE:pelvis`):
      - Thick dark oiled leather war-belt with bronze top/bottom piping (`z_b0 .. z_b1`)
      - Bold central pentagonal shield-cut faceted amber crystal buckle (`ang = 0`)
      - 6 flanking faceted amber crystal belt plates wrapping 360° (FRONT, SIDES, BACK)
      - Crossed diagonal dark leather X-straps descending across front hips
      - Pointed gothic faceted amber groin shield suspended below the center buckle!
    """
    z_w = cfg["z_waist"]
    z_b0 = z_w - 0.088
    z_b1 = z_w - 0.016
    z_bm = 0.5 * (z_b0 + z_b1)
    belt_r = 0.0095

    # 1. Continuous 360° heavy dark leather war-belt band with bronze edge rails
    nu = 48
    rings = []
    prof = [
        (z_b0 - 0.003, -0.002),
        (z_b0,          belt_r),
        (z_b0 + 0.008,  belt_r + 0.0025),
        (z_b1 - 0.008,  belt_r + 0.0025),
        (z_b1,          belt_r),
        (z_b1 + 0.003, -0.002),
    ]
    mats_b = [MAT_DARK_BRONZE, MAT_BRONZE, MAT_LEATHER, MAT_BRONZE, MAT_DARK_BRONZE]
    for z_lv, r_lv in prof:
        row = []
        for iu in range(nu):
            ang = -math.pi + (iu / nu) * 2.0 * math.pi
            # Slight regal V-dip in front center matching Dream Target!
            v_dip = -0.010 * math.exp(-((ang / 0.42) ** 2))
            p = _pelvis_point(ang, z_lv + v_dip, cfg, rig_id=rig_id, r_off=r_lv)
            row.append(bm.verts.new(p))
        rings.append(row)
    for lv, m_idx in enumerate(mats_b):
        for iu in range(nu):
            iu2 = (iu + 1) % nu
            bm.faces.new((rings[lv][iu], rings[lv][iu2], rings[lv + 1][iu2], rings[lv + 1][iu])).material_index = m_idx

    # 2. Central Pentagonal Shield-Cut Faceted Amber Buckle & Flanking Belt Hex Plates
    #    Built with the universal `add_framed_amber_plate` rule (ZERO gem protrusion / ZERO gaps!)
    def _build_belt_gem_plate(ang_c, ang_hw, z_mid, z_hh, r_base, is_shield=False, is_hex=False):
        if is_shield:
            poly = [
                (0.0, 1.0), (1.0, 0.55), (0.88, -0.35), (0.0, -1.0), (-0.88, -0.35), (-1.0, 0.55)
            ]
        elif is_hex:
            poly = [
                (-1.0, 0.0), (-0.76, 1.0), (0.76, 1.0), (1.0, 0.0), (0.76, -1.0), (-0.76, -1.0)
            ]
        else:
            poly = [(-1.0, -1.0), (1.0, -1.0), (1.0, 1.0), (-1.0, 1.0)]

        def _uv_to_az(ut, vt):
            if is_shield:
                w_fac = 1.0 - 0.14 * max(0.0, vt) - 0.42 * (max(0.0, -vt) ** 1.35)
                z_off = z_hh * vt + (0.012 * (1.0 - abs(ut)) if vt > 0 else -0.016 * (1.0 - abs(ut))) * abs(vt)
            else:
                w_fac = 1.0 - 0.18 * (abs(vt) ** 1.6)
                z_off = z_hh * vt * (1.0 - 0.12 * (abs(ut) ** 1.8))
            return ang_c + ut * ang_hw * w_fac, z_mid + z_off

        add_framed_amber_plate(
            bm, poly,
            eval_pt=lambda u, v, r: _pelvis_point(*_uv_to_az(u, v), cfg, rig_id=rig_id, r_off=r),
            eval_nrm=lambda u, v: _pelvis_normal(*_uv_to_az(u, v), cfg, rig_id=rig_id),
            r_base_fn=r_base,
            crown=0.0125 if is_shield else 0.0085,
            frame_hw=0.0070 if is_shield else 0.0054,
            thick_edge=0.0046, thick_groove=0.0022, thick_ridge=0.0068,
            back_depth=0.0040,
            subdiv_per_edge=3,
            mat_crystal=MAT_CRYSTAL, mat_bronze=MAT_BRONZE, mat_dark=MAT_DARK_BRONZE,
        )

    # Central shield buckle (`ang = 0`) — seated slightly higher so ZERO overlap with groin shield below!
    _build_belt_gem_plate(0.0, 0.23, z_bm - 0.002, 0.036, belt_r + 0.005, is_shield=True)
    # 8 flanking faceted amber belt plates wrapping 360° (FRONT-SIDE, SIDE-REAR, BACK!)
    for ang_c, hw_a in (
        (-0.62, 0.24), ( 0.62, 0.24),
        (-1.26, 0.26), ( 1.26, 0.26),
        (-1.98, 0.26), ( 1.98, 0.26),
        (-2.68, 0.28), ( 2.68, 0.28),
    ):
        r_extra = 0.0095 if abs(ang_c) > 2.2 else 0.0055
        _build_belt_gem_plate(ang_c, hw_a, z_bm, 0.024, belt_r + r_extra, is_hex=True)

    # 3. Crossed Front Charcoal-Dark X-Straps: continuous from under belt -> anchored cleanly under side tassets!
    #    Uses contrasting dark `MAT_GAMBESON` with `MAT_DARK_BRONZE` groove so they read crisply over brown leather!
    for sgn in (-1.0, 1.0):
        pts_x, nrms_x, hws_x = [], [], []
        for k in range(14):
            t = k / 13.0
            ang = sgn * (-0.22 + t * 1.28)  # extends cleanly to ang = ±1.06 tucked beneath hip tassets!
            z = (z_b0 + 0.008) - t * 0.088
            pts_x.append(_pelvis_point(ang, z, cfg, rig_id=rig_id, r_off=0.0040))
            nrms_x.append(_pelvis_normal(ang, z, cfg, rig_id=rig_id))
            hws_x.append(0.0105)
        _sweep_stepped_plate(bm, pts_x, nrms_x, hws_x, mat_index=MAT_GAMBESON,
                             thick_edge=0.0034, thick_groove=0.0022, thick_ridge=0.0044,
                             closed=False, groove_mat=MAT_DARK_BRONZE, skirt_depth=-0.003)

    # 4. Frontal Groin Armor (cleanly BELOW belt buckle with ~10 mm breathing gap! Universal framed plate):
    #    - On `girl`: elegant inverted-pentagon faceted amber shield
    #    - On `man`: broad, sturdy squared-bottom medieval knight brayette / trapezoidal armor plate!
    z_g_top = z_b0 - 0.044
    z_g_bot = cfg["z_split"] + (0.014 if rig_id == "girl" else 0.056)
    if rig_id == "girl":
        groin_poly = [(-1.0, 1.0), (0.0, 1.0), (1.0, 1.0), (0.85, 0.38), (0.0, 0.0), (-0.85, 0.38)]
        def _groin_az(ut, vt):
            w_fac = 0.14 + 0.86 * (vt ** 0.65) if vt > 0.0 else 0.0
            return ut * 0.28 * w_fac, z_g_bot + vt * (z_g_top - z_g_bot) + 0.008 * (1.0 - abs(ut)) * vt
    else:
        groin_poly = [(-1.0, 1.0), (0.0, 1.0), (1.0, 1.0), (0.95, 0.25), (0.68, 0.0), (-0.68, 0.0), (-0.95, 0.25)]
        def _groin_az(ut, vt):
            w_fac = 0.72 + 0.28 * vt
            return ut * 0.34 * w_fac, z_g_bot + vt * (z_g_top - z_g_bot) - 0.004 * (1.0 - abs(ut)) * (1.0 - vt)

    add_framed_amber_plate(
        bm, groin_poly,
        eval_pt=lambda u, v, r: _pelvis_point(*_groin_az(u, v), cfg, rig_id=rig_id, r_off=r),
        eval_nrm=lambda u, v: _pelvis_normal(*_groin_az(u, v), cfg, rig_id=rig_id),
        r_base_fn=0.0085 if rig_id == "girl" else 0.0115,
        crown=0.0105,
        frame_hw=0.0068,
        thick_edge=0.0044, thick_groove=0.0022, thick_ridge=0.0066,
        back_depth=0.0045,
        subdiv_per_edge=3,
        mat_crystal=MAT_CRYSTAL, mat_bronze=MAT_BRONZE, mat_dark=MAT_DARK_BRONZE,
    )


# ==============================================================================
# PIECE C: BIPARTITE FRONT/OUTER THIGH CUISSES + REAR HAMSTRING PLATES
# ==============================================================================
def _build_thigh_cuisses(bm, cfg, boot_cuff, rig_id="girl"):
    """
    1:1 Dream Target Bipartite Faceted Amber Thigh Cuisses (FRONT, PROFILE & BACK):
      - Front/outer cuisse (`th ∈ [-0.72, +1.42]`): twin broad diamond-faceted amber panels
        divided by a sharp vertical central bronze spine with heraldic Gothic top peak
        and diamond bottom boss + closed two-tone riveted bronze perimeter frame!
      - Rear hamstring plate (`th ∈ [pi - 0.88, pi + 0.88]`): twin faceted amber panels
        divided by a vertical bronze spine + closed two-tone bronze frame + 2 lateral
        dark leather buckle straps bridging to the front cuisse!
    """
    z_k = cfg["z_knee"]
    z_s = cfg["z_split"]
    # Shortened cleanly above patella (lowest tip at z_k + 0.072 -> 16 mm flexible leather gap above kneecap!)
    # and slightly below side tassets (zero overlap at upper outer thigh!)
    z_c0 = z_k + 0.088
    z_c1 = z_s - 0.036

    for side in (-1.0, 1.0):
        # ------------------------------------------------------------------
        # 1. FRONT / OUTER THIGH CUISSE (bipartite faceted amber + gothic spine)
        #    Centered on `TH_FRONT_AXIS` so spine aligns 100% dead-center with Kneecap!
        # ------------------------------------------------------------------
        th_center = TH_FRONT_AXIS
        th_in_max = -0.82
        th_out_max = 1.18

        def _cuisse_z_top(u_lat):
            # Sharp tall Gothic spearhead arch at central spine (`u_lat = 0`), sweeping steeply down to sides!
            return z_c1 + 0.044 * (1.0 - (abs(u_lat) ** 1.15)) - 0.016 * (u_lat ** 2)

        def _cuisse_z_bot(u_lat):
            # Crisp downward Gothic chevron stopping cleanly above the kneecap (ZERO overlap!)
            return z_c0 - 0.016 * (1.0 - (abs(u_lat) ** 1.15)) + 0.020 * (u_lat ** 2)

        def _cuisse_theta(u_lat):
            if u_lat < 0.0:
                return th_center + u_lat * (th_center - th_in_max)
            return th_center + u_lat * (th_out_max - th_center)

        # Twin broad-faceted amber crystal panels (inner half & outer half)
        for half_sgn in (-1.0, 1.0):
            nu, nv = 5, 7
            g_out, g_in = [], []
            for iv in range(nv):
                v_t = iv / (nv - 1)
                row_o, row_i = [], []
                for iu in range(nu):
                    u_t = iu / (nu - 1)  # 0 at spine, 1 at outer/inner border
                    u_lat = half_sgn * (0.04 + 0.92 * u_t)
                    th = _cuisse_theta(u_lat)
                    zb = _cuisse_z_bot(u_lat) + 0.008
                    zt = _cuisse_z_top(u_lat) - 0.008
                    z = zb + v_t * (zt - zb)
                    # Cut-gemstone pyramidal facet crown fading cleanly to 0 at edges
                    crown = 0.0095 * math.sin(math.pi * u_t) * math.sin(math.pi * v_t)
                    p_o = _leg_point(th, z, cfg, boot_cuff, side=side, rig_id=rig_id, r_off=0.0055 + crown)
                    p_i = _leg_point(th, z, cfg, boot_cuff, side=side, rig_id=rig_id, r_off=-0.0025)
                    row_o.append(bm.verts.new(p_o))
                    row_i.append(bm.verts.new(p_i))
                g_out.append(row_o)
                g_in.append(row_i)
            if (half_sgn * side) < 0:
                g_out = [r[::-1] for r in g_out]
                g_in = [r[::-1] for r in g_in]
            _add_solid_patch(bm, g_out, g_in, MAT_CRYSTAL, MAT_DARK_BRONZE, MAT_DARK_BRONZE)

        # Closed two-tone forged bronze perimeter frame around the entire front cuisse!
        pts_cf, nrms_cf, hws_cf = [], [], []
        # Top Gothic arch: inner (-1) -> peak (0) -> outer (+1)
        for k in range(15):
            u_lat = -1.0 + 2.0 * (k / 14.0)
            th = _cuisse_theta(u_lat)
            z = _cuisse_z_top(u_lat)
            pts_cf.append(_leg_point(th, z, cfg, boot_cuff, side=side, rig_id=rig_id, r_off=0.0072))
            nrms_cf.append(_leg_normal(th, z, cfg, boot_cuff, side=side, rig_id=rig_id))
            hws_cf.append(0.0105 if abs(u_lat) < 0.25 else 0.0082)
        # Outer vertical edge: top -> bottom
        for k in range(1, 10):
            v_t = 1.0 - (k / 10.0)
            th = _cuisse_theta(1.0)
            z = _cuisse_z_bot(1.0) + v_t * (_cuisse_z_top(1.0) - _cuisse_z_bot(1.0))
            pts_cf.append(_leg_point(th, z, cfg, boot_cuff, side=side, rig_id=rig_id, r_off=0.0072))
            nrms_cf.append(_leg_normal(th, z, cfg, boot_cuff, side=side, rig_id=rig_id))
            hws_cf.append(0.0080)
        # Bottom chevron arch: outer (+1) -> point (0) -> inner (-1)
        for k in range(15):
            u_lat = 1.0 - 2.0 * (k / 14.0)
            th = _cuisse_theta(u_lat)
            z = _cuisse_z_bot(u_lat)
            pts_cf.append(_leg_point(th, z, cfg, boot_cuff, side=side, rig_id=rig_id, r_off=0.0072))
            nrms_cf.append(_leg_normal(th, z, cfg, boot_cuff, side=side, rig_id=rig_id))
            hws_cf.append(0.0105 if abs(u_lat) < 0.25 else 0.0080)
        # Inner vertical edge: bottom -> top
        for k in range(1, 10):
            v_t = k / 10.0
            th = _cuisse_theta(-1.0)
            z = _cuisse_z_bot(-1.0) + v_t * (_cuisse_z_top(-1.0) - _cuisse_z_bot(-1.0))
            pts_cf.append(_leg_point(th, z, cfg, boot_cuff, side=side, rig_id=rig_id, r_off=0.0072))
            nrms_cf.append(_leg_normal(th, z, cfg, boot_cuff, side=side, rig_id=rig_id))
            hws_cf.append(0.0080)
        pts_cf, nrms_cf, hws_cf, _ = _subdivide_polyline(pts_cf, nrms_cf, hws_cf, max_step=0.008, closed=True)
        _sweep_stepped_plate(bm, pts_cf, nrms_cf, hws_cf, mat_index=MAT_BRONZE,
                             thick_edge=0.0048, thick_groove=0.0024, thick_ridge=0.0074, closed=True)

        # Bold central vertical Gothic bronze spine — laser-straight & symmetric, tapering cleanly to sharp tips!
        pts_sp, nrms_sp, hws_sp, boosts_sp = [], [], [], []
        z_sb = _cuisse_z_bot(0.0) + 0.002
        z_st = _cuisse_z_top(0.0) - 0.002
        n_sp = 24
        for k in range(n_sp):
            s = k / (n_sp - 1)
            z = z_sb + s * (z_st - z_sb)
            pts_sp.append(_leg_point(th_center, z, cfg, boot_cuff, side=side, rig_id=rig_id, r_off=0.0076))
            nrms_sp.append(_leg_normal(th_center, z, cfg, boot_cuff, side=side, rig_id=rig_id))
            # Heraldic diamond swell near top (s=0.86) and bottom (s=0.14), tapering to razor-sharp tips at s=0 & s=1!
            top_swell = 0.0095 * math.exp(-(((s - 0.86) / 0.09) ** 2))
            bot_swell = 0.0075 * math.exp(-(((s - 0.14) / 0.09) ** 2))
            tip_taper = min(1.0, s / 0.08) * min(1.0, (1.0 - s) / 0.08)
            hws_sp.append(max(0.0015, (0.0072 + top_swell + bot_swell) * tip_taper))
            boosts_sp.append((0.0028 + 0.0020 * (top_swell + bot_swell) / 0.0095) * tip_taper)
        # 4-pass 1D smoothing on interior spine points (X/Y only, preserving Z) eliminates ANY residual mesh facet kink!
        for _ in range(4):
            new_pts = [pts_sp[0]]
            for k in range(1, n_sp - 1):
                p_sm = pts_sp[k - 1] * 0.25 + pts_sp[k] * 0.50 + pts_sp[k + 1] * 0.25
                new_pts.append(Vector((p_sm.x, p_sm.y, pts_sp[k].z)))
            new_pts.append(pts_sp[-1])
            pts_sp = new_pts
        _sweep_stepped_plate(bm, pts_sp, nrms_sp, hws_sp, mat_index=MAT_BRONZE,
                             thick_edge=0.0048, thick_groove=0.0024, thick_ridge=0.0082,
                             closed=False, ridge_boosts=boosts_sp)

        # Signature rivets along front cuisse corners & outer/inner borders
        for u_r in (-0.82, -0.25, 0.25, 0.82):
            for is_top in (True, False):
                th_r = _cuisse_theta(u_r)
                z_r = _cuisse_z_top(u_r) if is_top else _cuisse_z_bot(u_r)
                p_r = _leg_point(th_r, z_r, cfg, boot_cuff, side=side, rig_id=rig_id, r_off=0.0148)
                n_r = _leg_normal(th_r, z_r, cfg, boot_cuff, side=side, rig_id=rig_id)
                add_rivet(bm, p_r, n_r, radius=0.0028, height=0.0020, segs=8, mat_index=MAT_BRONZE)

        # ------------------------------------------------------------------
        # 2. REAR HAMSTRING BIPARTITE AMBER PLATES (Dream Target BACK — 85–90% Amber!)
        # ------------------------------------------------------------------
        z_r0 = z_k + 0.056
        z_r1 = z_s - 0.072
        th_r_span = 0.82

        for half_sgn in (-1.0, 1.0):
            nu, nv = 4, 6
            g_out, g_in = [], []
            for iv in range(nv):
                v_t = iv / (nv - 1)
                row_o, row_i = [], []
                for iu in range(nu):
                    u_t = iu / (nu - 1)
                    th = math.pi + half_sgn * (0.05 + 0.90 * u_t) * th_r_span
                    z_top = z_r1 - 0.016 * (u_t ** 1.5)
                    z_bot = z_r0 + 0.010 * (u_t ** 1.5)
                    z = z_bot + v_t * (z_top - z_bot)
                    crown = 0.0075 * math.sin(math.pi * u_t) * math.sin(math.pi * v_t)
                    p_o = _leg_point(th, z, cfg, boot_cuff, side=side, rig_id=rig_id, r_off=0.0052 + crown)
                    p_i = _leg_point(th, z, cfg, boot_cuff, side=side, rig_id=rig_id, r_off=-0.0025)
                    row_o.append(bm.verts.new(p_o))
                    row_i.append(bm.verts.new(p_i))
                g_out.append(row_o)
                g_in.append(row_i)
            if (half_sgn * side) < 0:
                g_out = [r[::-1] for r in g_out]
                g_in = [r[::-1] for r in g_in]
            _add_solid_patch(bm, g_out, g_in, MAT_CRYSTAL, MAT_DARK_BRONZE, MAT_DARK_BRONZE)

        # Closed two-tone bronze frame around rear hamstring plate
        pts_rf, nrms_rf, hws_rf = [], [], []
        for k in range(13):
            u_s = -1.0 + 2.0 * (k / 12.0)
            th = math.pi + u_s * th_r_span
            z = z_r1 - 0.016 * (abs(u_s) ** 1.5)
            pts_rf.append(_leg_point(th, z, cfg, boot_cuff, side=side, rig_id=rig_id, r_off=0.0068))
            nrms_rf.append(_leg_normal(th, z, cfg, boot_cuff, side=side, rig_id=rig_id))
            hws_rf.append(0.0076)
        for k in range(1, 8):
            v_t = 1.0 - (k / 8.0)
            th = math.pi + th_r_span
            z = (z_r0 + 0.010) + v_t * ((z_r1 - 0.016) - (z_r0 + 0.010))
            pts_rf.append(_leg_point(th, z, cfg, boot_cuff, side=side, rig_id=rig_id, r_off=0.0068))
            nrms_rf.append(_leg_normal(th, z, cfg, boot_cuff, side=side, rig_id=rig_id))
            hws_rf.append(0.0072)
        for k in range(13):
            u_s = 1.0 - 2.0 * (k / 12.0)
            th = math.pi + u_s * th_r_span
            z = z_r0 + 0.010 * (abs(u_s) ** 1.5)
            pts_rf.append(_leg_point(th, z, cfg, boot_cuff, side=side, rig_id=rig_id, r_off=0.0068))
            nrms_rf.append(_leg_normal(th, z, cfg, boot_cuff, side=side, rig_id=rig_id))
            hws_rf.append(0.0076)
        for k in range(1, 8):
            v_t = k / 8.0
            th = math.pi - th_r_span
            z = (z_r0 + 0.010) + v_t * ((z_r1 - 0.016) - (z_r0 + 0.010))
            pts_rf.append(_leg_point(th, z, cfg, boot_cuff, side=side, rig_id=rig_id, r_off=0.0068))
            nrms_rf.append(_leg_normal(th, z, cfg, boot_cuff, side=side, rig_id=rig_id))
            hws_rf.append(0.0072)
        pts_rf, nrms_rf, hws_rf, _ = _subdivide_polyline(pts_rf, nrms_rf, hws_rf, max_step=0.008, closed=True)
        _sweep_stepped_plate(bm, pts_rf, nrms_rf, hws_rf, mat_index=MAT_BRONZE,
                             thick_edge=0.0046, thick_groove=0.0022, thick_ridge=0.0070, closed=True)

        # Rear vertical central bronze spine
        pts_rs, nrms_rs, hws_rs = [], [], []
        for k in range(12):
            s = k / 11.0
            z = z_r0 + s * (z_r1 - z_r0)
            pts_rs.append(_leg_point(math.pi, z, cfg, boot_cuff, side=side, rig_id=rig_id, r_off=0.0072))
            nrms_rs.append(_leg_normal(math.pi, z, cfg, boot_cuff, side=side, rig_id=rig_id))
            hws_rs.append(0.0076)
        _sweep_stepped_plate(bm, pts_rs, nrms_rs, hws_rs, mat_index=MAT_BRONZE,
                             thick_edge=0.0046, thick_groove=0.0024, thick_ridge=0.0076, closed=False)

        # 2 Lateral dark leather buckle straps on OUTER thigh bridging front cuisse <-> rear hamstring plate!
        # (Strictly on outer side so ZERO bridge ever crosses between inner thighs!)
        for z_st in (z_r0 + 0.045, z_r1 - 0.045):
            th0, th1 = (th_out_max - 0.05, math.pi - th_r_span + 0.05)
            pts_b, nrms_b, hws_b = [], [], []
            for k in range(8):
                t = k / 7.0
                th = th0 + t * (th1 - th0)
                pts_b.append(_leg_point(th, z_st, cfg, boot_cuff, side=side, rig_id=rig_id, r_off=0.0030))
                nrms_b.append(_leg_normal(th, z_st, cfg, boot_cuff, side=side, rig_id=rig_id))
                hws_b.append(0.0095)
            _sweep_stepped_plate(bm, pts_b, nrms_b, hws_b, mat_index=MAT_GAMBESON,
                                 thick_edge=0.0028, thick_groove=0.0018, thick_ridge=0.0036,
                                 closed=False, groove_mat=MAT_DARK_BRONZE, skirt_depth=-0.002)
            th_m = 0.5 * (th0 + th1)
            pm = _leg_point(th_m, z_st, cfg, boot_cuff, side=side, rig_id=rig_id, r_off=0.0055)
            nm = _leg_normal(th_m, z_st, cfg, boot_cuff, side=side, rig_id=rig_id)
            t_dir = (_leg_point(th_m + 0.05, z_st, cfg, boot_cuff, side=side, rig_id=rig_id) - pm)
            _add_buckle(bm, pm, nm, t_dir, width=0.014, height=0.018, thick=0.004, mat_index=MAT_BRONZE)


# ==============================================================================
# PIECE D: SEPARATE SPRING-PHYSICS 2-TIER HIP TASSETS + REAR CHEVRON FAULD
# ==============================================================================
def _build_amber_tassets(rig_id="girl", offset_x=0.0, collection=None, mat_list=None):
    """
    Separate physics-ready mesh (`AmberTassets_{Girl|Man}`) with `SPRING_HEM` + `RIGID_BONE:pelvis`:
      - 2-Tier overlapping gothic faceted-amber side hip tassets (L & R) with M-arch top,
        sharp downward V-point, two-tone bronze frames, rivets & leather suspension straps
      - 2-Tier overlapping gothic chevron faceted-amber rear glute fauld plates (`BACK`)!
    """
    cfg = RIG_PANTS_CFG[rig_id]
    col = collection or bpy.context.scene.collection
    obj_name = f"AmberTassets_{rig_id.capitalize()}"
    old = bpy.data.objects.get(obj_name)
    if old:
        bpy.data.objects.remove(old, do_unlink=True)

    bm = bmesh.new()
    z_w = cfg["z_waist"]
    z_b0 = z_w - 0.088

    def _add_chevron_tasset_plate(ang_c, ang_hw, z_top, z_bot, r_top, r_bot,
                                  v_dip_top=0.016, v_dip_bot=0.042,
                                  crown=0.0095, back_depth=0.0045, use_bvh=True):
        # Universal framed amber plate rule: crystal & gold border share the EXACT same chevron polygon!
        poly = [
            (-1.0, 1.0), (0.0, 1.0), (1.0, 1.0),
            (1.0, 0.0), (0.0, 0.0), (-1.0, 0.0),
        ]

        def _tasset_az(ut, vt):
            w_scale = 1.06 - 0.10 * vt
            ang = ang_c + ut * ang_hw * w_scale
            zt = z_top - v_dip_top * (1.0 - abs(ut)) * 0.5 - 0.014 * (ut ** 2)
            zb = z_bot - v_dip_bot * (1.0 - (abs(ut) ** 1.15))
            return ang, zb + vt * (zt - zb)

        add_framed_amber_plate(
            bm, poly,
            eval_pt=lambda u, v, r: _pelvis_point(*_tasset_az(u, v), cfg, rig_id=rig_id, r_off=r, use_bvh=use_bvh),
            eval_nrm=lambda u, v: _pelvis_normal(*_tasset_az(u, v), cfg, rig_id=rig_id, use_bvh=use_bvh),
            r_base_fn=lambda u, v: r_bot * (1.0 - v) + r_top * v,
            crown=crown,
            frame_hw=lambda u, v: 0.0090 if (v < 0.1 and abs(u) < 0.25) else 0.0078,
            thick_edge=0.0046, thick_groove=0.0022, thick_ridge=0.0072,
            back_depth=back_depth,
            subdiv_per_edge=5,
            mat_crystal=MAT_CRYSTAL, mat_bronze=MAT_BRONZE, mat_dark=MAT_DARK_BRONZE,
        )

        # Corner rivets
        for ut_r in (-0.82, 0.0, 0.82):
            ang_r = ang_c + ut_r * ang_hw * 1.02
            z_r = z_bot - v_dip_bot * (1.0 - (abs(ut_r) ** 1.15))
            p_r = _pelvis_point(ang_r, z_r, cfg, rig_id=rig_id, r_off=r_bot + 0.0092, use_bvh=use_bvh)
            n_r = _pelvis_normal(ang_r, z_r, cfg, rig_id=rig_id, use_bvh=use_bvh)
            add_rivet(bm, p_r, n_r, radius=0.0028, height=0.0020, segs=8, mat_index=MAT_BRONZE)

    # 1. 2-Tier Side Hip Tassets (Left & Right — centered around lateral hips `ang = ±1.42`)
    #    Strict +10 mm radial step between Tier 1 & Tier 2 guarantees ZERO crystal↔frame overlap!
    for sgn in (-1.0, 1.0):
        ang_hip = sgn * 1.42
        # Lower Tier 2 (tucked cleanly underneath Tier 1 with +10 mm radial breathing room!)
        _add_chevron_tasset_plate(
            ang_hip, 0.56,
            z_top=z_b0 - 0.074, z_bot=z_b0 - 0.152,
            r_top=0.011, r_bot=0.028, v_dip_top=0.010, v_dip_bot=0.042,
            crown=0.0080, back_depth=0.0042,
        )
        # Upper Tier 1 (overlapping proud OVER Tier 2 — bottom backing 0.036 > Tier 2 top peak 0.021 -> ZERO overlap!)
        _add_chevron_tasset_plate(
            ang_hip, 0.60,
            z_top=z_b0 - 0.015, z_bot=z_b0 - 0.086,
            r_top=0.020, r_bot=0.040, v_dip_top=0.016, v_dip_bot=0.042,
            crown=0.0090, back_depth=0.0042,
        )
        # 2 vertical contrasting charcoal suspension straps tucked cleanly BEHIND belt rail & tasset frame!
        for d_ang in (-0.34, 0.34):
            ang_s = ang_hip + d_ang
            pts_s, nrms_s, hws_s = [], [], []
            for k in range(6):
                t = k / 5.0
                z = (z_b0 - 0.001) - t * 0.022
                pts_s.append(_pelvis_point(ang_s, z, cfg, rig_id=rig_id, r_off=0.0105 + 0.0045 * t))
                nrms_s.append(_pelvis_normal(ang_s, z, cfg, rig_id=rig_id))
                hws_s.append(0.0095)
            _sweep_stepped_plate(bm, pts_s, nrms_s, hws_s, mat_index=MAT_GAMBESON,
                                 thick_edge=0.0028, thick_groove=0.0018, thick_ridge=0.0036,
                                 closed=False, groove_mat=MAT_DARK_BRONZE, skirt_depth=-0.003)
            p_riv = _pelvis_point(ang_s, z_b0 - 0.020, cfg, rig_id=rig_id, r_off=0.0285)
            n_riv = _pelvis_normal(ang_s, z_b0 - 0.020, cfg, rig_id=rig_id)
            add_rivet(bm, p_riv, n_riv, radius=0.0028, height=0.0022, segs=8, mat_index=MAT_BRONZE)

    # 2. Rear Fauld (`ang = pi`):
    #    - On `girl`: regal high V-chevron lumbar/sacral crest framing the sculpted AAA glutes from above (100% visible!)
    #    - On `man`: crisp 3-tier cascading gothic "lobster-tail" rear fauld on smooth analytical arc (ZERO distortion/overlap!)
    if rig_id == "girl":
        _add_chevron_tasset_plate(
            math.pi, 0.56,
            z_top=z_b0 - 0.004, z_bot=z_b0 - 0.036,
            r_top=0.0055, r_bot=0.0070, v_dip_top=0.004, v_dip_bot=0.028
        )
    else:
        # 3-Tier Cascading Gothic "Lobster-Tail" Rear Fauld (`use_bvh=False` -> pure geometric gothic cascade!)
        # Tier 3 (Bottom-most lame, tucked deepest)
        _add_chevron_tasset_plate(
            math.pi, 0.46,
            z_top=z_b0 - 0.102, z_bot=z_b0 - 0.150,
            r_top=0.010, r_bot=0.020, v_dip_top=0.006, v_dip_bot=0.030,
            crown=0.0075, back_depth=0.0040, use_bvh=False,
        )
        # Tier 2 (Middle lame — bottom backing 0.028 > Tier 3 top peak 0.0175 -> +10 mm clearance!)
        _add_chevron_tasset_plate(
            math.pi, 0.54,
            z_top=z_b0 - 0.054, z_bot=z_b0 - 0.102,
            r_top=0.020, r_bot=0.032, v_dip_top=0.006, v_dip_bot=0.032,
            crown=0.0075, back_depth=0.0040, use_bvh=False,
        )
        # Tier 1 (Upper lame — bottom backing 0.040 > Tier 2 top peak 0.0275 -> +12 mm clearance!)
        _add_chevron_tasset_plate(
            math.pi, 0.62,
            z_top=z_b0 - 0.008, z_bot=z_b0 - 0.056,
            r_top=0.030, r_bot=0.044, v_dip_top=0.006, v_dip_bot=0.032,
            crown=0.0075, back_depth=0.0040, use_bvh=False,
        )

    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    bm.verts.index_update()
    crystal_verts = {v.index for f in bm.faces if f.material_index == MAT_CRYSTAL for v in f.verts}
    z_all = [v.co.z for v in bm.verts]
    z_min_t, z_max_t = min(z_all), max(z_all)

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

    # Physics & Rig Vertex Groups
    vg_rigid = obj.vertex_groups.new(name="RIGID_BONE:pelvis")
    vg_rigid.add(list(range(len(obj.data.vertices))), 1.0, "REPLACE")
    vg_belt = obj.vertex_groups.new(name="BELT_ONLY")
    vg_belt.add(list(range(len(obj.data.vertices))), 1.0, "REPLACE")
    vg_spring = obj.vertex_groups.new(name="SPRING_HEM")
    for v in obj.data.vertices:
        w = max(0.0, min(1.0, (z_max_t - v.co.z) / max(1e-4, z_max_t - z_min_t))) ** 1.4
        if w > 0.02:
            vg_spring.add([v.index], w, "REPLACE")
    vg_glow = obj.vertex_groups.new(name="CRYSTAL_GLOW")
    if crystal_verts:
        vg_glow.add(sorted(crystal_verts), 1.0, "REPLACE")

    return obj


# ==============================================================================
# PIECE E: SEPARATE ARTICULATED FACETED AMBER KNEECAPS (`KNEE_ONLY`)
# ==============================================================================
def _build_amber_kneecaps(rig_id="girl", offset_x=0.0, collection=None, mat_list=None):
    """
    Separate articulated kneecap mesh (`AmberKneecaps_{Girl|Man}`, `KNEE_ONLY`):
      - Centered anatomically on `z_knee` so it bends naturally with the knee rig bone
      - Sculpted diamond-cut 4-facet amber crystal (`use_smooth = False`) framed in
        closed two-tone bronze with gothic top & bottom peaks
      - Dark leather rear knee flex-strap + bronze buckle behind each knee
      - Auto-hideable at runtime when `AmberBoots` (which has its own tall kneecap) is worn!
    """
    cfg = RIG_PANTS_CFG[rig_id]
    boot_cuff = get_amber_boot_cuff_bounds(rig_id)
    col = collection or bpy.context.scene.collection
    obj_name = f"AmberKneecaps_{rig_id.capitalize()}"
    old = bpy.data.objects.get(obj_name)
    if old:
        bpy.data.objects.remove(old, do_unlink=True)

    bm = bmesh.new()
    z_k = cfg["z_knee"]
    z_hh = 0.056  # Clean 16 mm flexible leather joint gap below thigh cuisse!
    th_hw = 0.56

    for side in (-1.0, 1.0):
        # 1. Diamond-cut faceted amber kneecap shield — centered on `TH_FRONT_AXIS` (100% aligned with cuisse spine!)
        #    Built with universal `add_framed_amber_plate` (ZERO gem protrusion / ZERO frame gaps!)
        knee_poly = [
            (0.0, 1.0), (0.82, 0.45), (1.0, 0.0), (0.82, -0.45),
            (0.0, -1.0), (-0.82, -0.45), (-1.0, 0.0), (-0.82, 0.45),
        ]

        def _knee_thz(ut, vt):
            w_fac = 1.0 - 0.45 * (abs(vt) ** 1.35)
            th = TH_FRONT_AXIS + ut * th_hw * w_fac
            z = z_k + vt * z_hh * (1.0 - 0.25 * (abs(ut) ** 1.4))
            return th, z

        add_framed_amber_plate(
            bm, knee_poly,
            eval_pt=lambda u, v, r: _leg_point(*_knee_thz(u, v), cfg, boot_cuff, side=side, rig_id=rig_id, r_off=r),
            eval_nrm=lambda u, v: _leg_normal(*_knee_thz(u, v), cfg, boot_cuff, side=side, rig_id=rig_id),
            r_base_fn=0.0082,
            crown=0.0155,
            frame_hw=lambda u, v: 0.0080 if abs(v) > 0.8 else 0.0070,
            thick_edge=0.0046, thick_groove=0.0022, thick_ridge=0.0072,
            back_depth=0.0045,
            subdiv_per_edge=2,
            flip_winding=(side < 0),
            mat_crystal=MAT_CRYSTAL, mat_bronze=MAT_BRONZE, mat_dark=MAT_DARK_BRONZE,
        )

        # Rear leather flex-strap + antique bronze buckle behind the knee (Dream Target BACK/PROFILE!)
        pts_ks, nrms_ks, hws_ks = [], [], []
        for k in range(13):
            t = k / 12.0
            th = TH_FRONT_AXIS + th_hw * 0.95 + t * (2.0 * math.pi - 2.0 * th_hw * 0.95)
            pts_ks.append(_leg_point(th, z_k - 0.008, cfg, boot_cuff, side=side, rig_id=rig_id, r_off=0.0044))
            nrms_ks.append(_leg_normal(th, z_k - 0.008, cfg, boot_cuff, side=side, rig_id=rig_id))
            hws_ks.append(0.0105)
        _sweep_stepped_plate(bm, pts_ks, nrms_ks, hws_ks, mat_index=MAT_GAMBESON,
                             thick_edge=0.0028, thick_groove=0.0018, thick_ridge=0.0036,
                             closed=False, groove_mat=MAT_DARK_BRONZE, skirt_depth=-0.002)
        th_bk = 2.35
        pb = _leg_point(th_bk, z_k - 0.008, cfg, boot_cuff, side=side, rig_id=rig_id, r_off=0.0055)
        nb = _leg_normal(th_bk, z_k - 0.008, cfg, boot_cuff, side=side, rig_id=rig_id)
        tb = (_leg_point(th_bk + 0.06, z_k - 0.008, cfg, boot_cuff, side=side, rig_id=rig_id) - pb)
        _add_buckle(bm, pb, nb, tb, width=0.015, height=0.019, thick=0.004, mat_index=MAT_BRONZE)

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

    vg_knee = obj.vertex_groups.new(name="KNEE_ONLY")
    vg_knee.add(list(range(len(obj.data.vertices))), 1.0, "REPLACE")
    vg_glow = obj.vertex_groups.new(name="CRYSTAL_GLOW")
    if crystal_verts:
        vg_glow.add(sorted(crystal_verts), 1.0, "REPLACE")

    return obj


# ==============================================================================
# MASTER AMBER PANTS ASSEMBLY (MODULAR: PANTS + TASSETS + KNEECAPS)
# ==============================================================================
def build_amber_pants(rig_id="girl", offset_x=0.0, collection=None, bake_mode=False):
    cfg = RIG_PANTS_CFG[rig_id]
    boot_cuff = get_amber_boot_cuff_bounds(rig_id)
    col = collection or bpy.context.scene.collection
    mats = get_amber_armor_materials(bake_mode=bake_mode)
    mat_list = [
        mats["amber_crystal"],
        mats["bronze"],
        mats["dark_bronze"],
        mats["leather"],
        mats["gambeson"],
    ]

    obj_name = f"AmberPants_{rig_id.capitalize()}"
    old = bpy.data.objects.get(obj_name)
    if old:
        bpy.data.objects.remove(old, do_unlink=True)

    bm = bmesh.new()
    _build_leather_trousers(bm, cfg, boot_cuff, rig_id=rig_id)
    _build_amber_belt_and_groin(bm, cfg, rig_id=rig_id)
    _build_thigh_cuisses(bm, cfg, boot_cuff, rig_id=rig_id)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)

    bm.verts.index_update()
    crystal_verts = {v.index for f in bm.faces if f.material_index == MAT_CRYSTAL for v in f.verts}
    belt_verts = [v.index for v in bm.verts if v.co.z >= cfg["z_waist"] - 0.115]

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

    vg_belt = obj.vertex_groups.new(name="BELT_ONLY")
    if belt_verts:
        vg_belt.add(belt_verts, 1.0, "REPLACE")
    vg_glow = obj.vertex_groups.new(name="CRYSTAL_GLOW")
    if crystal_verts:
        vg_glow.add(sorted(crystal_verts), 1.0, "REPLACE")

    if rig_id == "girl":
        vg_glute = obj.vertex_groups.new(name="SPRING_GLUTE")
        z_s = cfg["z_split"]
        z_w = cfg["z_waist"]
        for v in obj.data.vertices:
            if v.co.y > 0.04 and (z_s - 0.04) <= v.co.z <= (z_w - 0.08):
                # Smooth Gaussian weight peaked on lower-mid glute cheeks (away from cleft & waist)
                u_z = (v.co.z - (z_s + 0.045)) / 0.075
                u_x = (abs(v.co.x) - 0.072) / 0.065
                w = math.exp(-(u_z * u_z + u_x * u_x)) * min(1.0, (v.co.y - 0.04) / 0.08)
                if w > 0.05:
                    vg_glute.add([v.index], min(1.0, w), "REPLACE")

    tassets = _build_amber_tassets(rig_id=rig_id, offset_x=offset_x, collection=col, mat_list=mat_list)
    kneecaps = _build_amber_kneecaps(rig_id=rig_id, offset_x=offset_x, collection=col, mat_list=mat_list)

    return obj, tassets, kneecaps
