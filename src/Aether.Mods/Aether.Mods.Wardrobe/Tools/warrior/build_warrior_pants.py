"""
Warrior Pants + Pouch Belt + Separate Physics Leather Tassets — AAA Builder for Blender 4.5+
=============================================================================================
Matches Dream-Loop turnaround `dream_warrior_pants_target_1796317090112.jpg` (1:1):
  1) `WarriorPants_{Girl|Man}`:
     - Single unified high-res seamless charcoal-twill trousers (legs + natural V-crotch +
       360-deg pelvis + waist, ZERO flat crotch bar, ZERO floating knee plates!).
     - Reinforced dark-leather knee panels are INTEGRATED into the exact same trousers mesh
       (multi-material faces + deeply sculpted perimeter seam groove + twin parallel stitch
       grooves around top/bottom arches!).
     - Deep sculpted twin-stitched vertical seams on front, outer side, and back of each leg,
       horizontal back-knee seam, anatomical J-shaped front fly seam (`cierre`), central rear
       seam, and organic cloth creases radiating from inner thigh & knee.
     - Rigid Pouch Belt (`BELT_ONLY` + `RIGID_BONE:pelvis`):
       smooth open C-shaped aged-bronze buckle, tapered prong, dark leather strap tongue with
       rounded tip, vertical bronze keeper bar, and 15 pillowy rounded leather pouches with
       overhanging domed flaps & brass studs all around.
  2) `WarriorTassets_{Girl|Man}` (SEPARATE dedicated mesh for independent SpringPhysics!):
     - Split warm-brown leather hip tassets with inverted-V front & back openings, 3-panel
       vertical stitched seams (continuing into notches on the rolled hem), recessed inner
       border groove, and thick beveled leather trim.
     - Tagged `BELT_ONLY` + `RIGID_BONE:pelvis` (top anchor) + `SPRING_HEM` gradient (0 at
       belt -> 1.0 at bottom hem) so it exports as its own `LegsHem` AWP2 piece with live
       secondary spring physics in Unity!
"""
import bpy
import bmesh
import math
import numpy as np
from mathutils import Vector, Matrix

from build_warrior_boots import get_boot_cuff_bounds, _make_pbr_leather, _set_smooth, _make_obj

RIG_PANTS_CFG = {
    "girl": {
        "z_bot": 0.425,       # tucks 6cm cleanly inside WarriorBoots (z_top=0.485)
        "z_knee": 0.568,
        "z_split": 0.916,     # LONGER athletic legs (+4.6cm) + compact 23cm anatomical pelvis!
        "z_waist": 1.146,     # belt aligns 1:1 with Ibrahim's Cube.001 waist/navel marker (1.122..1.149)!
        "cx_thigh": 0.096,
        "rx_thigh": 0.083,
        "ry_thigh": 0.089,
        "cy_thigh": 0.030,
        "rx_pelvis": 0.178,   # seamless outer hip-to-thigh flow + exact V11 teardrop peach aspect ratio!
        "ry_pelvis_f": 0.092,
        "ry_pelvis_b": 0.114,
        "cy_pelvis": 0.025,
        "cy_waist": -0.012,   # exact Girl_Female_Ranger_Body center at z=1.146!
        "rx_waist": 0.122,    # sleek hourglass waist clearing real body (0.112) cleanly with 0 clipping!
        "ry_waist_f": 0.097,
        "ry_waist_b": 0.098,  # clears vanilla Girl_Female_Ranger_Body back (+0.084) by +14mm!
    },
    "man": {
        "z_bot": 0.430,
        "z_knee": 0.576,
        "z_split": 0.934,     # LONGER athletic legs (+4.6cm) + compact 23cm anatomical pelvis!
        "z_waist": 1.166,     # belt aligns cleanly with real anatomical waist on ManPlayer!
        "cx_thigh": 0.092,
        "rx_thigh": 0.084,
        "ry_thigh": 0.091,
        "cy_thigh": 0.030,
        "rx_pelvis": 0.174,
        "ry_pelvis_f": 0.091,
        "ry_pelvis_b": 0.124,
        "cy_pelvis": 0.025,
        "cy_waist": -0.002,   # exact Man_Male_Ranger_Body center at z=1.166!
        "rx_waist": 0.148,
        "ry_waist_f": 0.100,
        "ry_waist_b": 0.104,  # clears vanilla Man_Male_Ranger_Body back (+0.100) cleanly!
    },
}


# ---------------------------------------------------------------------------
# Materials (Charcoal Heavy Twill with AO Crevice Darkening, Integrated Dark
# Knee Leather, Warm Tasset Leather, Dark Pouch Leather, Aged Bronze)
# ---------------------------------------------------------------------------
def _make_bronze_mat(name="Warrior_AgedBronze"):
    mat = bpy.data.materials.get(name) or bpy.data.materials.new(name)
    mat.use_nodes = True
    nt = mat.node_tree
    nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputMaterial")
    bsdf = nt.nodes.new("ShaderNodeBsdfPrincipled")
    nt.links.new(bsdf.outputs["BSDF"], out.inputs["Surface"])

    tc = nt.nodes.new("ShaderNodeTexCoord")
    n = nt.nodes.new("ShaderNodeTexNoise")
    n.inputs["Scale"].default_value = 28.0
    n.inputs["Detail"].default_value = 6.0
    nt.links.new(tc.outputs["Object"], n.inputs["Vector"])

    ramp = nt.nodes.new("ShaderNodeValToRGB")
    ramp.color_ramp.elements[0].color = (0.14, 0.10, 0.055, 1.0)
    ramp.color_ramp.elements[1].color = (0.42, 0.31, 0.17, 1.0)
    nt.links.new(n.outputs["Fac"], ramp.inputs["Fac"])

    ao = nt.nodes.new("ShaderNodeAmbientOcclusion")
    ao.samples = 12
    ao.inputs["Distance"].default_value = 0.020
    mix = nt.nodes.new("ShaderNodeMix")
    mix.data_type = "RGBA"
    mix.blend_type = "MULTIPLY"
    mix.inputs["Factor"].default_value = 0.78
    nt.links.new(ramp.outputs["Color"], mix.inputs["A"])
    nt.links.new(ao.outputs["AO"], mix.inputs["B"])
    nt.links.new(mix.outputs["Result"], bsdf.inputs["Base Color"])

    bsdf.inputs["Metallic"].default_value = 0.80
    bsdf.inputs["Roughness"].default_value = 0.34
    return mat


def _build_trouser_seam_image(name="Warrior_TrouserSeams_1024", size=1024):
    """
    Generates a crisp 1024x1024 UV seam/stitch relief map for the unified trousers:
      - Lower half (v in [0.0, 0.58]): Leg UV space (`u = (theta mod 2pi) / 2pi`,
        where u=0/1 is front center, u=0.25 is outer side, u=0.5 is back center).
        Includes:
          * Deep recessed vertical seams + twin dashed parallel top-stitching at
            front (u=0/1, above knee), outer side (u=0.25), and back (u=0.50).
          * Curved double-stitched border around integrated dark-leather knee panel!
          * Horizontal back-knee stitched seam + twin stitch tracks (SS6!).
      - Upper half (v in [0.58, 1.0]): Pelvis UV space (`u = (theta + pi) / 2pi`,
        where u=0.5 is front center, u=0/1 is back center).
        Includes:
          * Central front fly seam + classic curved J-shaped fly top-stitching (`cierre`, SS4!).
          * Central rear seam running down the glutes (SS6!).
    Channel R = Height (0.5 neutral, <0.5 recessed seam/stitch, >0.5 raised seam lip)
    Channel G = Albedo crevice darkening (1.0 clean, 0.25 deep dark seam/stitch thread)
    """
    if name in bpy.data.images:
        bpy.data.images.remove(bpy.data.images[name])

    u = np.linspace(0.0, 1.0, size, dtype=np.float32)[None, :]   # (1, W)
    v = np.linspace(0.0, 1.0, size, dtype=np.float32)[:, None]   # (H, 1)

    height = np.full((size, size), 0.50, dtype=np.float32)
    darken = np.ones((size, size), dtype=np.float32)

    def _circ_dist(a, b):
        d = np.abs(a - b)
        return np.minimum(d, 1.0 - d)

    # --- LOWER HALF: LEGS (v in [0.0, 0.58]) ---
    # Knee panel region in leg UV: front center u within +-0.185 of 0/1, v in [v_k0, v_k1]
    du_front = _circ_dist(u, 0.0)
    u_kn = np.clip(du_front / 0.185, 0.0, 1.0)
    v_k0 = 0.120 - 0.012 * (1.0 - u_kn * u_kn)
    v_k1 = 0.345 + 0.015 * (1.0 - (u_kn ** 4)) - 0.016 * (u_kn * u_kn)
    in_leg = (v <= 0.58)
    in_knee = in_leg & (du_front <= 0.185) & (v >= v_k0) & (v <= v_k1)

    # Dashed stitch wave along vertical & horizontal directions
    dash_v = (np.sin(v * 2.0 * np.pi * 115.0) > -0.15).astype(np.float32)
    dash_u = (np.sin(u * 2.0 * np.pi * 140.0) > -0.15).astype(np.float32)

    # 1) Vertical twin-stitched seams: front (u=0.0, above knee), outer (u=0.25), back (u=0.50)
    for u_seam, skip_knee in ((0.0, True), (0.25, False), (0.50, False)):
        d = _circ_dist(u, u_seam)
        mask = in_leg & (~in_knee if skip_knee else True)
        # Main recessed seam channel
        ch = np.exp(-((d / 0.0042) ** 2)) * mask
        # Subtle raised seam lips
        lip = np.exp(-(((d - 0.0075) / 0.0030) ** 2)) * mask
        # Twin parallel dashed top-stitch tracks flanking the seam!
        st = np.exp(-(((d - 0.0135) / 0.0022) ** 2)) * dash_v * mask
        height += (-0.34 * ch + 0.09 * lip - 0.22 * st)
        darken *= (1.0 - 0.62 * ch - 0.48 * st)

    # 2) Curved double-stitched border around integrated dark-leather knee panel!
    d_kt = np.abs(v - v_k1)
    d_kb = np.abs(v - v_k0)
    d_ks = np.abs(du_front - 0.185)
    near_kn_u = in_leg & (du_front <= 0.198)
    near_kn_v = in_leg & (v >= v_k0 - 0.008) & (v <= v_k1 + 0.008)
    for dv_e in (d_kt, d_kb):
        ch = np.exp(-((dv_e / 0.0038) ** 2)) * near_kn_u
        st1 = np.exp(-(((dv_e - 0.0085) / 0.0020) ** 2)) * dash_u * near_kn_u
        st2 = np.exp(-(((dv_e - 0.0145) / 0.0020) ** 2)) * dash_u * near_kn_u
        height += (-0.36 * ch - 0.20 * st1 - 0.16 * st2)
        darken *= (1.0 - 0.68 * ch - 0.45 * st1 - 0.35 * st2)
    ch_s = np.exp(-((d_ks / 0.0040) ** 2)) * near_kn_v
    st_s = np.exp(-(((d_ks - 0.0090) / 0.0022) ** 2)) * dash_v * near_kn_v
    height += (-0.34 * ch_s - 0.20 * st_s)
    darken *= (1.0 - 0.64 * ch_s - 0.45 * st_s)
    # Slight raised leather body inside knee panel
    height += 0.08 * in_knee.astype(np.float32)

    # 3) Horizontal stitched seam across BACK of knee (SS6!)
    du_back = _circ_dist(u, 0.50)
    back_mask = in_leg & (du_back <= 0.28)
    d_bk_k = np.abs(v - 0.225)
    ch_bk = np.exp(-((d_bk_k / 0.0038) ** 2)) * back_mask
    st_bk = np.exp(-(((d_bk_k - 0.0090) / 0.0020) ** 2)) * dash_u * back_mask
    height += (-0.32 * ch_bk - 0.20 * st_bk)
    darken *= (1.0 - 0.58 * ch_bk - 0.42 * st_bk)

    # --- UPPER HALF: PELVIS (v in [0.58, 1.0]) ---
    in_pel = (v > 0.58)
    # 4) Front central fly seam (u=0.50) + J-shaped fly top-stitching (`bragueta / cierre`, SS4!)
    d_pf = np.abs(u - 0.50)
    ch_pf = np.exp(-((d_pf / 0.0035) ** 2)) * (in_pel & (v >= 0.60))
    height -= 0.32 * ch_pf
    darken *= (1.0 - 0.62 * ch_pf)

    # J-fly curve: runs vertically at u=0.538 from v=0.95 down to v=0.71, then hooks smoothly to u=0.50 at v=0.65!
    v_j_lo, v_j_bend, v_j_hi = 0.65, 0.72, 0.96
    u_j = np.where(
        v >= v_j_bend,
        0.538,
        0.50 + 0.038 * np.sqrt(np.clip(1.0 - ((v_j_bend - v) / (v_j_bend - v_j_lo)) ** 2, 0.0, 1.0)),
    )
    in_j = in_pel & (v >= v_j_lo) & (v <= v_j_hi)
    d_j = np.abs(u - u_j)
    # Twin parallel J-fly stitches!
    st_j1 = np.exp(-((d_j / 0.0024) ** 2)) * dash_v * in_j
    st_j2 = np.exp(-(((d_j - 0.0065) / 0.0020) ** 2)) * dash_v * in_j
    height -= (0.28 * st_j1 + 0.22 * st_j2)
    darken *= (1.0 - 0.58 * st_j1 - 0.45 * st_j2)

    # 5) Central rear pelvis seam at u=0.0/1.0 (SS6!)
    d_pb = _circ_dist(u, 0.0)
    ch_pb = np.exp(-((d_pb / 0.0040) ** 2)) * in_pel
    st_pb = np.exp(-(((d_pb - 0.0095) / 0.0022) ** 2)) * dash_v * in_pel
    height -= (0.34 * ch_pb + 0.18 * st_pb)
    darken *= (1.0 - 0.62 * ch_pb - 0.42 * st_pb)

    # Pack RGBA image: R=height, G=darken, B=height, A=1.0
    height = np.clip(height, 0.0, 1.0)
    darken = np.clip(darken, 0.15, 1.0)
    rgba = np.empty((size, size, 4), dtype=np.float32)
    rgba[:, :, 0] = height
    rgba[:, :, 1] = darken
    rgba[:, :, 2] = height
    rgba[:, :, 3] = 1.0

    import os
    out_png = os.path.join(os.path.dirname(os.path.abspath(__file__)), "warrior_trouser_seams_1024.png")
    img = bpy.data.images.new(name, width=size, height=size, alpha=False, float_buffer=False)
    img.pixels.foreach_set(rgba.ravel())
    img.filepath_raw = out_png
    img.file_format = "PNG"
    img.save()
    img.colorspace_settings.name = "Non-Color"
    img.reload()
    return img


