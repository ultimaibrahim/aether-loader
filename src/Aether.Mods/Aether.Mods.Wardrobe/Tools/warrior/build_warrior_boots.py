"""
Warrior Boots v3 (1:1 AAA Organic Gothic Greave + Anatomical Leather Last)
==========================================================================
Matches ALL 4 chunks of `dream_warrior_boots_target_1796317090092.jpg`:
  - Anatomical high-res leather boot last (forward-slanted shin, sculpted calf
    muscle, pinched Achilles tendon with soft leather flex wrinkles, rounded
    heel counter, rear vertical seam with top V-notch, smooth rounded toe box,
    beveled welt + raised heel + hollow plantar arch).
  - ONE-PIECE forged brushed-steel Gothic greave & instep cage built via
    smooth-union SDF (`smin`) on the anatomical boot surface -> razor-clean
    organic rounded fillets at every junction (zero blocky rectangular joints!),
    hourglass central shin spine, pointed knee peak, upper crimson slit + 3
    curved side windows per side, S-curved rear edge hugging the Achilles &
    heel, and 4 curved instep bands with Y-fork side rails.
  - Individual PILLOWED crimson cordovan leather inset panels (darkened beveled
    edges + subtle domed cushion profile inside each steel window).
  - 3 rear horizontal dark-leather straps with riveted triangular steel tabs,
    detailed dark-steel pin buckles, keeper loops, and rounded stitched tips.

Exports `get_boot_cuff_bounds(rig_id)` so Warrior Pants calibrate 100% inside.
"""
import bpy
import bmesh
import math
from mathutils import Vector, Matrix

RIG_BOOT_CFG = {
    "girl": {
        "cx_foot": 0.130,
        "cx_calf": 0.118,
        "rx_foot": 0.054,
        "rx_ankle": 0.052,
        "rx_calf": 0.072,
        "cy_ankle": 0.068,
        "cy_calf": 0.044,   # forward slant toward knee!
        "ry_ankle": 0.068,
        "ry_calf": 0.088,
        "y_toe": -0.172,
        "y_heel": 0.132,
        "z_top": 0.485,
        "z_peak": 0.532,
    },
    "man": {
        "cx_foot": 0.100,
        "cx_calf": 0.096,
        "rx_foot": 0.055,
        "rx_ankle": 0.054,
        "rx_calf": 0.074,
        "cy_ankle": 0.068,
        "cy_calf": 0.044,
        "ry_ankle": 0.070,
        "ry_calf": 0.090,
        "y_toe": -0.174,
        "y_heel": 0.134,
        "z_top": 0.490,
        "z_peak": 0.538,
    },
}


def get_boot_cuff_bounds(rig_id="girl"):
    c = RIG_BOOT_CFG[rig_id]
    return {
        "cx": c["cx_calf"],
        "cy": c["cy_calf"],
        "rx_inner": c["rx_calf"] - 0.007,
        "ry_inner": c["ry_calf"] - 0.007,
        "z_top": c["z_top"],
    }


# ---------------------------------------------------------------------------
# Historical AAA Materials (Cordovan Crimson Leather, Matte Black Grain Leather,
# Forged Brushed Steel with crevice AO)
# ---------------------------------------------------------------------------
def _make_pbr_leather(name, col_dark, col_light, rough_min, rough_max, grain_scale=110.0, bump_str=0.16, sheen=0.0):
    mat = bpy.data.materials.get(name) or bpy.data.materials.new(name)
    mat.use_nodes = True
    nt = mat.node_tree
    nt.nodes.clear()

    out = nt.nodes.new("ShaderNodeOutputMaterial")
    bsdf = nt.nodes.new("ShaderNodeBsdfPrincipled")
    nt.links.new(bsdf.outputs["BSDF"], out.inputs["Surface"])

    tc = nt.nodes.new("ShaderNodeTexCoord")

    # Fine leather pebble grain
    n_grain = nt.nodes.new("ShaderNodeTexNoise")
    n_grain.inputs["Scale"].default_value = grain_scale
    n_grain.inputs["Detail"].default_value = 9.0
    n_grain.inputs["Roughness"].default_value = 0.68
    nt.links.new(tc.outputs["Object"], n_grain.inputs["Vector"])

    # Macro patina / burnished wear
    n_wear = nt.nodes.new("ShaderNodeTexNoise")
    n_wear.inputs["Scale"].default_value = 11.0
    n_wear.inputs["Detail"].default_value = 6.0
    n_wear.inputs["Roughness"].default_value = 0.58
    nt.links.new(tc.outputs["Object"], n_wear.inputs["Vector"])

    ramp = nt.nodes.new("ShaderNodeValToRGB")
    ramp.color_ramp.elements[0].position = 0.28
    ramp.color_ramp.elements[0].color = (*col_dark, 1.0)
    ramp.color_ramp.elements[1].position = 0.74
    ramp.color_ramp.elements[1].color = (*col_light, 1.0)
    nt.links.new(n_wear.outputs["Fac"], ramp.inputs["Fac"])

    ao = nt.nodes.new("ShaderNodeAmbientOcclusion")
    ao.samples = 8
    ao.inputs["Distance"].default_value = 0.036
    ao_g = nt.nodes.new("ShaderNodeGamma")
    ao_g.inputs["Gamma"].default_value = 2.0
    nt.links.new(ao.outputs["AO"], ao_g.inputs["Color"])

    mix = nt.nodes.new("ShaderNodeMix")
    mix.data_type = "RGBA"
    mix.blend_type = "MULTIPLY"
    mix.inputs["Factor"].default_value = 0.80
    nt.links.new(ramp.outputs["Color"], mix.inputs["A"])
    nt.links.new(ao_g.outputs["Color"], mix.inputs["B"])
    nt.links.new(mix.outputs["Result"], bsdf.inputs["Base Color"])

    rm = nt.nodes.new("ShaderNodeMapRange")
    rm.inputs["From Min"].default_value = 0.25
    rm.inputs["From Max"].default_value = 0.75
    rm.inputs["To Min"].default_value = rough_min
    rm.inputs["To Max"].default_value = rough_max
    nt.links.new(n_grain.outputs["Fac"], rm.inputs["Value"])
    nt.links.new(rm.outputs["Result"], bsdf.inputs["Roughness"])
    bsdf.inputs["Metallic"].default_value = 0.0
    if "Sheen Weight" in bsdf.inputs and sheen > 0.0:
        bsdf.inputs["Sheen Weight"].default_value = sheen

    bump = nt.nodes.new("ShaderNodeBump")
    bump.inputs["Strength"].default_value = bump_str
    bump.inputs["Distance"].default_value = 0.0018
    nt.links.new(n_grain.outputs["Fac"], bump.inputs["Height"])
    nt.links.new(bump.outputs["Normal"], bsdf.inputs["Normal"])
    return mat


