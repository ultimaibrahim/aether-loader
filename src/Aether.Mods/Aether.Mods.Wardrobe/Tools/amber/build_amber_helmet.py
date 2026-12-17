"""
Amber Helmet v16 — Smooth Polished Amber + Flush Modular Fit + Dream PROFILE & Horn Medallions
==============================================================================================
Decomposed cleanly into 5 organic interlocking pieces matching
`dream_amber_helmet_target_1796853384509.jpg` (`FRONT`, `PROFILE`, `BACK`):
  1. `Dome`: Smooth polished Amber Crystal cranium + upper cranium liner (NO frontal leather!)
  2. `CenterCrest`: Flush-seated Gothic sculpted spine with channeled double-bevel depth
     (zero floating gap!) + natural ~20-deg M-brow meeting the circular temple hinge
  3. `VisorPlate`: Cohesive smooth amber visor with LONG eye-level slits extending into PROFILE,
     2 completely UNBLOCKED elongated pill vents, flush bronze slit borders (zero overlap),
     and continuous lower diagonal visor rim sweeping cleanly from temple hinge to cheek shelf
  4. `CheekPlates`: Channeled double-bevel bronze perimeter + Gothic stepped inner divider
     framing BOTH the front amber teardrop and rear curved amber wing (matching Dream PROFILE!),
     with graceful concave rear C-curve and 4 rivets/cheek
  5. `Horns + Circular Medallion Bezel + Ornate Filigree Collar`: 7-sided faceted crystal pincer
     horns with razor-sharp tips, tight double-rimmed bronze collar with 3D scrollwork relief,
     and circular bronze medallion ring + rivets flush on the dome connecting to the brow
  + `NapeGuard`: 3-lame flared V-chevron rear guard
"""
import math
import bpy
import bmesh
from mathutils import Vector

from amber_materials import get_amber_armor_materials
from amber_geom import (
    RIG_HEAD_CFG,
    smoothstep,
    ss,
    add_forged_rib,
    add_rivet,
    set_smooth,
    make_obj,
)

MAT_CRYSTAL = 0
MAT_BRONZE = 1
MAT_DARK_BRONZE = 2
MAT_GAMBESON = 3


def _dome_point(theta, phi, cfg, r_offset=0.0):
    # Plump, round knightly balloon dome (NOT a tall narrow egg!) matching Dream Image 2 (`42182cf2.png`)
    rx = cfg["rx"] + 0.011 + r_offset
    ry_f = cfg["ry_front"] + 0.006 + r_offset
    ry_b = cfg["ry_back"] + 0.006 + r_offset
    h = (cfg["z_top"] - cfg["z_brow"]) + 0.002 + r_offset

    c_t = math.cos(theta)
    s_t = math.sin(theta)
    back_w = max(0.0, -c_t)
    # Anatomical occipital depth at upper-back skull + pronounced FUNNEL ("efecto embudo") inward cinch below brow!
    occiput = 0.014 * (back_w ** 1.35) * (max(0.0, math.cos(phi)) ** 0.85)
    below_k = max(0.0, -phi) / 0.56  # 0 at brow, ~1 at lowered nape waist (phi=-0.56)
    funnel_x = -0.028 * (below_k ** 1.15) * (0.35 + 0.65 * back_w)
    funnel_y = -0.020 * (below_k ** 1.15) * back_w

    rx_eff = rx + funnel_x
    ry = ry_f if c_t >= 0.0 else (ry_b + occiput + funnel_y)

    c_p = math.cos(phi)
    s_p = math.sin(phi)
    # Full round upper-crown balloon fullness (`sin(2*phi)`) so upper shoulders stay broad & round!
    fullness = 1.0 + 0.088 * math.sin(2.0 * max(0.0, phi))
    crown_flat = -0.004 * (max(0.0, s_p) ** 3.0)

    x = cfg["cx"] + rx_eff * s_t * c_p * fullness
    y = cfg["cy"] - ry * c_t * c_p * fullness
    z = cfg["z_brow"] + h * math.copysign(abs(s_p) ** 0.96, s_p) + crown_flat
    return Vector((x, y, z))


def _dome_normal(theta, phi, cfg):
    p0 = _dome_point(theta, phi, cfg, 0.0)
    p1 = _dome_point(theta, phi, cfg, 0.012)
    return (p1 - p0).normalized()


def _face_point(theta, tz, cfg, r_offset=0.0):
    """
    Sharply tapered knightly faceplate (`widest at temples, narrowing boldly
    to twin sharp V-chin points at bottom`).
    """
    z_top = cfg["z_brow"] + 0.004
    z_bot = cfg["z_chin"] - 0.020
    u_th = min(1.0, abs(theta) / (0.58 * math.pi))
    jaw_slant = 0.064 * (u_th ** 0.95) * max(0.0, 1.0 - tz)
    z = z_bot + (z_top - z_bot) * tz + jaw_slant

    t_taper = 1.0 - 0.23 * (max(0.0, 1.0 - tz) ** 1.20)
    c_t = math.cos(theta)
    s_t = math.sin(theta)

    prow = 0.026 * (max(0.0, c_t) ** 1.65) * (0.35 + 0.65 * max(0.0, 1.0 - tz))
    rx = (cfg["rx"] + 0.011) * t_taper + r_offset
    ry = (cfg["ry_front"] + 0.007) * t_taper + prow + r_offset

    x = cfg["cx"] + rx * s_t
    y = cfg["cy"] - ry * c_t
    return Vector((x, y, z))


def _orient_faces_outward(bm, cfg):
    """Ensure every face normal on an open radial faceplate shell points outward."""
    center = Vector((cfg["cx"], cfg["cy"] + 0.015, 0.5 * (cfg["z_brow"] + cfg["z_chin"])))
    for f in bm.faces:
        rad = f.calc_center_median() - center
        rad.z *= 0.25
        if f.normal.dot(rad) < 0.0:
            f.normal_flip()


def _face_normal(theta, tz, cfg):
    p0 = _face_point(theta, tz, cfg, 0.0)
    p1 = _face_point(theta, tz, cfg, 0.012)
    return (p1 - p0).normalized()


def _face_point_ext(theta, tz, cfg, r_offset=0.0):
    """Evaluates `_face_point` smoothly even when `tz > 1.0` (brow temple peak)."""
    p = _face_point(theta, min(1.0, tz), cfg, r_offset=r_offset)
    if tz > 1.0:
        p.z += (tz - 1.0) * (cfg["z_brow"] - cfg["z_chin"]) * 0.85
        p -= _face_normal(theta, 1.0, cfg) * ((tz - 1.0) * 0.025)
    return p


def _brow_m_tz(th_a):
    """
    Natural M-shaped visor upper contour matching Dream FRONT & PROFILE:
    rises cleanly (~20 deg) from kite shoulders to a smooth temple peak ahead of
    the horn medallion, then sweeps concavely into the circular temple hinge!
    """
    pts = [
        (0.000, 0.835),
        (0.140, 0.860),
        (0.380, 0.945),
        (0.620, 1.025),
        (0.900, 0.975),
        (1.240, 0.895),
        (0.575 * math.pi, 0.825),  # Meets circular temple hinge cleanly!
    ]
    if th_a <= pts[0][0]:
        return pts[0][1]
    for i in range(len(pts) - 1):
        x0, y0 = pts[i]
        x1, y1 = pts[i + 1]
        if th_a <= x1:
            u = (th_a - x0) / max(1e-6, x1 - x0)
            return y0 + u * (y1 - y0)
    return pts[-1][1]


def _cheek_rear_th(tz):
    """
    Graceful concave C-curve rear boundary of the cheek plate in PROFILE
    (`media_1796868060752_ad227162.png`), sweeping from rear jaw corner up to the circular hinge.
    """
    pts = [
        (0.00, 1.24),
        (0.18, 1.19),
        (0.38, 1.22),
        (0.56, 1.38),
        (0.74, 1.66),
        (0.84, 0.575 * math.pi),
        (1.05, 0.575 * math.pi),
    ]
    if tz <= pts[0][0]:
        return pts[0][1]
    for i in range(len(pts) - 1):
        z0, t0 = pts[i]
        z1, t1 = pts[i + 1]
        if tz <= z1:
            u = (tz - z0) / max(1e-6, z1 - z0)
            return t0 + u * (t1 - t0)
    return pts[-1][1]