def _make_twill_cloth_mat(name="Warrior_CharcoalCloth", seam_img=None, is_knee=False):
    """Heavy dark-slate woven twill (or integrated dark knee leather) driven by 1024px UV seam/stitch map!"""
    mat = bpy.data.materials.get(name) or bpy.data.materials.new(name)
    mat.use_nodes = True
    nt = mat.node_tree
    nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputMaterial")
    bsdf = nt.nodes.new("ShaderNodeBsdfPrincipled")
    nt.links.new(bsdf.outputs["BSDF"], out.inputs["Surface"])

    tc = nt.nodes.new("ShaderNodeTexCoord")
    n_macro = nt.nodes.new("ShaderNodeTexNoise")
    n_macro.inputs["Scale"].default_value = 18.0 if not is_knee else 26.0
    n_macro.inputs["Detail"].default_value = 6.0
    nt.links.new(tc.outputs["Object"], n_macro.inputs["Vector"])

    n_weave = nt.nodes.new("ShaderNodeTexNoise")
    n_weave.inputs["Scale"].default_value = 260.0 if not is_knee else 145.0
    n_weave.inputs["Detail"].default_value = 8.0
    n_weave.inputs["Roughness"].default_value = 0.65
    nt.links.new(tc.outputs["Object"], n_weave.inputs["Vector"])

    ramp = nt.nodes.new("ShaderNodeValToRGB")
    if not is_knee:
        ramp.color_ramp.elements[0].color = (0.024, 0.031, 0.038, 1.0)
        ramp.color_ramp.elements[1].color = (0.060, 0.072, 0.084, 1.0)
    else:
        ramp.color_ramp.elements[0].color = (0.010, 0.011, 0.014, 1.0)
        ramp.color_ramp.elements[1].color = (0.032, 0.035, 0.040, 1.0)
    nt.links.new(n_macro.outputs["Fac"], ramp.inputs["Fac"])

    # UV Seam & Stitch Map (R = crisp seam/stitch bump height, G = dark crevice/thread multiplier)
    tex_seam = nt.nodes.new("ShaderNodeTexImage")
    tex_seam.image = seam_img
    nt.links.new(tc.outputs["UV"], tex_seam.inputs["Vector"])
    sep = nt.nodes.new("ShaderNodeSeparateColor")
    nt.links.new(tex_seam.outputs["Color"], sep.inputs["Color"])

    # Multiply base color by seam darkening (G)
    mix_col = nt.nodes.new("ShaderNodeMix")
    mix_col.data_type = "RGBA"
    mix_col.blend_type = "MULTIPLY"
    mix_col.inputs["Factor"].default_value = 0.92
    nt.links.new(ramp.outputs["Color"], mix_col.inputs["A"])
    nt.links.new(sep.outputs["Green"], mix_col.inputs["B"])
    nt.links.new(mix_col.outputs["Result"], bsdf.inputs["Base Color"])

    bsdf.inputs["Roughness"].default_value = 0.80 if not is_knee else 0.44
    if "Sheen Weight" in bsdf.inputs and not is_knee:
        bsdf.inputs["Sheen Weight"].default_value = 0.25

    # Two-stage Bump: fine weave/grain -> crisp deep UV seam & stitch channels!
    bump_grain = nt.nodes.new("ShaderNodeBump")
    bump_grain.inputs["Strength"].default_value = 0.14 if not is_knee else 0.20
    bump_grain.inputs["Distance"].default_value = 0.0015
    nt.links.new(n_weave.outputs["Fac"], bump_grain.inputs["Height"])

    bump_seam = nt.nodes.new("ShaderNodeBump")
    bump_seam.inputs["Strength"].default_value = 1.0
    bump_seam.inputs["Distance"].default_value = 0.009
    nt.links.new(sep.outputs["Red"], bump_seam.inputs["Height"])
    nt.links.new(bump_grain.outputs["Normal"], bump_seam.inputs["Normal"])
    nt.links.new(bump_seam.outputs["Normal"], bsdf.inputs["Normal"])
    return mat


def get_warrior_pants_materials():
    seam_img = _build_trouser_seam_image("Warrior_TrouserSeams_1024", size=1024)
    return {
        "cloth": _make_twill_cloth_mat("Warrior_CharcoalCloth", seam_img=seam_img, is_knee=False),
        "knee_leather": _make_twill_cloth_mat("Warrior_KneeLeather", seam_img=seam_img, is_knee=True),
        "tasset_leather": _make_pbr_leather(
            "Warrior_TassetBrown", (0.068, 0.028, 0.012), (0.155, 0.068, 0.028),
            0.46, 0.65, grain_scale=95.0, bump_str=0.18,
        ),
        "tasset_trim": _make_pbr_leather(
            "Warrior_TassetTrim", (0.036, 0.016, 0.008), (0.088, 0.040, 0.018),
            0.42, 0.60, grain_scale=110.0, bump_str=0.20,
        ),
        "pouch_leather": _make_pbr_leather(
            "Warrior_PouchBrown", (0.044, 0.020, 0.009), (0.112, 0.050, 0.023),
            0.44, 0.62, grain_scale=120.0, bump_str=0.17,
        ),
        "bronze": _make_bronze_mat("Warrior_AgedBronze"),
    }


# ---------------------------------------------------------------------------
# Knee Patch Boundary Function (shared by geometry + material assignment!)
# ---------------------------------------------------------------------------
def _knee_bounds(theta, cfg):
    """
    Returns (z_low, z_high, in_theta_dist) for the integrated dark-leather knee panel
    on the front of each leg (`theta = 0` is front center).
    Matches SS4: curved arch at top & bottom, hugging front ~130 deg of knee.
    """
    # Wrap theta to [-pi, pi]
    th = ((theta + math.pi) % (2.0 * math.pi)) - math.pi
    th_lim = 1.18
    u = max(-1.0, min(1.0, th / th_lim))
    # Gentle arch: slightly higher at sides/center curve matching SS4
    arch_top = 0.009 * (1.0 - (u ** 4)) - 0.010 * (u ** 2)
    arch_bot = -0.007 * (1.0 - (u ** 2))
    z_lo = cfg["z_knee"] - 0.056 + arch_bot
    z_hi = cfg["z_knee"] + 0.082 + arch_top
    return z_lo, z_hi, abs(th) - th_lim


def _is_knee_panel(theta, z, cfg):
    z_lo, z_hi, d_th = _knee_bounds(theta, cfg)
    return (d_th < 0.0) and (z_lo <= z <= z_hi)