def get_warrior_boot_materials():
    from build_warrior_helmet import get_or_create_warrior_steel_mat
    # Reuse WarriorArmor v10b exact PBR materials if already in scene (100% set harmony!)
    from build_warrior_armor import get_warrior_armor_materials
    amats = get_warrior_armor_materials()
    return {
        "steel": amats["steel"],             # Warrior_BrushedSteel (bright forged beveled silver!)
        "dark_plate": amats["dark_steel"],   # Warrior_DarkSteel (rich gunmetal plate!)
        "dark_steel": amats["dark_steel"],
        # Deep matte pebbled black combat leather
        "black_leather": _make_pbr_leather(
            "Warrior_BlackLeather", (0.015, 0.016, 0.019), (0.044, 0.047, 0.052),
            0.46, 0.68, grain_scale=125.0, bump_str=0.18,
        ),
        # Burnished stacked-leather/rubber sole
        "sole_dark": _make_pbr_leather(
            "Warrior_SoleDark", (0.012, 0.012, 0.014), (0.032, 0.032, 0.035),
            0.60, 0.80, grain_scale=80.0, bump_str=0.10,
        ),
        # Exact WarriorArmor crimson leather (supports CrimsonEdgeShadow vertex color + AO!)
        "crimson_cordovan": amats["crimson"],
        # Deep oxblood inner boot lining (dark & subtle so it never pokes out bright pink!)
        "inner_lining": _make_pbr_leather(
            "Warrior_BootLining", (0.045, 0.005, 0.007), (0.115, 0.012, 0.016),
            0.52, 0.72, grain_scale=95.0, bump_str=0.12, sheen=0.25,
        ),
        "strap_leather": amats["leather"],   # Exact dark-brown riveted strap leather of chestplate!
    }


def _set_smooth(obj, angle_deg=42.0):
    mesh = obj.data
    for p in mesh.polygons:
        p.use_smooth = True
    bm = bmesh.new()
    bm.from_mesh(mesh)
    thresh = math.radians(angle_deg)
    for e in bm.edges:
        if len(e.link_faces) == 2:
            e.smooth = (e.calc_face_angle(0.0) < thresh)
        else:
            e.smooth = False
    bm.to_mesh(mesh)
    bm.free()
    mesh.update()


def _make_obj(name, bm, mat, col):
    mesh = bpy.data.meshes.new(name)
    bm.normal_update()
    bm.to_mesh(mesh)
    bm.free()
    obj = bpy.data.objects.new(name, mesh)
    col.objects.link(obj)
    obj.data.materials.append(mat)
    _set_smooth(obj, 42.0)
    return obj


# ---------------------------------------------------------------------------
# Smooth SDF Math Helpers (creates organic forged fillets at every junction!)
# ---------------------------------------------------------------------------
def _smin(a, b, k=0.035):
    """Polynomial smooth minimum (smooth union of steel ribs with organic rounded fillets)."""
    h = max(k - abs(a - b), 0.0) / k
    return min(a, b) - h * h * k * 0.25


def _sd_seg(px, py, ax, ay, bx, by):
    """2D distance from point (px, py) to segment (ax, ay)-(bx, by)."""
    vx, vy = bx - ax, by - ay
    wx, wy = px - ax, py - ay
    l2 = vx * vx + vy * vy
    if l2 < 1e-9:
        return math.hypot(wx, wy)
    t = max(0.0, min(1.0, (wx * vx + wy * vy) / l2))
    return math.hypot(px - (ax + t * vx), py - (ay + t * vy))


def _sd_polyline(px, py, pts):
    d = 1e9
    for i in range(len(pts) - 1):
        d = min(d, _sd_seg(px, py, pts[i][0], pts[i][1], pts[i + 1][0], pts[i + 1][1]))
    return d


# ---------------------------------------------------------------------------
# Anatomical Boot Surface (continuous high-res curved calf + ankle + foot)
# ---------------------------------------------------------------------------
def _shaft_point(theta, z, cfg, side=1.0, r_off=0.0, add_wrinkles=False):
    """
    Anatomical leg/boot surface for z in [0.095, z_peak]:
      - Forward-slanted shin (cy shifts forward from ankle to knee)
      - Pronounced gastrocnemius calf curve in upper back
      - Pinched Achilles tendon behind ankle (z ~ 0.13..0.22)
      - Optional soft leather flex wrinkles at rear ankle + rear vertical seam
    """
    t = max(0.0, min(1.0, (z - 0.100) / (cfg["z_top"] - 0.100)))
    cx = side * (cfg["cx_foot"] * (1.0 - t) + cfg["cx_calf"] * t)
    # Forward shin lean (matches Image 3 profile!)
    cy = cfg["cy_ankle"] * (1.0 - t) + cfg["cy_calf"] * t - 0.012 * (t ** 1.4)

    c = math.cos(theta)
    s = math.sin(theta)

    # Anatomical muscle shaping:
    # 1) Pinched ankle around t=0.10, swelling into calf muscle around t=0.68
    achilles_pinch = -0.010 * math.exp(-(((t - 0.14) / 0.14) ** 2))
    calf_muscle = 0.014 * math.exp(-(((t - 0.66) / 0.28) ** 2))
    cuff_flare = 0.005 * (t ** 3.0)

    rx = cfg["rx_ankle"] * (1.0 - t) + cfg["rx_calf"] * t + 0.55 * calf_muscle + 0.45 * achilles_pinch + cuff_flare
    ry_f = cfg["ry_ankle"] * (1.0 - t) + cfg["ry_calf"] * t + 0.006 * (t ** 1.8) + cuff_flare
    # Back has strong Achilles pinch low + rounded calf high
    ry_b = cfg["ry_ankle"] * (1.0 - t) + cfg["ry_calf"] * t + 1.15 * calf_muscle + 1.10 * achilles_pinch + cuff_flare * 0.5

    ry = ry_f if c >= 0.0 else ry_b
    # Subtle anatomical tibia/shin ridge at front
    shin_ridge = 0.0055 * (max(0.0, c) ** 3.5) * (0.3 + 0.7 * t)

    extra = r_off
    if add_wrinkles:
        # Soft horizontal leather flex creases at rear Achilles & ankle (Image 2 & 3!)
        back_w = max(0.0, -c) ** 1.5
        ankle_env = math.exp(-(((z - 0.155) / 0.048) ** 2))
        wrinkle = 0.0022 * math.sin((z - 0.11) * 145.0 + 0.6 * math.cos(theta * 2.0)) * ankle_env * back_w
        # Rear vertical seam indentation at theta = +-pi (pronounced center seam like Image 0!)
        rear_dist = abs(abs(theta) - math.pi)
        seam_groove = -0.0036 * math.exp(-((rear_dist / 0.032) ** 2))
        # Crisp raised leather seam welts flanking the vertical seam
        seam_lips = 0.0018 * math.exp(-(((rear_dist - 0.055) / 0.024) ** 2))
        extra += wrinkle + seam_groove + seam_lips

    x = cx + side * (rx + extra) * s
    y = cy - (ry + shin_ridge + extra) * c
    return Vector((x, y, z))


