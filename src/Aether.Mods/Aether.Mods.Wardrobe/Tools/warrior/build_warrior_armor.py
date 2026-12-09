"""
Warrior Armor (Cuirass + 3-Spike Dragon-Wing Pauldrons) — AAA Builder v3 for Blender 4.5+
==========================================================================================
1:1 Faithful to Dream-Loop turnaround `dream_warrior_armor_target_1796317089753.jpg` &
vanilla Block Story icon `Warrior_Armor.png`:
  1) Smooth oval armhole cutouts (vertices snapped to exact ellipse + beveled dark-steel
     armhole collar rim — ZERO jagged staircase quads!).
  2) Structured standing medieval leather gorget collar (tall concave leather wall +
     recessed stitch groove + thick rolled top piping nested inside a sculpted steel gorget).
  3) Unified forged silver-steel Gothic scrollwork (variable-width flared junctions, sharp
     double-scalloped under-chest arches, Gothic thorn cusps, collar vine ornament, back
     scapula Y-arches, and lower-back Gothic spade shield — ZERO disconnected sausage tubes!).
  4) True side clamshell architecture: 4 stepped articulated dark-steel rib lames, vertical
     side seam groove, and 2 slim leather side straps with detailed pin-buckles & keepers.
  5) Iconic 3-tier articulated dragon-wing pauldrons with circular boss medallions, Gothic
     web fenestration, 3 organically rooted curved faceted steel spikes, 2 dark-steel arm
     lames, and leather bicep straps cleanly clearing T-pose arms.
"""
import bpy
import bmesh
import math
from mathutils import Vector, Matrix

from build_warrior_helmet import get_or_create_warrior_steel_mat
from build_warrior_boots import _make_pbr_leather, _set_smooth, _make_obj


RIG_ARMOR_CFG = {
    "girl": {
        "z_bot": 1.148,
        "z_chest": 1.305,
        "z_shldr": 1.488,
        "z_neck": 1.522,
        "rx_waist": 0.136,
        "ryf_waist": 0.124,
        "ryb_waist": 0.102,
        "cy_waist": -0.008,
        "rx_chest": 0.176,
        "ryf_chest": 0.168,
        "ryb_chest": 0.144,
        "cy_chest": 0.014,
        "rx_neck": 0.082,
        "ryf_neck": 0.078,
        "ryb_neck": 0.086,
        "cy_neck": 0.044,
        "arm_z": 1.425,
        "arm_y": 0.054,
        "arm_r": 0.052,
        "bicep_y": 0.050,
        "bicep_z": 1.411,
        "bicep_ry": 0.042,
        "bicep_rz": 0.0345,
        "strap_x": 0.292,
        "shldr_x": 0.182,
        "shldr_y": 0.054,
        "shldr_z": 1.464,
        "p_scale": 0.92,
        "bust_amp": 0.032,
    },
    "man": {
        "z_bot": 1.168,
        "z_chest": 1.355,
        "z_shldr": 1.532,
        "z_neck": 1.568,
        "rx_waist": 0.156,
        "ryf_waist": 0.116,
        "ryb_waist": 0.116,
        "cy_waist": 0.002,
        "rx_chest": 0.208,
        "ryf_chest": 0.156,
        "ryb_chest": 0.156,
        "cy_chest": 0.018,
        "rx_neck": 0.092,
        "ryf_neck": 0.086,
        "ryb_neck": 0.094,
        "cy_neck": 0.046,
        "arm_z": 1.462,
        "arm_y": 0.066,
        "arm_r": 0.064,
        "bicep_y": 0.066,
        "bicep_z": 1.453,
        "bicep_ry": 0.057,
        "bicep_rz": 0.046,
        "strap_x": 0.312,
        "shldr_x": 0.212,
        "shldr_y": 0.066,
        "shldr_z": 1.512,
        "p_scale": 1.04,
        "bust_amp": 0.0,
    },
}


# ---------------------------------------------------------------------------
# Materials (Shared Brushed Silver Steel, Dark Forged Gunmetal, Crimson Leather,
# Dark Oiled Gorget/Strap Leather)
# ---------------------------------------------------------------------------
def _make_crimson_leather_mat(name="Warrior_CrimsonLeather"):
    mat = bpy.data.materials.get(name) or bpy.data.materials.new(name)
    mat.use_nodes = True
    nt = mat.node_tree
    nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputMaterial")
    bsdf = nt.nodes.new("ShaderNodeBsdfPrincipled")
    nt.links.new(bsdf.outputs["BSDF"], out.inputs["Surface"])

    tc = nt.nodes.new("ShaderNodeTexCoord")
    n_macro = nt.nodes.new("ShaderNodeTexNoise")
    n_macro.inputs["Scale"].default_value = 18.0
    n_macro.inputs["Detail"].default_value = 6.0
    n_macro.inputs["Roughness"].default_value = 0.62
    nt.links.new(tc.outputs["Object"], n_macro.inputs["Vector"])

    n_grain = nt.nodes.new("ShaderNodeTexNoise")
    n_grain.inputs["Scale"].default_value = 175.0
    n_grain.inputs["Detail"].default_value = 8.0
    n_grain.inputs["Roughness"].default_value = 0.72
    nt.links.new(tc.outputs["Object"], n_grain.inputs["Vector"])

    ramp = nt.nodes.new("ShaderNodeValToRGB")
    ramp.color_ramp.elements[0].position = 0.20
    ramp.color_ramp.elements[0].color = (0.14, 0.010, 0.012, 1.0)
    ramp.color_ramp.elements[1].position = 0.80
    ramp.color_ramp.elements[1].color = (0.42, 0.026, 0.030, 1.0)
    nt.links.new(n_macro.outputs["Fac"], ramp.inputs["Fac"])

    # Analytical edge-vignette vertex color (`CrimsonEdgeShadow`) for rich recessed leather depth!
    attr = nt.nodes.new("ShaderNodeAttribute")
    attr.attribute_name = "CrimsonEdgeShadow"

    mix_edge = nt.nodes.new("ShaderNodeMix")
    mix_edge.data_type = "RGBA"
    mix_edge.blend_type = "MULTIPLY"
    mix_edge.inputs["Factor"].default_value = 0.94
    nt.links.new(ramp.outputs["Color"], mix_edge.inputs["A"])
    nt.links.new(attr.outputs["Color"], mix_edge.inputs["B"])

    ao = nt.nodes.new("ShaderNodeAmbientOcclusion")
    ao.samples = 16
    ao.inputs["Distance"].default_value = 0.048
    ao_g = nt.nodes.new("ShaderNodeGamma")
    ao_g.inputs["Gamma"].default_value = 2.15
    nt.links.new(ao.outputs["AO"], ao_g.inputs["Color"])

    mix = nt.nodes.new("ShaderNodeMix")
    mix.data_type = "RGBA"
    mix.blend_type = "MULTIPLY"
    mix.inputs["Factor"].default_value = 0.92
    nt.links.new(mix_edge.outputs["Result"], mix.inputs["A"])
    nt.links.new(ao_g.outputs["Color"], mix.inputs["B"])
    nt.links.new(mix.outputs["Result"], bsdf.inputs["Base Color"])

    bsdf.inputs["Metallic"].default_value = 0.05
    bsdf.inputs["Roughness"].default_value = 0.40
    if "Coat Weight" in bsdf.inputs:
        bsdf.inputs["Coat Weight"].default_value = 0.20
        bsdf.inputs["Coat Roughness"].default_value = 0.34

    bump = nt.nodes.new("ShaderNodeBump")
    bump.inputs["Strength"].default_value = 0.32
    bump.inputs["Distance"].default_value = 0.0024
    nt.links.new(n_grain.outputs["Fac"], bump.inputs["Height"])
    nt.links.new(bump.outputs["Normal"], bsdf.inputs["Normal"])
    return mat


def _make_bone_horn_mat(name="Warrior_BoneHorn"):
    """Organic aged dragon-bone / horn material for pauldron spikes (warm dark root -> ivory body -> polished tip)."""
    mat = bpy.data.materials.get(name) or bpy.data.materials.new(name)
    mat.use_nodes = True
    nt = mat.node_tree
    nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputMaterial")
    bsdf = nt.nodes.new("ShaderNodeBsdfPrincipled")
    nt.links.new(bsdf.outputs["BSDF"], out.inputs["Surface"])

    tc = nt.nodes.new("ShaderNodeTexCoord")
    mp = nt.nodes.new("ShaderNodeMapping")
    # Stretch along horn length for authentic longitudinal bone striations
    mp.inputs["Scale"].default_value = (18.0, 18.0, 3.2)
    nt.links.new(tc.outputs["Object"], mp.inputs["Vector"])

    n_grain = nt.nodes.new("ShaderNodeTexNoise")
    n_grain.inputs["Scale"].default_value = 9.5
    n_grain.inputs["Detail"].default_value = 8.0
    n_grain.inputs["Roughness"].default_value = 0.65
    nt.links.new(mp.outputs["Vector"], n_grain.inputs["Vector"])

    ramp = nt.nodes.new("ShaderNodeValToRGB")
    ramp.color_ramp.elements[0].position = 0.22
    ramp.color_ramp.elements[0].color = (0.48, 0.39, 0.27, 1.0)  # warm aged bone groove
    ramp.color_ramp.elements[1].position = 0.80
    ramp.color_ramp.elements[1].color = (0.86, 0.80, 0.66, 1.0)  # natural ivory highlight
    nt.links.new(n_grain.outputs["Fac"], ramp.inputs["Fac"])

    # Root-to-tip organic gradient (`BoneGradient` vertex color: darkened weathered root -> clean ivory tip!)
    attr = nt.nodes.new("ShaderNodeAttribute")
    attr.attribute_name = "BoneGradient"

    mix_grad = nt.nodes.new("ShaderNodeMix")
    mix_grad.data_type = "RGBA"
    mix_grad.blend_type = "MULTIPLY"
    mix_grad.inputs["Factor"].default_value = 0.90
    nt.links.new(ramp.outputs["Color"], mix_grad.inputs["A"])
    nt.links.new(attr.outputs["Color"], mix_grad.inputs["B"])

    ao = nt.nodes.new("ShaderNodeAmbientOcclusion")
    ao.samples = 16
    ao.inputs["Distance"].default_value = 0.045
    mix_ao = nt.nodes.new("ShaderNodeMix")
    mix_ao.data_type = "RGBA"
    mix_ao.blend_type = "MULTIPLY"
    mix_ao.inputs["Factor"].default_value = 0.65
    nt.links.new(mix_grad.outputs["Result"], mix_ao.inputs["A"])
    nt.links.new(ao.outputs["AO"], mix_ao.inputs["B"])
    nt.links.new(mix_ao.outputs["Result"], bsdf.inputs["Base Color"])

    bsdf.inputs["Metallic"].default_value = 0.0
    bsdf.inputs["Roughness"].default_value = 0.44
    if "Coat Weight" in bsdf.inputs:
        bsdf.inputs["Coat Weight"].default_value = 0.16
        bsdf.inputs["Coat Roughness"].default_value = 0.32
    if "Subsurface Weight" in bsdf.inputs:
        bsdf.inputs["Subsurface Weight"].default_value = 0.08

    bump = nt.nodes.new("ShaderNodeBump")
    bump.inputs["Strength"].default_value = 0.26
    bump.inputs["Distance"].default_value = 0.0022
    nt.links.new(n_grain.outputs["Fac"], bump.inputs["Height"])
    nt.links.new(bump.outputs["Normal"], bsdf.inputs["Normal"])
    return mat


def get_warrior_armor_materials():
    return {
        "steel": get_or_create_warrior_steel_mat("Warrior_BrushedSteel", dark=False),
        "dark_steel": get_or_create_warrior_steel_mat("Warrior_DarkSteel", dark=True),
        "crimson": _make_crimson_leather_mat("Warrior_CrimsonLeather"),
        "bone": _make_bone_horn_mat("Warrior_BoneHorn"),
        "leather": _make_pbr_leather(
            "Warrior_ArmorDarkLeather",
            col_dark=(0.038, 0.022, 0.013),
            col_light=(0.095, 0.058, 0.034),
            rough_min=0.50,
            rough_max=0.70,
            bump_str=0.24,
        ),
    }