# ==============================================================================
# PIECE 1: GEOMETRIC CUT-GEMSTONE AMBER CRYSTAL DOME + UPPER CRANIUM LINER
# ==============================================================================
def _build_dome_and_crystals(cfg, mat_list, col, prefix):
    objs = []
    thick = 0.0110  # Deep enough that planar cut-gem facets NEVER touch inner liner!

    bm_out = bmesh.new()
    # Clean symmetric jewel-cut gemstone facets (12 radial x 6 tiers — broad luminous flat planes!)
    nu = 12
    nv = 6
    rings = []
    for iv in range(nv):
        t = iv / (nv - 1)
        row = []
        for iu in range(nu):
            th = -math.pi + (iu / nu) * 2.0 * math.pi
            th_a = abs(th)
            # Seal completely behind front M-brow (ZERO forehead gap!), while lifting cleanly
            # behind the side pill-vent zone (th_a ~ 1.05) so upper vent stays 100% open!
            if th_a < 0.65:
                phi_min = -0.105
            elif th_a < 0.575 * math.pi:
                vent_lift = 0.075 * math.exp(-((th_a - 1.06) / 0.28) ** 2)
                phi_min = -0.065 + vent_lift
            else:
                # Stretch rear cranium LOWER & tighter into the nape funnel waist (`phi=-0.54` at center-back!)
                u_rear = (th_a - 0.575 * math.pi) / (0.425 * math.pi)
                phi_min = -0.24 - 0.30 * (u_rear ** 0.85)
            phi = phi_min + t * (math.pi * 0.5 - 0.06 - phi_min)
            skirt_seal = 0.0040 * (1.0 - smoothstep(t / 0.25)) if th_a < 0.575 * math.pi else 0.0
            p = _dome_point(th, phi, cfg, r_offset=skirt_seal)
            row.append(bm_out.verts.new(p))
        rings.append(row)

    apex = bm_out.verts.new(_dome_point(0.0, math.pi * 0.5, cfg, 0.0))
    for iv in range(nv - 1):
        for iu in range(nu):
            iu2 = (iu + 1) % nu
            bm_out.faces.new((rings[iv][iu], rings[iv][iu2], rings[iv + 1][iu2], rings[iv + 1][iu])).material_index = MAT_CRYSTAL
    for iu in range(nu):
        iu2 = (iu + 1) % nu
        bm_out.faces.new((rings[-1][iu], rings[-1][iu2], apex)).material_index = MAT_CRYSTAL

    bmesh.ops.recalc_face_normals(bm_out, faces=bm_out.faces)
    objs.append(make_obj(f"{prefix}_CrystalDome", bm_out, mat_list, col, angle_deg=1.0))

    # Inner cranium liner stays strictly ABOVE the brow (phi >= 0.06) so face & pill vents are 100% open!
    bm_in = bmesh.new()
    nu_in, nv_in = 32, 10
    rings_in = []
    for iv in range(nv_in):
        t = iv / (nv_in - 1)
        phi = 0.06 + t * (math.pi * 0.5 - 0.09)
        row = []
        for iu in range(nu_in):
            th = (iu / nu_in) * 2.0 * math.pi - math.pi
            p = _dome_point(th, phi, cfg, -thick)
            row.append(bm_in.verts.new(p))
        rings_in.append(row)
    apex_in = bm_in.verts.new(_dome_point(0.0, math.pi * 0.5, cfg, -thick))
    for iv in range(nv_in - 1):
        for iu in range(nu_in):
            iu2 = (iu + 1) % nu_in
            bm_in.faces.new((rings_in[iv][iu2], rings_in[iv][iu], rings_in[iv + 1][iu], rings_in[iv + 1][iu2])).material_index = MAT_DARK_BRONZE
    for iu in range(nu_in):
        iu2 = (iu + 1) % nu_in
        bm_in.faces.new((rings_in[-1][iu2], rings_in[-1][iu], apex_in)).material_index = MAT_DARK_BRONZE
    bmesh.ops.recalc_face_normals(bm_in, faces=bm_in.faces)
    objs.append(make_obj(f"{prefix}_DomeLiner", bm_in, mat_list, col, angle_deg=45.0))
    return objs


# ==============================================================================
# PIECE 2: FLUSH CHANNELED GOTHIC CENTER CREST + KITE SHIELD + M-BROW WINGS
# ==============================================================================
def _sweep_stepped_plate(bm, pts, nrms, half_widths, mat_index=MAT_BRONZE,
                         thick_edge=0.0050, thick_groove=0.0020, thick_ridge=0.0076,
                         ridge_boosts=None, closed=False, groove_mat=MAT_DARK_BRONZE):
    """
    Crisp double-beveled Gothic plate with:
      - Deeply embedded base skirt (-0.0035) so ZERO floating gaps ever appear!
      - Raised outer bevel wall + lip
      - Recessed dark-bronze crevice groove for real 3D metallic depth
      - Raised inner ridge/spine
    """
    n = len(pts)
    if n < 2:
        return
    base_prof = [
        (-1.02, -0.0035),
        (-0.94,  0.0005),
        (-0.88,  1.00),    # outer raised lip (scaled by thick_edge)
        (-0.74,  1.06),    # outer lip crown
        (-0.62,  0.00),    # recessed groove (scaled by thick_groove)
        (-0.46,  0.00),    # recessed groove inner
        (-0.24,  0.94),    # inner shoulder
        ( 0.00,  2.00),    # center spine (scaled by thick_ridge + boost)
        ( 0.24,  0.94),
        ( 0.46,  0.00),
        ( 0.62,  0.00),
        ( 0.74,  1.06),
        ( 0.88,  1.00),
        ( 0.94,  0.0005),
        ( 1.02, -0.0035),
    ]
    # Segment material indices (groove walls get subtle dark_bronze depth contrast!)
    seg_mats = [
        MAT_DARK_BRONZE,  # 0: embedded skirt -> wall
        mat_index,        # 1: outer bevel wall
        mat_index,        # 2: outer lip top
        groove_mat,       # 3: drop into groove
        groove_mat,       # 4: groove floor
        mat_index,        # 5: rise to inner shoulder
        mat_index,        # 6: shoulder -> ridge
        mat_index,        # 7: ridge -> shoulder
        mat_index,        # 8: shoulder -> groove
        groove_mat,       # 9: groove floor
        groove_mat,       # 10: rise from groove
        mat_index,        # 11: outer lip top
        mat_index,        # 12: outer bevel wall
        MAT_DARK_BRONZE,  # 13: wall -> embedded skirt
        MAT_DARK_BRONZE,  # 14: bottom cap
    ]

    rings = []
    for i in range(n):
        p = pts[i]
        nrm = nrms[i].normalized()
        if closed:
            p_prev = pts[(i - 1) % n]
            p_next = pts[(i + 1) % n]
        else:
            p_prev = pts[max(0, i - 1)]
            p_next = pts[min(n - 1, i + 1)]
        tang = p_next - p_prev
        tang = Vector((0.0, 0.0, 1.0)) if tang.length < 1e-6 else tang.normalized()
        sax = tang.cross(nrm)
        sax = Vector((1.0, 0.0, 0.0)) if sax.length < 1e-6 else sax.normalized()
        hw = max(0.0008, half_widths[i])
        r_boost = ridge_boosts[i] if ridge_boosts is not None else 0.0

        ring = []
        for idx_p, (wf, hf_code) in enumerate(base_prof):
            if idx_p in (0, 14):
                hf = -0.0035
            elif idx_p in (1, 13):
                hf = 0.0005
            elif idx_p in (4, 5, 9, 10):
                hf = thick_groove + r_boost * 0.25
            elif idx_p == 7:
                hf = thick_ridge + r_boost
            else:
                hf = thick_edge * hf_code + r_boost * 0.45
            ring.append(bm.verts.new(p + sax * (wf * hw) + nrm * hf))
        rings.append(ring)

    np_p = len(base_prof)
    seg_count = n if closed else (n - 1)
    for i in range(seg_count):
        i2 = (i + 1) % n
        for k in range(np_p):
            k2 = (k + 1) % np_p
            bm.faces.new((rings[i][k], rings[i][k2], rings[i2][k2], rings[i2][k])).material_index = seg_mats[k]
    if not closed:
        bm.faces.new(rings[0][::-1]).material_index = mat_index
        bm.faces.new(rings[-1]).material_index = mat_index