def _shaft_normal(theta, z, cfg, side=1.0):
    p0 = _shaft_point(theta, z, cfg, side, 0.0)
    p1 = _shaft_point(theta, z, cfg, side, 0.01)
    return (p1 - p0).normalized()


# ---------------------------------------------------------------------------
# Foot/Vamp Anatomical Surface (high-res, rounded organic toe & heel counter)
# ---------------------------------------------------------------------------
def _foot_point(ang, tv, cfg, side=1.0, r_off=0.0):
    """
    Smooth parametric foot upper from sole welt (tv=0) up to ankle collar (tv=1, z~0.115).
    ang = 0 is toe tip (-Y), +-pi/2 are sides, pi is heel (+Y).
    """
    cx_f = side * cfg["cx_foot"]
    rx_f = cfg["rx_foot"]
    y_toe = cfg["y_toe"]
    y_heel = cfg["y_heel"]

    c = math.cos(ang)
    s = math.sin(ang)

    # Smooth organic toe box (slightly asymmetric like a real boot, wide at ball, rounded at toe)
    if c >= 0.0:
        # Forefoot smoothly pulls back from toe tip (tv=0) to front ankle (tv=1)
        y_front = y_toe * ((1.0 - tv) ** 1.12) + (cfg["cy_ankle"] - cfg["ry_ankle"]) * (1.0 - (1.0 - tv) ** 1.12)
        y_pt = cfg["cy_ankle"] - (cfg["cy_ankle"] - y_front) * (c ** 0.76)
        # Toe width: fuller at ball, rounded taper at tip
        taper = 1.0 - 0.22 * (c ** 2.2) * (1.0 - tv)
    else:
        # Rounded heel counter hugging the calcaneus (Image 2 & 3!)
        y_back_top = cfg["cy_ankle"] + cfg["ry_ankle"] - 0.008  # Achilles tuck
        y_back = y_heel * (1.0 - tv) + y_back_top * tv + 0.007 * math.sin(tv * math.pi)
        y_pt = cfg["cy_ankle"] + (y_back - cfg["cy_ankle"]) * ((-c) ** 0.86)
        taper = 0.84 + 0.16 * (1.0 - abs(c))

    rx_cur = (rx_f * 1.01) * (1.0 - tv) + cfg["rx_ankle"] * tv
    x_pt = cx_f + side * (rx_cur * taper + r_off) * s

    # Z height profile: low rounded toe box, natural sloping instep, higher ankle collar
    z_front = 0.022 + 0.056 * (tv ** 0.62) + 0.036 * (tv ** 1.7)
    z_back = 0.026 + 0.088 * tv
    z_side = 0.023 + 0.090 * tv
    w_f = max(0.0, c)
    w_b = max(0.0, -c)
    w_s = 1.0 - abs(c)
    z_pt = z_front * w_f + z_back * w_b + z_side * w_s

    # Plump organic toe-cap dome + soft instep crease
    if c > 0.20 and tv < 0.55:
        z_pt += 0.011 * math.sin((tv / 0.55) * math.pi) * (c ** 1.25)

    # Apply outward normal offset cleanly
    if abs(r_off) > 1e-6:
        y_pt -= r_off * c
        z_pt += r_off * 0.45 * max(0.0, c) * (1.0 - tv)

    return Vector((x_pt, y_pt, z_pt))