# ---------------------------------------------------------------------------
# Parametric Anatomical Torso Surface + Side Clamshell Lames
# theta = 0 is front (-Y), +pi/2 is right (+X), pi is back (+Y)
# ---------------------------------------------------------------------------
def _torso_point(theta, t_z, cfg, rig_id="girl", extra_off=0.0):
    c = math.cos(theta)
    s = math.sin(theta)
    ath = abs(theta)

    # Bottom hem contour: crisp Gothic V-point at front (theta=0) & graceful curved V at back
    front_v = -0.028 * math.exp(-((ath / 0.40) ** 2))
    back_v = -0.018 * math.exp(-(((math.pi - ath) / 0.46) ** 2))
    side_lift = 0.015 * math.exp(-(((ath - 0.5 * math.pi) / 0.46) ** 2))
    z_lo = cfg["z_bot"] + front_v + back_v + side_lift

    # Top collar contour: high at shoulders/back, crisp sculpted U-dip at front throat
    front_throat = -0.044 * math.exp(-((ath / 0.58) ** 2))
    back_neck = -0.008 * math.exp(-(((math.pi - ath) / 0.56) ** 2))
    z_hi = cfg["z_neck"] + front_throat + back_neck

    z = z_lo * (1.0 - t_z) + z_hi * t_z
    z_span = max(0.05, cfg["z_neck"] - cfg["z_bot"])
    u = max(0.0, min(1.0, (z - cfg["z_bot"]) / z_span))

    if u <= 0.55:
        k = u / 0.55
        ks = k * k * (3.0 - 2.0 * k)
        rx = cfg["rx_waist"] * (1.0 - ks) + cfg["rx_chest"] * ks
        ryf = cfg["ryf_waist"] * (1.0 - ks) + cfg["ryf_chest"] * ks
        ryb = cfg["ryb_waist"] * (1.0 - ks) + cfg["ryb_chest"] * ks
        cy = cfg["cy_waist"] * (1.0 - ks) + cfg["cy_chest"] * ks
    else:
        k = (u - 0.55) / 0.45
        ks = k ** 1.65
        sh_flare = 0.018 * math.sin(k * math.pi)
        rx = cfg["rx_chest"] * (1.0 - ks) + cfg["rx_neck"] * ks + sh_flare
        ryf = cfg["ryf_chest"] * (1.0 - ks) + cfg["ryf_neck"] * ks
        ryb = cfg["ryb_chest"] * (1.0 - ks) + cfg["ryb_neck"] * ks + 0.008 * math.sin(k * math.pi)
        cy = cfg["cy_chest"] * (1.0 - ks) + cfg["cy_neck"] * ks

    # Lower fauld lip flare
    hem_flare = 0.008 * math.exp(-((t_z / 0.13) ** 2))

    # Anatomical chest / bust / back sculpting
    front_sculpt = 0.0
    back_sculpt = 0.0
    if rig_id == "girl":
        if c > 0.0:
            dz_b = (z - cfg["z_chest"]) / (0.068 if z >= cfg["z_chest"] else 0.058)
            d_cup = ((ath - 0.48) / 0.44) ** 2 + dz_b * dz_b
            cup = math.exp(-d_cup * 1.15)
            valley = -0.004 * math.exp(-((ath / 0.16) ** 2)) * math.exp(-(dz_b * dz_b))
            front_sculpt = (cfg["bust_amp"] * cup + valley) * (c ** 0.7)
        else:
            lumbar = -0.008 * math.exp(-(((u - 0.22) / 0.20) ** 2))
            scap = 0.010 * math.exp(-(((ath - 2.55) / 0.42) ** 2)) * math.exp(-(((u - 0.68) / 0.22) ** 2))
            back_sculpt = (lumbar + scap) * ((-c) ** 0.7)
    else:
        if c > 0.0:
            dz_p = (z - cfg["z_chest"]) / 0.075
            pec = math.exp(-(((ath - 0.52) / 0.48) ** 4)) * math.exp(-(dz_p * dz_p))
            ab_taper = -0.006 * math.exp(-(((u - 0.20) / 0.18) ** 2))
            front_sculpt = (0.016 * pec + ab_taper) * (c ** 0.7)
        else:
            scap = 0.012 * math.exp(-(((ath - 2.48) / 0.45) ** 2)) * math.exp(-(((u - 0.70) / 0.24) ** 2))
            back_sculpt = scap * ((-c) ** 0.7)

    # SIDE VIEW CLAMSHELL DETAIL (1:1 to Side Reference!):
    # - Rear flank (ath > pi/2): 4 crisp overlapping downward-stepped dark-steel rib lames!
    # - Front flank (ath < pi/2): clean smooth forged plate (receives the curved diagonal chest buttress!)
    # - Exact vertical clamshell split channel at ath = pi/2 from bottom hem up to armhole!
    lame_disp = 0.0
    if extra_off == 0.0:
        rear_flank_mask = (
            _smoothstep((ath - (0.5 * math.pi + 0.04)) / 0.08)
            * (1.0 - _smoothstep((ath - 2.18) / 0.22))
        )
        if 0.11 <= t_z <= 0.57 and rear_flank_mask > 0.01:
            phase = ((t_z - 0.11) / 0.46) * 4.0
            frac = phase - math.floor(phase)
            step = 0.0058 * (1.0 - frac) - 0.0022
            groove = -0.0036 * math.exp(-(((frac - 0.03) / 0.040) ** 2))
            lame_disp += (step + groove) * rear_flank_mask
        # Deep crisp vertical clamshell parting channel at exact side midline (ath = pi/2)
        seam_v = -0.0095 * math.exp(-(((ath - 0.5 * math.pi) / 0.026) ** 2)) * (1.0 if t_z < 0.62 else 0.0)
        lame_disp += seam_v

    ry = ryf if c >= 0.0 else ryb
    rad_y_extra = front_sculpt if c >= 0.0 else back_sculpt
    x = (rx + hem_flare + lame_disp + extra_off) * s
    y = cy - (ry + hem_flare + rad_y_extra + extra_off) * c
    return Vector((x, y, z))


# ---------------------------------------------------------------------------
# Piecewise Cubic Bézier Helper ("Divide y vencerás" for complex Gothic curves!)
# ---------------------------------------------------------------------------
def _eval_cubic_bezier(p0, p1, p2, p3, t):
    mt = 1.0 - t
    return (
        (mt ** 3) * p0[0] + 3 * (mt ** 2) * t * p1[0] + 3 * mt * (t ** 2) * p2[0] + (t ** 3) * p3[0],
        (mt ** 3) * p0[1] + 3 * (mt ** 2) * t * p1[1] + 3 * mt * (t ** 2) * p2[1] + (t ** 3) * p3[1],
    )


def _sample_piecewise_bezier(segments, samples_per_seg=14):
    """Samples a list of cubic Bézier segments `[(p0, p1, p2, p3), ...]` into continuous `(x, y)` lists."""
    xs, ys = [], []
    for idx, seg in enumerate(segments):
        start_i = 0 if idx == 0 else 1
        for i in range(start_i, samples_per_seg + 1):
            t = i / samples_per_seg
            x, y = _eval_cubic_bezier(*seg, t)
            xs.append(x)
            ys.append(y)
    return xs, ys


def _interp_y_at_x(xs, ys, x_q):
    """Monotonic-X lookup on a sampled piecewise Bézier curve."""
    if x_q <= xs[0]:
        return ys[0]
    if x_q >= xs[-1]:
        return ys[-1]
    for i in range(len(xs) - 1):
        if xs[i] <= x_q <= xs[i + 1]:
            dx = xs[i + 1] - xs[i]
            t = 0.0 if dx < 1e-8 else (x_q - xs[i]) / dx
            return ys[i] * (1.0 - t) + ys[i + 1] * t
    return ys[-1]


# ---------------------------------------------------------------------------
# Exact Piecewise Gothic Panel Curves (1:1 to `dream_warrior_armor_target`!)
# Each contour is split into clean Bézier sub-curves ("divide y vencerás")
# shared by BOTH `_cuirass_mat_index`, `CrimsonEdgeShadow`, AND 3D Filigree!
# ---------------------------------------------------------------------------
_FRONT_HI_SEGS = [
    # Seg 1: Sternum Y-fork -> concave Gothic sweep up-and-out toward collarbone
    ((0.00, 0.720), (0.09, 0.790), (0.28, 0.840), (0.58, 0.862)),
    # Seg 2: Shoulder crest -> smooth rounded turn down toward armhole
    ((0.58, 0.862), (0.78, 0.865), (0.93, 0.822), (0.97, 0.745)),
]
_FRONT_LO_SEGS = [
    # TRIPLE-SCALLOPED BAT-WING GOTHIC ARCH (exact match to reference crop!)
    # Scallop 1 (inner): flares sharply down-out from central Gothic diamond to Cusp 1
    ((0.00, 0.505), (0.11, 0.485), (0.22, 0.445), (0.33, 0.468)),
    # Scallop 2 (middle): deep concave Gothic vault from Cusp 1 to Cusp 2
    ((0.33, 0.468), (0.44, 0.435), (0.58, 0.415), (0.70, 0.448)),
    # Scallop 3 (outer): sweeping outer wing rising from Cusp 2 to side rib corner
    ((0.70, 0.448), (0.81, 0.438), (0.92, 0.475), (0.97, 0.545)),
]
_FRONT_AB_SEGS = [
    # Exact match to Crop 2: straight vertical wall at ath=0.305 up to mid-step t_z=0.338,
    # then graceful concave flare up to chest arch!
    ((0.105, 0.305), (0.185, 0.305), (0.260, 0.305), (0.338, 0.305)),
    ((0.338, 0.305), (0.368, 0.365), (0.415, 0.430), (0.465, 0.495)),
]

_BACK_HI_SEGS = [
    # Strictly monotonic in X (0.00 -> 0.34 -> 0.66 -> 0.76) -> cleanly clears armhole with ZERO red leak!
    ((0.00, 0.810), (0.11, 0.835), (0.22, 0.868), (0.34, 0.862)),
    ((0.34, 0.862), (0.45, 0.848), (0.58, 0.860), (0.66, 0.830)),
    ((0.66, 0.830), (0.71, 0.802), (0.74, 0.760), (0.76, 0.710)),
]
_BACK_LO_SEGS = [
    # Strictly monotonic in X (0.00 -> 0.38 -> 0.64 -> 0.76): Double-scalloped bat-wing lower arch!
    ((0.00, 0.565), (0.13, 0.505), (0.26, 0.448), (0.38, 0.466)),
    ((0.38, 0.466), (0.48, 0.442), (0.56, 0.446), (0.64, 0.482)),
    ((0.64, 0.482), (0.70, 0.502), (0.74, 0.538), (0.76, 0.585)),
]
_BACK_SHIELD_SEGS = [
    # Exact match to SS6 lower-back Gothic shield (t_z -> b_th):
    # Straight/gently-tapered lower wall with crisp angular flare to meet inverted-Y chevron!
    ((0.105, 0.285), (0.175, 0.288), (0.245, 0.292), (0.315, 0.305)),
    ((0.315, 0.305), (0.355, 0.355), (0.405, 0.415), (0.455, 0.475)),
]

_F_HI_X, _F_HI_Y = _sample_piecewise_bezier(_FRONT_HI_SEGS, 16)
_F_LO_X, _F_LO_Y = _sample_piecewise_bezier(_FRONT_LO_SEGS, 14)
_F_AB_Z, _F_AB_X = _sample_piecewise_bezier(_FRONT_AB_SEGS, 16)

_B_HI_X, _B_HI_Y = _sample_piecewise_bezier(_BACK_HI_SEGS, 16)
_B_LO_X, _B_LO_Y = _sample_piecewise_bezier(_BACK_LO_SEGS, 16)
_B_SH_Z, _B_SH_X = _sample_piecewise_bezier(_BACK_SHIELD_SEGS, 20)


def _front_upper_hi(ath):
    return _interp_y_at_x(_F_HI_X, _F_HI_Y, ath)


def _front_upper_lo(ath):
    return _interp_y_at_x(_F_LO_X, _F_LO_Y, ath)


def _front_ab_outer(tz):
    return _interp_y_at_x(_F_AB_Z, _F_AB_X, tz)


def _back_upper_hi(b_th):
    return _interp_y_at_x(_B_HI_X, _B_HI_Y, b_th)


def _back_upper_lo(b_th):
    return _interp_y_at_x(_B_LO_X, _B_LO_Y, b_th)


def _back_shield_outer(tz):
    return _interp_y_at_x(_B_SH_Z, _B_SH_X, tz)


def _back_shield_top_tz():
    """Exact t_z where `_back_shield_outer(tz)` intersects `_back_upper_lo(b_th)` -> ZERO stubs!"""
    lo, hi = 0.25, 0.56
    for _ in range(24):
        mid = 0.5 * (lo + hi)
        if mid < _back_upper_lo(_back_shield_outer(mid)):
            lo = mid
        else:
            hi = mid
    return 0.5 * (lo + hi)


def _front_ab_top_tz():
    """Exact t_z where `_front_ab_outer(tz)` intersects `_front_upper_lo(ath)` -> ZERO overhang!"""
    lo, hi = 0.25, 0.52
    for _ in range(24):
        mid = 0.5 * (lo + hi)
        if mid < _front_upper_lo(_front_ab_outer(mid)):
            lo = mid
        else:
            hi = mid
    return 0.5 * (lo + hi)


def _cuirass_mat_index(theta, t_z):
    ath = abs(theta)
    if t_z < 0.105 or t_z > 0.90:
        return 0
    # FRONT
    if ath < 1.04:
        if 0.02 <= ath <= 0.97:
            z_hi = _front_upper_hi(ath)
            z_lo = _front_upper_lo(ath)
            if z_lo <= t_z <= z_hi:
                return 1
            if 0.11 <= t_z <= z_lo and ath <= _front_ab_outer(t_z):
                # Carve out the small triangular dark-steel corner outside the curved lower J-wave (Crop 2!)
                if t_z < 0.215:
                    u_j = max(0.0, min(1.0, (t_z - 0.115) / 0.100))
                    max_ath_j = 0.025 + 0.270 * (u_j ** 0.48)
                    if ath > max_ath_j:
                        return 0
                return 1
        return 0
    # BACK
    if ath > 2.34:
        b_th = math.pi - ath
        if 0.02 <= b_th <= 0.755:
            z_hi = _back_upper_hi(b_th)
            z_lo = _back_upper_lo(b_th)
            if z_lo <= t_z <= z_hi:
                return 1
        if 0.11 <= t_z <= 0.56 and b_th <= _back_shield_outer(t_z):
            if t_z <= _back_upper_lo(b_th):
                # Carve out the small triangular dark-steel corner outside the lower-back J-wave (SS6!)
                if t_z < 0.215:
                    u_jb = max(0.0, min(1.0, (t_z - 0.112) / 0.103))
                    max_bth_j = 0.020 + 0.258 * (u_jb ** 0.52)
                    if b_th > max_bth_j:
                        return 0
                return 1
        return 0
    return 0