# ---------------------------------------------------------------------------
# Part 1: Unified 1-Piece High-Detail Trousers with Integrated Knee Panels,
#         Differentiated Girl/Man Anatomy, Deep Seams, J-Fly & True V-Crotch
# ---------------------------------------------------------------------------
def _leg_ring_point(theta, z, cfg, boot_cuff, side=1.0, rig_id="girl"):
    """
    Smooth anatomical leg tube from boot interior (z_bot) up to crotch bifurcation (z_split).
    theta = 0 is front (-Y), +pi/2 is outer side (+side*X), pi is back (+Y), -pi/2 is inner thigh.
    """
    t = max(0.0, min(1.0, (z - cfg["z_bot"]) / (cfg["z_split"] - cfg["z_bot"])))

    cx_bot = boot_cuff["cx"]
    cy_bot = boot_cuff["cy"]
    rx_bot = boot_cuff["rx_inner"] - 0.004
    ry_bot = boot_cuff["ry_inner"] - 0.004

    cx = side * (cx_bot * (1.0 - t) + cfg["cx_thigh"] * t)
    cy = cy_bot * (1.0 - t) + cfg["cy_thigh"] * t

    knee_t = math.exp(-(((z - cfg["z_knee"]) / 0.062) ** 2))
    c = math.cos(theta)
    s = math.sin(theta)

    # Differentiated anatomical thigh sculpting (Girl vs Man!)
    thigh_bell = math.sin(t * math.pi)
    upper_blend = max(0.0, (t - 0.62) / 0.38) ** 1.4  # seamless blend into lower glutes / front pelvis!
    if rig_id == "girl":
        # Curvier athletic female thigh: smooth upper-outer hip sweep (zero hip step!), tapered knee,
        # subtle sub-gluteal tuck right below the peach hemispheres!
        outer_curve = 0.008 * max(0.0, s) * (t ** 1.15)
        quad_curve = 0.006 * max(0.0, c) * thigh_bell
        # Subtle sub-gluteal transition (no deep -10mm notch under the glute!)
        sub_glute_tuck = -0.002 * math.exp(-(((t - 0.92) / 0.09) ** 2)) * max(0.0, -c)
        ham_curve = 0.009 * max(0.0, -c) * thigh_bell + sub_glute_tuck
        rx = rx_bot * (1.0 - t) + cfg["rx_thigh"] * t + 0.006 * thigh_bell + outer_curve
        ry = ry_bot * (1.0 - t) + cfg["ry_thigh"] * t + 0.006 * thigh_bell + quad_curve + ham_curve
    else:
        # Muscular male thigh (APPROVED — keep exact!)
        quad_bulge = 0.014 * math.exp(-(((theta - 0.35) / 0.62) ** 2)) * math.sin(max(0.0, (t - 0.15) / 0.85) * math.pi)
        outer_sweep = 0.011 * max(0.0, s) * math.sin(t * math.pi)
        ham_bulge = 0.009 * max(0.0, -c) * thigh_bell + 0.007 * max(0.0, -c) * upper_blend
        rx = rx_bot * (1.0 - t) + cfg["rx_thigh"] * t + 0.008 * thigh_bell + outer_sweep
        ry = ry_bot * (1.0 - t) + cfg["ry_thigh"] * t + 0.006 * thigh_bell + quad_bulge + ham_bulge

    # Pull inner thigh smoothly toward X=0 starting at mid-thigh -> crisp anatomical V-crotch!
    inner_w = max(0.0, -s)
    v_curve = (max(0.0, (t - 0.20) / 0.80)) ** 1.25
    v_pull = inner_w * v_curve * (0.036 if rig_id == "girl" else 0.032)
    x_raw = cx + side * (rx * s - v_pull)
    if side > 0:
        x_raw = max(0.009, x_raw)
    else:
        x_raw = min(-0.009, x_raw)

    # True anatomical V-crotch Z-curve: lowest at X=0 (crotch apex), rises diagonally to outer hip!
    x_norm = min(1.0, abs(x_raw) / max(0.05, cfg["rx_pelvis"]))
    if rig_id == "girl":
        z_v_shift = (t ** 1.8) * (-0.036 + 0.060 * (x_norm ** 0.78))
    else:
        z_v_shift = (t ** 2.0) * (-0.028 + 0.044 * (x_norm ** 0.85))

    # --- Sculpted Depth Details ---
    disp = 0.0
    z_lo, z_hi, d_th_k = _knee_bounds(theta, cfg)
    in_knee = (d_th_k < 0.0) and (z_lo <= z <= z_hi)
    if in_knee:
        d_top = abs(z - z_hi)
        d_bot = abs(z - z_lo)
        edge_clear = min(d_top / 0.009, d_bot / 0.009, (-d_th_k) / 0.09, 1.0)
        disp += 0.0022 * max(0.0, edge_clear)

    # Organic cloth tension folds (inner-thigh & back-knee creases)
    diag_thigh = math.sin((z * 68.0) + side * (theta * 2.2)) * (0.0016 * (t ** 1.2) * (0.4 + 0.6 * inner_w))
    back_knee_fold = math.sin(z * 110.0 + 0.8 * math.cos(theta * 2.0)) * (0.0022 * knee_t * max(0.0, -c))
    disp += diag_thigh + back_knee_fold

    rad_x = side * s
    rad_y = -c
    x_final = x_raw + rad_x * disp
    if side > 0:
        x_final = max(0.002, x_final)
    else:
        x_final = min(-0.002, x_final)
    y_final = cy - ry * c + rad_y * disp - 0.005 * knee_t * max(0.0, c)
    return Vector((x_final, y_final, z + z_v_shift))


def _pelvis_point(theta, z, cfg, extra_off=0.0, with_seams=False, rig_id="girl"):
    """
    Continuous 360-deg pelvis/hip surface for z in [z_split, z_waist] with
    differentiated Girl (sculpted round glutes + hip curve + crisp V-crotch)
    and Man (squarer athletic glutes + subtle anatomical front contour).
    theta = 0 is front (-Y), +pi/2 is right (+X), pi is back (+Y).
    """
    t = max(0.0, min(1.0, (z - cfg["z_split"]) / (cfg["z_waist"] - cfg["z_split"])))
    c = math.cos(theta)
    s = math.sin(theta)
    ath = abs(theta)  # 0 = front, pi/2 = side, pi = back

    hip_full = math.sin(t * math.pi)
    if rig_id == "girl":
        # Ergonomic hourglass S-curve: curvy hips around t=0.25..0.50, then cinches cleanly
        # into GirlPlayer's true narrow waist (without pinching the belt inward into the Body mesh!)
        t_cinch = t * t * (3.0 - 2.0 * t)
        hip_bell = math.exp(-(((t - 0.30) / 0.28) ** 2))
        waist_pinch = math.exp(-(((t - 0.88) / 0.22) ** 2)) if extra_off == 0.0 else 0.0
        rx = cfg["rx_pelvis"] * (1.0 - t_cinch) + cfg["rx_waist"] * t_cinch + 0.008 * hip_bell - 0.002 * waist_pinch
        ry_f = cfg["ry_pelvis_f"] * (1.0 - t_cinch) + cfg["ry_waist_f"] * t_cinch + 0.002 * hip_bell
        ry_b = cfg["ry_pelvis_b"] * (1.0 - t_cinch) + cfg["ry_waist_b"] * t_cinch + 0.006 * hip_bell - 0.003 * waist_pinch
        cy = cfg["cy_pelvis"] * (1.0 - t_cinch) + cfg["cy_waist"] * t_cinch
    else:
        # Masculine athletic pelvis: sleek ergonomic taper into real waist (zero barrel/botarga!)
        t_cinch = t * t * (3.0 - 2.0 * t)
        hip_dip = -0.006 * math.exp(-(((ath - 1.65) / 0.35) ** 2)) * math.exp(-(((t - 0.35) / 0.32) ** 2))
        rx = cfg["rx_pelvis"] * (1.0 - t_cinch) + cfg["rx_waist"] * t_cinch + 0.004 * hip_full + hip_dip
        ry_f = cfg["ry_pelvis_f"] * (1.0 - t_cinch) + cfg["ry_waist_f"] * t_cinch + 0.002 * hip_full
        ry_b = cfg["ry_pelvis_b"] * (1.0 - t_cinch) + cfg["ry_waist_b"] * t_cinch + 0.004 * hip_full
        cy = cfg["cy_pelvis"] * (1.0 - t_cinch) + cfg["cy_waist"] * t_cinch

    ry = ry_f if c >= 0.0 else ry_b

    # --- Anatomical Glutes & Front Pelvis Sculpting (only on cloth, extra_off == 0!) ---
    glute_lobe = 0.0
    cleft = 0.0
    front_sculpt = 0.0
    if extra_off == 0.0:
        if rig_id == "girl":
            # Keep base pelvis 100% clean & smooth (zero double-sculpting); anatomical teardrop glutes
            # & crisp V-crotch are sculpted cleanly post-smooth by `_sculpt_female_peach_and_v()`!
            glute_lobe = 0.0
            cleft = 0.0
            front_sculpt = 0.0
        else:
            # Squarer, firmer male glutes (APPROVED — keep exact!)
            gl_ang = math.exp(-(((ath - 2.52) / 0.48) ** 4))
            gl_z = math.exp(-(((t - 0.36) / 0.32) ** 2))
            glute_lobe = 0.014 * gl_ang * gl_z
            cleft = -0.010 * math.exp(-(((math.pi - ath) / 0.14) ** 2)) * math.sin(min(1.0, max(0.0, t) / 0.85) * math.pi)
            # Very subtle, natural anatomical front contour (`sutil bulto`) on ManPlayer
            bulge_ang = math.exp(-((ath / 0.30) ** 2))
            bulge_z = math.exp(-(((t - 0.12) / 0.18) ** 2))
            front_sculpt = 0.013 * bulge_ang * bulge_z

    seam_d = 0.0
    if with_seams:
        if c > 0.45:
            seam_d += 0.0012 * math.sin(z * 85.0 - ath * 4.0) * (1.0 - t)

    rad_y_extra = (front_sculpt if c >= 0.0 else (glute_lobe + cleft))
    x = (rx + extra_off + seam_d) * s
    y = cy - (ry + extra_off + rad_y_extra + seam_d) * c
    return Vector((x, y, z))