# ---------------------------------------------------------------------------
# Part 1: High-Res Anatomical Leather Boot Body + Sculpted Welt Sole + Lining
# ---------------------------------------------------------------------------
def build_anatomical_boot_body(cfg, mats, col, prefix):
    bm_sole = bmesh.new()
    bm_leather = bmesh.new()
    bm_lining = bmesh.new()

    for side in (-1.0, 1.0):
        cx_f = side * cfg["cx_foot"]
        rx_f = cfg["rx_foot"]
        y_toe = cfg["y_toe"]
        y_heel = cfg["y_heel"]

        # --- A) Sculpted Combat Sole with REAL Raised Heel + Hollow Plantar Arch + Rounded Toe ---
        # Transverse Y-slices (clean quads, NO giant bottom n-gon that bridges across the arch!)
        n_y = 36
        sole_bot = []
        sole_mid = []
        sole_top = []
        for iy in range(n_y):
            ty = iy / (n_y - 1)  # 0 = heel back, 1 = toe tip
            y = y_heel * (1.0 - ty) + y_toe * ty
            # Smooth anatomical foot width tightly hugging leather vamp (+3mm welt only — NO wide platform!)
            if ty < 0.08:
                u_h = ty / 0.08
                w = rx_f * (0.46 + 0.34 * math.sqrt(u_h))
            elif ty < 0.28:
                w = rx_f * (0.80 + 0.05 * math.sin(((ty - 0.08) / 0.20) * math.pi))
            elif ty < 0.46:
                w = rx_f * (0.80 - 0.09 * math.sin(((ty - 0.28) / 0.18) * math.pi))
            elif ty < 0.72:
                w = rx_f * (0.80 + 0.14 * math.sin(((ty - 0.46) / 0.26) * math.pi * 0.70))
            else:
                u_t = (ty - 0.72) / 0.28
                w = rx_f * 0.91 * ((1.0 - 0.68 * (u_t ** 1.55)))

            # Distinct crisp heel block (0..0.30), deep hollow arch (0.30..0.52), flat forefoot + toe-spring
            if ty <= 0.29:
                zb, zt = 0.000, 0.030
            elif ty <= 0.33:
                # Sharp vertical step up into plantar arch (real combat heel!)
                u_s = (ty - 0.29) / 0.04
                zb = 0.015 * u_s
                zt = 0.030 - 0.004 * u_s
            elif ty < 0.52:
                u_a = (ty - 0.33) / 0.19
                zb = 0.015 * (1.0 - (u_a ** 1.6))
                zt = 0.026 - 0.004 * u_a
            else:
                u_f = (ty - 0.52) / 0.48
                ts = 0.009 * (max(0.0, (u_f - 0.55) / 0.45) ** 2.0)
                zb = 0.000 + ts
                zt = 0.022 + ts

            zm = zb + (zt - zb) * 0.62
            sole_bot.append((bm_sole.verts.new((cx_f - w * 0.95, y, zb)), bm_sole.verts.new((cx_f + w * 0.95, y, zb))))
            sole_mid.append((bm_sole.verts.new((cx_f - w * 1.00, y, zm)), bm_sole.verts.new((cx_f + w * 1.00, y, zm))))
            sole_top.append((bm_sole.verts.new((cx_f - w * 0.97, y, zt)), bm_sole.verts.new((cx_f + w * 0.97, y, zt))))

        for iy in range(n_y - 1):
            bl0, br0 = sole_bot[iy]; bl1, br1 = sole_bot[iy + 1]
            ml0, mr0 = sole_mid[iy]; ml1, mr1 = sole_mid[iy + 1]
            tl0, tr0 = sole_top[iy]; tl1, tr1 = sole_top[iy + 1]
            bm_sole.faces.new((bl0, br0, br1, bl1))  # bottom (follows arch!)
            bm_sole.faces.new((tl1, tr1, tr0, tl0))  # top
            bm_sole.faces.new((bl0, bl1, ml1, ml0))  # lower left bevel
            bm_sole.faces.new((ml0, ml1, tl1, tl0))  # upper left welt
            bm_sole.faces.new((br1, br0, mr0, mr1))  # lower right bevel
            bm_sole.faces.new((mr1, mr0, tr0, tr1))  # upper right welt
        # Cap heel back & toe front cleanly
        bm_sole.faces.new((sole_bot[0][0], sole_mid[0][0], sole_mid[0][1], sole_bot[0][1]))
        bm_sole.faces.new((sole_mid[0][0], sole_top[0][0], sole_top[0][1], sole_mid[0][1]))
        bm_sole.faces.new((sole_bot[-1][1], sole_mid[-1][1], sole_mid[-1][0], sole_bot[-1][0]))
        bm_sole.faces.new((sole_mid[-1][1], sole_top[-1][1], sole_top[-1][0], sole_mid[-1][0]))

        # --- B) High-Res Foot Vamp & Heel Counter (36 x 18 smooth organic quads) ---
        n_fa = 36
        n_fv = 18
        vamp_rings = []
        for iv in range(n_fv):
            tv = iv / (n_fv - 1)
            ring = []
            for ia in range(n_fa):
                ang = (ia / n_fa) * 2.0 * math.pi
                ring.append(bm_leather.verts.new(_foot_point(ang, tv, cfg, side, r_off=0.0)))
            vamp_rings.append(ring)

        for iv in range(n_fv - 1):
            for ia in range(n_fa):
                ia2 = (ia + 1) % n_fa
                bm_leather.faces.new((vamp_rings[iv][ia], vamp_rings[iv][ia2], vamp_rings[iv + 1][ia2], vamp_rings[iv + 1][ia]))
        bm_leather.faces.new(vamp_rings[0][::-1])

        # --- C) High-Res Anatomical Calf Shaft (48 x 32 quads + Ankle Wrinkles + Rear Seam & V-Notch!) ---
        n_su = 48
        n_sz = 32
        sh_out = []
        sh_in = []
        for iz in range(n_sz):
            tz = iz / (n_sz - 1)
            r_o = []
            r_i = []
            for iu in range(n_su):
                th = (iu / n_su) * 2.0 * math.pi - math.pi
                # Front Gothic peak + subtle rear V-notch at theta = +-pi (Image 2!)
                front_peak = (cfg["z_peak"] - cfg["z_top"]) * (max(0.0, math.cos(th)) ** 2.4)
                rear_dist = abs(abs(th) - math.pi)
                rear_v_notch = -0.014 * math.exp(-((rear_dist / 0.14) ** 2))
                z_max_th = cfg["z_top"] + front_peak + rear_v_notch
                z_cur = 0.105 + tz * (z_max_th - 0.105)
                r_o.append(bm_leather.verts.new(_shaft_point(th, z_cur, cfg, side, r_off=0.0, add_wrinkles=True)))
                if iz >= n_sz - 8:
                    r_i.append(bm_lining.verts.new(_shaft_point(th, z_cur, cfg, side, r_off=-0.0065)))
            sh_out.append(r_o)
            if r_i:
                sh_in.append(r_i)

        for iz in range(n_sz - 1):
            for iu in range(n_su):
                iu2 = (iu + 1) % n_su
                bm_leather.faces.new((sh_out[iz][iu], sh_out[iz][iu2], sh_out[iz + 1][iu2], sh_out[iz + 1][iu]))

        # Crimson inner lining + rolled crimson top lip
        for iz in range(len(sh_in) - 1):
            for iu in range(n_su):
                iu2 = (iu + 1) % n_su
                bm_lining.faces.new((sh_in[iz][iu2], sh_in[iz][iu], sh_in[iz + 1][iu], sh_in[iz + 1][iu2]))
        rim_top = []
        for iu in range(n_su):
            th = (iu / n_su) * 2.0 * math.pi - math.pi
            front_peak = (cfg["z_peak"] - cfg["z_top"]) * (max(0.0, math.cos(th)) ** 2.4)
            rear_dist = abs(abs(th) - math.pi)
            rear_v_notch = -0.014 * math.exp(-((rear_dist / 0.14) ** 2))
            z_max_th = cfg["z_top"] + front_peak + rear_v_notch
            rim_top.append(bm_lining.verts.new(_shaft_point(th, z_max_th + 0.0005, cfg, side, r_off=-0.0010)))
        for iu in range(n_su):
            iu2 = (iu + 1) % n_su
            bm_lining.faces.new((sh_in[-1][iu], sh_in[-1][iu2], rim_top[iu2], rim_top[iu]))

    bmesh.ops.recalc_face_normals(bm_sole, faces=bm_sole.faces)
    bmesh.ops.recalc_face_normals(bm_leather, faces=bm_leather.faces)
    bmesh.ops.recalc_face_normals(bm_lining, faces=bm_lining.faces)

    return [
        _make_obj(f"{prefix}_Sole", bm_sole, mats["sole_dark"], col),
        _make_obj(f"{prefix}_Leather", bm_leather, mats["black_leather"], col),
        _make_obj(f"{prefix}_Lining", bm_lining, mats["inner_lining"], col),
    ]