def _crimson_edge_depth(theta, t_z):
    """
    Returns normalized interior depth `[0.0 .. 1.0]` inside each crimson leather panel:
      0.0 right at the forged steel trim edge -> deep burgundy/black vignette shadow!
      1.0 in the center of the leather pillow -> rich highlighted crimson!
    """
    ath = abs(theta)
    if ath < 1.04 and 0.01 <= ath <= 0.98:
        z_hi = _front_upper_hi(ath)
        z_lo = _front_upper_lo(ath)
        if z_lo <= t_z <= z_hi:
            d = min((ath - 0.02) * 0.42, (0.97 - ath) * 0.42, t_z - z_lo, z_hi - t_z)
            return max(0.0, min(1.0, d / 0.095))
        if 0.105 <= t_z <= z_lo and ath <= _front_ab_outer(t_z) + 0.02:
            d = min((ath - 0.02) * 0.45, (_front_ab_outer(t_z) - ath) * 0.45, t_z - 0.105, z_lo - t_z)
            return max(0.0, min(1.0, d / 0.075))
    elif ath > 2.20:
        b_th = math.pi - ath
        z_hi = _back_upper_hi(b_th)
        z_lo = _back_upper_lo(b_th)
        if 0.01 <= b_th <= 0.90 and z_lo <= t_z <= z_hi:
            d = min((b_th - 0.02) * 0.42, (0.88 - b_th) * 0.42, t_z - z_lo, z_hi - t_z)
            return max(0.0, min(1.0, d / 0.090))
        if 0.105 <= t_z <= z_lo and b_th <= _back_shield_outer(t_z) + 0.02:
            d = min((_back_shield_outer(t_z) - b_th) * 0.45, t_z - 0.105, z_lo - t_z)
            return max(0.0, min(1.0, d / 0.085))
    return 1.0


def _armhole_r2(p, cfg):
    """Normalized squared radius inside lateral armhole ellipse (< 1.0 = inside hole)."""
    if abs(p.x) < cfg["rx_chest"] * 0.58:
        return 99.0
    dy = (p.y - cfg["arm_y"]) / (cfg["arm_r"] * 1.16)
    dz = (p.z - (cfg["arm_z"] - 0.006)) / (cfg["arm_r"] * 1.18)
    return dy * dy + dz * dz


# ---------------------------------------------------------------------------
# Sculpted Variable-Width Gothic Forged Rib + Sharp Thorn Cusps
# ---------------------------------------------------------------------------
def _smoothstep(x):
    x = max(0.0, min(1.0, x))
    return x * x * (3.0 - 2.0 * x)


def _add_gothic_rib(bm, pts, normals, w_fn, h_fn, closed=False, taper_start=0.0, taper_end=0.0):
    """
    Sweeps a crisp, faceted forged-silver Gothic ridge profile along `pts` using
    continuous width `w_fn(u)` and height `h_fn(u)`.
      - `closed=True`: seamlessly bridges last ring to ring 0 with cyclic tangents (ZERO seam!).
      - `taper_start` / `taper_end`: smoothly melts height/width into parent steel at junctions
        so overlapping intersections look forged from one piece (ZERO flat cut ends!).
    """
    if closed and len(pts) > 2 and (pts[0] - pts[-1]).length < 1e-4:
        pts = pts[:-1]
        normals = normals[:-1]
    n = len(pts)
    if n < 2:
        return
    # Crisp architectural Gothic ridge: sunken shadow base -> angled chamfer -> sharp crest
    prof_u = [-1.00, -0.72, -0.14, 0.14, 0.72, 1.00]
    prof_v = [-0.28,  0.38,  1.00, 1.00, 0.38, -0.28]
    np_p = len(prof_u)

    rings = []
    for i in range(n):
        u = i / n if closed else i / (n - 1)
        p = pts[i]
        nrm = normals[i].normalized()
        if closed:
            p_prev = pts[(i - 1) % n]
            p_next = pts[(i + 1) % n]
        else:
            p_prev = pts[max(0, i - 1)]
            p_next = pts[min(n - 1, i + 1)]
        tang = p_next - p_prev
        tang = Vector((1, 0, 0)) if tang.length < 1e-6 else tang.normalized()
        side = tang.cross(nrm)
        side = Vector((1, 0, 0)) if side.length < 1e-5 else side.normalized()

        rw = max(0.0005, w_fn(u))
        rh = max(0.0005, h_fn(u))
        sink = 0.0
        if not closed:
            if taper_start > 1e-4 and u < taper_start:
                k = _smoothstep(u / taper_start)
                rw *= (0.45 + 0.55 * k)
                rh *= (0.18 + 0.82 * k)
                sink = -0.0014 * (1.0 - k)
            if taper_end > 1e-4 and (1.0 - u) < taper_end:
                k = _smoothstep((1.0 - u) / taper_end)
                rw *= (0.45 + 0.55 * k)
                rh *= (0.18 + 0.82 * k)
                sink = min(sink, -0.0014 * (1.0 - k))

        ring = []
        for pu, pv in zip(prof_u, prof_v):
            pt = p + side * (pu * rw) + nrm * (pv * rh + sink)
            ring.append(bm.verts.new(pt))
        rings.append(ring)

    seg_count = n if closed else (n - 1)
    for i in range(seg_count):
        i2 = (i + 1) % n
        for k in range(np_p):
            k2 = (k + 1) % np_p
            bm.faces.new((rings[i][k], rings[i2][k], rings[i2][k2], rings[i][k2]))
    if not closed:
        bm.faces.new(rings[0][::-1])
        bm.faces.new(rings[-1])


def _surf_curve(thetas, t_zs, cfg, rig_id, extra_off=0.0018):
    pts, nrms = [], []
    for th, tz in zip(thetas, t_zs):
        p = _torso_point(th, tz, cfg, rig_id=rig_id, extra_off=extra_off)
        p_out = _torso_point(th, tz, cfg, rig_id=rig_id, extra_off=extra_off + 0.010)
        pts.append(p)
        nrms.append((p_out - p).normalized())
    return pts, nrms


def _add_wave_hook(bm, segs, sgn, cfg, rig_id, w_base=0.0068, h_base=0.0046,
                   extra_off=0.0022, samples=14, back=False, taper_start=0.14):
    """
    Sweeps a genuine CURLED GOTHIC WAVE/HOOK tendril along one or more cubic Bézier
    segments `[(p0, p1, p2, p3), ...]` in `(abs_theta, t_z)` space, mirrored symmetrically
    by `sgn in (-1.0, +1.0)`. `taper_start` melts the root smoothly into its parent rib!
    """
    raw_th, raw_tz = _sample_piecewise_bezier(segs, samples_per_seg=samples)
    if back:
        ths = [sgn * (math.pi - x) for x in raw_th]
    else:
        ths = [sgn * x for x in raw_th]
    pts, nrms = _surf_curve(ths, raw_tz, cfg, rig_id, extra_off=extra_off)
    _add_gothic_rib(
        bm, pts, nrms,
        w_fn=lambda u: max(0.0004, w_base * ((1.0 - u) ** 0.86)),
        h_fn=lambda u: max(0.0004, h_base * ((1.0 - u) ** 0.76)),
        taper_start=taper_start,
    )


def _add_leather_tab_strap(bm_str, bm_bkl, th_lo, tz_lo, th_hi, tz_hi, sgn, cfg, rig_id,
                           half_w=0.0092, thick=0.0032, rivet_u=0.22):
    """
    Creates a clean rounded-tip leather shoulder tab strap (matching SS4 / Crop 3 / SS6)
    with a perfectly centered steel rivet on the rounded lower lobe (ZERO diagonal cut!).
    """
    n_s = 14
    ths = [sgn * (th_lo + (i / (n_s - 1)) * (th_hi - th_lo)) for i in range(n_s)]
    tzs = [tz_lo + (i / (n_s - 1)) * (tz_hi - tz_lo) for i in range(n_s)]
    pts, nrms = _surf_curve(ths, tzs, cfg, rig_id, extra_off=0.0024)

    def _w_tab(u):
        # Semicircular rounded bottom tip at u=0..0.24, full width strap above!
        if u < 0.24:
            k = u / 0.24
            return max(0.0012, half_w * math.sqrt(max(0.0, 1.0 - ((1.0 - k) ** 2))))
        return half_w

    _add_gothic_rib(
        bm_str, pts, nrms,
        w_fn=_w_tab,
        h_fn=lambda u: thick * (0.65 + 0.35 * _smoothstep(u / 0.18)),
        taper_end=0.14,
    )
    # Place steel rivet EXACTLY on the centerline of the rounded lower lobe!
    idx_r = max(1, min(n_s - 2, int(round(rivet_u * (n_s - 1)))))
    _add_rivet(bm_bkl, pts[idx_r] + nrms[idx_r] * (thick * 0.92), nrms[idx_r], radius=0.0035, height=0.0023)


def _add_side_clamshell_strap(bm_str, bm_bkl, tz_s, sgn, cfg, rig_id):
    """
    1:1 Side Reference leather clamshell strap spanning the vertical split at ath = pi/2:
      - Flat beveled leather strap with clean rounded/lanceolate ends (ZERO pin tips!)
      - Two anchor steel rivets on the rounded rear & front bases
      - Slender forged steel rectangular pin-buckle centered over the vertical clamshell seam
      - Snug leather keeper loop flanking the buckle on the rear side
    """
    n_s = 22
    th_start = 0.5 * math.pi - 0.34   # front flank anchor
    th_end = 0.5 * math.pi + 0.36     # rear flank anchor
    ths = [sgn * (th_start + (i / (n_s - 1)) * (th_end - th_start)) for i in range(n_s)]
    pts, nrms = _surf_curve(ths, [tz_s] * n_s, cfg, rig_id, extra_off=0.0064)

    def _w_strap(u):
        # Smooth rounded-lanceolate ends at u=0..0.14 and u=0.86..1.0, crisp uniform width in middle!
        if u < 0.14:
            k = u / 0.14
            return max(0.0014, 0.0074 * math.sqrt(max(0.0, 1.0 - ((1.0 - k) ** 2))))
        if u > 0.86:
            k = (1.0 - u) / 0.14
            return max(0.0014, 0.0074 * math.sqrt(max(0.0, 1.0 - ((1.0 - k) ** 2))))
        return 0.0074

    # Flat beveled strap profile (sleeker than Gothic ridge!)
    prof_u = [-1.00, -0.82, 0.82, 1.00]
    prof_v = [-0.25,  1.00, 1.00, -0.25]
    rings = []
    for i in range(n_s):
        u = i / (n_s - 1)
        p = pts[i]
        nrm = nrms[i].normalized()
        tang = (pts[min(n_s - 1, i + 1)] - pts[max(0, i - 1)]).normalized()
        side = tang.cross(nrm)
        side = Vector((0, 0, 1)) if side.length < 1e-5 else side.normalized()
        rw = _w_strap(u)
        rh = 0.0024
        rings.append([bm_str.verts.new(p + side * (pu * rw) + nrm * (pv * rh)) for pu, pv in zip(prof_u, prof_v)])
    for i in range(n_s - 1):
        for k in range(4):
            k2 = (k + 1) % 4
            bm_str.faces.new((rings[i][k], rings[i + 1][k], rings[i + 1][k2], rings[i][k2]))
    bm_str.faces.new(rings[0][::-1])
    bm_str.faces.new(rings[-1])

    # Small steel anchor rivets on BOTH rounded ends of the leather strap
    for idx_r in (2, n_s - 3):
        _add_rivet(bm_bkl, pts[idx_r] + nrms[idx_r] * 0.0024, nrms[idx_r], radius=0.0024, height=0.0016)

    # Slender forged steel rectangular pin-buckle right over the vertical clamshell split (ath = pi/2)
    p_bk = _torso_point(sgn * 0.5 * math.pi, tz_s, cfg, rig_id=rig_id, extra_off=0.0082)
    n_bk = (_torso_point(sgn * 0.5 * math.pi, tz_s, cfg, rig_id=rig_id, extra_off=0.018) - p_bk).normalized()
    up_v = Vector((0, 0, 1))
    tang_v = up_v.cross(n_bk).normalized()
    rot_m = Matrix((tang_v, n_bk, up_v)).transposed().to_4x4()
    # Sleek slender buckle bars + central prong (matches Side Reference proportions!)
    for bx, bz, sx, sz in (
        ( 0.0000,  0.0086, 0.0110, 0.0014),  # top bar
        ( 0.0000, -0.0086, 0.0110, 0.0014),  # bottom bar
        (-0.0100,  0.0000, 0.0014, 0.0086),  # rear bar
        ( 0.0100,  0.0000, 0.0014, 0.0086),  # front roller bar
        ( 0.0005,  0.0000, 0.0085, 0.0010),  # slender center tongue pin!
    ):
        m_bar = Matrix.Translation(p_bk + tang_v * bx + up_v * bz) @ rot_m @ Matrix.Diagonal((sx, 0.0016, sz, 1.0))
        bmesh.ops.create_cube(bm_bkl, size=2.0, matrix=m_bar)
    # Snug leather keeper loop flanking the buckle on the rear side
    m_kp = Matrix.Translation(p_bk + tang_v * (-0.0165 * sgn)) @ rot_m @ Matrix.Diagonal((0.0028, 0.0036, 0.0088, 1.0))
    bmesh.ops.create_cube(bm_str, size=2.0, matrix=m_kp)