def _build_brow_and_crest(bm, cfg):
    """
    Continuous FLUSH-SEATED CenterCrest piece + Channeled M-Brow Wings:
      - Zero floating gap over the dome (`pts_c` seated at `r_offset=-0.0008`, height via `ridge_boosts`!)
      - Sharp Gothic kite tip between eyes -> diamond shoulders -> concave waist -> forehead barbs
      - Natural ~20-deg M-brow meeting the circular temple hinge cleanly
      - Inner-brow gusset tucked cleanly behind kite/brow with ZERO slit overlap
    """
    pts_c, nrms_c, hws_c, boosts_c = [], [], [], []

    # Section A: Front Gothic Kite Shield
    kite_samples = [
        (0.715, 0.0014),
        (0.770, 0.0074),
        (0.835, 0.0145),
        (0.895, 0.0230),
        (0.945, 0.0155),
        (0.990, 0.0108),
    ]
    for tz, hw in kite_samples:
        pts_c.append(_face_point(0.0, tz, cfg, r_offset=0.0022))
        nrms_c.append(_face_normal(0.0, tz, cfg))
        hws_c.append(hw)
        boosts_c.append(0.0005)

    # Smooth bridge station between faceplate prow and dome forehead (flush!)
    p_br0 = _face_point(0.0, 1.00, cfg, r_offset=0.0018)
    p_br1 = _dome_point(0.0, 0.04 * math.pi, cfg, r_offset=-0.0005)
    pts_c.append(p_br0.lerp(p_br1, 0.5))
    nrms_c.append(_face_normal(0.0, 1.00, cfg).lerp(_dome_normal(0.0, 0.04 * math.pi, cfg), 0.5).normalized())
    hws_c.append(0.0102)
    boosts_c.append(0.0008)

    # Section B: Scalloped Forehead Barbs -> FLUSH Crown Ridge -> Elongated Rear Cranium (merges cleanly into T-Band!)
    n_arc = 52
    for i in range(n_arc):
        s = i / (n_arc - 1)
        phi_tot = 0.05 * math.pi + s * (1.10 * math.pi)  # Runs down to phi = -0.15*pi (-0.47 rad), meeting T-band!
        if phi_tot <= 0.5 * math.pi:
            th, ph = 0.0, phi_tot
        else:
            th, ph = math.pi, math.pi - phi_tot

        if s < 0.07:
            hw = 0.0102 - 0.0012 * smoothstep(s / 0.07)
        elif s < 0.19:
            u_b = (s - 0.07) / 0.12
            hw = 0.0090 + 0.0140 * (u_b ** 1.35)
        elif s < 0.27:
            u_b = (s - 0.19) / 0.08
            hw = 0.0230 - 0.0065 * smoothstep(u_b)
        elif s < 0.58:
            hw = 0.0165 - 0.0020 * smoothstep((s - 0.27) / 0.31)
        elif s < 0.66:
            # Symmetrical Gothic rear crown barbs (`media_1796871098930_13e5d09e.png`!)
            u_rb = (s - 0.58) / 0.08
            hw = 0.0145 + 0.0075 * math.sin(math.pi * u_rb)
        else:
            # Slender spine running cleanly down into the organic inverted-T nape collar band (ZERO diamond overlap!)
            u_w = (s - 0.66) / 0.34
            hw = 0.0145 - 0.0040 * smoothstep(u_w)

        p = _dome_point(th, ph, cfg, r_offset=-0.0006)
        ridge_boost = 0.0048 * math.exp(-((s - 0.40) / 0.22) ** 2)
        pts_c.append(p)
        nrms_c.append(_dome_normal(th, ph, cfg))
        hws_c.append(hw)
        boosts_c.append(ridge_boost)

    _sweep_stepped_plate(
        bm, pts_c, nrms_c, hws_c, mat_index=MAT_BRONZE,
        thick_edge=0.0058, thick_groove=0.0022, thick_ridge=0.0092,
        ridge_boosts=boosts_c,
    )

    # Sculpted inner Gothic spear/dagger emblem embossed cleanly on the kite face (`media_1796869032559_615262c0.png`!)
    pts_emb, nrms_emb, hws_emb = [], [], []
    emb_samples = [
        (0.750, 0.0010),
        (0.815, 0.0068),
        (0.875, 0.0115),
        (0.925, 0.0055),
        (0.965, 0.0012),
    ]
    for tz, hw in emb_samples:
        pts_emb.append(_face_point(0.0, tz, cfg, r_offset=0.0074))
        nrms_emb.append(_face_normal(0.0, tz, cfg))
        hws_emb.append(hw)
    _sweep_stepped_plate(
        bm, pts_emb, nrms_emb, hws_emb, mat_index=MAT_BRONZE,
        thick_edge=0.0032, thick_groove=0.0014, thick_ridge=0.0054,
    )

    # M-Shaped Upper Visor Brow Frame — starts cleanly OUTSIDE kite edge (`th=0.165`) so ZERO overlap pokes through kite!
    for sgn in (-1.0, 1.0):
        pts_w, nrms_w, hws_w = [], [], []
        brow_ths = [0.165, 0.240, 0.380, 0.520, 0.620, 0.780, 0.980, 1.260, 0.575 * math.pi]
        brow_sub = []
        for idx in range(len(brow_ths) - 1):
            t0, t1 = brow_ths[idx], brow_ths[idx + 1]
            for si in range(4):
                u = si / 4.0
                th_i = t0 + u * (t1 - t0)
                frac = (idx + u) / (len(brow_ths) - 1)
                brow_sub.append((th_i, _brow_m_tz(th_i), 0.0092 - 0.0026 * (frac ** 1.2)))
        brow_sub.append((brow_ths[-1], _brow_m_tz(brow_ths[-1]), 0.0066))

        for idx_s, (th_a, tz_w, hw_w) in enumerate(brow_sub):
            # Slightly tuck the inner start behind the kite shoulder so the junction is 100% seamless!
            tuck = -0.0018 * max(0.0, 1.0 - idx_s / 3.0)
            p = _face_point_ext(sgn * th_a, tz_w, cfg, r_offset=0.0022 + tuck)
            pts_w.append(p)
            nrms_w.append(_face_normal(sgn * th_a, min(1.0, tz_w), cfg))
            hws_w.append(hw_w)
        _sweep_stepped_plate(
            bm, pts_w, nrms_w, hws_w, mat_index=MAT_BRONZE,
            thick_edge=0.0050, thick_groove=0.0020, thick_ridge=0.0064,
        )

        # Flat bronze inner-brow gusset plate tucked cleanly behind kite & M-brow (ZERO slit overlap!)
        g_uv = [
            (0.045, 0.765),
            (0.225, 0.805),
            (0.225, 0.888),
            (0.065, 0.862),
        ]
        g_front, g_back = [], []
        for th_g, tz_g in g_uv:
            pf = _face_point(sgn * th_g, tz_g, cfg, r_offset=0.0046)
            pb = _face_point(sgn * th_g, tz_g, cfg, r_offset=-0.0020)
            g_front.append(bm.verts.new(pf))
            g_back.append(bm.verts.new(pb))
        bm.faces.new(g_front if sgn > 0 else g_front[::-1]).material_index = MAT_BRONZE
        bm.faces.new(g_back[::-1] if sgn > 0 else g_back).material_index = MAT_DARK_BRONZE
        for k in range(4):
            k2 = (k + 1) % 4
            q = (g_front[k], g_front[k2], g_back[k2], g_back[k])
            bm.faces.new(q if sgn > 0 else q[::-1]).material_index = MAT_BRONZE

        # Large brow rivet flanking the kite tip
        p_rv = _face_point(sgn * 0.165, 0.822, cfg, r_offset=0.0064)
        n_rv = _face_normal(sgn * 0.165, 0.822, cfg)
        add_rivet(bm, p_rv, n_rv, radius=0.0046, height=0.0030, mat_index=MAT_BRONZE)

    # Unified Gothic Inverted-T Rear Nape Collar Band (`media_1796872842516_63709c80.png` 1:1!)
    # Smooth, arched horizontal bronze plate whose top edge sweeps tangentially UP into the center spine
    # while the bottom edge dips into a crisp shallow V-point at center — ZERO diamond flaps/overlaps!
    n_nb = 48
    t_rings = []
    pts_top_rim, nrms_top_rim, hws_top_rim = [], [], []
    pts_bot_rim, nrms_bot_rim, hws_bot_rim = [], [], []
    for i in range(n_nb):
        u = i / (n_nb - 1)
        th = (0.575 * math.pi) + u * (0.85 * math.pi)
        d_ctr = abs(u - 0.5) * 2.0  # 0 at center back, 1 at side borders
        c_back = 1.0 - d_ctr
        # Base waist curve dropping into lowered, cinched funnel waist (-0.52 rad at center!)
        phi_base = -0.24 - 0.28 * (c_back ** 0.85)
        # Smooth organic inverted-T rise on top edge + shallow V-dip on bottom edge!
        t_rise = 0.22 * math.exp(-((d_ctr / 0.26) ** 1.85))
        v_dip = 0.065 * max(0.0, 1.0 - d_ctr / 0.32) ** 1.25
        phi_top = phi_base + 0.048 + t_rise
        phi_bot = phi_base - 0.048 - v_dip

        p_top_o = _dome_point(th, phi_top, cfg, r_offset=0.0052)
        p_top_i = _dome_point(th, phi_top, cfg, r_offset=-0.0020)
        p_bot_o = _dome_point(th, phi_bot, cfg, r_offset=0.0052)
        p_bot_i = _dome_point(th, phi_bot, cfg, r_offset=-0.0020)
        # Subtle center vertical spine ridge down the middle of the T-gusset!
        r_mid = 0.0054 + 0.0028 * math.exp(-((d_ctr / 0.07) ** 2))
        p_mid_o = _dome_point(th, 0.5 * (phi_top + phi_bot), cfg, r_offset=r_mid)
        t_rings.append([
            bm.verts.new(p_bot_i),
            bm.verts.new(p_bot_o),
            bm.verts.new(p_mid_o),
            bm.verts.new(p_top_o),
            bm.verts.new(p_top_i),
        ])

        pts_top_rim.append(_dome_point(th, phi_top, cfg, r_offset=0.0036))
        nrms_top_rim.append(_dome_normal(th, phi_top, cfg))
        hws_top_rim.append(0.0028)

        pts_bot_rim.append(_dome_point(th, phi_bot, cfg, r_offset=0.0036))
        nrms_bot_rim.append(_dome_normal(th, phi_bot, cfg))
        hws_bot_rim.append(0.0030)

    for i in range(n_nb - 1):
        for k in range(5):
            k2 = (k + 1) % 5
            mi = MAT_DARK_BRONZE if k == 4 else MAT_BRONZE
            bm.faces.new((t_rings[i][k], t_rings[i][k2], t_rings[i + 1][k2], t_rings[i + 1][k])).material_index = mi
    bm.faces.new(t_rings[0][::-1]).material_index = MAT_BRONZE
    bm.faces.new(t_rings[-1]).material_index = MAT_BRONZE

    # Crisp thin raised golden border beading along the top & bottom contours of the inverted-T band!
    _sweep_stepped_plate(bm, pts_top_rim, nrms_top_rim, hws_top_rim, mat_index=MAT_BRONZE,
                         thick_edge=0.0032, thick_groove=0.0014, thick_ridge=0.0042)
    _sweep_stepped_plate(bm, pts_bot_rim, nrms_bot_rim, hws_bot_rim, mat_index=MAT_BRONZE,
                         thick_edge=0.0034, thick_groove=0.0015, thick_ridge=0.0044)

    # Twin proud round bronze rivets seated cleanly on the smooth flat inverted-T gusset (`Dream BACK`!)
    for sgn in (-1.0, 1.0):
        th_rv = math.pi - sgn * 0.140
        ph_rv = -0.465
        add_rivet(bm, _dome_point(th_rv, ph_rv, cfg, r_offset=0.0068),
                  _dome_normal(th_rv, ph_rv, cfg), radius=0.0042, height=0.0032, mat_index=MAT_BRONZE)

    # Side rear dome borders dropping cleanly from circular temple hinge down to the nape collar waist!
    for sgn in (-1.0, 1.0):
        th_sb = sgn * (0.575 * math.pi)
        pts_sb, nrms_sb, hws_sb = [], [], []
        for k_s in range(6):
            ph_s = -0.02 - (k_s / 5.0) * 0.23
            pts_sb.append(_dome_point(th_sb, ph_s, cfg, r_offset=0.0010))
            nrms_sb.append(_dome_normal(th_sb, ph_s, cfg))
            hws_sb.append(0.0060)
        _sweep_stepped_plate(
            bm, pts_sb, nrms_sb, hws_sb, mat_index=MAT_BRONZE,
            thick_edge=0.0044, thick_groove=0.0018, thick_ridge=0.0056,
        )