def build_unified_trousers(cfg, boot_cuff, mats, col, prefix, rig_id="girl"):
    """
    Builds ONE unified high-res seamless trousers mesh (legs + natural V-crotch +
    differentiated Girl/Man pelvis & thighs + INTEGRATED dark-leather knee panels +
    exact UV mapping for razor-sharp 1024px twin-stitched seams & J-fly +
    subtle SPRING_GLUTE weights on GirlPlayer!).
    """
    bm = bmesh.new()
    uv_layer = bm.loops.layers.uv.new("UVMap")
    n_leg_u = 48     # divisible by 4 -> exact edge loops at front/side/back & knee boundary!
    n_leg_z = 36
    n_pel_z = 22

    iz_k0 = 7
    iz_k1 = 21
    n_kn_half = 9    # 9/48 = 0.1875 (matches du_front <= 0.185 in seam map!)

    # 1) Build both legs from z_bot up to z_split with conforming curved knee-panel Z rings!
    leg_rings = {-1.0: [], 1.0: []}
    leg_uvs = {-1.0: [], 1.0: []}
    z_span = cfg["z_split"] - cfg["z_bot"]
    for side in (-1.0, 1.0):
        for iz in range(n_leg_z):
            ring = []
            ring_uv = []
            for iu in range(n_leg_u):
                u_norm = iu / n_leg_u
                th = u_norm * 2.0 * math.pi
                du_f = min(u_norm, 1.0 - u_norm)
                u_kn = min(1.0, du_f / (n_kn_half / n_leg_u))
                v_k0_u = 0.120 - 0.012 * (1.0 - u_kn * u_kn)
                v_k1_u = 0.345 + 0.015 * (1.0 - (u_kn ** 4)) - 0.016 * (u_kn * u_kn)
                if iz <= iz_k0:
                    v_uv = (iz / iz_k0) * v_k0_u
                elif iz <= iz_k1:
                    v_uv = v_k0_u + ((iz - iz_k0) / (iz_k1 - iz_k0)) * (v_k1_u - v_k0_u)
                else:
                    v_uv = v_k1_u + ((iz - iz_k1) / (n_leg_z - 1 - iz_k1)) * (0.58 - v_k1_u)
                tz = v_uv / 0.58
                z = cfg["z_bot"] + tz * z_span
                ring.append(bm.verts.new(_leg_ring_point(th, z, cfg, boot_cuff, side, rig_id=rig_id)))
                ring_uv.append((u_norm, v_uv))
            leg_rings[side].append(ring)
            leg_uvs[side].append(ring_uv)

        for iz in range(n_leg_z - 1):
            for iu in range(n_leg_u):
                iu2 = (iu + 1) % n_leg_u
                v00, v10 = leg_rings[side][iz][iu], leg_rings[side][iz][iu2]
                v11, v01 = leg_rings[side][iz + 1][iu2], leg_rings[side][iz + 1][iu]
                uv00 = leg_uvs[side][iz][iu]
                uv10 = (1.0 if iu2 == 0 else leg_uvs[side][iz][iu2][0], leg_uvs[side][iz][iu2][1])
                uv11 = (1.0 if iu2 == 0 else leg_uvs[side][iz + 1][iu2][0], leg_uvs[side][iz + 1][iu2][1])
                uv01 = leg_uvs[side][iz + 1][iu]

                if side > 0:
                    f = bm.faces.new((v00, v10, v11, v01))
                    f_uvs = (uv00, uv10, uv11, uv01)
                else:
                    f = bm.faces.new((v10, v00, v01, v11))
                    f_uvs = (uv10, uv00, uv01, uv11)

                for lp, uvc in zip(f.loops, f_uvs):
                    lp[uv_layer].uv = uvc

                in_k_u = (iu < n_kn_half) or (iu >= n_leg_u - n_kn_half)
                f.material_index = 1 if (in_k_u and (iz_k0 <= iz < iz_k1)) else 0

    # 2) Weld the crotch bridge as an AAA 4-column anatomical Pelvic Saddle / U-Gusset!
    #    (Eliminates the hanging 2.1cm vertical keel AND the 4.6cm giant front/back diamond tris!)
    half = n_leg_u // 2
    r_top = leg_rings[1.0][-1]
    l_top = leg_rings[-1.0][-1]

    p_pel_front = _pelvis_point(0.0, cfg["z_split"], cfg, rig_id=rig_id)
    p_pel_back = _pelvis_point(math.pi, cfg["z_split"], cfg, rig_id=rig_id)

    r_gus, crotch_mid, l_gus = [], [], []
    for k in range(half + 1):
        ir = (n_leg_u - k) % n_leg_u
        s_arch = math.sin((k / half) * math.pi)
        # Gentle U-saddle concavity (3mm at thigh rims, 2.5mm at center -> ZERO hanging keel!)
        r_top[ir].co.z -= 0.003 * s_arch
        l_top[ir].co.z -= 0.003 * s_arch
        p_mid = (r_top[ir].co + l_top[ir].co) * 0.5
        p_mid.x = 0.0
        p_mid.z -= 0.0025 * s_arch
        if k == 0:
            p_mid.y = p_pel_front.y
        elif k == half:
            p_mid.y = p_pel_back.y
        p_rg = r_top[ir].co.lerp(p_mid, 0.5)
        p_lg = l_top[ir].co.lerp(p_mid, 0.5)
        p_rg.z -= 0.0010 * s_arch
        p_lg.z -= 0.0010 * s_arch
        r_gus.append(bm.verts.new(p_rg))
        crotch_mid.append(bm.verts.new(p_mid))
        l_gus.append(bm.verts.new(p_lg))

    for k in range(half):
        ir0 = (n_leg_u - k) % n_leg_u
        ir1 = (n_leg_u - (k + 1)) % n_leg_u
        quads_c = (
            bm.faces.new((r_top[ir0], r_top[ir1], r_gus[k + 1], r_gus[k])),
            bm.faces.new((r_gus[k], r_gus[k + 1], crotch_mid[k + 1], crotch_mid[k])),
            bm.faces.new((crotch_mid[k], crotch_mid[k + 1], l_gus[k + 1], l_gus[k])),
            bm.faces.new((l_gus[k], l_gus[k + 1], l_top[ir1], l_top[ir0])),
        )
        for f_c in quads_c:
            f_c.material_index = 0
            for lp in f_c.loops:
                lp[uv_layer].uv = (0.75, 0.56)

    # 3) Extract continuous 360-deg perimeter loop around both legs + 4-column saddle at z_split
    perim_z0 = []
    for iu in range(0, half + 1):
        perim_z0.append(r_top[iu])
    perim_z0.append(r_gus[half])
    perim_z0.append(crotch_mid[half])
    perim_z0.append(l_gus[half])
    for iu in range(half, -1, -1):
        perim_z0.append(l_top[iu])
    perim_z0.append(l_gus[0])
    perim_z0.append(crotch_mid[0])
    perim_z0.append(r_gus[0])
    n_per = len(perim_z0)

    perim_thetas = [math.atan2(v.co.x, -(v.co.y - cfg["cy_pelvis"])) for v in perim_z0]

    # 4) Extrude continuous pelvis rings preserving the anatomical V-crotch & gluteal arch!
    pel_rings = [perim_z0]
    pel_v = [0.58]
    blend_ramp = 0.34
    for iz in range(1, n_pel_z):
        tp = iz / (n_pel_z - 1)
        blend = min(1.0, tp / blend_ramp)
        blend = blend * blend * (3.0 - 2.0 * blend)
        ring = []
        for k in range(n_per):
            z_k0 = perim_z0[k].co.z
            z_k = z_k0 * (1.0 - tp) + cfg["z_waist"] * tp
            p_base = perim_z0[k].co.copy()
            p_base.z = z_k
            p_pel = _pelvis_point(perim_thetas[k], z_k, cfg, with_seams=True, rig_id=rig_id)
            ring.append(bm.verts.new(p_base.lerp(p_pel, blend)))
        pel_rings.append(ring)
        pel_v.append(0.58 + 0.42 * tp)

    # 4b) Tapered high-waist tuck collar (+4.4cm above z_waist) + closed top cap:
    #     Seals the belt-to-torso transition 100% (ZERO hollow ring looking down inside the belt,
    #     ZERO daylight gap between Body shirt and pants on front/sides/back, even during bending!)
    is_girl = (rig_id == "girl")
    tuck_rx = 0.098 if is_girl else 0.126
    tuck_ryf = 0.080 if is_girl else 0.084
    tuck_ryb = 0.068 if is_girl else 0.084
    tuck_cy = cfg["cy_waist"]
    tuck_steps = [
        (0.008, 0.35),
        (0.018, 0.72),
        (0.030, 0.94),
        (0.044, 1.00),
    ]
    for dz_t, s_t in tuck_steps:
        ring = []
        z_t = cfg["z_waist"] + dz_t
        for k in range(n_per):
            th = perim_thetas[k]
            p_w = _pelvis_point(th, cfg["z_waist"], cfg, with_seams=False, rig_id=rig_id)
            c_th, s_th = math.cos(th), math.sin(th)
            ry_in = tuck_ryf if c_th >= 0.0 else tuck_ryb
            p_in = Vector((tuck_rx * s_th, tuck_cy - ry_in * c_th, z_t))
            p_w_z = Vector((p_w.x, p_w.y, z_t))
            ring.append(bm.verts.new(p_w_z.lerp(p_in, s_t)))
        pel_rings.append(ring)
        pel_v.append(0.995)

    for iz in range(len(pel_rings) - 1):
        v0, v1 = pel_v[iz], pel_v[iz + 1]
        for k in range(n_per):
            k2 = (k + 1) % n_per
            f = bm.faces.new((pel_rings[iz][k], pel_rings[iz][k2], pel_rings[iz + 1][k2], pel_rings[iz + 1][k]))
            f.material_index = 0
            u0 = (perim_thetas[k] + math.pi) / (2.0 * math.pi)
            u1 = (perim_thetas[k2] + math.pi) / (2.0 * math.pi)
            if abs(u1 - u0) > 0.5:
                if u0 > 0.5:
                    u1 += 1.0
                else:
                    u0 += 1.0
            for lp, uvc in zip(f.loops, ((u0, v0), (u1, v0), (u1, v1), (u0, v1))):
                lp[uv_layer].uv = uvc

    # Closed top cap at z_waist + 0.044 (manifold & zero hollow interior!)
    v_cap_center = bm.verts.new(Vector((0.0, tuck_cy, cfg["z_waist"] + 0.044)))
    top_ring = pel_rings[-1]
    for k in range(n_per):
        k2 = (k + 1) % n_per
        fc = bm.faces.new((top_ring[k], top_ring[k2], v_cap_center))
        fc.material_index = 0
        for lp in fc.loops:
            lp[uv_layer].uv = (0.75, 0.995)

    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    ob_pants = _make_obj(f"{prefix}_Cloth", bm, mats["cloth"], col)
    ob_pants.data.materials.append(mats["knee_leather"])

    # Smooth gently around the crotch-pelvis transition (clean legs, zero UV distortion!)
    vg_crotch = ob_pants.vertex_groups.new(name="_tmp_crotch_smooth")
    for vi, v in enumerate(ob_pants.data.vertices):
        dz = abs(v.co.z - cfg["z_split"])
        w_sm = 0.0
        if dz < 0.055:
            w_sm = max(w_sm, (1.0 - dz / 0.055) * 0.80)
        if w_sm > 0.01:
            vg_crotch.add([vi], w_sm, "REPLACE")
    mod_sm = ob_pants.modifiers.new("Smooth", "SMOOTH")
    mod_sm.factor = 0.48
    mod_sm.iterations = 5
    mod_sm.vertex_group = "_tmp_crotch_smooth"
    deps = bpy.context.evaluated_depsgraph_get()
    new_m = bpy.data.meshes.new_from_object(ob_pants.evaluated_get(deps))
    ob_pants.modifiers.clear()
    old_m = ob_pants.data
    ob_pants.data = new_m
    bpy.data.meshes.remove(old_m)
    if "_tmp_crotch_smooth" in ob_pants.vertex_groups:
        ob_pants.vertex_groups.remove(ob_pants.vertex_groups["_tmp_crotch_smooth"])
    _set_smooth(ob_pants, 44.0)

    # Clean, distortion-free peach/heart glutes & crisp front V-crotch + SPRING_GLUTE on GirlPlayer!
    if rig_id == "girl":
        _sculpt_female_peach_and_v(ob_pants, cfg)
        vg_g = ob_pants.vertex_groups.new(name="SPRING_GLUTE")
        z_g0 = cfg["z_split"]
        z_span_p = cfg["z_waist"] - z_g0
        for vi, v in enumerate(ob_pants.data.vertices):
            if v.co.y > cfg["cy_pelvis"] + 0.04 and z_g0 - 0.01 <= v.co.z <= cfg["z_waist"] - 0.04:
                tp = (v.co.z - z_g0) / z_span_p
                ath = abs(math.atan2(v.co.x, -(v.co.y - cfg["cy_pelvis"])))
                w_ang = math.exp(-(((ath - 2.60) / 0.36) ** 2))
                w_z = math.exp(-(((tp - 0.30) / 0.24) ** 2))
                w = 0.35 * w_ang * w_z
                if w > 0.03:
                    vg_g.add([vi], w, "REPLACE")

    return [ob_pants]