def _add_gothic_thorn(bm, th0, tz0, d_th, d_tz, cfg, rig_id, r_base=0.0068, h_base=0.0048, steps=9):
    """Legacy simple thorn helper (kept for backwards compatibility)."""
    ths, tzs = [], []
    for i in range(steps):
        u = i / (steps - 1)
        ths.append(th0 + d_th * u)
        tzs.append(tz0 + d_tz * (u ** 1.15))
    pts, nrms = _surf_curve(ths, tzs, cfg, rig_id, extra_off=0.0018)
    _add_gothic_rib(
        bm, pts, nrms,
        w_fn=lambda u: r_base * ((1.0 - u) ** 0.85),
        h_fn=lambda u: h_base * ((1.0 - u) ** 0.75),
    )


def _add_rivet(bm, pos, nrm, radius=0.0044, height=0.0028):
    up = nrm.normalized()
    ref = Vector((0, 0, 1)) if abs(up.z) < 0.9 else Vector((1, 0, 0))
    tx = up.cross(ref).normalized()
    ty = up.cross(tx).normalized()
    rot_m = Matrix((tx, ty, up)).transposed().to_4x4()
    mat = Matrix.Translation(pos) @ rot_m @ Matrix.Diagonal((radius, radius, height, 1.0))
    bmesh.ops.create_icosphere(bm, subdivisions=2, radius=1.0, matrix=mat)