# ==============================================================================
# PIECES 3 & 4: COHESIVE VISOR PLATE + DREAM PROFILE CHEEK PLATES (NO LEATHER!)
# ==============================================================================
def _add_wedge_visor_cutter(bm_cut, cfg, side, th0, th1, tz_in_bot, tz_in_top, tz_out_bot, tz_out_top, outer_square=False):
    n_seg = 28
    ring_f, ring_b = [], []
    th_start = th0 - 0.035
    th_c = 0.5 * (th_start + th1)
    th_h = 0.5 * (th1 - th_start)
    p_exp = 0.16 if outer_square else 0.28
    for k in range(n_seg):
        a = (k / n_seg) * 2.0 * math.pi
        ca, sa = math.cos(a), math.sin(a)
        ux = math.copysign(abs(ca) ** p_exp, ca)
        uz = math.copysign(abs(sa) ** p_exp, sa)
        tx = 0.5 * (ux + 1.0)
        th_a = th_c + ux * th_h
        bot = tz_in_bot + tx * (tz_out_bot - tz_in_bot)
        top = tz_in_top + tx * (tz_out_top - tz_in_top)
        tz = 0.5 * (bot + top) + 0.5 * (top - bot) * uz
        p_mid = _face_point_ext(side * th_a, tz, cfg, r_offset=0.0)
        n_out = _face_normal(side * th_a, min(1.0, tz), cfg)
        ring_f.append(bm_cut.verts.new(p_mid + n_out * 0.036))
        ring_b.append(bm_cut.verts.new(p_mid - n_out * 0.036))

    for k in range(n_seg):
        k2 = (k + 1) % n_seg
        q = (ring_f[k], ring_f[k2], ring_b[k2], ring_b[k])
        bm_cut.faces.new(q if side > 0 else q[::-1])
    bm_cut.faces.new(ring_f if side > 0 else ring_f[::-1])
    bm_cut.faces.new(ring_b[::-1] if side > 0 else ring_b)


def _add_oval_vent_cutter(bm_cut, cfg, side, th_center, tz_center, half_th, half_tz, slant_k):
    n_seg = 26
    ring_f, ring_b = [], []
    for k in range(n_seg):
        a = (k / n_seg) * 2.0 * math.pi
        ca, sa = math.cos(a), math.sin(a)
        # Elongated pill/stadium cross-section matching Dream PROFILE close-up!
        ux = math.copysign(abs(ca) ** 0.72, ca)
        uz = math.copysign(abs(sa) ** 0.72, sa)
        th_a = th_center + ux * half_th
        tz = tz_center + uz * half_tz + slant_k * (th_a - th_center)
        p_mid = _face_point_ext(side * th_a, tz, cfg, r_offset=0.0)
        n_out = _face_normal(side * th_a, min(1.0, tz), cfg)
        ring_f.append(bm_cut.verts.new(p_mid + n_out * 0.036))
        ring_b.append(bm_cut.verts.new(p_mid - n_out * 0.036))

    for k in range(n_seg):
        k2 = (k + 1) % n_seg
        q = (ring_f[k], ring_f[k2], ring_b[k2], ring_b[k])
        bm_cut.faces.new(q if side > 0 else q[::-1])
    bm_cut.faces.new(ring_f if side > 0 else ring_f[::-1])
    bm_cut.faces.new(ring_b[::-1] if side > 0 else ring_b)


def _sample_uv_polyline(uv_pts, max_step=0.08):
    """Densely subdivides a (th, tz) polyline so bronze borders hug curved amber with zero chord sag."""
    out = []
    for idx in range(len(uv_pts) - 1):
        u0, v0 = uv_pts[idx]
        u1, v1 = uv_pts[idx + 1]
        dist = math.hypot(u1 - u0, (v1 - v0) * 0.8)
        sub = max(1, int(math.ceil(dist / max_step)))
        for s_i in range(sub):
            t = s_i / sub
            out.append((u0 + t * (u1 - u0), v0 + t * (v1 - v0)))
    out.append(uv_pts[-1])
    return out