def _sculpt_female_peach_and_v(ob_pants, cfg):
    """
    Sculpts clean, full, round heart/peach glutes (twin smooth hemispheres with a deep
    continuous central cleft + infragluteal fold) and a crisp diagonal front V-crotch
    DIRECTLY on the clean v8b trousers topology (ZERO Shrinkwrap, ZERO UV distortion,
    keeping the clean legs, straight twin seams, and curved knee panels 100% intact!).
    """
    z_split = cfg["z_split"]      # 0.778
    z_waist = cfg["z_waist"]      # 1.035
    cy = cfg["cy_pelvis"]         # 0.030

    bm = bmesh.new()
    bm.from_mesh(ob_pants.data)

    # CRITICAL FIX: In the base pelvis loop, the span from each leg's back/front center (x=±0.15)
    # to the midline (x=0) was a SINGLE 15cm wide quad! Subdivide those wide horizontal edges
    # (cuts=7 -> 8 smooth columns per cheek & per front V-side) while preserving UVs 100% cleanly!
    wide_edges = [
        e for e in bm.edges
        if e.verts[0].co.z >= (z_split - 0.055)
        and e.verts[1].co.z >= (z_split - 0.055)
        and abs(e.verts[0].co.z - e.verts[1].co.z) < 0.035
        and abs(e.verts[0].co.x - e.verts[1].co.x) > 0.026
    ]
    if wide_edges:
        bmesh.ops.subdivide_edges(bm, edges=wide_edges, cuts=7, use_grid_fill=True)
        # Re-project the newly inserted horizontal vertices smoothly onto the elliptical pelvis contour
        # so the base glute/front surface starts perfectly round before sculpting the peach lobes!
        for v in bm.verts:
            if v.co.z >= z_split - 0.015 and abs(v.co.x) < 0.165:
                t_z = max(0.0, min(1.0, (v.co.z - z_split) / max(0.01, z_waist - z_split)))
                t_c = t_z * t_z * (3.0 - 2.0 * t_z)
                hip_bell = math.exp(-(((t_z - 0.30) / 0.28) ** 2))
                waist_pinch = math.exp(-(((t_z - 0.88) / 0.22) ** 2))
                rx_e = cfg["rx_pelvis"] * (1.0 - t_c) + cfg["rx_waist"] * t_c + 0.012 * hip_bell - 0.003 * waist_pinch
                ry_f = cfg["ry_pelvis_f"] * (1.0 - t_c) + cfg["ry_waist_f"] * t_c + 0.002 * hip_bell
                ry_b = cfg["ry_pelvis_b"] * (1.0 - t_c) + cfg["ry_waist_b"] * t_c + 0.008 * hip_bell - 0.005 * waist_pinch
                cy_e = cfg["cy_pelvis"] * (1.0 - t_c) + cfg["cy_waist"] * t_c
                nx = max(-0.98, min(0.98, v.co.x / max(0.05, rx_e)))
                ny = math.sqrt(max(0.0, 1.0 - nx * nx))
                w_x = max(0.0, min(1.0, (0.165 - abs(v.co.x)) / 0.035))
                w_x = w_x * w_x * (3.0 - 2.0 * w_x)
                w_z = min(1.0, (v.co.z - (z_split - 0.015)) / 0.045)
                w_blend = w_x * w_z
                if v.co.y > cy_e:
                    y_ell = cy_e + ry_b * ny
                    v.co.y = v.co.y * (1.0 - w_blend) + y_ell * w_blend
                else:
                    y_ell = cy_e - ry_f * ny
                    v.co.y = v.co.y * (1.0 - w_blend) + y_ell * w_blend

    # AAA ANATOMICAL FULL-DOME TEARDROP GLUTES + FABRIC BRIDGING (NieR / Genshin / Stellar Blade standard):
    # Full, round gluteal dome profile (smooth C2 cap, NOT a pointy Gaussian peak!), integrated cleanly
    # into the upper hamstring with natural fabric bridging (-13mm cleft) and subtle oblique infragluteal fold.
    gx = 0.066
    gz = z_split + 0.048          # apex 2cm above thigh pivot (0.944) -> minimal lever arm at 90° flex!
    rx_s = 0.098
    rz_s_up = 0.122
    rz_s_dn = 0.082

    for v in bm.verts:
        x, y, z = v.co.x, v.co.y, v.co.z
        ax = abs(x)
        t_z = max(0.0, min(1.0, (z - z_split) / max(0.01, z_waist - z_split)))
        cy_loc = cfg["cy_pelvis"] * (1.0 - t_z) + cfg["cy_waist"] * t_z

        # --- BACK: Full round anatomical gluteal dome + tailored trouser fabric bridging ---
        if y > cy_loc - 0.020 and (z_split - 0.075) <= z <= (z_waist + 0.005):
            back_w = max(0.0, min(1.0, (y - (cy_loc - 0.020)) / 0.070))
            back_w = back_w * back_w * (3.0 - 2.0 * back_w)
            waist_w = max(0.0, min(1.0, (z_waist - 0.010 - z) / 0.100))
            waist_w = waist_w * waist_w * (3.0 - 2.0 * waist_w)

            rz_eff = rz_s_up if z >= gz else rz_s_dn
            dz = (z - gz) / rz_eff
            # Anatomical sweep: lower glute merges outward-downward into the upper hamstring
            x_shift = gx + 0.010 * max(0.0, -dz)
            dL2 = ((x + x_shift) / rx_s) ** 2 + dz * dz
            dR2 = ((x - x_shift) / rx_s) ** 2 + dz * dz
            # Full round spherical-dome cap (eliminates pointy Gaussian profile!) + smooth outer tail
            cL = (max(0.0, 1.0 - dL2) ** 0.72) if dL2 < 1.0 else 0.0
            cR = (max(0.0, 1.0 - dR2) ** 0.72) if dR2 < 1.0 else 0.0
            gL = max(cL, 0.30 * math.exp(-dL2 * 1.45))
            gR = max(cR, 0.30 * math.exp(-dR2 * 1.45))
            # C2 smooth union for full medial volume without hard center ridge
            teardrop = min(1.0, gL + gR - 0.58 * gL * gR)

            # Sleek hourglass hip fullness on outer hips
            hip_w = math.exp(-(((ax - 0.142) / 0.064) ** 2)) * math.exp(-(((z - (z_split + 0.062)) / 0.105) ** 2))

            # Defined yet natural trouser fabric bridging across central seam (-13mm, sigma=0.024)
            cleft_x = math.exp(-((ax / 0.024) ** 2))
            cleft_z = math.exp(-(((z - (z_split + 0.056)) / 0.080) ** 2))
            cleft_d = -0.013 * cleft_x * cleft_z

            # Subtle oblique infragluteal fold (medial-central only, fades out laterally into hamstring!)
            fold_z = z_split - 0.008 + 0.018 * min(1.0, (ax / 0.110) ** 1.6)
            fold_x = math.exp(-(((ax - 0.058) / 0.044) ** 2)) * (1.0 - 0.72 * math.exp(-((ax / 0.020) ** 2)))
            fold_d = -0.005 * fold_x * math.exp(-(((z - fold_z) / 0.018) ** 2))

            dy_back = (0.038 * teardrop + cleft_d + fold_d) * back_w * waist_w
            x_sign = math.tanh(x / 0.025)
            dx_hip = (0.007 * hip_w + 0.005 * teardrop) * back_w * waist_w * x_sign

            v.co.y += dy_back
            v.co.x += dx_hip
            if ax < 0.0015:
                v.co.x = 0.0

        # --- FRONT: Crisp, clean female inguinal V-crotch (zero hanging tab, zero UV stretch!) ---
        elif y < cy_loc and (z_split - 0.035) <= z <= (z_waist - 0.045):
            front_w = max(0.0, min(1.0, (cy_loc - y) / 0.055))
            front_w = front_w * front_w * (3.0 - 2.0 * front_w)

            # Diagonal inguinal V-line from (ax=0.022, z=z_split-0.005) up-out to hip bones!
            tz_v = (z - (z_split - 0.005)) / 0.110
            if -0.15 <= tz_v <= 1.15:
                x_v = 0.022 + 0.125 * max(0.0, tz_v)
                d_line = abs(ax - x_v)
                v_env = math.sin(max(0.0, min(1.0, (tz_v + 0.10) / 1.20)) * math.pi)
                # Subtle inward crease along the V-line (+Y = inward on front since front is -Y)
                v_crease = 0.013 * math.exp(-((d_line / 0.022) ** 2)) * v_env * front_w
                # Gentle smooth fullness in the inner V-triangle (mons pubis) so it reads natural & sleek
                in_v = max(0.0, 1.0 - (ax / max(0.024, x_v)) ** 2) if ax < x_v else 0.0
                v_pubis = -0.005 * in_v * math.exp(-(((tz_v - 0.32) / 0.30) ** 2)) * front_w
                v.co.y += (v_crease + v_pubis)

    bm.to_mesh(ob_pants.data)
    bm.free()
    ob_pants.data.update()

    # 1 light polish pass ONLY on the outer sculpted zone (protecting the central cleft so it stays crisp & deep!)
    vg_p = ob_pants.vertex_groups.new(name="_tmp_peach_polish")
    for vi, v in enumerate(ob_pants.data.vertices):
        if (z_split - 0.06) <= v.co.z <= (z_waist - 0.015):
            # Keep the rear central cleft crisp (low smooth weight near x=0 on the back)
            if v.co.y > cy and abs(v.co.x) < 0.040:
                wp = 0.10 + 0.50 * (abs(v.co.x) / 0.040)
            else:
                wp = 0.60
            vg_p.add([vi], wp, "REPLACE")
    mod_s = ob_pants.modifiers.new("PeachPolish", "SMOOTH")
    mod_s.factor = 0.24
    mod_s.iterations = 1
    mod_s.vertex_group = "_tmp_peach_polish"
    deps = bpy.context.evaluated_depsgraph_get()
    new_m = bpy.data.meshes.new_from_object(ob_pants.evaluated_get(deps))
    ob_pants.modifiers.clear()
    old_m = ob_pants.data
    ob_pants.data = new_m
    bpy.data.meshes.remove(old_m)
    if "_tmp_peach_polish" in ob_pants.vertex_groups:
        ob_pants.vertex_groups.remove(ob_pants.vertex_groups["_tmp_peach_polish"])
    _set_smooth(ob_pants, 44.0)
    print(f"[WarriorPants] Sculpted clean peach glutes & V-crotch on {ob_pants.name} (0 UV distortion!)")