# ---------------------------------------------------------------------------
# Part 2: 3D Forged Gothic Steel Greave + Continuous Crimson Backing (v4)
# (Piecewise Bézier beveled ribs — ZERO SDF stair-stepping, 100% Armor v10b harmony!)
# ---------------------------------------------------------------------------
def _eval_bezier_2d(p0, p1, p2, p3, n=24):
    pts = []
    for i in range(n):
        t = i / (n - 1)
        mt = 1.0 - t
        x = mt**3 * p0[0] + 3 * mt**2 * t * p1[0] + 3 * mt * t**2 * p2[0] + t**3 * p3[0]
        y = mt**3 * p0[1] + 3 * mt**2 * t * p1[1] + 3 * mt * t**2 * p2[1] + t**3 * p3[1]
        pts.append((x, y))
    return pts


def _add_forged_rib(bm, pts, normals, width=0.014, thick=0.0068, peak_ratio=1.18,
                    taper_start=1.0, taper_end=1.0, closed=False):
    """
    True 3D forged beveled steel rib (faceted chamfered profile with subtle central ridge)
    matching WarriorArmor v10b trim language 1:1.
    """
    n = len(pts)
    if n < 2:
        return
    prof = [
        (-1.00, -0.18),
        (-0.92,  0.42),
        (-0.48,  0.94),
        ( 0.00,  peak_ratio),
        ( 0.48,  0.94),
        ( 0.92,  0.42),
        ( 1.00, -0.18),
    ]
    rings = []
    for i in range(n):
        t = i / (n - 1) if n > 1 else 0.0
        tw = 1.0
        if taper_start < 1.0 and t < 0.18:
            u = t / 0.18
            tw *= taper_start + (1.0 - taper_start) * (u * u * (3.0 - 2.0 * u))
        if taper_end < 1.0 and t > 0.82:
            u = (1.0 - t) / 0.18
            tw *= taper_end + (1.0 - taper_end) * (u * u * (3.0 - 2.0 * u))
        w_cur = width * tw * 0.5
        th_cur = thick * (0.65 + 0.35 * tw)

        p = pts[i]
        nrm = normals[i].normalized()
        if closed:
            tang = (pts[(i + 1) % n] - pts[(i - 1) % n]).normalized()
        else:
            tang = (pts[min(n - 1, i + 1)] - pts[max(0, i - 1)]).normalized()
        if tang.length < 1e-6:
            tang = Vector((0.0, 0.0, 1.0))
        sax = tang.cross(nrm)
        if sax.length < 1e-6:
            sax = Vector((1.0, 0.0, 0.0))
        else:
            sax.normalize()
        rings.append([bm.verts.new(p + sax * (wf * w_cur) + nrm * (hf * th_cur)) for wf, hf in prof])

    np_p = len(prof)
    segs = n if closed else (n - 1)
    for i in range(segs):
        i2 = (i + 1) % n
        for k in range(np_p):
            k2 = (k + 1) % np_p
            bm.faces.new((rings[i][k], rings[i][k2], rings[i2][k2], rings[i2][k]))
    if not closed:
        bm.faces.new(rings[0][::-1])
        bm.faces.new(rings[-1])


def _greave_z_bounds(th_abs, cfg):
    c = max(0.0, math.cos(th_abs))
    z_top = cfg["z_top"] + (cfg["z_peak"] - cfg["z_top"]) * (c ** 2.15)
    u_th = min(1.0, th_abs / 1.92)
    z_bot = 0.128 + 0.036 * (u_th ** 1.35)
    return z_bot, z_top


def _greave_rear_theta(tz):
    if tz < 0.35:
        u = tz / 0.35
        return 1.36 + 0.34 * (u * u * (3.0 - 2.0 * u))
    else:
        u = (tz - 0.35) / 0.65
        return 1.70 + 0.22 * (u ** 0.72)


def _greave_pt(th, tz, cfg, side, r_off=0.0):
    z_bot, z_top = _greave_z_bounds(abs(th), cfg)
    z = z_bot + tz * (z_top - z_bot)
    return _shaft_point(th, z, cfg, side, r_off=r_off, add_wrinkles=False)


def _greave_nrm(th, tz, cfg, side):
    z_bot, z_top = _greave_z_bounds(abs(th), cfg)
    z = z_bot + tz * (z_top - z_bot)
    return _shaft_normal(th, z, cfg, side)