# ---------------------------------------------------------------------------
# Part 1: Anatomical Cuirass (Smooth Armhole Cutout) + Standing Leather Gorget
#         + Unified Gothic Filigree Scrollwork + Side Clamshell Straps/Buckles
# ---------------------------------------------------------------------------
def build_cuirass_and_filigree(cfg, mats, col, prefix, rig_id="girl"):
    objs = []

    # 1) High-Res Main Cuirass Shell (n_u=128, n_z=64 -> ultra-crisp panel edges & lames!)
    #    Includes `CrimsonEdgeShadow` color layer + physical 2.4mm leather pillow recess at borders!
    bm = bmesh.new()
    edge_col_layer = bm.loops.layers.color.new("CrimsonEdgeShadow")
    n_u = 128
    n_z = 64
    grid = []
    depth_grid = []
    for iz in range(n_z):
        tz = iz / (n_z - 1)
        row = []
        drow = []
        for iu in range(n_u):
            th = (iu / n_u) * 2.0 * math.pi - math.pi
            d_crim = _crimson_edge_depth(th, tz)
            # Subtle physical pillow recess right where crimson leather tucks under steel filigree!
            is_crim = (_cuirass_mat_index(th, tz) == 1)
            recess = (-0.0026 * ((1.0 - d_crim) ** 1.6)) if is_crim else 0.0
            # Seal top gorget edge inward smoothly beneath the standing leather collar (ZERO top gap!)
            neck_tuck = -0.0085 * _smoothstep((tz - 0.94) / 0.06) if tz > 0.94 else 0.0
            p = _torso_point(th, tz, cfg, rig_id=rig_id, extra_off=recess + neck_tuck)
            row.append(bm.verts.new(p))
            drow.append(d_crim)
        grid.append(row)
        depth_grid.append(drow)

    for iz in range(n_z - 1):
        tz_mid = (iz + 0.5) / (n_z - 1)
        for iu in range(n_u):
            iu2 = (iu + 1) % n_u
            v00, v01 = grid[iz][iu], grid[iz][iu2]
            v11, v10 = grid[iz + 1][iu2], grid[iz + 1][iu]
            fc = (v00.co + v01.co + v11.co + v10.co) * 0.25
            if _armhole_r2(fc, cfg) < 1.0:
                continue
            th_mid = ((iu + 0.5) / n_u) * 2.0 * math.pi - math.pi
            f = bm.faces.new((v00, v01, v11, v10))
            m_idx = _cuirass_mat_index(th_mid, tz_mid)
            f.material_index = m_idx
            ds = (depth_grid[iz][iu], depth_grid[iz][iu2], depth_grid[iz + 1][iu2], depth_grid[iz + 1][iu])
            for lp, dv in zip(f.loops, ds):
                if m_idx == 1:
                    # Deep burgundy-black border shading -> rich luminous crimson center!
                    sh = 0.16 + 0.84 * (dv ** 0.62)
                    lp[edge_col_layer] = (sh, sh * 0.82, sh * 0.82, 1.0)
                else:
                    lp[edge_col_layer] = (1.0, 1.0, 1.0, 1.0)

    # Remove unused verts inside armhole cutouts
    dead = [v for v in bm.verts if not v.link_faces]
    if dead:
        bmesh.ops.delete(bm, geom=dead, context='VERTS')

    # CRITICAL FIX FOR SS5 & TOP CLOSURE:
    # Snap armhole boundary vertices smoothly onto the exact oval (ry_h, rz_h) + project X cleanly
    # onto the torso surface -> 100% glass-smooth armhole with ZERO jagged staircase!
    arm_zc = cfg["arm_z"] - 0.006
    ry_h = cfg["arm_r"] * 1.16
    rz_h = cfg["arm_r"] * 1.18
    bm.edges.ensure_lookup_table()
    arm_bverts = [
        v for v in bm.verts
        if v.is_boundary and abs(v.co.x) > cfg["rx_chest"] * 0.52 and 0.45 < _armhole_r2(v.co, cfg) < 2.15
    ]
    for _ in range(5):
        for v in arm_bverts:
            side = 1.0 if v.co.x >= 0.0 else -1.0
            dy = v.co.y - cfg["arm_y"]
            dz = v.co.z - arm_zc
            ang = math.atan2(dz / rz_h, dy / ry_h)
            target_y = cfg["arm_y"] + math.cos(ang) * (ry_h * 0.98)
            target_z = arm_zc + math.sin(ang) * (rz_h * 0.98)
            tz_est = max(0.05, min(0.96, (target_z - cfg["z_bot"]) / (cfg["z_neck"] - cfg["z_bot"])))
            th_est = side * (0.5 * math.pi + math.atan2(target_y - cfg["cy_chest"], cfg["rx_chest"]) * 0.85)
            p_s = _torso_point(th_est, tz_est, cfg, rig_id=rig_id, extra_off=0.0)
            v.co.x = v.co.x * 0.25 + p_s.x * 0.75
            v.co.y = v.co.y * 0.15 + target_y * 0.85
            v.co.z = v.co.z * 0.15 + target_z * 0.85
    # Guarantee ZERO crimson leather faces ever bleed into the armhole boundary ring (Girl & Man!)
    for v in arm_bverts:
        for f in v.link_faces:
            f.material_index = 0

    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    ob_cuirass = _make_obj(f"{prefix}_Cuirass", bm, mats["dark_steel"], col)
    ob_cuirass.data.materials.append(mats["crimson"])
    mod_sol = ob_cuirass.modifiers.new("Solidify", "SOLIDIFY")
    mod_sol.thickness = 0.0055
    mod_sol.offset = -1.0
    mod_sol.use_rim = True
    deps = bpy.context.evaluated_depsgraph_get()
    m_new = bpy.data.meshes.new_from_object(ob_cuirass.evaluated_get(deps))
    ob_cuirass.modifiers.clear()
    old_m = ob_cuirass.data
    ob_cuirass.data = m_new
    bpy.data.meshes.remove(old_m)
    _set_smooth(ob_cuirass, 62.0)
    objs.append(ob_cuirass)

    # Separate SEAMLESS (`closed=True`, NO Solidify distortion!) beveled dark-steel armhole rim
    # wrapping and sealing BOTH smooth oval openings -> fixes SS5 seam & jagged edge 100%!
    bm_armrim = bmesh.new()
    for side in (-1.0, 1.0):
        n_ar = 48
        ar_pts, ar_nrms = [], []
        for i in range(n_ar):
            ang = (i / n_ar) * 2.0 * math.pi
            yy = cfg["arm_y"] + math.cos(ang) * ry_h
            zz = arm_zc + math.sin(ang) * rz_h
            tz_est = max(0.05, min(0.96, (zz - cfg["z_bot"]) / (cfg["z_neck"] - cfg["z_bot"])))
            th_est = side * (0.5 * math.pi + math.atan2(yy - cfg["cy_chest"], cfg["rx_chest"]) * 0.85)
            p_s = _torso_point(th_est, tz_est, cfg, rig_id=rig_id, extra_off=0.0012)
            ar_pts.append(Vector((p_s.x, yy, zz)))
            ar_nrms.append(Vector((side * 0.88, (yy - cfg["arm_y"]) * 2.2, (zz - arm_zc) * 2.2)).normalized())
        _add_gothic_rib(bm_armrim, ar_pts, ar_nrms, w_fn=lambda u: 0.0072, h_fn=lambda u: 0.0046, closed=True)
    bmesh.ops.recalc_face_normals(bm_armrim, faces=bm_armrim.faces)
    ob_armrim = _make_obj(f"{prefix}_ArmRim", bm_armrim, mats["steel"], col)
    _set_smooth(ob_armrim, 62.0)
    objs.append(ob_armrim)

    # 2) REAL STANDING MEDIEVAL SPLIT-FRONT LEATHER GORGET COLLAR (1:1 to reference crop!)
    #    Features the iconic curved front throat notch (`split-front`) + rolled stitched top piping!
    bm_col = bmesh.new()
    n_cu = 72
    col_prof = [
        (-0.008, -0.008),  # inner lower tuck inside steel gorget
        ( 0.003, -0.006),  # outer lower tuck inside steel gorget
        ( 0.002,  0.010),  # snug lower leather wall
        ( 0.000,  0.022),  # upright slightly inward-hugging wall
        (-0.001,  0.027),  # subtle horizontal stitch groove
        ( 0.001,  0.031),  # soft rolled top piping outer cheek
        (-0.001,  0.036),  # rolled top piping crest (snug, zero outward flare!)
        (-0.005,  0.035),  # top-inner curve
        (-0.008,  0.028),  # inner piping tuck
        (-0.008,  0.012),  # inner collar lining
    ]
    n_cp = len(col_prof)
    col_rings = []
    for iu in range(n_cu):
        th = (iu / n_cu) * 2.0 * math.pi - math.pi
        ath = abs(th)
        p_rim = _torso_point(th, 0.96, cfg, rig_id=rig_id, extra_off=-0.005)
        p_out = _torso_point(th, 0.96, cfg, rig_id=rig_id, extra_off=0.005)
        n_rad = (p_out - p_rim).normalized()
        # Iconic split-front U-notch at exact center throat: smooth rounded collar lobes curving down!
        front_notch = 0.84 * math.exp(-((ath / 0.24) ** 2.6))
        h_scale = max(0.08, 0.96 + 0.16 * max(0.0, -math.cos(th)) - front_notch)
        ring = []
        for dr, dz in col_prof:
            pt = p_rim + n_rad * dr + Vector((0, 0, dz * h_scale))
            ring.append(bm_col.verts.new(pt))
        col_rings.append(ring)
    for iu in range(n_cu):
        iu2 = (iu + 1) % n_cu
        for ip in range(n_cp):
            ip2 = (ip + 1) % n_cp
            bm_col.faces.new((col_rings[iu][ip], col_rings[iu2][ip], col_rings[iu2][ip2], col_rings[iu][ip2]))
    # Inner dark-leather neck lining ring closing the top opening cleanly around the base of the neck!
    inner_rings = []
    for r_in, z_in in ((0.000, -0.008), (-0.014, -0.012), (-0.028, -0.016), (-0.036, -0.028)):
        ir = []
        for iu in range(n_cu):
            th = (iu / n_cu) * 2.0 * math.pi - math.pi
            p_rim = _torso_point(th, 0.96, cfg, rig_id=rig_id, extra_off=-0.008 + r_in)
            ir.append(bm_col.verts.new(p_rim + Vector((0, 0, z_in))))
        inner_rings.append(ir)
    for ir_i in range(len(inner_rings) - 1):
        for iu in range(n_cu):
            iu2 = (iu + 1) % n_cu
            bm_col.faces.new((inner_rings[ir_i][iu], inner_rings[ir_i][iu2],
                              inner_rings[ir_i + 1][iu2], inner_rings[ir_i + 1][iu]))
    # Close inner neck floor cap in dark leather so top-down views NEVER see hollow red solidify interior!
    ctr_cap = sum((v.co for v in inner_rings[-1]), Vector((0, 0, 0))) / n_cu
    v_cap = bm_col.verts.new(ctr_cap + Vector((0, 0, -0.015)))
    for iu in range(n_cu):
        iu2 = (iu + 1) % n_cu
        bm_col.faces.new((inner_rings[-1][iu], inner_rings[-1][iu2], v_cap))
    bmesh.ops.recalc_face_normals(bm_col, faces=bm_col.faces)
    ob_col = _make_obj(f"{prefix}_Collar", bm_col, mats["leather"], col)
    _set_smooth(ob_col, 48.0)
    objs.append(ob_col)

    # 3) UNIFIED FORGED SILVER-STEEL GOTHIC SCROLLWORK (1:1 to Dream-Loop Front & Back!)
    bm_fil = bmesh.new()

    # 3a) Thick Beveled Silver-Steel Bottom Fauld Border + Upper Fauld Bead + Rivets (SEAMLESS closed=True!)
    ths_360 = [(i / 84) * 2.0 * math.pi - math.pi for i in range(84)]
    pts, nrms = _surf_curve(ths_360, [0.018] * 84, cfg, rig_id, extra_off=0.0018)
    _add_gothic_rib(bm_fil, pts, nrms, w_fn=lambda u: 0.0098, h_fn=lambda u: 0.0058, closed=True)
    pts2, nrms2 = _surf_curve(ths_360, [0.105] * 84, cfg, rig_id, extra_off=0.0014)
    _add_gothic_rib(bm_fil, pts2, nrms2, w_fn=lambda u: 0.0056, h_fn=lambda u: 0.0038, closed=True)
    for i in range(0, 84, 7):
        if abs(abs(ths_360[i]) - 0.5 * math.pi) < 0.14:
            continue  # keep vertical clamshell split clear of rivets!
        p_r = _torso_point(ths_360[i], 0.062, cfg, rig_id=rig_id, extra_off=0.0022)
        n_r = (_torso_point(ths_360[i], 0.062, cfg, rig_id=rig_id, extra_off=0.012) - p_r).normalized()
        _add_rivet(bm_fil, p_r, n_r, radius=0.0038, height=0.0026)

    # 3b) Sculpted Silver-Steel Gorget Rim framing the standing leather collar (SEAMLESS closed=True!)
    pts, nrms = _surf_curve(ths_360, [0.955] * 84, cfg, rig_id, extra_off=0.0020)
    _add_gothic_rib(bm_fil, pts, nrms, w_fn=lambda u: 0.0082, h_fn=lambda u: 0.0050, closed=True)

    # 3c) FRONT GOTHIC TREE/CROSS SCROLLWORK (100% FUSED INTERSECTIONS — SS1, SS2, SS3 FIXED!)
    # Single UNBROKEN central sternum spine from waist V (0.015) all the way up to throat finial (0.905)
    # -> eliminates the SS1 junction step completely!
    tz_sp = [0.015 + (i / 52) * 0.890 for i in range(53)]
    pts, nrms = _surf_curve([0.0] * 53, tz_sp, cfg, rig_id, extra_off=0.0024)
    def _spine_w(u):
        # u=0 -> tz=0.015, u=0.55 -> mid-chest diamond (tz=0.505), u=0.79 -> Y-fork (tz=0.72), u=1.0 -> finial (0.905)
        if u > 0.79:
            uf = (u - 0.79) / 0.21
            return 0.0108 * ((1.0 - uf) ** 0.72) + 0.0012
        return (
            0.0092
            + 0.0092 * math.exp(-(((u - 0.55) / 0.11) ** 2))
            + 0.0032 * math.exp(-(((u - 0.78) / 0.09) ** 2))
            - 0.0055 * ((1.0 - u) ** 3.2)
        )
    def _spine_h(u):
        if u > 0.79:
            uf = (u - 0.79) / 0.21
            return 0.0062 * ((1.0 - uf) ** 0.65) + 0.0012
        return 0.0062 + 0.0024 * math.exp(-(((u - 0.55) / 0.12) ** 2))
    _add_gothic_rib(bm_fil, pts, nrms, w_fn=_spine_w, h_fn=_spine_h, taper_start=0.04, taper_end=0.06)

    tz_ab_top = _front_ab_top_tz()
    for sgn in (-1.0, 1.0):
        # 1+2) SINGLE UNBROKEN CONTINUOUS FRONT CHEST LOOP:
        #      Sternum Y-fork (0.0, 0.72) -> upper arch -> outer chest -> TRIPLE-SCALLOPED lower arch -> sternum (0.0, 0.505)!
        #      Fixes SS2 (ZERO side thickness step!) AND SS1/SS3 (melts seamlessly into central sternum spine!)
        rev_front_lo = [(p3, p2, p1, p0) for (p0, p1, p2, p3) in reversed(_FRONT_LO_SEGS)]
        front_loop_segs = (
            _FRONT_HI_SEGS
            + [((0.97, 0.745), (0.99, 0.680), (0.99, 0.610), (0.97, 0.545))]
            + rev_front_lo
        )
        fl_th_raw, fl_tz_raw = _sample_piecewise_bezier(front_loop_segs, 14)
        ths = [sgn * x for x in fl_th_raw]
        pts, nrms = _surf_curve(ths, fl_tz_raw, cfg, rig_id, extra_off=0.0023)
        _add_gothic_rib(
            bm_fil, pts, nrms,
            w_fn=lambda u: 0.0086 * (0.90 + 0.14 * math.sin(u * math.pi)),
            h_fn=lambda u: 0.0058,
            taper_start=0.05, taper_end=0.05,
        )

        # 3) CROP 1 — ICONIC CURLED CRESCENT WAVE HOOK on central sternum spine!
        _add_wave_hook(
            bm_fil,
            [((0.004, 0.562), (0.112, 0.578), (0.146, 0.625), (0.092, 0.668))],
            sgn, cfg, rig_id, w_base=0.0076, h_base=0.0052, extra_off=0.0024, samples=16, taper_start=0.16,
        )
        # Upper chest curled eyebrow/wave hook hugging beneath the upper chest arch (curls inward!)
        _add_wave_hook(
            bm_fil,
            [((0.42, _front_upper_hi(0.42)), (0.37, _front_upper_hi(0.37) - 0.036),
              (0.31, _front_upper_hi(0.31) - 0.044), (0.25, _front_upper_hi(0.25) - 0.026))],
            sgn, cfg, rig_id, w_base=0.0060, h_base=0.0044, extra_off=0.0023, samples=14, taper_start=0.16,
        )
        # Outer chest lateral inward-pointing Gothic wave cusp (mid-outer edge near armhole!)
        _add_wave_hook(
            bm_fil,
            [((0.975, 0.695), (0.940, 0.665), (0.908, 0.652), (0.875, 0.650))],
            sgn, cfg, rig_id, w_base=0.0062, h_base=0.0044, extra_off=0.0023, samples=10, taper_start=0.18,
        )
        # Triple-scallop Cusp 1 & Cusp 2: CURLED WAVE CRESTS arcing cleanly into the crimson chest!
        _add_wave_hook(
            bm_fil,
            [((0.305, 0.456), (0.328, 0.482), (0.348, 0.502), (0.374, 0.514))],
            sgn, cfg, rig_id, w_base=0.0066, h_base=0.0048, extra_off=0.0023, samples=12, taper_start=0.18,
        )
        _add_wave_hook(
            bm_fil,
            [((0.675, 0.436), (0.698, 0.464), (0.718, 0.488), (0.744, 0.502))],
            sgn, cfg, rig_id, w_base=0.0068, h_base=0.0050, extra_off=0.0023, samples=12, taper_start=0.18,
        )

        # 4) CROP 2 (SS3 FIXED!) — STRAIGHT ANGULAR OUTER FRAME + SEPARATE CURVED J/U-WAVE TRACERY!
        # 4a) Straight/angular outer Gothic shield border melting cleanly into fauld bead & chest arch!
        ab_straight_segs = [
            ((0.305, 0.102), (0.305, 0.185), (0.305, 0.260), (0.305, 0.338)),
            ((0.305, 0.338), (0.365, 0.368), (0.430, 0.415), (0.492, tz_ab_top + 0.004)),
        ]
        abs_th, abs_tz = _sample_piecewise_bezier(ab_straight_segs, 14)
        pts_as, nrms_as = _surf_curve([sgn * x for x in abs_th], abs_tz, cfg, rig_id, extra_off=0.0022)
        _add_gothic_rib(
            bm_fil, pts_as, nrms_as,
            w_fn=lambda u: 0.0074 * (0.88 + 0.14 * math.sin(u * math.pi)),
            h_fn=lambda u: 0.0050,
            taper_start=0.08, taper_end=0.09,
        )
        # 4b) Parallel outer framing rib creating the dark openwork channel on the flanks!
        ab_outer_segs = [
            ((0.365, 0.102), (0.365, 0.205), (0.370, 0.295), (0.395, 0.370)),
            ((0.395, 0.370), (0.445, 0.405), (0.505, 0.430), (0.562, 0.452)),
        ]
        abo_th, abo_tz = _sample_piecewise_bezier(ab_outer_segs, 14)
        pts_ao, nrms_ao = _surf_curve([sgn * x for x in abo_th], abo_tz, cfg, rig_id, extra_off=0.0019)
        _add_gothic_rib(
            bm_fil, pts_ao, nrms_ao,
            w_fn=lambda u: 0.0056 * (0.86 + 0.14 * math.sin(u * math.pi)),
            h_fn=lambda u: 0.0040,
            taper_start=0.08, taper_end=0.10,
        )
        # 4c) SEPARATE CURVED J/U-WAVE TRACERY inside lower abdomen corner (SS3 FIXED!):
        #     Sweeps from sternum -> arcs smoothly -> merges tangentially UP into vertical wall (ZERO cut end!)
        ab_wave_segs = [
            ((0.004, 0.116), (0.145, 0.122), (0.268, 0.150), (0.298, 0.218)),
            ((0.298, 0.218), (0.304, 0.236), (0.305, 0.254), (0.305, 0.272)),
        ]
        abw_th, abw_tz = _sample_piecewise_bezier(ab_wave_segs, 14)
        pts_aw, nrms_aw = _surf_curve([sgn * x for x in abw_th], abw_tz, cfg, rig_id, extra_off=0.0022)
        _add_gothic_rib(
            bm_fil, pts_aw, nrms_aw,
            w_fn=lambda u: 0.0064 * (0.88 + 0.14 * math.sin(u * math.pi)),
            h_fn=lambda u: 0.0046,
            taper_start=0.08, taper_end=0.16,
        )
        # Smooth tangential inward-curled wave-hook (SS3 FIXED — ZERO broken triangle / ZERO 110° kink!)
        _add_wave_hook(
            bm_fil,
            [((0.288, 0.194), (0.276, 0.220), (0.248, 0.235), (0.214, 0.242))],
            sgn, cfg, rig_id, w_base=0.0058, h_base=0.0042, extra_off=0.0023, samples=14, taper_start=0.20,
        )

        # Diagonal forged silver buttress sweeping smoothly from Cusp 2 (th=0.68) ALL THE WAY
        # into the front vertical clamshell border (ath = pi/2 - 0.044, tz = 0.375) -> exact match to Side Ref!
        th_cl_front = 0.5 * math.pi - 0.044
        diag_segs = [
            ((0.68, 0.445), (0.94, 0.405), (1.24, 0.372), (th_cl_front, 0.375)),
        ]
        dg_th, dg_tz = _sample_piecewise_bezier(diag_segs, 16)
        pts_dg, nrms_dg = _surf_curve([sgn * x for x in dg_th], dg_tz, cfg, rig_id, extra_off=0.0022)
        _add_gothic_rib(
            bm_fil, pts_dg, nrms_dg,
            w_fn=lambda u: 0.0062 * (0.92 + 0.08 * math.sin(u * math.pi)),
            h_fn=lambda u: 0.0044,
            taper_start=0.10, taper_end=0.05,
        )

        # 5) CROP 3 (SS1 FIXED!) — SYMMETRIC CURLED S-WAVE GORGET COLLARBONE FILIGREE!
        #    Roots cleanly INSIDE the upper sternum finial (ath=0.003, tz=0.790) with taper_start=0.16
        #    -> ZERO floating cut ends in SS1!
        gorget_main_segs = [
            ((0.003, 0.790), (0.095, 0.870), (0.235, 0.905), (0.375, 0.918)),
            ((0.375, 0.918), (0.455, 0.924), (0.505, 0.935), (0.495, 0.952)),
        ]
        gm_th, gm_tz = _sample_piecewise_bezier(gorget_main_segs, 14)
        pts_gm, nrms_gm = _surf_curve([sgn * x for x in gm_th], gm_tz, cfg, rig_id, extra_off=0.0021)
        _add_gothic_rib(
            bm_fil, pts_gm, nrms_gm,
            w_fn=lambda u: 0.0048 * (1.0 - 0.56 * (u ** 1.4)),
            h_fn=lambda u: 0.0036 * (1.0 - 0.45 * (u ** 1.4)),
            taper_start=0.16, taper_end=0.10,
        )
        # Curled Wave Hook 1 (inner gorget barb curling down & inward — rooted cleanly inside branch!)
        _add_wave_hook(
            bm_fil,
            [((0.168, 0.889), (0.194, 0.865), (0.178, 0.844), (0.144, 0.834))],
            sgn, cfg, rig_id, w_base=0.0040, h_base=0.0031, extra_off=0.0020, samples=12, taper_start=0.24,
        )
        # Curled Wave Hook 2 (outer gorget barb curling down & inward like a breaking wave!)
        _add_wave_hook(
            bm_fil,
            [((0.320, 0.911), (0.342, 0.885), (0.320, 0.862), (0.280, 0.854))],
            sgn, cfg, rig_id, w_base=0.0042, h_base=0.0032, extra_off=0.0020, samples=12, taper_start=0.24,
        )

    # 3d) BACK GOTHIC SPINE, SCAPULA WINGS & LOWER SHIELD (1:1 MAX DETAIL TO SS6 REFERENCE!)
    # Single continuous back spine from inverted-Y base (0.555) up to nape finial (0.885)
    tz_bsp = [0.555 + (i / 24) * 0.330 for i in range(25)]
    pts, nrms = _surf_curve([math.pi] * 25, tz_bsp, cfg, rig_id, extra_off=0.0024)
    def _bsp_w(u):
        if u > 0.78:
            uf = (u - 0.78) / 0.22
            return 0.0095 * ((1.0 - uf) ** 0.75) + 0.0014
        return 0.0086 + 0.0072 * math.exp(-((u / 0.18) ** 2)) + 0.0038 * math.exp(-(((u - 0.76) / 0.14) ** 2))
    _add_gothic_rib(
        bm_fil, pts, nrms,
        w_fn=_bsp_w,
        h_fn=lambda u: 0.0058 * (1.0 - 0.55 * max(0.0, (u - 0.78) / 0.22)),
        taper_start=0.08, taper_end=0.10,
    )

    tz_shield_top = _back_shield_top_tz()
    for sgn in (-1.0, 1.0):
        # 1) SINGLE UNBROKEN CONTINUOUS BACK SCAPULA WING LOOP (SS6 exact silhouette, ZERO seams!):
        #    Upper spine -> arched scapula top -> outer wing -> double-scalloped lower arch -> inverted-Y spine!
        rev_back_lo = [(p3, p2, p1, p0) for (p0, p1, p2, p3) in reversed(_BACK_LO_SEGS)]
        back_loop_segs = (
            _BACK_HI_SEGS
            + [((0.76, 0.710), (0.78, 0.668), (0.78, 0.625), (0.76, 0.585))]
            + rev_back_lo
        )
        blp_th, blp_tz = _sample_piecewise_bezier(back_loop_segs, 14)
        ths = [sgn * (math.pi - bt) for bt in blp_th]
        pts, nrms = _surf_curve(ths, blp_tz, cfg, rig_id, extra_off=0.0023)
        _add_gothic_rib(
            bm_fil, pts, nrms,
            w_fn=lambda u: 0.0084 * (0.90 + 0.14 * math.sin(u * math.pi)),
            h_fn=lambda u: 0.0056,
            taper_start=0.05, taper_end=0.05,
        )

        # 2) SS6 BACK WAVE HOOKS (100% symmetrical, organically melted into parent arches!):
        # 2a) Upper-spine twin small curled wave-hooks flanking the mid-upper spine (SS6!)
        _add_wave_hook(
            bm_fil,
            [((0.004, 0.720), (0.068, 0.735), (0.092, 0.768), (0.060, 0.792))],
            sgn, cfg, rig_id, w_base=0.0054, h_base=0.0038, extra_off=0.0023, samples=12, back=True, taper_start=0.18,
        )
        # 2b) Upper scapula arch downward-inward curled wave-cusp (at b_th=0.34, exact match to SS6!)
        _add_wave_hook(
            bm_fil,
            [((0.35, _back_upper_hi(0.35)), (0.37, _back_upper_hi(0.35) - 0.032),
              (0.33, _back_upper_hi(0.35) - 0.054), (0.27, _back_upper_hi(0.35) - 0.058))],
            sgn, cfg, rig_id, w_base=0.0062, h_base=0.0044, extra_off=0.0023, samples=14, back=True, taper_start=0.18,
        )
        # 2c) Lower scapula Scallop 1 upward-curled wave crest (b_th=0.38, curling into crimson wing!)
        _add_wave_hook(
            bm_fil,
            [((0.36, 0.458), (0.385, 0.486), (0.398, 0.514), (0.372, 0.532))],
            sgn, cfg, rig_id, w_base=0.0064, h_base=0.0046, extra_off=0.0023, samples=12, back=True, taper_start=0.18,
        )
        # 2d) Lower scapula Scallop 2 outer upward-curled wave crest (b_th=0.64, curling into wing!)
        _add_wave_hook(
            bm_fil,
            [((0.63, 0.474), (0.655, 0.502), (0.665, 0.528), (0.635, 0.545))],
            sgn, cfg, rig_id, w_base=0.0062, h_base=0.0044, extra_off=0.0023, samples=12, back=True, taper_start=0.18,
        )

        # 3) SS6 LOWER-BACK GOTHIC SHIELD — STRAIGHT/ANGULAR FRAME + CURVED CORNER J-WAVE + HOOK!
        # 3a) Main lower-back shield border clamped cleanly to `tz_shield_top` (ZERO stubs!)
        us_b = [i / 26 for i in range(27)]
        tzs_d = [0.102 + u * (tz_shield_top + 0.004 - 0.102) for u in us_b]
        ths_d = [sgn * (math.pi - _back_shield_outer(tz)) for tz in tzs_d]
        pts, nrms = _surf_curve(ths_d, tzs_d, cfg, rig_id, extra_off=0.0022)
        _add_gothic_rib(
            bm_fil, pts, nrms,
            w_fn=lambda u: 0.0076 * (0.88 + 0.14 * math.sin(u * math.pi)),
            h_fn=lambda u: 0.0050,
            taper_start=0.08, taper_end=0.10,
        )
        # 3b) Parallel outer framing rib on lower back flanks (matches SS6 double-bordered channel!)
        bsh_out_segs = [
            ((0.345, 0.102), (0.348, 0.195), (0.358, 0.285), (0.378, 0.355)),
            ((0.378, 0.355), (0.425, 0.398), (0.485, 0.430), (0.540, 0.448)),
        ]
        bso_th, bso_tz = _sample_piecewise_bezier(bsh_out_segs, 12)
        pts_bo, nrms_bo = _surf_curve([sgn * (math.pi - x) for x in bso_th], bso_tz, cfg, rig_id, extra_off=0.0019)
        _add_gothic_rib(
            bm_fil, pts_bo, nrms_bo,
            w_fn=lambda u: 0.0054 * (0.86 + 0.14 * math.sin(u * math.pi)),
            h_fn=lambda u: 0.0038,
            taper_start=0.08, taper_end=0.10,
        )
        # 3c) Separate curved J/U-wave tracery inside lower-back shield corners (exact match to SS6!)
        bsh_wave_segs = [
            ((0.000, 0.105), (0.125, 0.114), (0.245, 0.145), (0.282, 0.212)),
            ((0.282, 0.212), (0.288, 0.232), (0.290, 0.252), (0.292, 0.270)),
        ]
        bsw_th, bsw_tz = _sample_piecewise_bezier(bsh_wave_segs, 14)
        pts_bw, nrms_bw = _surf_curve([sgn * (math.pi - x) for x in bsw_th], bsw_tz, cfg, rig_id, extra_off=0.0022)
        _add_gothic_rib(
            bm_fil, pts_bw, nrms_bw,
            w_fn=lambda u: 0.0062 * (0.88 + 0.14 * math.sin(u * math.pi)),
            h_fn=lambda u: 0.0044,
            taper_start=0.04, taper_end=0.16,
        )
        # Tangential inward-curled wave-hook in lower-back shield corners (SS6!)
        _add_wave_hook(
            bm_fil,
            [((0.272, 0.190), (0.258, 0.216), (0.230, 0.232), (0.196, 0.240))],
            sgn, cfg, rig_id, w_base=0.0056, h_base=0.0040, extra_off=0.0023, samples=14, back=True, taper_start=0.20,
        )

    # 3e) SIDE CLAMSHELL VERTICAL SILVER BORDERS (1:1 to Side Reference — ZERO floating whiskers!)
    #     Two crisp parallel vertical forged-steel rims framing the deep clamshell split at ath = pi/2,
    #     clamped dynamically to the exact bottom of the armhole rim on BOTH Girl & Man!
    tz_v_top = max(0.50, min(0.60, ((arm_zc - rz_h) - cfg["z_bot"]) / (cfg["z_neck"] - cfg["z_bot"]) + 0.012))
    for sgn in (-1.0, 1.0):
        for d_th in (-0.048, 0.048):
            th_v = sgn * (0.5 * math.pi + d_th)
            tzs_v = [0.020 + (i / 24) * (tz_v_top - 0.020) for i in range(25)]
            pts_v, nrms_v = _surf_curve([th_v] * 25, tzs_v, cfg, rig_id, extra_off=0.0020)
            _add_gothic_rib(
                bm_fil, pts_v, nrms_v,
                w_fn=lambda u: 0.0056,
                h_fn=lambda u: 0.0040,
                taper_start=0.04, taper_end=0.06,
            )

    bmesh.ops.recalc_face_normals(bm_fil, faces=bm_fil.faces)
    ob_fil = _make_obj(f"{prefix}_Filigree", bm_fil, mats["steel"], col)
    _set_smooth(ob_fil, 52.0)
    objs.append(ob_fil)

    # 4) 1:1 Side Clamshell Leather Straps + Slender Steel Pin-Buckles, Keepers & Rounded Shoulder Tabs!
    bm_str = bmesh.new()
    bm_bkl = bmesh.new()
    for sgn in (-1.0, 1.0):
        for tz_s in (0.24, 0.44):
            _add_side_clamshell_strap(bm_str, bm_bkl, tz_s, sgn, cfg, rig_id)

        # SS4 FIXED: Clean rounded-tip leather shoulder tabs tucking cleanly under gorget rim with centered rivets!
        _add_leather_tab_strap(bm_str, bm_bkl, 0.68, 0.892, 0.80, 0.968, sgn, cfg, rig_id, half_w=0.0086, thick=0.0030, rivet_u=0.22)
        _add_leather_tab_strap(bm_str, bm_bkl, math.pi - 0.66, 0.892, math.pi - 0.78, 0.968, sgn, cfg, rig_id, half_w=0.0086, thick=0.0030, rivet_u=0.22)

        # Hanging lower-hem tasset leather straps with centered steel rivets (front & back, matching ref & SS6!)
        for th_hang in (0.46, math.pi - 0.44):
            p_top = _torso_point(sgn * th_hang, 0.025, cfg, rig_id=rig_id, extra_off=-0.002)
            p_out = _torso_point(sgn * th_hang, 0.025, cfg, rig_id=rig_id, extra_off=0.008)
            n_h = (p_out - p_top).normalized()
            h_pts = [p_top + Vector((0, 0, -0.056 * (1.0 - i / 8.0))) + n_h * (0.003 * (1.0 - i / 8.0)) for i in range(9)]
            h_nrms = [n_h] * 9
            _add_gothic_rib(
                bm_str, h_pts, h_nrms,
                w_fn=lambda u: max(0.0018, 0.0085 * math.sqrt(max(0.0, 1.0 - ((1.0 - min(1.0, u / 0.25)) ** 2)))),
                h_fn=lambda u: 0.0028,
            )
            _add_rivet(bm_bkl, h_pts[2] + n_h * 0.0026, n_h, radius=0.0030, height=0.0020)

    bmesh.ops.recalc_face_normals(bm_str, faces=bm_str.faces)
    bmesh.ops.recalc_face_normals(bm_bkl, faces=bm_bkl.faces)
    ob_str = _make_obj(f"{prefix}_Straps", bm_str, mats["leather"], col)
    ob_bkl = _make_obj(f"{prefix}_Buckles", bm_bkl, mats["steel"], col)
    _set_smooth(ob_str, 55.0)
    _set_smooth(ob_bkl, 45.0)
    objs.extend([ob_str, ob_bkl])

    return objs