FEMALE_BASEMESH_BLEND = "/home/ultimaibrahim/.gemini/antigravity/brain/097a4821-96e2-4128-a66e-46e06dac470d/scratch/basemeshes/human_base_meshes_bundle.blend"


def _conform_to_female_basemesh(ob_pants, cfg):
    """
    Conforms GirlPlayer's trousers (mid-thighs, V-crotch, sculpted heart/peach glutes,
    hips & waist) 1:1 onto Blender Studio's official CC0 `GEO-body_female_realistic`
    via weighted Shrinkwrap, while keeping the lower calves cleanly tucked inside WarriorBoots!
    """
    import os
    if not os.path.exists(FEMALE_BASEMESH_BLEND):
        print("[WarriorPants] Warning: CC0 female basemesh not found, skipping Shrinkwrap.")
        return

    with bpy.data.libraries.load(FEMALE_BASEMESH_BLEND, link=False) as (data_from, data_to):
        data_to.objects = ["GEO-body_female_realistic"]
    ref = data_to.objects[0]
    if ref is None:
        return
    bpy.context.scene.collection.objects.link(ref)
    # CRITICAL: Reset bundle grid transform (GEO-body_female_realistic sits at x=-1.353 in the bundle!)
    ref.parent = None
    ref.matrix_world = Matrix.Identity(4)

    # Strip arms/upper torso/feet so Shrinkwrap ONLY targets lower body (thighs + pelvis + glutes)!
    bm_r = bmesh.new()
    bm_r.from_mesh(ref.data)
    del_verts = [v for v in bm_r.verts if (abs(v.co.x) > 0.215 or v.co.z < 0.36 or v.co.z > 1.10)]
    if del_verts:
        bmesh.ops.delete(bm_r, geom=del_verts, context='VERTS')
    # Align 1:1 to GirlPlayer's crotch, pelvis Y-center (cy=0.030) & hip width!
    # Lift the tiny under-crotch perineal tab cleanly into a crisp fabric V-arch,
    # keep thighs smoothly tapered into the knee, and accentuate heart/peach glute fullness (+Y).
    for v in bm_r.verts:
        # Smoothly lift any hanging center-crotch tab so cloth forms a crisp V between the thighs
        if abs(v.co.x) < 0.042 and 0.72 <= v.co.z <= 0.785:
            t_mid = math.exp(-((v.co.x / 0.028) ** 2))
            v.co.z = max(v.co.z, 0.756 + 0.018 * t_mid)
        v.co.x *= 1.035
        if v.co.y > 0.015 and 0.71 <= v.co.z <= 0.96:
            # Sculpted peach lift & round cheek fullness while preserving the deep central cleft
            tz = math.exp(-(((v.co.z - 0.825) / 0.088) ** 2))
            tx = math.exp(-(((abs(v.co.x) - 0.084) / 0.068) ** 2))
            v.co.y = (v.co.y * 1.18) + 0.028 + (0.019 * tz * tx)
        else:
            v.co.y = (v.co.y * 1.15) + 0.026
        v.co.z = v.co.z + 0.026
    bm_r.to_mesh(ref.data)
    bm_r.free()
    ref.data.update()

    # Subdivide reference once for buttery smooth projection of gluteal cleft & inguinal V!
    mod_rs = ref.modifiers.new("Sub", "SUBSURF")
    mod_rs.levels = 1
    mod_rs.render_levels = 1

    # Weight ramp:
    # - Bottom: 0.0 at knee top (0.585) -> 1.0 at mid-upper thigh (0.745) (smooth thigh flow, razor-clean knee border!)
    # - Top: 1.0 at upper hip (0.945) -> 0.0 at waistband (1.005) (keeps fabric cleanly tucked BEHIND belt buckle!)
    vg_sw = ob_pants.vertex_groups.new(name="_tmp_basemesh_sw")
    vg_cr = ob_pants.vertex_groups.new(name="_tmp_crotch_smooth")
    for vi, v in enumerate(ob_pants.data.vertices):
        w_bot = max(0.0, min(1.0, (v.co.z - 0.585) / (0.745 - 0.585)))
        w_bot = w_bot * w_bot * (3.0 - 2.0 * w_bot)
        w_top = max(0.0, min(1.0, (1.005 - v.co.z) / (1.005 - 0.945)))
        w_top = w_top * w_top * (3.0 - 2.0 * w_top)
        w = w_bot * w_top
        if w > 0.001:
            vg_sw.add([vi], w, "REPLACE")
        # Extra gentle smoothing right on the crotch seam to prevent any bridge pinch/tab
        if abs(v.co.x) < 0.055 and 0.72 <= v.co.z <= 0.84:
            wc = math.exp(-((v.co.x / 0.036) ** 2)) * math.exp(-(((v.co.z - 0.782) / 0.045) ** 2))
            if wc > 0.02:
                vg_cr.add([vi], wc, "REPLACE")

    # Add 1-level Subsurf on cloth BEFORE Shrinkwrap so it captures the crisp V-crotch & peach glutes!
    mod_sub = ob_pants.modifiers.new("Sub", "SUBSURF")
    mod_sub.levels = 1
    mod_sub.render_levels = 1
    mod_sub.boundary_smooth = 'ALL'

    mod_sw = ob_pants.modifiers.new("BasemeshShrinkwrap", "SHRINKWRAP")
    mod_sw.target = ref
    mod_sw.wrap_method = 'NEAREST_SURFACEPOINT'
    mod_sw.wrap_mode = 'ON_SURFACE'
    mod_sw.offset = 0.0065
    mod_sw.vertex_group = "_tmp_basemesh_sw"

    mod_sm = ob_pants.modifiers.new("PostSmooth", "SMOOTH")
    mod_sm.factor = 0.36
    mod_sm.iterations = 3
    mod_sm.vertex_group = "_tmp_basemesh_sw"

    mod_sm_cr = ob_pants.modifiers.new("CrotchSmooth", "SMOOTH")
    mod_sm_cr.factor = 0.50
    mod_sm_cr.iterations = 3
    mod_sm_cr.vertex_group = "_tmp_crotch_smooth"

    deps = bpy.context.evaluated_depsgraph_get()
    new_m = bpy.data.meshes.new_from_object(ob_pants.evaluated_get(deps))
    ob_pants.modifiers.clear()
    old_m = ob_pants.data
    ob_pants.data = new_m
    bpy.data.meshes.remove(old_m)
    for tmp_vg in ("_tmp_basemesh_sw", "_tmp_crotch_smooth"):
        if tmp_vg in ob_pants.vertex_groups:
            ob_pants.vertex_groups.remove(ob_pants.vertex_groups[tmp_vg])
    _set_smooth(ob_pants, 44.0)

    # Clean up temporary reference mesh
    ref_mesh = ref.data
    bpy.data.objects.remove(ref, do_unlink=True)
    if ref_mesh.users == 0:
        bpy.data.meshes.remove(ref_mesh)
    print(f"[WarriorPants] Conformed {ob_pants.name} to Blender Studio CC0 Realistic Female basemesh!")


# ---------------------------------------------------------------------------
# Super-ellipsoid Helper for Pillowy Rounded Leather Pouches
# ---------------------------------------------------------------------------
def _add_superellipsoid(bm, center, rot_m, rx, ry, rz, e1=0.38, e2=0.38, nu=16, nv=10):
    def _spow(val, p):
        return math.copysign(abs(val) ** p, val)

    rings = []
    v_bot = bm.verts.new(center + (rot_m @ Vector((0.0, 0.0, -rz))))
    v_top = bm.verts.new(center + (rot_m @ Vector((0.0, 0.0, rz))))

    for iv in range(1, nv):
        phi = -0.5 * math.pi + (iv / nv) * math.pi
        cp, sp = math.cos(phi), math.sin(phi)
        z = rz * _spow(sp, e1)
        rcp = _spow(cp, e1)
        ring = []
        for iu in range(nu):
            th = (iu / nu) * 2.0 * math.pi
            x = rx * rcp * _spow(math.cos(th), e2)
            y = ry * rcp * _spow(math.sin(th), e2)
            ring.append(bm.verts.new(center + (rot_m @ Vector((x, y, z)))))
        rings.append(ring)

    for iu in range(nu):
        iu2 = (iu + 1) % nu
        bm.faces.new((v_bot, rings[0][iu2], rings[0][iu]))
    for ir in range(len(rings) - 1):
        for iu in range(nu):
            iu2 = (iu + 1) % nu
            bm.faces.new((rings[ir][iu], rings[ir][iu2], rings[ir + 1][iu2], rings[ir + 1][iu]))
    for iu in range(nu):
        iu2 = (iu + 1) % nu
        bm.faces.new((rings[-1][iu], rings[-1][iu2], v_top))