def build_organic_sdf_greave(cfg, mats, col, prefix):
    """
    WarriorBoots v4 Forged Gothic Greave:
      - Smooth continuous pillowed crimson leather backing with `CrimsonEdgeShadow`
      - Sculpted dark-plate central hourglass shin shield + bright forged keel ridge
      - Piecewise Bézier 3D beveled silver perimeter & 3 sweeping cross-ribs per side
      - ZERO jagged cutouts, ZERO melted edges!
    """
    bm_crim = bmesh.new()
    bm_dark = bmesh.new()
    bm_trim = bmesh.new()

    def _spine_half_th(tz):
        knee = 0.28 * math.exp(-(((tz - 0.86) / 0.14) ** 2))
        ankle = 0.34 * math.exp(-(((tz - 0.04) / 0.13) ** 2))
        tip_taper = 1.0 - 0.72 * max(0.0, (tz - 0.92) / 0.08) ** 1.4
        return (0.14 + knee + ankle) * tip_taper

    # Cross-ribs start cleanly INSIDE the spine border & terminate INSIDE the rear border (100% flush fusion!)
    rib1_uv = _eval_bezier_2d((_spine_half_th(0.91) - 0.02, 0.91), (0.72, 0.90), (1.32, 0.86), (_greave_rear_theta(0.84) - 0.02, 0.84), 22)
    rib2_uv = _eval_bezier_2d((_spine_half_th(0.72) - 0.02, 0.72), (0.68, 0.75), (1.28, 0.74), (_greave_rear_theta(0.71) - 0.02, 0.71), 22)
    rib3_uv = _eval_bezier_2d((_spine_half_th(0.45) - 0.02, 0.45), (0.62, 0.56), (1.22, 0.56), (_greave_rear_theta(0.49) - 0.02, 0.49), 22)

    def _dist_to_ribs(th_abs, tz):
        d = min(
            abs(tz - 1.0) * 1.4,
            abs(tz - 0.0) * 1.4,
            abs(th_abs - _greave_rear_theta(tz)) * 0.75,
            max(0.0, th_abs - _spine_half_th(tz)) * 0.85,
        )
        for ruv in (rib1_uv, rib2_uv, rib3_uv):
            d = min(d, _sd_polyline(th_abs, tz, ruv))
        return d

    # 1) Smooth Continuous Pillowed Crimson Backing (with CrimsonEdgeShadow!)
    color_layer = bm_crim.loops.layers.color.new("CrimsonEdgeShadow")
    n_u, n_z = 44, 34
    for side in (-1.0, 1.0):
        grid = []
        sh_grid = []
        for iz in range(n_z):
            tz = iz / (n_z - 1)
            th_max = _greave_rear_theta(tz) - 0.03
            row = []
            srow = []
            for iu in range(n_u):
                u = (iu / (n_u - 1)) * 2.0 - 1.0
                th = u * th_max
                d_rib = _dist_to_ribs(abs(th), tz)
                pillow = 0.0026 * min(1.0, max(0.0, d_rib / 0.09))
                r_off = 0.0022 + pillow
                row.append(bm_crim.verts.new(_greave_pt(th, tz, cfg, side, r_off=r_off)))
                sf = min(1.0, max(0.0, (d_rib - 0.015) / 0.11))
                sf = sf * sf * (3.0 - 2.0 * sf)
                srow.append(0.24 + 0.76 * sf)
            grid.append(row)
            sh_grid.append(srow)

        for iz in range(n_z - 1):
            for iu in range(n_u - 1):
                a, b = grid[iz][iu], grid[iz][iu + 1]
                c_v, d_v = grid[iz + 1][iu + 1], grid[iz + 1][iu]
                f = bm_crim.faces.new((a, b, c_v, d_v))
                vals = (sh_grid[iz][iu], sh_grid[iz][iu + 1], sh_grid[iz + 1][iu + 1], sh_grid[iz + 1][iu])
                for lp, sv in zip(f.loops, vals):
                    lp[color_layer] = (sv, sv, sv, 1.0)

    # 2) Sculpted Dark-Plate Central Hourglass Shin Shield (Warrior_DarkPlate)
    n_sp_z, n_sp_u = 32, 11
    for side in (-1.0, 1.0):
        sp_out = []
        sp_in = []
        for iz in range(n_sp_z):
            tz = iz / (n_sp_z - 1)
            hw = _spine_half_th(tz)
            ro, ri = [], []
            for iu in range(n_sp_u):
                u = (iu / (n_sp_u - 1)) * 2.0 - 1.0
                th = u * hw
                ridge = 0.0042 * (1.0 - abs(u)) ** 1.15
                bevel_edge = 1.0 - max(0.0, (abs(u) - 0.80) / 0.20) ** 2 * 0.55
                h_out = 0.0052 + (0.0038 + ridge) * bevel_edge
                ro.append(bm_dark.verts.new(_greave_pt(th, tz, cfg, side, r_off=h_out)))
                ri.append(bm_dark.verts.new(_greave_pt(th, tz, cfg, side, r_off=0.0018)))
            sp_out.append(ro)
            sp_in.append(ri)

        for iz in range(n_sp_z - 1):
            for iu in range(n_sp_u - 1):
                bm_dark.faces.new((sp_out[iz][iu], sp_out[iz][iu + 1], sp_out[iz + 1][iu + 1], sp_out[iz + 1][iu]))
                bm_dark.faces.new((sp_in[iz][iu + 1], sp_in[iz][iu], sp_in[iz + 1][iu], sp_in[iz + 1][iu + 1]))
        for iz in range(n_sp_z - 1):
            bm_dark.faces.new((sp_in[iz][0], sp_out[iz][0], sp_out[iz + 1][0], sp_in[iz + 1][0]))
            bm_dark.faces.new((sp_out[iz][-1], sp_in[iz][-1], sp_in[iz + 1][-1], sp_out[iz + 1][-1]))
        for iu in range(n_sp_u - 1):
            bm_dark.faces.new((sp_in[0][iu], sp_in[0][iu + 1], sp_out[0][iu + 1], sp_out[0][iu]))
            bm_dark.faces.new((sp_out[-1][iu], sp_out[-1][iu + 1], sp_in[-1][iu + 1], sp_in[-1][iu]))

    # 3) True 3D Forged Beveled Silver Ribs & Frame (Warrior_SteelTrim)
    for side in (-1.0, 1.0):
        # 3a) Crisp Central Shin Keel Ridge (echoes Chestplate sternum keel!)
        keel_pts, keel_nrms = [], []
        for i in range(30):
            tz = i / 29.0
            keel_pts.append(_greave_pt(0.0, tz, cfg, side, r_off=0.0092))
            keel_nrms.append(_greave_nrm(0.0, tz, cfg, side))
        _add_forged_rib(bm_trim, keel_pts, keel_nrms, width=0.011, thick=0.0046, peak_ratio=1.35,
                        taper_start=0.70, taper_end=0.45)

        # 3b) Left & Right Hourglass Spine Edge Trims
        for sgn in (-1.0, 1.0):
            pts, nrms = [], []
            for i in range(30):
                tz = i / 29.0
                th = sgn * _spine_half_th(tz)
                pts.append(_greave_pt(th, tz, cfg, side, r_off=0.0056))
                nrms.append(_greave_nrm(th, tz, cfg, side))
            _add_forged_rib(bm_trim, pts, nrms, width=0.011, thick=0.0052, peak_ratio=1.22,
                            taper_start=0.85, taper_end=0.65)

        # 3c) Top Knee Crown Rim
        top_pts, top_nrms = [], []
        for i in range(41):
            u = (i / 40.0) * 2.0 - 1.0
            th = u * _greave_rear_theta(1.0)
            top_pts.append(_greave_pt(th, 1.0, cfg, side, r_off=0.0052))
            top_nrms.append(_greave_nrm(th, 1.0, cfg, side))
        _add_forged_rib(bm_trim, top_pts, top_nrms, width=0.016, thick=0.0072, peak_ratio=1.20)

        # 3d) Bottom Ankle Collar Rim
        bot_pts, bot_nrms = [], []
        for i in range(37):
            u = (i / 36.0) * 2.0 - 1.0
            th = u * _greave_rear_theta(0.0)
            bot_pts.append(_greave_pt(th, 0.0, cfg, side, r_off=0.0050))
            bot_nrms.append(_greave_nrm(th, 0.0, cfg, side))
        _add_forged_rib(bm_trim, bot_pts, bot_nrms, width=0.016, thick=0.0070, peak_ratio=1.18)

        # 3e) Continuous S-Curve Rear Border Rails + 3 Sweeping Cross-Ribs
        for sgn in (-1.0, 1.0):
            r_pts, r_nrms = [], []
            for i in range(32):
                tz = i / 31.0
                th = sgn * _greave_rear_theta(tz)
                r_pts.append(_greave_pt(th, tz, cfg, side, r_off=0.0048))
                r_nrms.append(_greave_nrm(th, tz, cfg, side))
            _add_forged_rib(bm_trim, r_pts, r_nrms, width=0.016, thick=0.0072, peak_ratio=1.18)

            for ruv, rw in ((rib1_uv, 0.0135), (rib2_uv, 0.0145), (rib3_uv, 0.0145)):
                c_pts = [_greave_pt(sgn * th_a, tz_a, cfg, side, r_off=0.0044) for th_a, tz_a in ruv]
                c_nrms = [_greave_nrm(sgn * th_a, tz_a, cfg, side) for th_a, tz_a in ruv]
                _add_forged_rib(bm_trim, c_pts, c_nrms, width=rw, thick=0.0062, peak_ratio=1.20,
                                taper_start=0.72, taper_end=0.72)

            for tz_riv in (0.84, 0.71, 0.49):
                th_r = sgn * (_greave_rear_theta(tz_riv) - 0.02)
                p_r = _greave_pt(th_r, tz_riv, cfg, side, r_off=0.0112)
                bmesh.ops.create_icosphere(bm_trim, subdivisions=1, radius=0.0028, matrix=Matrix.Translation(p_r))

        p_kp = _greave_pt(0.0, 0.93, cfg, side, r_off=0.0132)
        bmesh.ops.create_icosphere(bm_trim, subdivisions=1, radius=0.0034, matrix=Matrix.Translation(p_kp))

    for bm_x in (bm_crim, bm_dark, bm_trim):
        bmesh.ops.recalc_face_normals(bm_x, faces=bm_x.faces)

    ob_cr = _make_obj(f"{prefix}_CrimsonPanels", bm_crim, mats["crimson_cordovan"], col)
    ob_dk = _make_obj(f"{prefix}_DarkShinShield", bm_dark, mats["dark_plate"], col)
    ob_tr = _make_obj(f"{prefix}_SteelGreave", bm_trim, mats["steel"], col)
    return [ob_cr, ob_dk, ob_tr]