def _add_dream_cheek_and_visor_rims(bm, cfg, side):
    """
    Cohesive Dream FRONT + PROFILE cheek & lower visor architecture (`media_1796868060752_ad227162.png`
    & `media_1796868970762_fbbb048e.png`):
      1. SINGLE CLOSED mitered bronze loop (`closed=True`, ZERO cut-off corners!) wrapping:
         top-inner chin corner (`th=0.140` -> crisp open chin split!) -> front vertical chin post ->
         sharp bottom V-jaw -> concave rear C-curve up to circular temple hinge -> lower diagonal
         visor rim under pill vent -> outer breath-cutout corner -> upper cheek shelf -> mitered corner!
      2. Stepped Gothic Inner Divider Bar separating the glowing front amber teardrop from the
         rear curved amber wing (with the iconic top-outer Gothic step notch!).
      3. Rounded inner corner gussets at front vertical chin post (`Dream Image 1`!).
    """
    # A) SINGLE CLOSED MITERED LOOP: Lower Visor Rim + Cheek Outer Perimeter (ZERO cut-off corners!)
    cheek_loop_uv = [
        (0.140, 0.398),            # Top-inner chin corner (open ~22mm split from opposite cheek!)
        (0.140, 0.205),
        (0.140, 0.010),            # Sharp bottom-inner chin point!
        (0.360, 0.012),
        (0.660, 0.018),
        (0.960, 0.028),
        (1.240, 0.042),            # Rear jaw corner!
        (1.190, 0.200),            # Graceful concave rear C-curve!
        (1.210, 0.370),
        (1.360, 0.540),
        (1.580, 0.700),
        (0.575 * math.pi, 0.785),  # Meets circular temple hinge cleanly!
        (1.520, 0.720),            # Lower diagonal visor rim sweeping forward under lower pill vent
        (1.220, 0.640),
        (0.920, 0.568),
        (0.680, 0.525),            # Crisp V-corner right below outer end of lower breath cutout!
        (0.460, 0.475),            # Diagonal shelf under lower breath cutout
        (0.280, 0.432),
    ]
    # Subdivide closed loop cleanly
    co_sub = []
    n_l = len(cheek_loop_uv)
    for idx in range(n_l):
        u0, v0 = cheek_loop_uv[idx]
        u1, v1 = cheek_loop_uv[(idx + 1) % n_l]
        dist = math.hypot(u1 - u0, (v1 - v0) * 0.8)
        sub = max(1, int(math.ceil(dist / 0.07)))
        for s_i in range(sub):
            t = s_i / sub
            co_sub.append((u0 + t * (u1 - u0), v0 + t * (v1 - v0)))

    pts_co = [_face_point_ext(side * th, tz, cfg, r_offset=0.0022) for th, tz in co_sub]
    nrms_co = [_face_normal(side * th, min(1.0, tz), cfg) for th, tz in co_sub]
    hws_co = [0.0092 if th < 0.18 else 0.0078 for th, tz in co_sub]
    _sweep_stepped_plate(
        bm, pts_co, nrms_co, hws_co, mat_index=MAT_BRONZE,
        thick_edge=0.0054, thick_groove=0.0020, thick_ridge=0.0068,
        closed=True,
    )

    # B) Gothic Stepped Inner Divider Bar (separates front amber teardrop from rear curved amber wing!)
    divider_uv = [
        (0.840, 0.026),            # Anchors cleanly into bottom jaw border
        (0.880, 0.145),            # Smooth rounded outer belly of teardrop
        (0.865, 0.275),
        (0.820, 0.365),            # Curves inward into the Gothic step notch!
        (0.695, 0.382),            # Horizontal step shelf (TOP-OUTER Gothic notch!)
        (0.680, 0.525),            # Steps vertically UP into the V-corner of visor rim!
    ]
    div_sub = _sample_uv_polyline(divider_uv, max_step=0.055)
    pts_d = [_face_point_ext(side * th, tz, cfg, r_offset=0.0022) for th, tz in div_sub]
    nrms_d = [_face_normal(side * th, min(1.0, tz), cfg) for th, tz in div_sub]
    hws_d = [0.0066] * len(div_sub)
    _sweep_stepped_plate(
        bm, pts_d, nrms_d, hws_d, mat_index=MAT_BRONZE,
        thick_edge=0.0050, thick_groove=0.0019, thick_ridge=0.0064,
    )

    # C) Inner rounded corner gussets at front vertical chin post (`Dream Image 1` smooth curved corners!)
    for corner_uv in (
        [(0.140, 0.398), (0.275, 0.425), (0.215, 0.345), (0.140, 0.285)],
        [(0.140, 0.120), (0.215, 0.068), (0.290, 0.012), (0.140, 0.010)],
    ):
        gf, gb = [], []
        for th_g, tz_g in corner_uv:
            gf.append(bm.verts.new(_face_point(side * th_g, tz_g, cfg, r_offset=0.0058)))
            gb.append(bm.verts.new(_face_point(side * th_g, tz_g, cfg, r_offset=-0.0015)))
        bm.faces.new(gf if side > 0 else gf[::-1]).material_index = MAT_BRONZE
        bm.faces.new(gb[::-1] if side > 0 else gb).material_index = MAT_DARK_BRONZE
        for k in range(4):
            k2 = (k + 1) % 4
            q = (gf[k], gf[k2], gb[k2], gb[k])
            bm.faces.new(q if side > 0 else q[::-1]).material_index = MAT_BRONZE


def _build_visor_and_cheek_plates(cfg, mat_list, col, prefix):
    objs = []

    # 1) Geometric Cut-Amber Crystal Base Plate (`18x12` clean planar quad facets, ZERO smooth sphere look!)
    bm_fp = bmesh.new()
    nu_s, nv_s = 18, 12
    for sgn in (-1.0, 1.0):
        grid = []
        for iv in range(nv_s):
            v = iv / (nv_s - 1)
            row = []
            for iu in range(nu_s):
                u = iu / (nu_s - 1)
                tz_est = v
                th_0 = 0.140
                th_1_v = _cheek_rear_th(tz_est)
                th_a = th_0 + u * (th_1_v - th_0)
                tz_max = _brow_m_tz(th_a)
                tz = v * tz_max
                cheek_bulge = 0.0014 * math.sin(math.pi * u) * math.sin(math.pi * v)
                r_off = 0.0016 + cheek_bulge
                p = _face_point_ext(sgn * th_a, tz, cfg, r_offset=r_off)
                row.append(bm_fp.verts.new(p))
            grid.append(row)
        for iv in range(nv_s - 1):
            for iu in range(nu_s - 1):
                v00, v01 = grid[iv][iu], grid[iv][iu + 1]
                v11, v10 = grid[iv + 1][iu + 1], grid[iv + 1][iu]
                q = (v00, v01, v11, v10)
                bm_fp.faces.new(q if sgn > 0 else q[::-1]).material_index = MAT_CRYSTAL

    _orient_faces_outward(bm_fp, cfg)
    ob_fp = make_obj(f"{prefix}_FaceOuter", bm_fp, mat_list, col, angle_deg=1.0)
    mod_sol = ob_fp.modifiers.new("Sol", "SOLIDIFY")
    mod_sol.thickness = 0.0076
    mod_sol.offset = -1.0
    mod_sol.material_offset = 2      # inner -> MAT_DARK_BRONZE
    mod_sol.material_offset_rim = 1  # clean antique-bronze beveled rim on all cut edges!
    mod_sol.use_even_offset = True

    bm_cut = bmesh.new()
    for sgn in (-1.0, 1.0):
        # Upper slit: LONG natural ~19-deg eye-level wedge reaching well into PROFILE (`th=0.145..0.720`)!
        _add_wedge_visor_cutter(
            bm_cut, cfg, sgn,
            th0=0.145, th1=0.720,
            tz_in_bot=0.675, tz_in_top=0.752,
            tz_out_bot=0.815, tz_out_top=0.885,
            outer_square=False,
        )
        # Lower cutout: LONG wide trapezoidal breath cutout (`th=0.145..0.680`)!
        _add_wedge_visor_cutter(
            bm_cut, cfg, sgn,
            th0=0.145, th1=0.680,
            tz_in_bot=0.415, tz_in_top=0.525,
            tz_out_bot=0.545, tz_out_top=0.672,
            outer_square=True,
        )
        # 2 Elongated Pill Vents cleanly behind the long slits — 100% UNBLOCKED & full-profile readable!
        _add_oval_vent_cutter(bm_cut, cfg, sgn, th_center=1.06, tz_center=0.870, half_th=0.115, half_tz=0.044, slant_k=0.16)
        _add_oval_vent_cutter(bm_cut, cfg, sgn, th_center=1.03, tz_center=0.680, half_th=0.115, half_tz=0.044, slant_k=0.16)

    bmesh.ops.recalc_face_normals(bm_cut, faces=bm_cut.faces)
    cut_obj = make_obj(f"{prefix}_VisorCut", bm_cut, mat_list, col, angle_deg=35.0)

    mod_bool = ob_fp.modifiers.new("VisorBool", "BOOLEAN")
    mod_bool.operation = "DIFFERENCE"
    mod_bool.solver = "EXACT"
    mod_bool.object = cut_obj

    deps = bpy.context.evaluated_depsgraph_get()
    new_m = bpy.data.meshes.new_from_object(ob_fp.evaluated_get(deps))
    ob_fp.modifiers.clear()
    old_m = ob_fp.data
    ob_fp.data = new_m
    bpy.data.meshes.remove(old_m)
    bpy.data.objects.remove(cut_obj, do_unlink=True)
    objs.append(ob_fp)

    # 2) Cheek Frames + Cohesive Lower Visor Rim + Flush Slit Bevel Trim + Rivets (NO frontal leather!)
    bm_det = bmesh.new()

    for sgn in (-1.0, 1.0):
        # Cohesive Dream FRONT + PROFILE cheek perimeter, lower visor rim & Gothic stepped divider!
        _add_dream_cheek_and_visor_rims(bm_det, cfg, sgn)

        # Flush bronze trim hugging the cut edge of the upper eye slit & middle amber bar (ZERO floating overlap!)
        pts_utop, nrms_utop = [], []
        for k in range(14):
            u = k / 13.0
            th_a = 0.155 + u * (0.720 - 0.155)
            tz_u = 0.760 + u * (0.892 - 0.760)
            pts_utop.append(_face_point_ext(sgn * th_a, tz_u, cfg, r_offset=0.0014))
            nrms_utop.append(_face_normal(sgn * th_a, min(1.0, tz_u), cfg))
        add_forged_rib(bm_det, pts_utop, nrms_utop, width=0.0040, thick=0.0022, peak_ratio=1.08,
                       taper_start=0.04, taper_end=0.06, closed=False, mat_index=MAT_BRONZE)

        pts_mbar, nrms_mbar = [], []
        for k in range(14):
            u = 1.0 - k / 13.0
            th_a = 0.150 + u * (0.720 - 0.150)
            tz_t = 0.668 + u * (0.808 - 0.668)
            pts_mbar.append(_face_point_ext(sgn * th_a, tz_t, cfg, r_offset=0.0014))
            nrms_mbar.append(_face_normal(sgn * th_a, min(1.0, tz_t), cfg))
        pts_mbar.append(_face_point(sgn * 0.150, 0.600, cfg, r_offset=0.0014))
        nrms_mbar.append(_face_normal(sgn * 0.150, 0.600, cfg))
        for k in range(14):
            u = k / 13.0
            th_a = 0.150 + u * (0.680 - 0.150)
            tz_b = 0.532 + u * (0.678 - 0.532)
            pts_mbar.append(_face_point_ext(sgn * th_a, tz_b, cfg, r_offset=0.0014))
            nrms_mbar.append(_face_normal(sgn * th_a, min(1.0, tz_b), cfg))
        add_forged_rib(bm_det, pts_mbar, nrms_mbar, width=0.0040, thick=0.0022, peak_ratio=1.08,
                       taper_start=0.06, taper_end=0.06, closed=False, mat_index=MAT_BRONZE)

        # 4 Corner Rivets matching Dream FRONT & PROFILE (`media_1796868060752_ad227162.png`!)
        for r_th, r_tz in (
            (0.176, 0.362),  # Top-inner cheek corner rivet
            (0.174, 0.052),  # Bottom-inner sharp chin tip rivet
            (1.240, 0.455),  # Upper rear cheek concave border rivet (`PROFILE`!)
            (1.160, 0.110),  # Lower rear jaw corner rivet (`PROFILE`!)
        ):
            add_rivet(bm_det, _face_point(sgn * r_th, r_tz, cfg, r_offset=0.0068),
                      _face_normal(sgn * r_th, r_tz, cfg), radius=0.0038, height=0.0024, mat_index=MAT_BRONZE)

        # Large circular temple hinge medallion with concentric stepped ring (`Dream PROFILE`!)
        p_h = _face_point_ext(sgn * 0.575 * math.pi, 0.805, cfg, r_offset=0.0042)
        n_h = _face_normal(sgn * 0.575 * math.pi, 0.805, cfg)
        add_rivet(bm_det, p_h, n_h, radius=0.0178, height=0.0052, segs=20, mat_index=MAT_BRONZE)
        add_rivet(bm_det, p_h + n_h * 0.0036, n_h, radius=0.0115, height=0.0022, segs=16, mat_index=MAT_DARK_BRONZE)
        add_rivet(bm_det, p_h + n_h * 0.0046, n_h, radius=0.0076, height=0.0048, segs=14, mat_index=MAT_BRONZE)

    bmesh.ops.recalc_face_normals(bm_det, faces=bm_det.faces)
    objs.append(make_obj(f"{prefix}_FaceDetails", bm_det, mat_list, col, angle_deg=35.0))
    return objs