# ---------------------------------------------------------------------------
# Part 2: Rigid Pouch Belt + Exact 1:1 Open C-Buckle + Leather Strap Tongue
#         + Vertical Bronze Keeper Bar + 15 Pillowy Pouches (`RIGID_BONE:pelvis`)
# ---------------------------------------------------------------------------
def build_pouch_belt(cfg, mats, col, prefix, rig_id="girl"):
    bm_band = bmesh.new()
    bm_pouch = bmesh.new()
    bm_bronze = bmesh.new()

    is_girl = (rig_id == "girl")
    z_b0 = cfg["z_waist"] - (0.054 if is_girl else 0.060)
    z_b1 = cfg["z_waist"] - 0.002
    z_mid = (z_b0 + z_b1) * 0.5
    # Form-fitting ergonomic offset: hugs the trousers & real waist curves directly (zero botarga!)
    belt_off = 0.0045 if is_girl else 0.0055
    s_bk = 0.84 if is_girl else 0.92

    # 1) Main Leather Belt Band (sleek beveled closed 360-deg ring hugging real waist curve!)
    n_u = 64
    prof = [
        (-0.005, z_b0),
        ( 0.0045, z_b0),
        ( 0.0062, z_b0 + 0.0035),
        ( 0.0062, z_b1 - 0.0035),
        ( 0.0045, z_b1),
        (-0.007, z_b1),
    ]
    rings = []
    for iu in range(n_u):
        th = (iu / n_u) * 2.0 * math.pi - math.pi
        ring = []
        for dr, zz in prof:
            ring.append(bm_band.verts.new(_pelvis_point(th, zz, cfg, extra_off=belt_off + dr, rig_id=rig_id)))
        rings.append(ring)
    np = len(prof)
    for iu in range(n_u):
        iu2 = (iu + 1) % n_u
        for ip in range(np):
            ip2 = (ip + 1) % np
            bm_band.faces.new((rings[iu][ip], rings[iu2][ip], rings[iu2][ip2], rings[iu][ip2]))

    # 2) Exact 1:1 Front Buckle Assembly (scaled proportionally to fit the ergonomic waist!)
    p_bk = _pelvis_point(0.0, z_mid, cfg, extra_off=belt_off + 0.0075, rig_id=rig_id)

    # 2a) Dark-brown leather strap tongue passing through buckle and ending in a rounded tip (+X)
    n_st = 20
    st_w = 0.021 * s_bk
    st_thick = 0.0065 * s_bk
    st_rings = []
    for i in range(n_st):
        u = i / (n_st - 1)
        x_s = (-0.024 + u * 0.072) * s_bk
        if u > 0.72:
            ut = (u - 0.72) / 0.28
            h_s = st_w * math.sqrt(max(0.04, 1.0 - ut * ut))
        else:
            h_s = st_w
        y_arch = -0.0042 * s_bk * math.sin(u * math.pi)
        ring = []
        for k in range(12):
            a = (k / 12) * 2.0 * math.pi
            dy = math.cos(a) * (st_thick * 0.5)
            dz = math.sin(a) * h_s
            pt = p_bk + Vector((x_s, y_arch + dy, dz))
            ring.append(bm_band.verts.new(pt))
        st_rings.append(ring)
    for i in range(n_st - 1):
        for k in range(12):
            k2 = (k + 1) % 12
            bm_band.faces.new((st_rings[i][k], st_rings[i + 1][k], st_rings[i + 1][k2], st_rings[i][k2]))
    bm_band.faces.new(st_rings[0][::-1])
    bm_band.faces.new(st_rings[-1])

    # 2b) Smooth high-res open C/U-shaped bronze buckle frame
    n_c_pts = 32
    c_pts = []
    for i in range(n_c_pts):
        u = i / (n_c_pts - 1)
        ang = (0.36 * math.pi) + u * (1.28 * math.pi)
        cx_b = (-0.004 + 0.025 * math.cos(ang)) * s_bk
        cz_b = (0.029 * math.sin(ang)) * s_bk
        c_pts.append(Vector((cx_b, -0.0048 * s_bk, cz_b)))

    n_tube = 12
    r_tube = 0.0046 * s_bk
    c_rings = []
    for i in range(n_c_pts):
        p0 = c_pts[i]
        p_prev = c_pts[max(0, i - 1)]
        p_next = c_pts[min(n_c_pts - 1, i + 1)]
        tang = (p_next - p_prev).normalized()
        n_fwd = Vector((0.0, -1.0, 0.0))
        rad_ax = tang.cross(n_fwd).normalized()
        u = i / (n_c_pts - 1)
        r_loc = r_tube * (0.78 + 0.28 * math.sin(u * math.pi))
        ring = []
        for k in range(n_tube):
            a = (k / n_tube) * 2.0 * math.pi
            pt = p_bk + p0 + (rad_ax * math.cos(a) + n_fwd * math.sin(a) * 0.80) * r_loc
            ring.append(bm_bronze.verts.new(pt))
        c_rings.append(ring)
    for i in range(n_c_pts - 1):
        for k in range(n_tube):
            k2 = (k + 1) % n_tube
            bm_bronze.faces.new((c_rings[i][k], c_rings[i + 1][k], c_rings[i + 1][k2], c_rings[i][k2]))
    bm_bronze.faces.new(c_rings[0][::-1])
    bm_bronze.faces.new(c_rings[-1])

    # 2c) Tapered short bronze prong resting on left curve of C-buckle
    _add_superellipsoid(
        bm_bronze,
        center=p_bk + Vector((-0.017 * s_bk, -0.008 * s_bk, 0.0)),
        rot_m=Matrix.Identity(3),
        rx=0.014 * s_bk, ry=0.0026 * s_bk, rz=0.0026 * s_bk, e1=0.65, e2=0.55, nu=12, nv=8,
    )

    # 2d) Vertical Aged-Bronze Metal Keeper Bar holding down the leather strap tongue
    _add_superellipsoid(
        bm_bronze,
        center=p_bk + Vector((0.020 * s_bk, -0.0035 * s_bk, 0.0)),
        rot_m=Matrix.Identity(3),
        rx=0.0044 * s_bk, ry=0.0070 * s_bk, rz=0.028 * s_bk, e1=0.28, e2=0.28, nu=12, nv=8,
    )

    # 3) Sleek, Low-Profile Contoured Leather Pouches hugging the real waist curves organically!
    #    Girl: 9 sleek pouches (4 per side + 1 back), Man: 11 sleek pouches (5 per side + 1 back)
    if is_girl:
        pouch_thetas = [sgn * a for sgn in (-1.0, 1.0) for a in (0.58, 1.12, 1.68, 2.26)] + [math.pi]
        p_rx, p_ry, p_rz = 0.021, 0.0110, 0.026
        f_rx, f_ry, f_rz = 0.020, 0.0085, 0.017
        p_off, f_off, st_off = 0.006, 0.0105, 0.0195
    else:
        pouch_thetas = [sgn * a for sgn in (-1.0, 1.0) for a in (0.48, 0.96, 1.46, 1.98, 2.52)] + [math.pi]
        p_rx, p_ry, p_rz = 0.023, 0.0125, 0.029
        f_rx, f_ry, f_rz = 0.022, 0.0095, 0.019
        p_off, f_off, st_off = 0.007, 0.0120, 0.0220

    for th in pouch_thetas:
        p0 = _pelvis_point(th, z_mid, cfg, extra_off=belt_off + 0.005, rig_id=rig_id)
        p_out = _pelvis_point(th, z_mid, cfg, extra_off=belt_off + 0.016, rig_id=rig_id)
        n_out = (p_out - p0).normalized()
        up = Vector((0.0, 0.0, 1.0))
        tang = up.cross(n_out).normalized()
        rot_m3 = Matrix((tang, n_out, up)).transposed()
        rot_m4 = rot_m3.to_4x4()

        _add_superellipsoid(
            bm_pouch,
            center=p0 + n_out * p_off + Vector((0, 0, -0.003)),
            rot_m=rot_m3,
            rx=p_rx, ry=p_ry, rz=p_rz,
            e1=0.45, e2=0.45, nu=16, nv=10,
        )
        _add_superellipsoid(
            bm_pouch,
            center=p0 + n_out * f_off + Vector((0, 0, 0.009)),
            rot_m=rot_m3,
            rx=f_rx, ry=f_ry, rz=f_rz,
            e1=0.50, e2=0.42, nu=14, nv=8,
        )
        mat_stud = Matrix.Translation(p0 + n_out * st_off + Vector((0, 0, 0.005))) @ rot_m4 @ Matrix.Diagonal((0.0056, 0.0038, 0.0056, 1.0))
        bmesh.ops.create_icosphere(bm_bronze, subdivisions=2, radius=1.0, matrix=mat_stud)

    bmesh.ops.recalc_face_normals(bm_band, faces=bm_band.faces)
    bmesh.ops.recalc_face_normals(bm_pouch, faces=bm_pouch.faces)
    bmesh.ops.recalc_face_normals(bm_bronze, faces=bm_bronze.faces)

    return [
        _make_obj(f"{prefix}_BeltBand", bm_band, mats["pouch_leather"], col),
        _make_obj(f"{prefix}_Pouches", bm_pouch, mats["pouch_leather"], col),
        _make_obj(f"{prefix}_BuckleStuds", bm_bronze, mats["bronze"], col),
    ]