# ---------------------------------------------------------------------------
# Part 3: 3D Forged Beveled Instep Cage (4 Crisp Chevron Arches + Side Rails!)
# ---------------------------------------------------------------------------
def _foot_normal(ang, tv, cfg, side=1.0):
    p0 = _foot_point(ang, tv, cfg, side, r_off=0.0)
    p1 = _foot_point(ang, tv, cfg, side, r_off=0.01)
    return (p1 - p0).normalized()


def build_organic_sdf_instep(cfg, mats, col, prefix):
    """
    WarriorBoots v4 Forged Instep Cage:
      - Pure 3D beveled forged-steel arches & side rails directly on `_foot_point`
      - ZERO SDF stair-stepping, ZERO melted blobs!
    """
    bm = bmesh.new()

    arch_specs = [
        (_eval_bezier_2d((0.0, 0.96), (0.50, 0.84), (1.12, 0.60), (1.56, 0.11), 18), 0.0135, 0.0056),
        (_eval_bezier_2d((0.0, 0.74), (0.46, 0.62), (0.98, 0.40), (1.36, 0.09), 18), 0.0130, 0.0054),
        (_eval_bezier_2d((0.0, 0.50), (0.46, 0.46), (0.92, 0.30), (1.16, 0.08), 16), 0.0125, 0.0052),
        (_eval_bezier_2d((0.0, 0.25), (0.34, 0.23), (0.68, 0.15), (0.92, 0.07), 16), 0.0115, 0.0048),
    ]

    rail_uv = (
        _eval_bezier_2d((0.86, 0.07), (1.15, 0.07), (1.48, 0.08), (1.70, 0.14), 14)
        + _eval_bezier_2d((1.70, 0.14), (1.82, 0.30), (1.68, 0.68), (1.42, 1.00), 14)[1:]
    )

    for side in (-1.0, 1.0):
        for half_uv, w_rib, th_rib in arch_specs:
            full_uv = [(-a, t) for a, t in reversed(half_uv[1:])] + list(half_uv)
            pts = [_foot_point(a, t, cfg, side, r_off=0.0016) for a, t in full_uv]
            nrms = [_foot_normal(a, t, cfg, side) for a, t in full_uv]
            _add_forged_rib(bm, pts, nrms, width=w_rib, thick=th_rib, peak_ratio=1.22)

        for sgn in (-1.0, 1.0):
            r_pts = [_foot_point(sgn * a, t, cfg, side, r_off=0.0016) for a, t in rail_uv]
            r_nrms = [_foot_normal(sgn * a, t, cfg, side) for a, t in rail_uv]
            _add_forged_rib(bm, r_pts, r_nrms, width=0.0135, thick=0.0056, peak_ratio=1.18,
                            taper_start=0.75, taper_end=0.85)

    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    return _make_obj(f"{prefix}_SteelInstep", bm, mats["steel"], col)


# ---------------------------------------------------------------------------
# Part 4: 3 Detailed Rear Straps + Riveted Triangular Steel Tabs + Pin Buckles
# ---------------------------------------------------------------------------
def _add_beveled_ribbon(bm, pts, normals, width, thick=0.0048):
    n = len(pts)
    prof = [(-1.0, 0.0), (-1.0, 0.6), (-0.75, 1.0), (0.75, 1.0), (1.0, 0.6), (1.0, 0.0)]
    rings = []
    for i in range(n):
        p = pts[i]
        nrm = normals[i].normalized()
        tang = (pts[min(n - 1, i + 1)] - pts[max(0, i - 1)]).normalized()
        sax = tang.cross(nrm).normalized()
        hw = width * 0.5
        rings.append([bm.verts.new(p + sax * (wf * hw) + nrm * (hf * thick)) for wf, hf in prof])
    np = len(prof)
    for i in range(n - 1):
        for k in range(np):
            k2 = (k + 1) % np
            bm.faces.new((rings[i][k], rings[i][k2], rings[i + 1][k2], rings[i + 1][k]))
    bm.faces.new(rings[0][::-1])
    bm.faces.new(rings[-1])