# ---------------------------------------------------------------------------
# Part 2: Iconic 3-Bone-Spike Layered Dragon-Wing Pauldrons (1:1 to Reference!)
# ---------------------------------------------------------------------------
def _add_bone_horn_spike(bm_bone, bm_socket, base_pt, axis_dir, bend_dir, length, r_base, n_seg=18, n_sides=16):
    """
    Organic curved dragon-bone / horn spike (16-sided smooth cross-section, subtle basal
    growth ridges, `BoneGradient` root-to-tip vertex color, + forged steel root socket collar!).
    """
    bone_col = bm_bone.loops.layers.color.get("BoneGradient") or bm_bone.loops.layers.color.new("BoneGradient")
    ax = axis_dir.normalized()
    bd = (bend_dir - ax * bend_dir.dot(ax)).normalized()
    sd = ax.cross(bd).normalized()

    # 1) Forged steel socket collar clamping the root of the bone horn
    s_rings = []
    for i in range(6):
        ts = i / 5.0
        ctr_s = base_pt + ax * (ts * length * 0.14 - r_base * 0.25)
        rs = r_base * (1.28 - 0.18 * ts)
        ring_s = []
        for k in range(n_sides):
            a = (k / n_sides) * 2.0 * math.pi
            # Subtle 4-lobe Gothic claw flare at top of steel socket!
            flare = 1.0 + (0.09 * math.cos(a * 4.0) * ts)
            pt = ctr_s + (bd * math.cos(a) * 1.12 + sd * math.sin(a) * 0.90) * (rs * flare)
            ring_s.append(bm_socket.verts.new(pt))
        s_rings.append(ring_s)
    for i in range(5):
        for k in range(n_sides):
            k2 = (k + 1) % n_sides
            bm_socket.faces.new((s_rings[i][k], s_rings[i][k2], s_rings[i + 1][k2], s_rings[i + 1][k]))
    bm_socket.faces.new(s_rings[0][::-1])
    bm_socket.faces.new(s_rings[-1])

    # 2) Organic curved bone horn body (natural slight S-taper + subtle basal rings)
    rings = []
    t_vals = []
    for i in range(n_seg):
        t = i / (n_seg - 1)
        t_vals.append(t)
        curve = (t ** 1.75) * (length * 0.16)
        ctr = base_pt + ax * (t * length) + bd * curve
        # Organic horn profile: stout oval root -> graceful taper -> razor-sharp natural point
        r = r_base * ((1.0 - t) ** 0.78)
        # Subtle organic bone growth rings near base (t = 0.10..0.45)
        if 0.08 < t < 0.48:
            r *= (1.0 + 0.035 * math.sin((t - 0.08) * 38.0) * (1.0 - (t - 0.08) / 0.40))
        r = max(0.0006, r)
        ring = []
        for k in range(n_sides):
            a = (k / n_sides) * 2.0 * math.pi
            # Organic longitudinal fluting near root
            flute = 1.0 + 0.032 * math.cos(a * 6.0) * ((1.0 - t) ** 1.6)
            pt = ctr + (bd * math.cos(a) * 1.12 + sd * math.sin(a) * 0.88) * (r * flute)
            ring.append(bm_bone.verts.new(pt))
        rings.append(ring)

    def _bone_rgba(tv):
        # Dark warm ochre-brown weathered root (0.38, 0.28, 0.18) -> clean natural ivory tip (1.0, 0.97, 0.90)
        k = _smoothstep(tv / 0.65)
        return (0.40 + 0.60 * k, 0.30 + 0.67 * k, 0.20 + 0.70 * k, 1.0)

    for i in range(n_seg - 1):
        c0 = _bone_rgba(t_vals[i])
        c1 = _bone_rgba(t_vals[i + 1])
        for k in range(n_sides):
            k2 = (k + 1) % n_sides
            f = bm_bone.faces.new((rings[i][k], rings[i][k2], rings[i + 1][k2], rings[i + 1][k]))
            for lp, cv in zip(f.loops, (c0, c0, c1, c1)):
                lp[bone_col] = cv
    f_b = bm_bone.faces.new(rings[0][::-1])
    for lp in f_b.loops:
        lp[bone_col] = _bone_rgba(0.0)
    v_tip = bm_bone.verts.new(base_pt + ax * (length * 1.02) + bd * (length * 0.175))
    c_end = _bone_rgba(1.0)
    for k in range(n_sides):
        k2 = (k + 1) % n_sides
        f = bm_bone.faces.new((rings[-1][k], rings[-1][k2], v_tip))
        for lp in f.loops:
            lp[bone_col] = c_end