# ==============================================================================
# EUROPEAN GOTHIC ARMET TWIN-WING NAPE SHIELD + CENTRAL SPINE FINIAL (ZERO SAMURAI!)
# ==============================================================================
def _nape_point(sgn, u_lat, v_vert, cfg, r_offset=0.0):
    """
    Smooth anatomical European Gothic Armet nape-guard surface:
      - `u_lat` in [0, 1]: 0 at center-back spine (`th = pi`), 1 at outer rear cheek edge (`th = pi - sgn*0.39*pi`)
      - `v_vert` in [0, 1]: 1 at narrowed funnel waist, 0 at bottom V-tail lip over base of neck
    Curves anatomically along the neck (subtle S-contour: hugs upper nape, flares gently at bottom V-tip).
    """
    th_span = 0.395 * math.pi
    th = math.pi - sgn * (u_lat * th_span)
    c_back = 1.0 - u_lat
    phi_waist = -0.24 - 0.28 * (c_back ** 0.85)
    p_w = _dome_point(th, phi_waist, cfg, r_offset=0.0)

    # Graceful Gothic V-tail length: longest at center-back spine (60mm), curving up toward sides (34mm)
    h_span = 0.032 + 0.030 * (c_back ** 1.15)
    z = p_w.z - (1.0 - v_vert) * h_span

    # Subtle anatomical European Armet S-curve: cinches slightly at mid-nape, flares gently (+10mm) at very bottom!
    d_v = max(0.0, 1.0 - v_vert)
    s_flare = -0.004 * math.sin(math.pi * max(0.0, min(1.0, v_vert))) + 0.011 * (d_v ** 2.1)
    p_s = _dome_point(th, phi_waist, cfg, r_offset=s_flare + r_offset)
    p_s.y += 0.010 * (d_v ** 2.0) * (c_back ** 1.1)
    p_s.z = z
    return p_s


def _nape_normal(sgn, u_lat, v_vert, cfg):
    p0 = _nape_point(sgn, u_lat, v_vert, cfg, 0.0)
    p1 = _nape_point(sgn, u_lat, v_vert, cfg, 0.012)
    return (p1 - p0).normalized()