# ---------------------------------------------------------------------------
# Part 3: SEPARATE Dedicated Physics Leather Tassets (`WarriorTassets_{Rig}`)
#         Independent mesh + `SPRING_HEM` gradient for live SpringPhysics!
# ---------------------------------------------------------------------------
def build_warrior_tassets(rig_id="girl", offset_x=0.0, collection=None):
    """
    Builds `WarriorTassets_{Girl|Man}` as an INDEPENDENT mesh object so it can
    export as its own `LegsHem` sub-piece in AWP2 with live secondary SpringPhysics
    (rigidly anchored under the pouch belt, swinging organically at the hem!).
    """
    cfg = RIG_PANTS_CFG[rig_id]
    col = collection or bpy.context.scene.collection
    mats = get_warrior_pants_materials()
    prefix = f"WarriorTassets_{rig_id.capitalize()}"

    if prefix in bpy.data.objects:
        bpy.data.objects.remove(bpy.data.objects[prefix], do_unlink=True)

    bm_tas = bmesh.new()
    bm_trim = bmesh.new()
    bm_riv = bmesh.new()

    z_top = cfg["z_waist"] - (0.044 if rig_id == "girl" else 0.048)
    z_bot = cfg["z_split"] - 0.015

    nu = 36
    nv = 18
    for side in (-1.0, 1.0):
        grid = []
        for iv in range(nv):
            tv = iv / (nv - 1)  # 0 = bottom hem, 1 = under belt
            zz = z_bot + tv * (z_top - z_bot)
            gap_f = 0.03 + 0.48 * ((1.0 - tv) ** 1.05)
            gap_b = (0.06 + 0.56 * ((1.0 - tv) ** 0.92)) if rig_id == "girl" else (0.03 + 0.44 * ((1.0 - tv) ** 1.05))
            th_start = gap_f
            th_end = math.pi - gap_b

            # Firm, crisp boiled-leather A-line drape:
            # On GirlPlayer, compute a clean straight-line A-line frustum in X/front (ZERO lampshade dome!)
            # with clean rear-only clearance framing the V11 peach glutes with 0% clipping!
            row = []
            for iu in range(nu):
                u = iu / (nu - 1)
                th = side * (th_start + u * (th_end - th_start))
                # Deep vertical 3-panel seam grooves at u=0.33 and u=0.67 + recessed border groove!
                seam = 0.0
                for us in (0.333, 0.667):
                    seam -= 0.0036 * math.exp(-(((u - us) / 0.018) ** 2))
                # Recessed inset channel just inside the rolled border (SS6!)
                d_border = min(tv, u * 1.6, (1.0 - u) * 1.6)
                seam -= 0.0022 * math.exp(-(((d_border - 0.11) / 0.025) ** 2))
                if rig_id == "girl":
                    # Clean straight rigid A-line frustum in X/front (matches Man's crisp armored silhouette!)
                    # + smooth rear-only arched clearance over the peach glutes (0% clipping, ZERO side dome!)
                    c_th = math.cos(th)
                    s_th = math.sin(th)
                    camber_x = 0.004 * math.sin(tv * math.pi)
                    back_f = max(0.0, -c_th) ** 0.80
                    back_arch = back_f * 0.044 * (math.sin(tv * math.pi) ** 0.72)
                    rx_top = cfg["rx_waist"] + 0.007
                    rx_bot = cfg["rx_pelvis"] + 0.046
                    ryf_top = cfg["ry_waist_f"] + 0.007
                    ryf_bot = cfg["ry_pelvis_f"] + 0.040
                    ryb_top = cfg["ry_waist_b"] + 0.012
                    ryb_bot = cfg["ry_pelvis_b"] + 0.104
                    rx_t = rx_bot * (1.0 - tv) + rx_top * tv + camber_x + seam
                    ry_t = (ryf_bot * (1.0 - tv) + ryf_top * tv + camber_x if c_th >= 0.0 else ryb_bot * (1.0 - tv) + ryb_top * tv + back_arch) + seam
                    cy_t = cfg["cy_pelvis"] * (1.0 - tv) + cfg["cy_waist"] * tv
                    p = Vector((rx_t * s_th, cy_t - ry_t * c_th, zz))
                else:
                    flare = 0.007 + 0.044 * ((1.0 - tv) ** 0.95)
                    p = _pelvis_point(th, zz, cfg, extra_off=flare + seam, rig_id=rig_id)
                row.append(bm_tas.verts.new(p))
            grid.append(row)

        for iv in range(nv - 1):
            for iu in range(nu - 1):
                if side > 0:
                    bm_tas.faces.new((grid[iv][iu], grid[iv][iu + 1], grid[iv + 1][iu + 1], grid[iv + 1][iu]))
                else:
                    bm_tas.faces.new((grid[iv][iu + 1], grid[iv][iu], grid[iv + 1][iu], grid[iv + 1][iu + 1]))

        # Rolled thick leather border trim along the entire U-perimeter (front V -> bottom -> rear V)
        border_pts = []
        border_nrms = []
        border_notches = []
        for iv in range(nv - 1, -1, -1):
            p = grid[iv][0].co
            border_pts.append(p)
            border_nrms.append(Vector((p.x, p.y - cfg["cy_pelvis"], 0.0)).normalized())
            border_notches.append(1.0)
        for iu in range(1, nu):
            p = grid[0][iu].co
            u = iu / (nu - 1)
            # Subtle vertical seam notch on bottom rolled trim where the 3 panels meet (SS6!)
            notch = 1.0 - 0.30 * max(math.exp(-(((u - 0.333) / 0.022) ** 2)), math.exp(-(((u - 0.667) / 0.022) ** 2)))
            border_pts.append(p)
            border_nrms.append(Vector((p.x, p.y - cfg["cy_pelvis"], 0.0)).normalized())
            border_notches.append(notch)
        for iv in range(1, nv):
            p = grid[iv][-1].co
            border_pts.append(p)
            border_nrms.append(Vector((p.x, p.y - cfg["cy_pelvis"], 0.0)).normalized())
            border_notches.append(1.0)

        n_bp = len(border_pts)
        n_c = 10
        r_trim = 0.0068
        t_rings = []
        for i in range(n_bp):
            p = border_pts[i]
            n_o = border_nrms[i]
            tang = (border_pts[min(n_bp - 1, i + 1)] - border_pts[max(0, i - 1)]).normalized()
            b_ax = tang.cross(n_o)
            b_ax = Vector((0, 0, 1)) if b_ax.length < 1e-5 else b_ax.normalized()
            r_loc = r_trim * border_notches[i]
            ring = []
            for k in range(n_c):
                a = (k / n_c) * 2.0 * math.pi
                pt = p + n_o * (0.0022 + math.cos(a) * r_loc * 0.85) + b_ax * (math.sin(a) * r_loc)
                ring.append(bm_trim.verts.new(pt))
            t_rings.append(ring)
        for i in range(n_bp - 1):
            for k in range(n_c):
                k2 = (k + 1) % n_c
                bm_trim.faces.new((t_rings[i][k], t_rings[i][k2], t_rings[i + 1][k2], t_rings[i + 1][k]))

        # Crisp dark stitched vertical seam ribs at u=0.333 and u=0.667
        for iu_seam in (nu // 3, (2 * nu) // 3):
            s_rings = []
            r_seam = 0.0024
            for iv in range(nv):
                p = grid[iv][iu_seam].co
                n_o = Vector((p.x, p.y - cfg["cy_pelvis"], 0.0)).normalized()
                tang = (grid[min(nv - 1, iv + 1)][iu_seam].co - grid[max(0, iv - 1)][iu_seam].co).normalized()
                b_ax = tang.cross(n_o).normalized()
                ring = []
                for k in range(6):
                    a = (k / 6) * 2.0 * math.pi
                    pt = p + n_o * (0.0014 + math.cos(a) * r_seam * 0.7) + b_ax * (math.sin(a) * r_seam)
                    ring.append(bm_trim.verts.new(pt))
                s_rings.append(ring)
            for iv in range(nv - 1):
                for k in range(6):
                    k2 = (k + 1) % 6
                    bm_trim.faces.new((s_rings[iv][k], s_rings[iv][k2], s_rings[iv + 1][k2], s_rings[iv + 1][k]))

        # Subtle forged steel rivets flush on the lower corners & seam ends of each tasset panel
        for iu_riv in (2, nu // 3, (2 * nu) // 3, nu - 3):
            p_r = grid[nv - 3][iu_riv].co
            n_r = Vector((p_r.x, p_r.y - cfg["cy_pelvis"], 0.0)).normalized()
            bmesh.ops.create_icosphere(bm_riv, subdivisions=1, radius=0.0032, matrix=Matrix.Translation(p_r + n_r * 0.0024))

    bmesh.ops.recalc_face_normals(bm_tas, faces=bm_tas.faces)
    bmesh.ops.recalc_face_normals(bm_trim, faces=bm_trim.faces)
    bmesh.ops.recalc_face_normals(bm_riv, faces=bm_riv.faces)

    ob_tas = _make_obj(f"{prefix}_Panels", bm_tas, mats["tasset_leather"], col)
    mod_t = ob_tas.modifiers.new("Sol", "SOLIDIFY")
    mod_t.thickness = 0.0068
    mod_t.offset = -1.0
    deps = bpy.context.evaluated_depsgraph_get()
    new_mt = bpy.data.meshes.new_from_object(ob_tas.evaluated_get(deps))
    ob_tas.modifiers.clear()
    old_mt = ob_tas.data
    ob_tas.data = new_mt
    bpy.data.meshes.remove(old_mt)
    _set_smooth(ob_tas, 45.0)

    ob_trim = _make_obj(f"{prefix}_Trim", bm_trim, mats["tasset_trim"], col)
    from build_warrior_armor import get_warrior_armor_materials
    ob_riv = _make_obj(f"{prefix}_Rivets", bm_riv, get_warrior_armor_materials()["steel"], col)

    bpy.ops.object.select_all(action='DESELECT')
    ob_tas.select_set(True)
    ob_trim.select_set(True)
    ob_riv.select_set(True)
    bpy.context.view_layer.objects.active = ob_tas
    bpy.ops.object.join()

    tassets = bpy.context.view_layer.objects.active
    tassets.name = prefix
    tassets.data.name = prefix
    tassets.location.x = offset_x
    _set_smooth(tassets, 44.0)

    # Physics Vertex Groups (ready for AWP2 `LegsHem` SpringPhysics!)
    vg_b = tassets.vertex_groups.new(name="BELT_ONLY")
    vg_r = tassets.vertex_groups.new(name="RIGID_BONE:pelvis")
    vg_s = tassets.vertex_groups.new(name="SPRING_HEM")
    all_v = list(range(len(tassets.data.vertices)))
    vg_b.add(all_v, 1.0, "REPLACE")
    vg_r.add(all_v, 1.0, "REPLACE")
    for vi, v in enumerate(tassets.data.vertices):
        # 0.0 rigidly anchored under belt -> 1.0 free-swinging organic leather hem!
        w_hem = max(0.0, min(1.0, (z_top - v.co.z) / max(0.05, z_top - z_bot))) ** 1.55
        if w_hem > 0.02:
            vg_s.add([vi], w_hem, "REPLACE")

    print(f"[WarriorTassets] Built {prefix}: verts={len(tassets.data.vertices)}, faces={len(tassets.data.polygons)} (SEPARATE SpringPhysics mesh!)")
    return tassets


# ---------------------------------------------------------------------------
# Master Builder (builds BOTH WarriorPants + separate WarriorTassets!)
# ---------------------------------------------------------------------------
def build_warrior_pants(rig_id="girl", offset_x=0.0, collection=None):
    cfg = RIG_PANTS_CFG[rig_id]
    boot_cuff = get_boot_cuff_bounds(rig_id)
    col = collection or bpy.context.scene.collection
    mats = get_warrior_pants_materials()
    prefix = f"WarriorPants_{rig_id.capitalize()}"

    if prefix in bpy.data.objects:
        bpy.data.objects.remove(bpy.data.objects[prefix], do_unlink=True)

    parts = []
    parts.extend(build_unified_trousers(cfg, boot_cuff, mats, col, prefix, rig_id=rig_id))
    belt_parts = build_pouch_belt(cfg, mats, col, prefix, rig_id=rig_id)

    # Tag BELT_ONLY + RIGID_BONE:pelvis on pouch belt
    for ob in belt_parts:
        vg_b = ob.vertex_groups.new(name="BELT_ONLY")
        vg_r = ob.vertex_groups.new(name="RIGID_BONE:pelvis")
        all_v = list(range(len(ob.data.vertices)))
        vg_b.add(all_v, 1.0, "REPLACE")
        vg_r.add(all_v, 1.0, "REPLACE")

    parts.extend(belt_parts)

    bpy.ops.object.select_all(action='DESELECT')
    for p in parts:
        p.select_set(True)
    bpy.context.view_layer.objects.active = parts[0]
    bpy.ops.object.join()

    pants = bpy.context.view_layer.objects.active
    pants.name = prefix
    pants.data.name = prefix
    pants.location.x = offset_x
    _set_smooth(pants, 44.0)
    print(f"[WarriorPants] Built {prefix}: verts={len(pants.data.vertices)}, faces={len(pants.data.polygons)}")

    # Build separate physics-ready leather tassets mesh!
    tassets = build_warrior_tassets(rig_id=rig_id, offset_x=offset_x, collection=col)
    return pants, tassets