def _pauldron_surf_pt(pivot, side, scale, u_val, v_val, v_range, r_rad, r_y_scale,
                      curl_out=0.0, scallop_amp=0.018):
    """
    Exact analytical point & normal on a sculpted dragon-wing pauldron tier shell.
    `scallop_amp` sculpts the iconic Gothic bat-wing peak at u=0 and sweeping wing lobes!
    """
    tv = max(0.0, min(1.0, (v_val - v_range[0]) / max(1e-6, v_range[1] - v_range[0])))
    # Gothic bat-wing scallop on outer edge (peaks at u=0, dips at u=+-0.65, flares at u=+-1.15!)
    wing_wave = math.cos(u_val * 2.5) * 0.65 + math.cos(u_val * 5.0) * 0.35
    scallop = scallop_amp * scale * (tv ** 1.7) * wing_wave
    x_loc = side * ((0.004 + v_val * 0.145) * scale + scallop * 0.65)
    z_drop = -0.030 * (max(0.0, v_val + 0.08) ** 1.20) * scale + curl_out * (tv ** 2.0) * scale + scallop * 0.35
    r_loc = r_rad * scale * (1.0 - 0.10 * v_val) + 0.008 * scale * math.sin(tv * math.pi)
    y_loc = math.sin(u_val) * r_loc * r_y_scale
    z_loc = math.cos(u_val) * r_loc + z_drop
    p = pivot + Vector((x_loc, y_loc, z_loc))
    n = Vector((side * 0.34, math.sin(u_val), math.cos(u_val))).normalized()
    return p, n


def _add_turned_medallion(bm, pos, nrm, radius, height, segs=24):
    """Smooth 24-sided beveled circular steel boss medallion."""
    up = nrm.normalized()
    ref = Vector((0, 0, 1)) if abs(up.z) < 0.9 else Vector((1, 0, 0))
    tx = up.cross(ref).normalized()
    ty = up.cross(tx).normalized()
    rot_m = Matrix((tx, ty, up)).transposed().to_4x4()
    mat = Matrix.Translation(pos + up * (height * 0.45)) @ rot_m
    bmesh.ops.create_cone(
        bm, cap_ends=True, cap_tris=False, segments=segs,
        radius1=radius, radius2=radius * 0.86, depth=height, matrix=mat,
    )


def _build_pauldron_tier_shell(bm_crim, bm_trim, pivot, side, scale,
                               u_range, v_range, r_rad, r_y_scale, curl_out=0.0,
                               scallop_amp=0.018, nu=26, nv=16):
    edge_col = bm_crim.loops.layers.color.get("CrimsonEdgeShadow") or bm_crim.loops.layers.color.new("CrimsonEdgeShadow")
    grid = []
    nrm_grid = []
    d_grid = []
    for iv in range(nv):
        tv = iv / (nv - 1)
        v_val = v_range[0] + tv * (v_range[1] - v_range[0])
        row = []
        nrow = []
        drow = []
        for iu in range(nu):
            tu = iu / (nu - 1)
            u_val = u_range[0] + tu * (u_range[1] - u_range[0])
            p, n = _pauldron_surf_pt(pivot, side, scale, u_val, v_val, v_range, r_rad, r_y_scale, curl_out, scallop_amp)
            d_edge = min(tu, 1.0 - tu, tv, 1.0 - tv) / 0.28
            d_edge = max(0.0, min(1.0, d_edge))
            row.append(bm_crim.verts.new(p))
            nrow.append(n)
            drow.append(d_edge)
        grid.append(row)
        nrm_grid.append(nrow)
        d_grid.append(drow)

    for iv in range(nv - 1):
        for iu in range(nu - 1):
            if side > 0:
                f = bm_crim.faces.new((grid[iv][iu], grid[iv][iu + 1], grid[iv + 1][iu + 1], grid[iv + 1][iu]))
                ds = (d_grid[iv][iu], d_grid[iv][iu + 1], d_grid[iv + 1][iu + 1], d_grid[iv + 1][iu])
            else:
                f = bm_crim.faces.new((grid[iv][iu + 1], grid[iv][iu], grid[iv + 1][iu], grid[iv + 1][iu + 1]))
                ds = (d_grid[iv][iu + 1], d_grid[iv][iu], d_grid[iv + 1][iu], d_grid[iv + 1][iu + 1])
            for lp, dv in zip(f.loops, ds):
                sh = 0.18 + 0.82 * (dv ** 0.58)
                lp[edge_col] = (sh, sh * 0.82, sh * 0.82, 1.0)

    b_pts, b_nrms = [], []
    for iu in range(nu):
        b_pts.append(grid[0][iu].co.copy())
        b_nrms.append(nrm_grid[0][iu])
    for iv in range(1, nv):
        b_pts.append(grid[iv][-1].co.copy())
        b_nrms.append(nrm_grid[iv][-1])
    for iu in range(nu - 2, -1, -1):
        b_pts.append(grid[-1][iu].co.copy())
        b_nrms.append(nrm_grid[-1][iu])
    for iv in range(nv - 2, 0, -1):
        b_pts.append(grid[iv][0].co.copy())
        b_nrms.append(nrm_grid[iv][0])

    # Bevel sharp corners (1 Chaikin pass) + seamless `closed=True` -> ZERO corner pinch!
    nb = len(b_pts)
    sm_pts, sm_nrms = [], []
    for i in range(nb):
        p_prev, p_cur, p_next = b_pts[(i - 1) % nb], b_pts[i], b_pts[(i + 1) % nb]
        v1 = (p_cur - p_prev).normalized()
        v2 = (p_next - p_cur).normalized()
        if v1.dot(v2) < 0.72:
            sm_pts.append(p_cur.lerp(p_prev, 0.35))
            sm_nrms.append(b_nrms[i].lerp(b_nrms[(i - 1) % nb], 0.35).normalized())
            sm_pts.append(p_cur.lerp(p_next, 0.35))
            sm_nrms.append(b_nrms[i].lerp(b_nrms[(i + 1) % nb], 0.35).normalized())
        else:
            sm_pts.append(p_cur)
            sm_nrms.append(b_nrms[i])
    _add_gothic_rib(bm_trim, sm_pts, sm_nrms, w_fn=lambda u: 0.0072 * scale, h_fn=lambda u: 0.0054 * scale, closed=True)
    return grid, nrm_grid