def _build_nape_guard(bm, cfg):
    """
    European Gothic Armet Rear Neck-Guard (ZERO horizontal samurai stripes!):
      - Twin symmetrical geometric faceted Amber Crystal nape shield wings echoing the front cheek plates
      - Channeled double-bevel bronze perimeter frame around each wing (closed mitered loops)
      - Continuous central Gothic bronze spine descending from the inverted-T anchor to a sharp V-tail finial
      - Subtle Gothic bevel rivets on each wing
    """
    # 1) Twin Symmetrical Faceted Amber Crystal Nape Wing Plates + Dark-Bronze Inner Backing
    nu, nv = 7, 5
    for sgn in (-1.0, 1.0):
        g_o, g_i = [], []
        for iv in range(nv):
            v_vert = iv / (nv - 1)
            ro, ri = [], []
            for iu in range(nu):
                u_lat = iu / (nu - 1)
                p_o = _nape_point(sgn, u_lat, v_vert, cfg, r_offset=0.0012)
                p_i = _nape_point(sgn, u_lat, v_vert, cfg, r_offset=-0.0044)
                ro.append(bm.verts.new(p_o))
                ri.append(bm.verts.new(p_i))
            g_o.append(ro)
            g_i.append(ri)

        for iv in range(nv - 1):
            for iu in range(nu - 1):
                q_o = (g_o[iv][iu], g_o[iv][iu + 1], g_o[iv + 1][iu + 1], g_o[iv + 1][iu])
                q_i = (g_i[iv][iu + 1], g_i[iv][iu], g_i[iv + 1][iu], g_i[iv + 1][iu + 1])
                # Note: `th` decreases with u_lat when sgn > 0, so orient consistently outward
                bm.faces.new(q_o if sgn < 0 else q_o[::-1]).material_index = MAT_CRYSTAL
                bm.faces.new(q_i if sgn < 0 else q_i[::-1]).material_index = MAT_DARK_BRONZE
        # Close outer edges in bronze
        for iu in range(nu - 1):
            q_b = (g_i[0][iu], g_i[0][iu + 1], g_o[0][iu + 1], g_o[0][iu])
            q_t = (g_o[-1][iu], g_o[-1][iu + 1], g_i[-1][iu + 1], g_i[-1][iu])
            bm.faces.new(q_b if sgn < 0 else q_b[::-1]).material_index = MAT_BRONZE
            bm.faces.new(q_t if sgn < 0 else q_t[::-1]).material_index = MAT_BRONZE
        for iv in range(nv - 1):
            q_s = (g_o[iv][-1], g_i[iv][-1], g_i[iv + 1][-1], g_o[iv + 1][-1])
            bm.faces.new(q_s if sgn < 0 else q_s[::-1]).material_index = MAT_BRONZE

        # 2) Channeled Double-Bevel Bronze Gothic Perimeter Frame around each Rear Wing (echoes front cheeks!)
        wing_loop = [
            (0.04, 0.96),
            (0.04, 0.04),
            (0.32, 0.04),
            (0.66, 0.04),
            (0.96, 0.06),
            (0.97, 0.50),
            (0.96, 0.96),
            (0.50, 0.97),
        ]
        wl_sub = []
        n_w = len(wing_loop)
        for idx in range(n_w):
            u0, v0 = wing_loop[idx]
            u1, v1 = wing_loop[(idx + 1) % n_w]
            sub = max(2, int(math.ceil(math.hypot(u1 - u0, v1 - v0) / 0.14)))
            for si in range(sub):
                t = si / sub
                wl_sub.append((u0 + t * (u1 - u0), v0 + t * (v1 - v0)))

        pts_w = [_nape_point(sgn, u, v, cfg, r_offset=0.0014) for u, v in wl_sub]
        nrms_w = [_nape_normal(sgn, u, v, cfg) for u, v in wl_sub]
        hws_w = [0.0052] * len(wl_sub)
        _sweep_stepped_plate(
            bm, pts_w, nrms_w, hws_w, mat_index=MAT_BRONZE,
            thick_edge=0.0044, thick_groove=0.0018, thick_ridge=0.0058,
            closed=True,
        )

        # Subtle diagonal Gothic accent rib + 2 small rivets on each rear wing!
        for ru, rv in ((0.84, 0.22), (0.84, 0.78)):
            add_rivet(bm, _nape_point(sgn, ru, rv, cfg, r_offset=0.0056),
                      _nape_normal(sgn, ru, rv, cfg), radius=0.0030, height=0.0022, mat_index=MAT_BRONZE)

    # 3) Continuous Central Gothic Bronze Spine Finial descending from Inverted-T Anchor to sharp V-Tail Point!
    pts_sp, nrms_sp, hws_sp, boosts_sp = [], [], [], []
    sp_samples = [
        (1.02, 0.0110, 0.0010),
        (0.82, 0.0095, 0.0018),
        (0.55, 0.0105, 0.0024),
        (0.28, 0.0125, 0.0020),  # Slight Gothic spear flare near bottom
        (0.08, 0.0075, 0.0010),
        (-0.06, 0.0012, 0.0000), # Crisp pointed medieval V-tail finial!
    ]
    for v_s, hw_s, b_s in sp_samples:
        pts_sp.append(_nape_point(1.0, 0.0, v_s, cfg, r_offset=0.0020))
        nrms_sp.append(_nape_normal(1.0, 0.0, v_s, cfg))
        hws_sp.append(hw_s)
        boosts_sp.append(b_s)
    _sweep_stepped_plate(
        bm, pts_sp, nrms_sp, hws_sp, mat_index=MAT_BRONZE,
        thick_edge=0.0054, thick_groove=0.0020, thick_ridge=0.0086,
        ridge_boosts=boosts_sp,
    )