def build_rear_straps_and_hardware(cfg, mats, col, prefix):
    bm_st = bmesh.new()
    bm_seam = bmesh.new()
    bm_bk = bmesh.new()
    bm_tab = bmesh.new()

    # Exact strap heights matching Image 2 & Image 3 (upper calf, mid calf, lower ankle)
    strap_specs = [
        (cfg["z_top"] - 0.062, 1.90),
        (cfg["z_top"] - 0.148, 1.86),
        (0.188,                1.54),
    ]

    for side in (-1.0, 1.0):
        # 0b) Pronounced rear vertical stitched BLACK leather center seam (Image 0!)
        for th_seam in (math.pi - 0.045, math.pi + 0.045):
            s_pts, s_nrms = [], []
            for k in range(28):
                tk = k / 27.0
                zz = 0.040 + tk * (cfg["z_top"] - 0.056)
                s_pts.append(_shaft_point(th_seam, zz, cfg, side, r_off=0.0008, add_wrinkles=False))
                s_nrms.append(_shaft_normal(th_seam, zz, cfg, side))
            _add_beveled_ribbon(bm_seam, s_pts, s_nrms, width=0.0055, thick=0.0020)

        for zs, th_edge in strap_specs:
            # 1) Rear horizontal leather cinch strap hugging the calf
            pts, nrms = [], []
            steps = 24
            for i in range(steps):
                t = i / (steps - 1)
                th = th_edge + t * (2.0 * math.pi - 2.0 * th_edge)
                pts.append(_shaft_point(th, zs, cfg, side, r_off=0.0022, add_wrinkles=False))
                nrms.append(_shaft_normal(th, zs, cfg, side))
            _add_beveled_ribbon(bm_st, pts, nrms, width=0.021, thick=0.0046)

            # 2) On BOTH rear edges: riveted triangular steel tab (Image 2 & 3!) + dark-steel pin buckle!
            for sgn_r in (1.0, -1.0):
                # Triangular steel mounting tab anchored cleanly onto rear greave border
                th_tab = sgn_r * (th_edge - 0.04)
                p_t = _shaft_point(th_tab, zs, cfg, side, r_off=0.0052)
                n_t = _shaft_normal(th_tab, zs, cfg, side)
                up = Vector((0.0, 0.0, 1.0))
                tang = up.cross(n_t).normalized()
                # Point triangle forward toward greave rib
                fwd_sign = -sgn_r * side
                # 3-vertex extruded riveted shield tab
                tab_pts_2d = [
                    (0.0,  0.013),
                    (0.0, -0.013),
                    (fwd_sign * 0.017, 0.0),
                ]
                vf = [bm_tab.verts.new(p_t + tang * ox + up * oz + n_t * 0.0038) for ox, oz in tab_pts_2d]
                vb = [bm_tab.verts.new(p_t + tang * ox + up * oz - n_t * 0.0015) for ox, oz in tab_pts_2d]
                bm_tab.faces.new(vf)
                bm_tab.faces.new(vb[::-1])
                for k in range(3):
                    k2 = (k + 1) % 3
                    bm_tab.faces.new((vf[k], vb[k], vb[k2], vf[k2]))
                # Rivet dome on tab
                riv_c = p_t + tang * (fwd_sign * 0.007) + n_t * 0.0048
                bmesh.ops.create_icosphere(bm_tab, subdivisions=1, radius=0.0030, matrix=Matrix.Translation(riv_c))

                # Dark-steel buckle positioned cleanly BEHIND the greave edge (ZERO overlap!)
                th_b = sgn_r * (th_edge + 0.28)
                p_b = _shaft_point(th_b, zs, cfg, side, r_off=0.0068)
                n_b = _shaft_normal(th_b, zs, cfg, side)
                tang_b = up.cross(n_b).normalized()
                rot_m = Matrix((tang_b, n_b, up)).transposed().to_4x4()
                bw, bh, bt = 0.020, 0.026, 0.0044
                bars = [
                    (0.0,  bh * 0.5, bw, 0.0036),
                    (0.0, -bh * 0.5, bw, 0.0036),
                    ( bw * 0.5, 0.0, 0.0038, bh + 0.003),
                    (-bw * 0.5, 0.0, 0.0038, bh + 0.003),
                    (0.0, 0.0, 0.0026, bh),  # center buckle bar
                    (fwd_sign * 0.004, 0.0, 0.009, 0.0024),  # buckle prong!
                ]
                for ox, oz, sx, sz in bars:
                    c_bar = p_b + tang_b * ox + up * oz
                    bmesh.ops.create_cube(bm_bk, size=1.0, matrix=Matrix.Translation(c_bar) @ rot_m @ Matrix.Diagonal((sx, bt, sz, 1.0)))

    bmesh.ops.recalc_face_normals(bm_st, faces=bm_st.faces)
    bmesh.ops.recalc_face_normals(bm_seam, faces=bm_seam.faces)
    bmesh.ops.recalc_face_normals(bm_bk, faces=bm_bk.faces)
    bmesh.ops.recalc_face_normals(bm_tab, faces=bm_tab.faces)
    return [
        _make_obj(f"{prefix}_Straps", bm_st, mats["strap_leather"], col),
        _make_obj(f"{prefix}_RearSeam", bm_seam, mats["black_leather"], col),
        _make_obj(f"{prefix}_Buckles", bm_bk, mats["dark_steel"], col),
        _make_obj(f"{prefix}_Tabs", bm_tab, mats["steel"], col),
    ]


# ---------------------------------------------------------------------------
# Master Builder
# ---------------------------------------------------------------------------
def build_warrior_boots(rig_id="girl", offset_x=0.0, collection=None):
    cfg = RIG_BOOT_CFG[rig_id]
    col = collection or bpy.context.scene.collection
    mats = get_warrior_boot_materials()
    prefix = f"WarriorBoots_{rig_id.capitalize()}"

    if prefix in bpy.data.objects:
        bpy.data.objects.remove(bpy.data.objects[prefix], do_unlink=True)

    parts = []
    parts.extend(build_anatomical_boot_body(cfg, mats, col, prefix))
    parts.extend(build_organic_sdf_greave(cfg, mats, col, prefix))
    parts.append(build_organic_sdf_instep(cfg, mats, col, prefix))
    parts.extend(build_rear_straps_and_hardware(cfg, mats, col, prefix))

    bpy.ops.object.select_all(action='DESELECT')
    for p in parts:
        p.select_set(True)
    bpy.context.view_layer.objects.active = parts[0]
    bpy.ops.object.join()

    boots = bpy.context.view_layer.objects.active
    boots.name = prefix
    boots.data.name = prefix
    boots.location.x = offset_x
    _set_smooth(boots, 42.0)
    print(f"[WarriorBoots v4] Built {prefix}: verts={len(boots.data.vertices)}, faces={len(boots.data.polygons)}")
    return boots