def build_pauldrons(cfg, mats, col, prefix, rig_id="girl"):
    bm_crim = bmesh.new()
    bm_steel = bmesh.new()
    bm_dark = bmesh.new()
    bm_bone = bmesh.new()
    bm_leath = bmesh.new()

    sc = cfg["p_scale"]

    for side in (-1.0, 1.0):
        # Sweet-spot height: seated snugly over shoulder & arm lames (ZERO floating tunnel, ZERO arm clipping!)
        piv = Vector((side * (cfg["shldr_x"] - 0.010 * sc), cfg["bicep_y"], cfg["bicep_z"] + 0.020 * sc))

        # --- TIER 1: Upper Dragon-Wing Crimson Cap + Medallions + Gothic Web Filigree + GIANT Bone Horn ---
        v1_rng = (-0.18, 0.50)
        g1, n1 = _build_pauldron_tier_shell(
            bm_crim, bm_steel, piv, side, sc,
            u_range=(-1.28, 1.28), v_range=v1_rng,
            r_rad=0.088, r_y_scale=1.06, curl_out=0.0, scallop_amp=0.015, nu=26, nv=16,
        )
        # Smooth 24-sided circular boss medallions nestled at lower-inner front & back corners of Tier 1!
        for u_m in (-1.14, 1.14):
            pm, nm = _pauldron_surf_pt(piv, side, sc, u_m, 0.36, v1_rng, 0.088, 1.06, 0.0, 0.015)
            _add_turned_medallion(bm_steel, pm + nm * (0.0012 * sc), nm, radius=0.0185 * sc, height=0.0064 * sc, segs=24)
            _add_turned_medallion(bm_dark,  pm + nm * (0.0046 * sc), nm, radius=0.0118 * sc, height=0.0040 * sc, segs=24)
            _add_turned_medallion(bm_steel, pm + nm * (0.0072 * sc), nm, radius=0.0054 * sc, height=0.0038 * sc, segs=18)

        # 1:1 SYMMETRIC GOTHIC WEB TRACERY on Tier 1 (piecewise Bézier in (u, v) space, 100% fused!)
        for u_sgn in (-1.0, 1.0):
            # Main sweeping Gothic rib from spike root (0.0, 0.34) curving toward inner-front/back edge
            w1_u, w1_v = _sample_piecewise_bezier([
                ((0.00, 0.34), (0.30, 0.22), (0.60, 0.08), (0.88, -0.14)),
            ], 16)
            pts_w, nrs_w = [], []
            for uu, vv in zip(w1_u, w1_v):
                pw, nw = _pauldron_surf_pt(piv, side, sc, u_sgn * uu, vv, v1_rng, 0.088, 1.06, 0.0, 0.015)
                pts_w.append(pw + nw * (0.0018 * sc))
                nrs_w.append(nw)
            _add_gothic_rib(bm_steel, pts_w, nrs_w, w_fn=lambda u: 0.0046 * sc, h_fn=lambda u: 0.0036 * sc, taper_start=0.10, taper_end=0.12)

            # Secondary lower Gothic web branch sweeping toward the medallion corner
            w2_u, w2_v = _sample_piecewise_bezier([
                ((0.12, 0.34), (0.46, 0.32), (0.78, 0.35), (1.04, 0.36)),
            ], 14)
            pts_w2, nrs_w2 = [], []
            for uu, vv in zip(w2_u, w2_v):
                pw, nw = _pauldron_surf_pt(piv, side, sc, u_sgn * uu, vv, v1_rng, 0.088, 1.06, 0.0, 0.015)
                pts_w2.append(pw + nw * (0.0018 * sc))
                nrs_w2.append(nw)
            _add_gothic_rib(bm_steel, pts_w2, nrs_w2, w_fn=lambda u: 0.0042 * sc, h_fn=lambda u: 0.0034 * sc, taper_start=0.12, taper_end=0.12)

            # Two curved transverse web arches connecting w1 cleanly INTO w2 (closed Gothic fenestration!)
            for (va, vb, ua, ub) in ((0.14, 0.34, 0.43, 0.49), (0.00, 0.35, 0.68, 0.80)):
                wa_u, wa_v = _sample_piecewise_bezier([
                    ((ua, va), (ua * 0.94, (va + vb) * 0.45), (ub * 1.02, (va + vb) * 0.65), (ub, vb)),
                ], 12)
                pts_a, nrs_a = [], []
                for uu, vv in zip(wa_u, wa_v):
                    pa, na = _pauldron_surf_pt(piv, side, sc, u_sgn * uu, vv, v1_rng, 0.088, 1.06, 0.0, 0.015)
                    pts_a.append(pa + na * (0.0016 * sc))
                    nrs_a.append(na)
                _add_gothic_rib(bm_steel, pts_a, nrs_a, w_fn=lambda u: 0.0036 * sc, h_fn=lambda u: 0.0030 * sc, taper_start=0.14, taper_end=0.14)

        # GIANT Organic Bone Horn 1 rooted cleanly in steel socket at crown of Tier 1!
        p_sp1, _ = _pauldron_surf_pt(piv, side, sc, 0.0, 0.34, v1_rng, 0.088, 1.06, 0.0, 0.015)
        _add_bone_horn_spike(
            bm_bone, bm_steel, base_pt=p_sp1 - Vector((0, 0, 0.004 * sc)),
            axis_dir=Vector((side * 0.56, 0.01, 0.83)),
            bend_dir=Vector((-side * 0.22, 0.0, 0.97)),
            length=0.168 * sc, r_base=0.019 * sc, n_seg=18, n_sides=16,
        )

        # --- TIER 2: Sculpted Bat-Wing Overlapping Crimson Lame + Medium Bone Horn 2 ---
        v2_rng = (0.36, 0.96)
        g2, n2 = _build_pauldron_tier_shell(
            bm_crim, bm_steel, piv + Vector((0, 0, -0.003 * sc)), side, sc,
            u_range=(-1.16, 1.16), v_range=v2_rng,
            r_rad=0.082, r_y_scale=1.02, curl_out=0.016, scallop_amp=0.020, nu=24, nv=14,
        )
        # Central Gothic crest rib bracing Bone Horn 2 across Tier 2
        c2_pts, c2_nrms = [], []
        for i in range(13):
            vv = 0.42 + (i / 12.0) * 0.48
            pc2, nc2 = _pauldron_surf_pt(piv + Vector((0, 0, -0.003 * sc)), side, sc, 0.0, vv, v2_rng, 0.082, 1.02, 0.016, 0.020)
            c2_pts.append(pc2 + nc2 * (0.0018 * sc))
            c2_nrms.append(nc2)
        _add_gothic_rib(bm_steel, c2_pts, c2_nrms, w_fn=lambda u: 0.0046 * sc, h_fn=lambda u: 0.0036 * sc, taper_start=0.12, taper_end=0.12)

        p_sp2, _ = _pauldron_surf_pt(piv + Vector((0, 0, -0.003 * sc)), side, sc, 0.0, 0.78, v2_rng, 0.082, 1.02, 0.016, 0.020)
        _add_bone_horn_spike(
            bm_bone, bm_steel, base_pt=p_sp2 - Vector((0, 0, 0.003 * sc)),
            axis_dir=Vector((side * 0.48, 0.01, 0.88)),
            bend_dir=Vector((-side * 0.30, 0.0, 0.95)),
            length=0.102 * sc, r_base=0.013 * sc, n_seg=14, n_sides=16,
        )

        # --- TIER 3: Swept Outer Wing Lame + Tertiary Bone Horn 3 (relaxed tip, zero excessive lift) ---
        v3_rng = (0.74, 1.32)
        g3, n3 = _build_pauldron_tier_shell(
            bm_crim, bm_steel, piv + Vector((0, 0, -0.008 * sc)), side, sc,
            u_range=(-0.98, 0.98), v_range=v3_rng,
            r_rad=0.075, r_y_scale=0.96, curl_out=0.022, scallop_amp=0.018, nu=22, nv=14,
        )
        p_sp3, _ = _pauldron_surf_pt(piv + Vector((0, 0, -0.008 * sc)), side, sc, 0.0, 1.22, v3_rng, 0.075, 0.96, 0.022, 0.018)
        _add_bone_horn_spike(
            bm_bone, bm_steel, base_pt=p_sp3 + Vector((0, 0, 0.001 * sc)),
            axis_dir=Vector((side * 0.24, 0.0, 0.97)),
            bend_dir=Vector((-side * 0.34, 0.0, 0.94)),
            length=0.068 * sc, r_base=0.0092 * sc, n_seg=12, n_sides=16,
        )

        # --- UNDER-PAULDRON ARTICULATED DARK-STEEL ARM LAMES + SILVER TRIM (fitted to real bicep!) ---
        x_sc = cfg["shldr_x"] / 0.182
        by, bz = cfg["bicep_y"], cfg["bicep_z"]
        bry, brz = cfg["bicep_ry"], cfg["bicep_rz"]
        for (x0, x1, r_off) in ((0.194 * x_sc, 0.244 * x_sc, 0.010), (0.236 * x_sc, 0.286 * x_sc, 0.0065)):
            l_grid = []
            nu_l, nv_l = 28, 8
            for iv in range(nv_l):
                tv = iv / (nv_l - 1)
                xx = side * (x0 + tv * (x1 - x0))
                row = []
                for iu in range(nu_l):
                    tu = iu / (nu_l - 1)
                    ang = -1.78 + tu * 3.56
                    yy = by + math.sin(ang) * (bry + r_off)
                    zz = bz + math.cos(ang) * (brz + r_off)
                    row.append(bm_dark.verts.new(Vector((xx, yy, zz))))
                l_grid.append(row)
            for iv in range(nv_l - 1):
                for iu in range(nu_l - 1):
                    if side > 0:
                        bm_dark.faces.new((l_grid[iv][iu], l_grid[iv][iu + 1], l_grid[iv + 1][iu + 1], l_grid[iv + 1][iu]))
                    else:
                        bm_dark.faces.new((l_grid[iv][iu + 1], l_grid[iv][iu], l_grid[iv + 1][iu], l_grid[iv + 1][iu + 1]))
            rim_pts = [l_grid[-1][iu].co.copy() for iu in range(nu_l)]
            rim_nrms = [Vector((0.0, (p.y - by) / max(1e-4, bry), (p.z - bz) / max(1e-4, brz))).normalized() for p in rim_pts]
            _add_gothic_rib(bm_steel, rim_pts, rim_nrms, w_fn=lambda u: 0.0040 * sc, h_fn=lambda u: 0.0028 * sc, taper_start=0.06, taper_end=0.06)
            for iu_r in (5, 22):
                pr = l_grid[4][iu_r].co
                nr = Vector((0.0, (pr.y - by) / max(1e-4, bry), (pr.z - bz) / max(1e-4, brz))).normalized()
                _add_rivet(bm_steel, pr + nr * 0.0018, nr, radius=0.0032, height=0.0020)

        # --- TIGHT-CINCHED LEATHER BICEP STRAP + STEEL BUCKLE (BVHTree-fitted 360° to real arm mesh -> ZERO gap!) ---
        n_bs = 36
        x_st = side * cfg["strap_x"]
        ry_st = bry + 0.0022
        rz_st = brz + 0.0022

        # Try exact raycast against real Arms mesh in scene so strap hugs asymmetric underside with 0.0 mm gap!
        arm_bvh = None
        arm_ox = 0.0
        rig_tag = "Girl" if rig_id == "girl" else "Man"
        for o in bpy.data.objects:
            if o.type == 'MESH' and rig_tag in o.name and o.name.endswith("_Arms") and "QA_" not in o.name:
                from mathutils.bvhtree import BVHTree
                mw = o.matrix_world
                # Infer rig offset_x from object bounding box center X
                bb_x = sum((mw @ Vector(c)).x for c in o.bound_box) / 8.0
                arm_ox = round(bb_x, 2)
                verts_loc = [(mw @ v.co) - Vector((arm_ox, 0.0, 0.0)) for v in o.data.vertices]
                polys_loc = [list(p.vertices) for p in o.data.polygons]
                arm_bvh = BVHTree.FromPolygons(verts_loc, polys_loc)
                break

        st_pts, st_nrms = [], []
        radii_fit = []
        for i in range(n_bs):
            ang = (i / n_bs) * 2.0 * math.pi
            d_dir = Vector((0.0, math.sin(ang), math.cos(ang))).normalized()
            r_ell = 1.0 / math.sqrt((math.sin(ang) / ry_st) ** 2 + (math.cos(ang) / rz_st) ** 2)
            r_hit = r_ell
            if arm_bvh is not None:
                # Raycast INWARD from outside toward bicep axis to find exact outer skin surface
                ro = Vector((x_st, by, bz)) + d_dir * 0.14
                loc, _n, _idx, dist = arm_bvh.ray_cast(ro, -d_dir, 0.14)
                if loc is not None:
                    r_surf = (loc - Vector((x_st, by, bz))).dot(d_dir)
                    if 0.015 < r_surf < 0.090:
                        r_hit = r_surf + 0.0008
            radii_fit.append(r_hit)

        # 2 gentle circular smoothing passes so the cinch strap wraps taut like real leather over facets
        for _ in range(2):
            radii_fit = [
                0.25 * radii_fit[(i - 1) % n_bs] + 0.50 * radii_fit[i] + 0.25 * radii_fit[(i + 1) % n_bs]
                for i in range(n_bs)
            ]

        for i in range(n_bs):
            ang = (i / n_bs) * 2.0 * math.pi
            d_dir = Vector((0.0, math.sin(ang), math.cos(ang))).normalized()
            st_pts.append(Vector((x_st, by, bz)) + d_dir * radii_fit[i])
            st_nrms.append(d_dir)
        _add_gothic_rib(bm_leath, st_pts, st_nrms, w_fn=lambda u: 0.0086, h_fn=lambda u: 0.0034, closed=True)

        # Small forged steel cinch-buckle seated flush on front-lower bicep strap!
        i_b = int(round((-0.68 % 2.0) / 2.0 * n_bs)) % n_bs
        ang_b = (i_b / n_bs) * 2.0 * math.pi
        nb = Vector((0.0, math.sin(ang_b), math.cos(ang_b))).normalized()
        pb = st_pts[i_b] + nb * 0.0024
        tb = Vector((0.0, math.cos(ang_b), -math.sin(ang_b))).normalized()
        xb = Vector((side, 0.0, 0.0))
        bw, bh = 0.0068, 0.0082
        bk_pts = [
            pb - xb * bw - tb * bh, pb + xb * bw - tb * bh,
            pb + xb * bw + tb * bh, pb - xb * bw + tb * bh,
        ]
        _add_gothic_rib(bm_steel, bk_pts, [nb] * 4, w_fn=lambda u: 0.0020, h_fn=lambda u: 0.0018, closed=True)
        _add_gothic_rib(bm_steel, [pb - xb * bw, pb + xb * bw], [nb, nb], w_fn=lambda u: 0.0015, h_fn=lambda u: 0.0015)

    bmesh.ops.recalc_face_normals(bm_crim, faces=bm_crim.faces)
    bmesh.ops.recalc_face_normals(bm_steel, faces=bm_steel.faces)
    bmesh.ops.recalc_face_normals(bm_dark, faces=bm_dark.faces)
    bmesh.ops.recalc_face_normals(bm_bone, faces=bm_bone.faces)
    bmesh.ops.recalc_face_normals(bm_leath, faces=bm_leath.faces)

    out_objs = []
    for name_s, bm_s, mat_s, do_sol in (
        (f"{prefix}_PauldronCrim", bm_crim, mats["crimson"], True),
        (f"{prefix}_PauldronSteel", bm_steel, mats["steel"], False),
        (f"{prefix}_PauldronDark", bm_dark, mats["dark_steel"], True),
        (f"{prefix}_PauldronBone", bm_bone, mats["bone"], False),
        (f"{prefix}_PauldronStrap", bm_leath, mats["leather"], False),
    ):
        ob = _make_obj(name_s, bm_s, mat_s, col)
        if do_sol:
            ms = ob.modifiers.new("Sol", "SOLIDIFY")
            ms.thickness = 0.0045
            ms.offset = -1.0
            ms.use_rim = True
            deps = bpy.context.evaluated_depsgraph_get()
            nm = bpy.data.meshes.new_from_object(ob.evaluated_get(deps))
            ob.modifiers.clear()
            om = ob.data
            ob.data = nm
            bpy.data.meshes.remove(om)
        _set_smooth(ob, 58.0)
        out_objs.append(ob)

    return out_objs


# ---------------------------------------------------------------------------
# Public Entry Point: Build Unified `WarriorArmor_{Girl|Man}`
# ---------------------------------------------------------------------------
def build_warrior_armor(rig_id="girl", offset_x=0.0, collection=None):
    cfg = RIG_ARMOR_CFG[rig_id]
    col = collection or bpy.context.scene.collection
    mats = get_warrior_armor_materials()
    prefix = f"WarriorArmor_{rig_id.capitalize()}"

    if prefix in bpy.data.objects:
        bpy.data.objects.remove(bpy.data.objects[prefix], do_unlink=True)

    parts = []
    parts.extend(build_cuirass_and_filigree(cfg, mats, col, prefix, rig_id=rig_id))
    parts.extend(build_pauldrons(cfg, mats, col, prefix, rig_id=rig_id))

    bpy.ops.object.select_all(action='DESELECT')
    for o in parts:
        o.select_set(True)
    bpy.context.view_layer.objects.active = parts[0]
    bpy.ops.object.join()
    ob = bpy.context.view_layer.objects.active
    ob.name = prefix
    ob.location = Vector((offset_x, 0.0, 0.0))
    _set_smooth(ob, 58.0)
    print(f"[WarriorArmor v10] Built {ob.name}: verts={len(ob.data.vertices)}, faces={len(ob.data.polygons)}")
    return ob