# ==============================================================================
# PIECE 5: FACETED CRYSTAL HORNS + CIRCULAR MEDALLION BEZEL + ORNATE FILIGREE COLLAR
# ==============================================================================
def _build_horns(cfg, mat_list, col, prefix):
    objs = []
    hs = cfg["horn_scale"]
    bm_horn = bmesh.new()
    bm_cuff = bmesh.new()

    for sgn in (-1.0, 1.0):
        th_base = sgn * 0.50 * math.pi
        phi_base = 0.185 * math.pi  # Seated higher & prominently on the round balloon shoulders (`42182cf2.png`!)
        p_root = _dome_point(th_base, phi_base, cfg, r_offset=-0.014)

        n_seg = 15
        n_sides = 7
        c_pts = []
        for i in range(n_seg):
            t = i / (n_seg - 1)
            x_sweep = 0.104 * math.sin(0.76 * math.pi * t) - 0.084 * (t ** 2.05)
            y_sweep = 0.036 * math.sin(0.92 * math.pi * t) + 0.010 * t
            z_sweep = -0.006 * math.sin(math.pi * t) + 0.142 * (t ** 1.18)
            c_pts.append(Vector((
                p_root.x + sgn * hs * x_sweep,
                p_root.y + hs * y_sweep,
                p_root.z + hs * z_sweep,
            )))

        rings = []
        for i in range(n_seg):
            t = i / (n_seg - 1)
            p = c_pts[i]
            tang = (c_pts[min(n_seg - 1, i + 1)] - c_pts[max(0, i - 1)]).normalized()
            ref = Vector((0.0, 1.0, 0.0)) if abs(tang.y) < 0.9 else Vector((1.0, 0.0, 0.0))
            b1 = tang.cross(ref).normalized()
            b2 = tang.cross(b1).normalized()

            r = hs * (0.0335 * ((1.0 - t) ** 0.78) + 0.0032 * math.sin(math.pi * t) * (1.0 - t))
            r = max(0.0007, r)
            ring = []
            for k in range(n_sides):
                a = (k / n_sides) * 2.0 * math.pi + 0.25
                ca, sa = math.cos(a) * 1.06, math.sin(a) * 0.93
                ring.append(bm_horn.verts.new(p + b1 * (ca * r) + b2 * (sa * r)))
            rings.append(ring)

        for i in range(n_seg - 1):
            for k in range(n_sides):
                k2 = (k + 1) % n_sides
                bm_horn.faces.new((rings[i][k], rings[i][k2], rings[i + 1][k2], rings[i + 1][k])).material_index = MAT_CRYSTAL
        tip_dir = (c_pts[-1] - c_pts[-2]).normalized()
        tip = bm_horn.verts.new(c_pts[-1] + tip_dir * (0.018 * hs))
        for k in range(n_sides):
            k2 = (k + 1) % n_sides
            bm_horn.faces.new((rings[-1][k], rings[-1][k2], tip)).material_index = MAT_CRYSTAL

        # A) True Geodesic Circular Bronze Medallion Ring FLUSH on Dome (`media_1796871098930_13e5d09e.png`!)
        # Projected radially from the dome center around the horn axis (zero polar pinch, zero flat clamp!)
        dome_ctr = Vector((cfg["cx"], cfg["cy"], cfg["z_brow"]))
        p_h_surf = _dome_point(th_base, phi_base, cfg, r_offset=0.0)
        axis_h = (p_h_surf - dome_ctr).normalized()
        up_ref = Vector((0.0, 0.0, 1.0))
        t_u = up_ref.cross(axis_h).normalized()
        t_v = axis_h.cross(t_u).normalized()

        def _project_dome_dir(d_vec, r_off=0.0):
            # Convert 3D unit direction on dome back to (theta, phi) cleanly
            th_d = math.atan2(d_vec.x, -d_vec.y)
            ph_d = math.asin(max(-0.98, min(0.98, d_vec.z)))
            return _dome_point(th_d, ph_d, cfg, r_offset=r_off), _dome_normal(th_d, ph_d, cfg), ph_d

        pts_med, nrms_med, hws_med = [], [], []
        n_med = 56
        ang_rad = 0.66  # Wide geodesic circle sweeping cleanly down behind the visor pivot hinge (`4578b71b.png`!)
        for k in range(n_med):
            a = (k / n_med) * 2.0 * math.pi
            d_ring = (axis_h * math.cos(ang_rad) + (t_u * math.cos(a) + t_v * math.sin(a)) * math.sin(ang_rad)).normalized()
            p_m, n_m, ph_m = _project_dome_dir(d_ring, r_off=-0.0002)
            # Let the lower arc curve naturally all the way down behind the visor pivot hinge (no flat clamp!)
            if ph_m < -0.14:
                p_m, n_m, _ = _project_dome_dir(Vector((d_ring.x, d_ring.y, math.sin(-0.14))).normalized(), r_off=-0.0002)
            pts_med.append(p_m)
            nrms_med.append(n_m)
            hws_med.append(0.0028)  # Fine delicate golden trim line!
        _sweep_stepped_plate(
            bm_cuff, pts_med, nrms_med, hws_med, mat_index=MAT_BRONZE,
            thick_edge=0.0026, thick_groove=0.0012, thick_ridge=0.0034,
            closed=True,
        )

        # Clean rivets centered inside the wide amber crescent (`media_1796873812412_4578b71b.png`!)
        for a_rv in (0.30, 1.25, 2.25, 3.20, 4.85):
            d_rv = (axis_h * math.cos(ang_rad * 0.80) + (t_u * math.cos(a_rv) + t_v * math.sin(a_rv)) * math.sin(ang_rad * 0.80)).normalized()
            p_rv, n_rv, ph_rv = _project_dome_dir(d_rv, r_off=0.0012)
            if ph_rv >= -0.08:
                add_rivet(bm_cuff, p_rv, n_rv, radius=0.0034, height=0.0022, mat_index=MAT_BRONZE)

        # Lower-rear side corner rivet right above the nape collar band (`Dream BACK`!)
        th_lr = sgn * (0.61 * math.pi)
        add_rivet(bm_cuff, _dome_point(th_lr, 0.055, cfg, r_offset=0.0016),
                  _dome_normal(th_lr, 0.055, cfg), radius=0.0032, height=0.0021, mat_index=MAT_BRONZE)

        # B) Tight Double-Rimmed Ornate Filigree Horn Collar (`media_1796867994459_9287fcbb.png`!)
        # Compact band hugging the horn tightly (`t=0.02..0.155`) with crisp top/bottom double rims
        # + recessed dark-bronze center channel + raised 3D scrollwork relief waves & small bosses!
        sock_rings = []
        n_cuff = 14
        n_circ = 32
        p_last, b1_last, b2_last, r_last = c_pts[0], Vector((1, 0, 0)), Vector((0, 1, 0)), 0.035 * hs
        cuff_mats = []
        for i in range(n_cuff):
            u = i / (n_cuff - 1)
            t = 0.015 + u * 0.145
            f_idx = t * (n_seg - 1)
            i0 = min(n_seg - 2, int(f_idx))
            frac = f_idx - i0
            p = c_pts[i0].lerp(c_pts[i0 + 1], frac)
            tang = (c_pts[i0 + 1] - c_pts[i0]).normalized()
            ref = Vector((0.0, 1.0, 0.0)) if abs(tang.y) < 0.9 else Vector((1.0, 0.0, 0.0))
            b1 = tang.cross(ref).normalized()
            b2 = tang.cross(b1).normalized()
            r_horn_t = hs * (0.0335 * ((1.0 - t) ** 0.78) + 0.0032 * math.sin(math.pi * t) * (1.0 - t))
            r_base = r_horn_t + 0.0024 * hs

            # Crisp raised twin molded rims at bottom (u~0.10) & top (u~0.90), recessed channel in middle!
            bot_rim = 0.0038 * math.exp(-((u - 0.10) / 0.07) ** 2)
            top_rim = 0.0038 * math.exp(-((u - 0.90) / 0.07) ** 2)
            in_channel = (0.22 <= u <= 0.78)
            cuff_mats.append(MAT_DARK_BRONZE if in_channel else MAT_BRONZE)

            sr = []
            for k in range(n_circ):
                a = (k / n_circ) * 2.0 * math.pi
                # 3D raised filigree S-scroll relief inside the center channel!
                scroll_relief = 0.0
                if in_channel:
                    v_ch = (u - 0.50) / 0.28  # -1..+1 across channel
                    wave = math.sin(6.0 * a + 1.8 * v_ch)
                    scroll_relief = 0.0016 * max(0.0, wave) * (1.0 - v_ch * v_ch)
                r_s = r_base + bot_rim + top_rim + scroll_relief
                sr.append(bm_cuff.verts.new(p + b1 * (math.cos(a) * r_s) + b2 * (math.sin(a) * r_s)))
            sock_rings.append(sr)
            p_last, b1_last, b2_last, r_last = p, b1, b2, r_base

        for i in range(n_cuff - 1):
            mi = cuff_mats[i]
            for k in range(n_circ):
                k2 = (k + 1) % n_circ
                bm_cuff.faces.new((sock_rings[i][k], sock_rings[i][k2], sock_rings[i + 1][k2], sock_rings[i + 1][k])).material_index = mi
        # Top inner lip sealing collar snugly to crystal horn
        r_in = r_last * 0.78
        inner_lip = [bm_cuff.verts.new(p_last + b1_last * (math.cos((k / n_circ) * 2.0 * math.pi) * r_in) + b2_last * (math.sin((k / n_circ) * 2.0 * math.pi) * r_in)) for k in range(n_circ)]
        for k in range(n_circ):
            k2 = (k + 1) % n_circ
            bm_cuff.faces.new((sock_rings[-1][k], sock_rings[-1][k2], inner_lip[k2], inner_lip[k])).material_index = MAT_DARK_BRONZE

        # Raised 3D golden filigree S-vine rib + tiny ornamental bosses around the collar center band!
        t_mid = 0.088
        f_idx = t_mid * (n_seg - 1)
        i0 = min(n_seg - 2, int(f_idx))
        frac = f_idx - i0
        p_m = c_pts[i0].lerp(c_pts[i0 + 1], frac)
        tang_m = (c_pts[i0 + 1] - c_pts[i0]).normalized()
        ref_m = Vector((0.0, 1.0, 0.0)) if abs(tang_m.y) < 0.9 else Vector((1.0, 0.0, 0.0))
        b1_m = tang_m.cross(ref_m).normalized()
        b2_m = tang_m.cross(b1_m).normalized()
        r_mid = hs * (0.0335 * ((1.0 - t_mid) ** 0.78) + 0.0032 * math.sin(math.pi * t_mid) * (1.0 - t_mid)) + 0.0026 * hs

        pts_fil, nrms_fil = [], []
        n_fil = 48
        for k in range(n_fil):
            a = (k / n_fil) * 2.0 * math.pi
            rad_dir = b1_m * math.cos(a) + b2_m * math.sin(a)
            p_f = p_m + rad_dir * r_mid + tang_m * (0.0042 * math.sin(6.0 * a))
            pts_fil.append(p_f)
            nrms_fil.append(rad_dir)
        add_forged_rib(bm_cuff, pts_fil, nrms_fil, width=0.0030, thick=0.0020, peak_ratio=1.18,
                       taper_start=0.0, taper_end=0.0, closed=True, mat_index=MAT_BRONZE)

        for k_b in range(6):
            a_b = ((k_b + 0.25) / 6.0) * 2.0 * math.pi
            rad_dir = b1_m * math.cos(a_b) + b2_m * math.sin(a_b)
            p_b = p_m + rad_dir * (r_mid + 0.0005)
            add_rivet(bm_cuff, p_b, rad_dir, radius=0.0026, height=0.0018, segs=10, mat_index=MAT_BRONZE)

    bmesh.ops.recalc_face_normals(bm_horn, faces=bm_horn.faces)
    objs.append(make_obj(f"{prefix}_CrystalHorns", bm_horn, mat_list, col, angle_deg=1.0))

    bmesh.ops.recalc_face_normals(bm_cuff, faces=bm_cuff.faces)
    objs.append(make_obj(f"{prefix}_HornCuffs", bm_cuff, mat_list, col, angle_deg=42.0))
    return objs


def build_amber_helmet(rig_id="girl", offset_x=0.0, collection=None, bake_mode=False):
    cfg = RIG_HEAD_CFG[rig_id]
    col = collection or bpy.context.scene.collection
    mats = get_amber_armor_materials(bake_mode=bake_mode)
    mat_list = [mats["amber_crystal"], mats["bronze"], mats["dark_bronze"], mats["gambeson"]]

    obj_name = f"AmberHelmet_{rig_id.capitalize()}"
    old = bpy.data.objects.get(obj_name)
    if old:
        bpy.data.objects.remove(old, do_unlink=True)

    bm = bmesh.new()
    _build_brow_and_crest(bm, cfg)
    _build_nape_guard(bm, cfg)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)

    ob_base = make_obj(f"{obj_name}_Base", bm, mat_list, col, angle_deg=35.0)
    parts = []
    parts.extend(_build_dome_and_crystals(cfg, mat_list, col, obj_name))
    parts.extend(_build_visor_and_cheek_plates(cfg, mat_list, col, obj_name))
    parts.extend(_build_horns(cfg, mat_list, col, obj_name))

    bpy.ops.object.select_all(action="DESELECT")
    ob_base.select_set(True)
    for ob in parts:
        ob.select_set(True)
    bpy.context.view_layer.objects.active = ob_base
    bpy.ops.object.join()

    obj = bpy.context.view_layer.objects.active
    obj.name = obj_name
    obj.data.name = obj_name
    obj.location.x = offset_x

    # Smooth-bevel all Antique Bronze (38 deg), flat-facet all geometric Amber Crystal cut-gem planes!
    set_smooth(obj, angle_deg=38.0)
    for f in obj.data.polygons:
        if f.material_index == MAT_CRYSTAL:
            f.use_smooth = False

    crystal_verts = {vi for f in obj.data.polygons if f.material_index == MAT_CRYSTAL for vi in f.vertices}
    vg = obj.vertex_groups.new(name="CRYSTAL_GLOW")
    if crystal_verts:
        vg.add(sorted(crystal_verts), 1.0, "REPLACE")

    return obj
