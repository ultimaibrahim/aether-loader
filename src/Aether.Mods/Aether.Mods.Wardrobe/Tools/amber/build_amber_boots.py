"""
Amber Boots v1 — Faceted Cut-Gemstone Amber + Channeled Antique Bronze (Blender 4.5+)
=====================================================================================
Sculpted from scratch to match the approved orthogonal turnaround
`dream_amber_boots_target_1796874923392.jpg` (`FRONT`, `BACK`, `PROFILE`) and the
exact visual language of `AmberHelmet v23`:
  - Architectural quad-faceted Amber Crystal (`MAT_CRYSTAL`, flat shaded)
  - Channeled double-bevel Bronze frames with dark-bronze groove & `-3.5 mm`
    embedded skirt (`_sweep_stepped_plate`) + mitered closed loops (`closed=True`)
  - Real anatomical boot last (separate block heel, hollow plantar arch, toe spring,
    lugged sole, narrow ankle waist, flared Gothic calf wing, pointed knee shield)
  - 3 articulated overlapping instep sabaton lames with central V-ridge over dark leather
  - Circular stepped bronze ankle medallions (lateral & medial)
  - Rear faceted calf greave panels + faceted heel cup + dark leather Achilles gusset
  - Respects `RIG_BOOT_CFG` in `amber_geom.py` & shared `amber_materials.py`
"""
import math
import bpy
import bmesh
from mathutils import Vector

from amber_materials import get_amber_armor_materials
from amber_geom import (
    RIG_BOOT_CFG,
    smoothstep,
    ss,
    add_rivet,
    set_smooth,
)

MAT_CRYSTAL = 0
MAT_BRONZE = 1
MAT_DARK_BRONZE = 2
MAT_LEATHER = 3
MAT_GAMBESON = 4


def get_amber_boot_cuff_bounds(rig_id="girl"):
    c = RIG_BOOT_CFG[rig_id]
    return {
        "cx": c["cx_calf"],
        "cy": c["cy_calf"],
        "rx_inner": c["rx_calf"] - 0.007,
        "ry_inner": c["ry_calf"] - 0.007,
        "z_top": c["z_top"],
    }


# ==============================================================================
# CORE SURFACE PARAMETRIZATION (SHAFT + FOOT LAST)
# ==============================================================================
def _shaft_cx_cy(z, cfg, side=1.0):
    z0 = 0.115
    z1 = cfg["z_top"]
    t = max(0.0, min(1.0, (z - z0) / max(1e-6, z1 - z0)))
    cx = side * (cfg["cx_foot"] * (1.0 - t) + cfg["cx_calf"] * t)
    # Forward-slanted shin matching Dream PROFILE
    cy = cfg["cy_ankle"] * (1.0 - t) + cfg["cy_calf"] * t - 0.015 * (t ** 1.35)
    return cx, cy, t


def _shaft_point(theta, z, cfg, side=1.0, r_off=0.0):
    """
    Parametric anatomical boot shaft (`theta = 0` is straight FRONT `-Y`,
    `theta = +pi/2` is OUTER/LATERAL `+side*X`, `theta = -pi/2` is INNER/MEDIAL `-side*X`,
    `theta = ±pi` is straight BACK `+Y`).
    Calibrated to Dream FRONT/BACK/PROFILE width ratios & `RIG_BOOT_CFG`.
    """
    cx, cy, t = _shaft_cx_cy(z, cfg, side)
    h_norm = z / cfg["z_peak"]
    c = math.cos(theta)
    s = math.sin(theta)

    # Dream Target width profile: narrowest at ankle waist (h~0.37), crisp angular wing swell at h~0.70,
    # slight taper above h~0.72 into knee cuff.
    ankle_waist = -0.0095 * math.exp(-(((h_norm - 0.37) / 0.11) ** 2))
    calf_wing = 0.0175 * math.exp(-(((h_norm - 0.70) / 0.13) ** 2))
    achilles_pinch = -0.0105 * math.exp(-(((h_norm - 0.25) / 0.09) ** 2))
    calf_back = 0.0165 * math.exp(-(((h_norm - 0.68) / 0.20) ** 2))

    # Subtle lateral-vs-medial asymmetry so outer wing flares heroically without inter-boot clipping
    lat_w = max(0.0, s)
    med_w = max(0.0, -s)
    rx_base = cfg["rx_ankle"] * (1.0 - t) + cfg["rx_calf"] * t
    rx = rx_base + ankle_waist + calf_wing * (0.92 * lat_w + 0.64 * med_w + 0.35 * abs(c))
    # Slight knee-cuff taper at very top (h > 0.78)
    top_taper = -0.0055 * smoothstep((h_norm - 0.77) / 0.15)
    rx += top_taper

    ry_f = cfg["ry_ankle"] * (1.0 - t) + cfg["ry_calf"] * t + 0.004 * (t ** 1.4) + 0.005 * calf_wing / 0.0145
    ry_b = cfg["ry_ankle"] * (1.0 - t) + cfg["ry_calf"] * t + achilles_pinch + calf_back
    ry = ry_f if c >= 0.0 else ry_b

    # Crisp Gothic anterior shin keel (`theta ≈ 0`) + crisp posterior calf keel (`theta ≈ ±pi`)
    # Note: `rear_keel` is strictly 0.0 on the front half (`c >= 0`), so FRONT is untouched!
    shin_keel = 0.0068 * (max(0.0, c) ** 3.2) * (0.35 + 0.65 * smoothstep((h_norm - 0.28) / 0.45))
    rear_keel = 0.0062 * (max(0.0, -c) ** 4.0) * (0.45 + 0.55 * smoothstep((h_norm - 0.26) / 0.40))

    x = cx + side * (rx + r_off) * s
    y = cy - (ry + shin_keel + rear_keel + r_off) * c
    return Vector((x, y, z))


def _shaft_normal(theta, z, cfg, side=1.0):
    p0 = _shaft_point(theta, z, cfg, side, 0.0)
    p1 = _shaft_point(theta, z, cfg, side, 0.010)
    n = p1 - p0
    return n.normalized() if n.length > 1e-8 else Vector((0.0, -1.0, 0.0))


def _interp_curve(x, pts):
    """Smooth piecewise linear interpolation over sorted `(x_i, y_i)` control points."""
    if x <= pts[0][0]:
        return pts[0][1]
    for i in range(len(pts) - 1):
        x0, y0 = pts[i]
        x1, y1 = pts[i + 1]
        if x <= x1:
            u = (x - x0) / max(1e-7, x1 - x0)
            return y0 + u * (y1 - y0)
    return pts[-1][1]


def _foot_dorsum_z(y, cfg):
    """
    True anatomical knight-boot dorsal profile `z_top(y)` measured 1:1 on Dream PROFILE (`Image 0`):
      - Curved toe-spring nose (`y=-0.196 -> z=0.026`)
      - Organic rise to toe box (`y=-0.168 -> z=0.056`)
      - FLATTENED horizontal toe-to-vamp crown (`y=-0.168..-0.105 -> z=0.056..0.068`, ZERO ski-slope!)
      - Graceful concave-to-convex instep climb (`y=-0.105..+0.005 -> z=0.068..0.140`)
    """
    y_toe = cfg["y_toe"] - 0.024
    # Normalize y into canonical [-0.196 .. +0.136]
    dy = y - y_toe
    pts = [
        (0.000, 0.026),  # sharp raised toe tip (toe-spring!)
        (0.016, 0.044),  # crisp nose bevel
        (0.036, 0.056),  # toe box front crown
        (0.068, 0.062),  # FLATTENED over toes (real foot anatomy!)
        (0.100, 0.070),  # vamp transition
        (0.138, 0.092),  # mid instep (~36 deg)
        (0.178, 0.122),  # upper instep (~42 deg)
        (0.212, 0.140),  # ankle throat
        (0.340, 0.142),  # heel collar
    ]
    return _interp_curve(dy, pts)


def _foot_welt_z(y, cfg):
    """Anatomical sole welt height `z_welt(y)` with curved toe-spring, flat ball, raised arch & block heel."""
    y_toe = cfg["y_toe"] - 0.024
    dy = y - y_toe
    pts = [
        (0.000, 0.024),  # curved toe-spring lift at tip
        (0.032, 0.017),  # curves down smoothly to ground
        (0.068, 0.015),  # flat ball of foot
        (0.155, 0.017),  # end of forefoot sole
        (0.195, 0.029),  # hollow plantar arch rise
        (0.252, 0.034),  # heel breast welt
        (0.340, 0.035),  # back of heel welt
    ]
    return _interp_curve(dy, pts)


def _foot_half_width(y, cfg, side_sign=1.0):
    """Anatomical half-width `rx(y)` at world Y (narrow waist at arch, fuller ball, sleek almond toe)."""
    y_toe = cfg["y_toe"] - 0.024
    y_heel = cfg["y_heel"] + 0.004
    t = max(0.0, min(1.0, (y - y_toe) / max(1e-6, y_heel - y_toe)))
    pts = [
        (0.00, 0.006),   # pointed toe tip
        (0.06, 0.032),   # nose width
        (0.16, 0.050),   # toe box
        (0.32, 0.059),   # widest at ball of foot
        (0.52, 0.054),   # sleek arch waist pinch
        (0.72, 0.053),   # ankle/heel waist
        (0.88, 0.052),   # heel cup
        (0.96, 0.036),   # rear heel curve
        (1.00, 0.008),   # back tip
    ]
    base = _interp_curve(t, pts) * (cfg["rx_foot"] / 0.054)
    return base * (1.04 if side_sign >= 0.0 else 0.95)


def _foot_anat_point(y, phi, cfg, side=1.0, r_off=0.0):
    """
    True anatomical 3D boot last point parameterized by longitudinal `y` and cross-section
    angle `phi ∈ [-pi/2 .. +pi/2]` (`0` = top dorsal ridge, `±pi/2` = sole welt sides).
    Produces an organic real boot silhouette (flattened toe box + curved instep + ankle throat).
    """
    cx = side * cfg["cx_foot"]
    y_toe = cfg["y_toe"] - 0.024
    y_heel = cfg["y_heel"] + 0.004
    y_c = max(y_toe + 0.001, min(y_heel - 0.001, y))

    z_w = _foot_welt_z(y_c, cfg)
    z_t = _foot_dorsum_z(y_c, cfg)
    hw = _foot_half_width(y_c, cfg, side_sign=(1.0 if phi >= 0.0 else -1.0))

    sp = math.sin(phi)
    cp = max(0.0, math.cos(phi))
    # Boxy-organic cross-section (superellipse exp 0.82 so sides stand up like a real leather boot!)
    sx = math.copysign(abs(sp) ** 0.82, sp)
    cz = cp ** 0.86

    # Crisp dorsal prow keel along centerline (`phi ≈ 0`) on forefoot/instep
    keel = 0.0042 * (cp ** 4.0) * ss(0.04, -0.02, y_c)
    x = cx + side * (hw * sx + r_off * sp)
    z = z_w + (z_t - z_w) * cz + keel + r_off * cp
    # Subtle forward push near toe tip when offsetting outward
    y_out = y_c - r_off * 0.45 * ss(-0.14, -0.195, y_c)
    return Vector((x, y_out, z))


def _foot_anat_normal(y, phi, cfg, side=1.0):
    eps_y = 0.006
    eps_p = 0.04
    p0 = _foot_anat_point(y, phi, cfg, side, 0.0)
    py = _foot_anat_point(y + eps_y, phi, cfg, side, 0.0)
    pp = _foot_anat_point(y, phi + eps_p, cfg, side, 0.0)
    ty = py - p0
    tp = pp - p0
    n = tp.cross(ty) if side > 0 else ty.cross(tp)
    if n.length < 1e-8:
        return Vector((0.0, -0.4, 0.9)).normalized()
    n.normalize()
    core = Vector((side * cfg["cx_foot"], y, _foot_welt_z(y, cfg) + 0.010))
    if n.dot(p0 - core) < 0.0:
        n = -n
    return n


def _foot_plan_xy(ang, cfg, side=1.0, scale_r=1.0, r_off=0.0):
    """
    2D anatomical knight-boot foot plan (`ang = 0` is sharp pointed toe tip `-Y`,
    `ang = ±pi` is heel `+Y`, `ang = +pi/2` is lateral `+side*X`).
    """
    cx = side * cfg["cx_foot"]
    cy_ank = cfg["cy_ankle"]
    y_toe = cfg["y_toe"] - 0.024
    y_heel = cfg["y_heel"] + 0.004

    ca = math.cos(ang)
    sa = math.sin(ang)

    if ca >= 0.0:
        len_f = cy_ank - y_toe
        y = cy_ank - (len_f * scale_r + r_off) * (ca ** 0.88)
        rx = _foot_half_width(y, cfg, side_sign=sa) * scale_r + r_off
    else:
        len_b = y_heel - cy_ank
        cb = -ca
        y = cy_ank + (len_b * scale_r + r_off) * (cb ** 0.90)
        rx = _foot_half_width(y, cfg, side_sign=sa) * scale_r + r_off

    x = cx + side * rx * sa
    return x, y


def _foot_surface_point(ang, tv, cfg, side=1.0, r_off=0.0):
    """
    3D upper foot last (`tv = 0.0` at sole welt, `tv = 1.0` at ankle collar) aligned
    1:1 with `_foot_anat_point` so heel counter, leather chassis, and sole all share the exact same last!
    """
    ca = math.cos(ang)
    sa = math.sin(ang)
    y_toe = cfg["y_toe"] - 0.024
    y_heel = cfg["y_heel"] + 0.004
    cy_ank = cfg["cy_ankle"]

    if ca >= 0.0:
        # Forefoot mapped directly onto the organic anatomical boot last (`_foot_anat_point`)!
        y_edge = cy_ank - (cy_ank - y_toe) * (ca ** 0.88)
        y = y_edge + (cy_ank - 0.040 - y_edge) * (tv ** 1.15)
        phi = math.copysign(0.5 * math.pi * (1.0 - tv * 0.95) * (abs(sa) ** 0.72), sa)
        return _foot_anat_point(y, phi, cfg, side=side, r_off=r_off)
    else:
        cb = -ca
        z_welt = _foot_welt_z(cy_ank + (y_heel - cy_ank) * cb, cfg)
        z_top = 0.142
        scale_r = 1.0 - 0.10 * (tv ** 1.1)
        x, y = _foot_plan_xy(ang, cfg, side=side, scale_r=scale_r, r_off=r_off)
        z = z_welt + (z_top - z_welt) * tv
        return Vector((x, y, z))


def _foot_surface_normal(ang, tv, cfg, side=1.0):
    eps = 0.015
    p0 = _foot_surface_point(ang, tv, cfg, side, 0.0)
    pa = _foot_surface_point(ang + eps, tv, cfg, side, 0.0)
    pt = _foot_surface_point(ang, min(0.999, tv + eps), cfg, side, 0.0)
    if tv > 0.98:
        pt = p0 + (p0 - _foot_surface_point(ang, tv - eps, cfg, side, 0.0))
    t_a = (pa - p0)
    t_v = (pt - p0)
    n = t_a.cross(t_v) if side > 0 else t_v.cross(t_a)
    if n.length < 1e-8:
        return Vector((0.0, -1.0, 0.5)).normalized()
    n.normalize()
    # Ensure outward away from foot core
    core = Vector((side * cfg["cx_foot"], cfg["cy_ankle"] - 0.03, 0.045))
    if n.dot(p0 - core) < 0.0:
        n = -n
    return n


# ==============================================================================
# HELPER: CHANNELED DOUBLE-BEVEL STEPPED PLATE (IDENTICAL TO AMBERHELMET v23)
# ==============================================================================
def _subdivide_polyline(pts, nrms, hws, boosts=None, max_step=0.010, closed=False):
    out_p, out_n, out_w = [], [], []
    out_b = [] if boosts is not None else None
    n = len(pts)
    segs = n if closed else (n - 1)
    for i in range(segs):
        i2 = (i + 1) % n
        p0, p1 = pts[i], pts[i2]
        n0, n1 = nrms[i], nrms[i2]
        w0, w1 = hws[i], hws[i2]
        b0 = boosts[i] if boosts is not None else 0.0
        b1 = boosts[i2] if boosts is not None else 0.0
        dist = (p1 - p0).length
        steps = max(1, int(math.ceil(dist / max_step)))
        for s in range(steps):
            u = s / steps
            out_p.append(p0.lerp(p1, u))
            out_n.append(n0.lerp(n1, u).normalized())
            out_w.append(w0 + (w1 - w0) * u)
            if out_b is not None:
                out_b.append(b0 + (b1 - b0) * u)
    if not closed and n > 0:
        out_p.append(pts[-1])
        out_n.append(nrms[-1])
        out_w.append(hws[-1])
        if out_b is not None:
            out_b.append(boosts[-1])
    return out_p, out_n, out_w, out_b


def _sweep_stepped_plate(bm, pts, nrms, half_widths, mat_index=MAT_BRONZE,
                         thick_edge=0.0050, thick_groove=0.0030, thick_ridge=0.0074,
                         ridge_boosts=None, closed=False, groove_mat=MAT_DARK_BRONZE,
                         skirt_depth=-0.0035):
    """
    Bold forged Gothic bronze molding matching Dream Target macro crops (`Image 0 & 1`)
    and `AmberHelmet v23`:
      - Deeply embedded base skirt (`-3.5 mm`) so ZERO floating gaps ever appear
      - Crisp raised outer bevel lip (`MAT_BRONZE`)
      - Hairline dark-bronze shadow step (`MAT_DARK_BRONZE`)
      - Broad burnished satin-bronze stepped plateau (`MAT_BRONZE`)
      - Crisp central bevel crest (`MAT_BRONZE` + optional `ridge_boosts`)
    """
    if closed and len(pts) > 2 and (pts[0] - pts[-1]).length < 1e-4:
        pts = pts[:-1]
        nrms = nrms[:-1]
        half_widths = half_widths[:-1]
        if ridge_boosts is not None:
            ridge_boosts = ridge_boosts[:-1]

    n = len(pts)
    if n < 2:
        return

    base_prof = [
        (-1.02, skirt_depth),
        (-0.95, 0.0005),
        (-0.88, 1.00),    # bright burnished outer raised lip
        (-0.74, 1.08),    # outer lip crown (bright bronze!)
        (-0.68, 0.00),    # recessed darker patinated bronze fill (outer wall)
        (-0.32, 0.00),    # recessed darker patinated bronze fill (inner wall)
        (-0.18, 0.96),    # crisp bright center ridge shoulder
        ( 0.00, 2.00),    # razor bright center bevel crest (^)
        ( 0.18, 0.96),
        ( 0.32, 0.00),
        ( 0.68, 0.00),
        ( 0.74, 1.08),
        ( 0.88, 1.00),
        ( 0.95, 0.0005),
        ( 1.02, skirt_depth),
    ]
    seg_mats = [
        MAT_DARK_BRONZE, mat_index, mat_index, groove_mat, groove_mat,
        groove_mat, mat_index, mat_index, groove_mat, groove_mat,
        groove_mat, mat_index, mat_index, MAT_DARK_BRONZE, MAT_DARK_BRONZE,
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
                hf = skirt_depth
            elif idx_p in (1, 13):
                hf = 0.0004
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
            f = bm.faces.new((rings[i][k], rings[i][k2], rings[i2][k2], rings[i2][k]))
            f.material_index = seg_mats[k]
    if not closed:
        bm.faces.new(rings[0][::-1]).material_index = mat_index
        bm.faces.new(rings[-1]).material_index = mat_index


def _add_solid_patch(bm, grid_out, grid_in, mat_front, mat_back=MAT_DARK_BRONZE, mat_side=MAT_DARK_BRONZE):
    """Build a closed manifold solid patch from matching 2D grids of outer & inner BMVerts."""
    nr = len(grid_out)
    nc = len(grid_out[0])
    for r in range(nr - 1):
        for c in range(nc - 1):
            bm.faces.new((grid_out[r][c], grid_out[r][c + 1], grid_out[r + 1][c + 1], grid_out[r + 1][c])).material_index = mat_front
            bm.faces.new((grid_in[r][c], grid_in[r + 1][c], grid_in[r + 1][c + 1], grid_in[r][c + 1])).material_index = mat_back
    # Side walls around perimeter
    for c in range(nc - 1):
        bm.faces.new((grid_out[0][c], grid_in[0][c], grid_in[0][c + 1], grid_out[0][c + 1])).material_index = mat_side
        bm.faces.new((grid_out[-1][c + 1], grid_in[-1][c + 1], grid_in[-1][c], grid_out[-1][c])).material_index = mat_side
    for r in range(nr - 1):
        bm.faces.new((grid_out[r + 1][0], grid_in[r + 1][0], grid_in[r][0], grid_out[r][0])).material_index = mat_side
        bm.faces.new((grid_out[r][-1], grid_in[r][-1], grid_in[r + 1][-1], grid_out[r + 1][-1])).material_index = mat_side


# ==============================================================================
# PIECE A: ANATOMICAL DARK LEATHER BOOT CHASSIS + INNER CUFF LINER
# ==============================================================================
def _build_leather_chassis(bm, cfg, side=1.0):
    """
    Continuous oiled dark leather boot body underneath the crystal armor:
      - Visible at the instep side gussets, Achilles tendon flex zone, and inside the open top cuff.
      - Recessed `-2.5 mm` under shaft armor so crystal panels sit cleanly proud.
    """
    nu = 28
    # 1. Foot leather body (from sole welt tv=0.0 up to ankle collar tv=1.0)
    # Includes sculpted diagonal leather gusset seams & organic ankle flex creases (`Image 0`!)
    nv_f = 14
    foot_rings = []
    for iv in range(nv_f):
        tv = iv / (nv_f - 1)
        row = []
        for iu in range(nu):
            ang = -math.pi + (iu / nu) * 2.0 * math.pi
            p = _foot_surface_point(ang, tv, cfg, side=side, r_off=-0.0012)
            # Embed bottom leather edge -9 mm deep inside the bronze sole welt -> ZERO sole gap!
            if iv == 0:
                p.z -= 0.009
            elif iv == 1:
                p.z -= 0.004
            # Soft organic leather flex wrinkles at front ankle throat & Achilles tendon (`Image 0`!)
            if tv > 0.68:
                wrinkle = 0.0022 * math.sin((tv - 0.68) * 34.0) * math.sin(math.pi * (tv - 0.68) / 0.32)
                p.y -= wrinkle * math.cos(ang)
            row.append(bm.verts.new(p))
        foot_rings.append(row)

    for iv in range(nv_f - 1):
        for iu in range(nu):
            iu2 = (iu + 1) % nu
            q = (foot_rings[iv][iu], foot_rings[iv][iu2], foot_rings[iv + 1][iu2], foot_rings[iv + 1][iu])
            if side < 0:
                q = q[::-1]
            bm.faces.new(q).material_index = MAT_LEATHER

    # 2. Shaft leather core (from ankle z=0.125 up to sculpted cuff rim)
    nv_s = 12
    shaft_rings = []
    for iv in range(nv_s):
        t = iv / (nv_s - 1)
        row = []
        for iu in range(nu):
            th = -math.pi + (iu / nu) * 2.0 * math.pi
            z_top_rim = _cuff_rim_z(th, cfg) - 0.004
            z = 0.125 + t * (z_top_rim - 0.125)
            # Slightly fuller in Achilles leather flex zone (z=0.12..0.155)
            ach_full = 0.0015 * math.exp(-(((z - 0.135) / 0.025) ** 2))
            p = _shaft_point(th, z, cfg, side=side, r_off=-0.0028 + ach_full)
            row.append(bm.verts.new(p))
        shaft_rings.append(row)

    # Stitch foot top ring to shaft bottom ring cleanly
    for iu in range(nu):
        iu2 = (iu + 1) % nu
        q = (foot_rings[-1][iu], foot_rings[-1][iu2], shaft_rings[0][iu2], shaft_rings[0][iu])
        if side < 0:
            q = q[::-1]
        bm.faces.new(q).material_index = MAT_LEATHER

    for iv in range(nv_s - 1):
        for iu in range(nu):
            iu2 = (iu + 1) % nu
            q = (shaft_rings[iv][iu], shaft_rings[iv][iu2], shaft_rings[iv + 1][iu2], shaft_rings[iv + 1][iu])
            if side < 0:
                q = q[::-1]
            bm.faces.new(q).material_index = MAT_LEATHER

    # 3. Inner cuff leather liner (visible from BACK & top-down views, zero hollow backface or poke-through!)
    nv_in = 7
    inner_rings = []
    for iv in range(nv_in):
        t = iv / (nv_in - 1)
        row = []
        for iu in range(nu):
            th = -math.pi + (iu / nu) * 2.0 * math.pi
            z_top_rim = _cuff_rim_z(th, cfg) - 0.003
            z = z_top_rim - t * 0.165
            # Seat cleanly INSIDE kneecap/greave g_in (-0.0032) so zero inner-plate lines show from BACK!
            inset = -0.0055 - 0.0035 * t
            p = _shaft_point(th, z, cfg, side=side, r_off=inset)
            row.append(bm.verts.new(p))
        inner_rings.append(row)

    # Top lip bridge between outer shaft top & inner liner top
    for iu in range(nu):
        iu2 = (iu + 1) % nu
        q = (shaft_rings[-1][iu], shaft_rings[-1][iu2], inner_rings[0][iu2], inner_rings[0][iu])
        if side < 0:
            q = q[::-1]
        bm.faces.new(q).material_index = MAT_LEATHER

    for iv in range(nv_in - 1):
        for iu in range(nu):
            iu2 = (iu + 1) % nu
            q = (inner_rings[iv][iu], inner_rings[iv][iu2], inner_rings[iv + 1][iu2], inner_rings[iv + 1][iu])
            if side < 0:
                q = q[::-1]
            bm.faces.new(q).material_index = MAT_LEATHER


def _cuff_rim_z(th, cfg):
    """
    Top cuff silhouette matching Dream FRONT, BACK & PROFILE 1:1:
      - Follows the scalloped Gothic kneecap crown in FRONT (`z_peak` -> shoulder `0.916` -> cheek `0.838`),
      - Sweeps smoothly into the deep V-dip at center BACK (`0.785 * z_peak`).
    """
    th_a = abs(th)
    z_pk = cfg["z_peak"]
    if th_a <= 0.88:
        s = th_a / 0.88
        return z_pk * (1.000 - 0.084 * (s ** 0.92))
    elif th_a <= 1.42:
        s = (th_a - 0.88) / (1.42 - 0.88)
        return z_pk * (0.916 - 0.078 * s)
    else:
        u = (th_a - 1.42) / (math.pi - 1.42)
        return z_pk * (0.838 - 0.070 * (u ** 1.12))


# ==============================================================================
# PIECE B: REAL BOOT SOLE, PLANTAR ARCH & SEPARATE BLOCK HEEL
# ==============================================================================
def _add_contoured_sole_slab(bm, cx, y0, y1, hw_fn, z_bot_fn, z_top_fn,
                             n_sub=6, chamfer=0.95, mat_side=MAT_DARK_BRONZE, mat_top=MAT_BRONZE):
    """Build a crisp manifold 3D sole/heel/lug slab that follows the exact curved boot outline `hw_fn(y)`."""
    top_l, top_r, bot_l, bot_r = [], [], [], []
    for k in range(n_sub + 1):
        t = k / n_sub
        y = y0 + t * (y1 - y0)
        yb = (y0 + 0.0010) + t * max(0.001, (y1 - y0) - 0.0020)
        hw = max(0.006, hw_fn(y))
        hwb = max(0.004, hw * chamfer)
        zb = z_bot_fn(yb)
        zt = z_top_fn(y)
        top_l.append(bm.verts.new(Vector((cx - hw, y, zt))))
        top_r.append(bm.verts.new(Vector((cx + hw, y, zt))))
        bot_l.append(bm.verts.new(Vector((cx - hwb, yb, zb))))
        bot_r.append(bm.verts.new(Vector((cx + hwb, yb, zb))))

    for k in range(n_sub):
        # Top & bottom faces
        bm.faces.new((top_l[k], top_r[k], top_r[k + 1], top_l[k + 1])).material_index = mat_top
        bm.faces.new((bot_l[k], bot_l[k + 1], bot_r[k + 1], bot_r[k])).material_index = mat_side
        # Left & right curved side walls
        bm.faces.new((bot_l[k], top_l[k], top_l[k + 1], bot_l[k + 1])).material_index = mat_side
        bm.faces.new((bot_r[k], bot_r[k + 1], top_r[k + 1], top_r[k])).material_index = mat_side
    # Front (y0) & rear (y1) end caps
    bm.faces.new((bot_l[0], bot_r[0], top_r[0], top_l[0])).material_index = mat_side
    bm.faces.new((bot_r[-1], bot_l[-1], top_l[-1], top_r[-1])).material_index = mat_side


def _build_sole_and_heel(bm, cfg, side=1.0):
    """
    Two-Part Modular Boot Sole & Separate Block Heel matching Dream PROFILE (`Image 0`) 1:1:
      1. Continuous upper bronze welt + sleek raised arch shank bridge (`y_toe .. y_heel`)
      2. Independent FOREFOOT SOLE (`y_toe .. +0.015`) with 6 distinct 3D lugged tread blocks & toe-spring
      3. Independent BLOCK HEEL (`y = +0.056 .. y_heel`) with crisp 90-deg vertical heel breast,
         narrowed sculpted rear profile (`heel_W/H ≈ 0.196`), bronze upper rim & 3 distinct 3D tread lugs!
    """
    cx = side * cfg["cx_foot"]
    y_toe = cfg["y_toe"] - 0.024
    y_heel = cfg["y_heel"] + 0.004

    # 1. Upper bronze welt + sleek arched shank bridge (runs full perimeter cleanly)
    nu = 40
    rings = []
    for level in range(3):
        row = []
        for iu in range(nu):
            ang = -math.pi + (iu / nu) * 2.0 * math.pi
            ca = math.cos(ang)
            x0, y0 = _foot_plan_xy(ang, cfg, side=side, scale_r=1.0, r_off=0.0040)

            is_heel = ss(0.050, 0.060, y0)
            is_fore = 1.0 - ss(-0.015, 0.010, y0)
            in_arch = max(0.0, 1.0 - is_heel - is_fore)

            toe_spring = 0.014 * (max(0.0, (-y0 - 0.105) / 0.095) ** 1.75)
            z_base = 0.007 + toe_spring + 0.014 * in_arch + 0.018 * is_heel
            z_welt = (
                0.017
                + 0.009 * (max(0.0, ca) ** 2.2)
                + 0.015 * in_arch
                + 0.019 * is_heel
            )

            if level == 0:
                r_ex = 0.0038
                z = z_base
            elif level == 1:
                r_ex = 0.0052
                z = z_welt
            else:
                r_ex = -0.0030
                z = z_welt + 0.0040

            x, y = _foot_plan_xy(ang, cfg, side=side, scale_r=1.0, r_off=r_ex)
            row.append(bm.verts.new(Vector((x, y, z))))
        rings.append(row)

    for lv, m_idx in ((0, MAT_BRONZE), (1, MAT_DARK_BRONZE)):
        for iu in range(nu):
            iu2 = (iu + 1) % nu
            q = (rings[lv][iu], rings[lv][iu2], rings[lv + 1][iu2], rings[lv + 1][iu])
            if side < 0:
                q = q[::-1]
            bm.faces.new(q).material_index = m_idx

    # Close bottom of upper welt/shank bridge following arch contour (ZERO flat fan!)
    half = nu // 2
    for i in range(1, half - 1):
        q = (rings[0][i], rings[0][nu - i], rings[0][nu - (i + 1)], rings[0][i + 1])
        if side < 0:
            q = q[::-1]
        bm.faces.new(q).material_index = MAT_DARK_BRONZE
    tri_h = (rings[0][0], rings[0][nu - 1], rings[0][1])
    tri_t = (rings[0][half], rings[0][half - 1], rings[0][half + 1])
    if side < 0:
        tri_h, tri_t = tri_h[::-1], tri_t[::-1]
    bm.faces.new(tri_h).material_index = MAT_DARK_BRONZE
    bm.faces.new(tri_t).material_index = MAT_DARK_BRONZE

    # Helper: exact curved half-width of the sole plan at a given world Y (ZERO square overhang!)
    def _half_w_at_y(y_q, inset=0.0020):
        cy_ank = cfg["cy_ankle"]
        if y_q <= cy_ank:
            ca = max(0.0, min(0.995, (cy_ank - y_q) / max(1e-5, cy_ank - y_toe)))
            ball = 1.0 + 0.12 * math.exp(-(((ca - 0.44) / 0.26) ** 2))
            toe_narrow = 1.0 - 0.34 * (ca ** 2.1)
            sa_w = math.sqrt(max(0.015, 1.0 - ca * ca))
            return max(0.008, cfg["rx_foot"] * 1.01 * ball * toe_narrow * sa_w - inset)
        else:
            cb = max(0.0, min(0.995, (y_q - cy_ank) / max(1e-5, y_heel - cy_ank)))
            heel_narrow = 1.0 - 0.12 * (cb ** 1.8)
            sa_w = math.sqrt(max(0.025, 1.0 - cb * cb))
            return max(0.008, cfg["rx_foot"] * 0.94 * heel_narrow * sa_w - inset)

    def _toe_spring_z(y_q):
        return 0.014 * (max(0.0, (-y_q - 0.105) / 0.095) ** 1.75)

    # 2. INDEPENDENT FOREFOOT 3D CONTOURED LUGGED TREAD BLOCKS (6 cleats following exact almond curve!)
    fore_lugs = [
        (-0.168, -0.148),
        (-0.140, -0.118),
        (-0.110, -0.086),
        (-0.078, -0.056),
        (-0.048, -0.026),
        (-0.018, -0.002),
    ]
    for y0, y1 in fore_lugs:
        _add_contoured_sole_slab(
            bm, cx, y0, y1,
            hw_fn=lambda yq: _half_w_at_y(yq, inset=0.0022),
            z_bot_fn=lambda yq: max(0.0, _toe_spring_z(yq)),
            z_top_fn=lambda yq: 0.015 + _toe_spring_z(yq),
            n_sub=4, chamfer=0.94, mat_side=MAT_DARK_BRONZE, mat_top=MAT_BRONZE,
        )

    # 3. INDEPENDENT CURVED HORSESHOE BLOCK HEEL (straight 90-deg breast at y=+0.056, rounded rear curve!)
    y_h0 = 0.056
    y_h1 = y_heel - 0.003
    # Main solid bronze/dark-bronze horseshoe heel block body (z = 0.006 .. 0.030)
    _add_contoured_sole_slab(
        bm, cx, y_h0, y_h1,
        hw_fn=lambda yq: _half_w_at_y(yq, inset=0.0005),
        z_bot_fn=lambda yq: 0.006,
        z_top_fn=lambda yq: 0.030,
        n_sub=8, chamfer=0.97, mat_side=MAT_BRONZE, mat_top=MAT_DARK_BRONZE,
    )
    # 3 crisp 3D tread lugs underneath the horseshoe block heel (`z = 0.000 .. 0.008`), contoured to curve!
    heel_lugs = [
        (y_h0 + 0.002, y_h0 + 0.021),
        (y_h0 + 0.027, y_h0 + 0.046),
        (y_h0 + 0.052, y_h1 - 0.003),
    ]
    for y0, y1 in heel_lugs:
        _add_contoured_sole_slab(
            bm, cx, y0, y1,
            hw_fn=lambda yq: _half_w_at_y(yq, inset=0.0025),
            z_bot_fn=lambda yq: 0.000,
            z_top_fn=lambda yq: 0.008,
            n_sub=4, chamfer=0.95, mat_side=MAT_DARK_BRONZE, mat_top=MAT_DARK_BRONZE,
        )


# ==============================================================================
# PIECE C: FACETED AMBER TOE CAP + VAMP COLLAR + CHANNELED BRONZE FRAME (IMAGE 0!)
# ==============================================================================
def _build_toe_cap(bm, cfg, side=1.0):
    """
    1:1 Anatomical Faceted Toe Cap + Intermediate Vamp Collar matching Dream PROFILE (`Image 0`):
      - Low, sculpted pointed-almond toe box (`y = y_toe .. y_toe + 0.082`) that FLATTENS over the toes
      - Sharp diamond-cut facets with central horizontal-prow ridge
      - Curved bronze perimeter frame sweeping down to the sole welt with 2 bold rivets per side
      - Secondary intermediate amber vamp collar (`y_toe + 0.068 .. y_toe + 0.105`) behind the toe cap
        bridging seamlessly into the 1st diagonal sabaton lame!
    """
    y_toe = cfg["y_toe"] - 0.024
    nu, nv = 6, 4

    # Part 1: Front Pointed Toe Cap (`y = y_toe .. y_toe + 0.072`), CLOSED to a sharp prow tip on the sole welt!
    cx = side * cfg["cx_foot"]
    z_tip_welt = _foot_welt_z(y_toe + 0.001, cfg)
    g_out, g_in = [], []
    for iv in range(nv):
        v_t = iv / (nv - 1)
        row_o, row_i = [], []
        for iu in range(nu + 1):
            u_t = -1.0 + 2.0 * (iu / nu)  # -1 left sole welt, 0 top prow, +1 right sole welt
            phi = u_t * (0.50 * math.pi)
            y_back = y_toe + 0.062 + 0.022 * (u_t ** 2)
            y = (y_toe + 0.002) + v_t * (y_back - (y_toe + 0.002))
            prow = 0.0055 * (1.0 - abs(u_t)) * math.sin(math.pi * v_t)
            r_welt = 0.0028 if abs(u_t) < 0.99 else -0.0008
            if iv == 0:
                # Close front row cleanly into the sharp pointed nose tip right on the sole welt (ZERO tunnel hole!)
                p_o = Vector((cx + u_t * 0.0012, y_toe + 0.001 + abs(u_t) * 0.0015, z_tip_welt + 0.0025))
                p_i = Vector((cx + u_t * 0.0008, y_toe + 0.006, z_tip_welt + 0.0010))
            else:
                p_o = _foot_anat_point(y, phi, cfg, side=side, r_off=r_welt + prow)
                if abs(u_t) > 0.99:
                    p_o.z -= 0.0020
                p_i = _foot_anat_point(y, phi, cfg, side=side, r_off=-0.0030)
            row_o.append(bm.verts.new(p_o))
            row_i.append(bm.verts.new(p_i))
        g_out.append(row_o)
        g_in.append(row_i)

    if side < 0:
        g_out = [r[::-1] for r in g_out]
        g_in = [r[::-1] for r in g_in]
    _add_solid_patch(bm, g_out, g_in, MAT_CRYSTAL, MAT_DARK_BRONZE, MAT_DARK_BRONZE)

    # Closed channeled bronze perimeter frame around toe cap (rear arch + CLOSED pointed front welt rim!)
    pts_f, nrms_f, hws_f = [], [], []
    # Rear arch: left welt (-1) -> top dorsum (0) -> right welt (+1)
    for k in range(15):
        u_t = -1.0 + 2.0 * (k / 14.0)
        phi = u_t * (0.49 * math.pi)
        y_back = y_toe + 0.062 + 0.022 * (u_t ** 2)
        pts_f.append(_foot_anat_point(y_back, phi, cfg, side=side, r_off=0.0036))
        nrms_f.append(_foot_anat_normal(y_back, phi, cfg, side=side))
        hws_f.append(0.0062 if abs(u_t) < 0.85 else 0.0054)
    # Front lower rim along the sole welt: right side -> sharp closed nose tip -> left side!
    for k in range(1, 14):
        s_f = k / 14.0  # 0..1 from right welt to left welt through nose tip at s_f=0.5
        u_side = 1.0 - 2.0 * s_f  # +1 (right) -> 0 (nose tip) -> -1 (left)
        y_f = y_toe + 0.0005 + 0.0835 * (abs(u_side) ** 1.85)
        if abs(u_side) < 1e-4:
            p_rim = Vector((cx, y_toe + 0.0005, z_tip_welt + 0.0030))
            n_rim = Vector((0.0, -0.92, 0.39)).normalized()
        else:
            sgn_u = 1.0 if u_side > 0 else -1.0
            p_rim = _foot_anat_point(y_f, sgn_u * (0.49 * math.pi), cfg, side=side, r_off=0.0032)
            # Blend normal smoothly forward toward the nose tip so miter is razor-clean!
            n_lat = _foot_anat_normal(y_f, sgn_u * (0.49 * math.pi), cfg, side=side)
            w_tip = max(0.0, 1.0 - abs(u_side)) ** 1.4
            n_rim = (n_lat * (1.0 - w_tip) + Vector((0.0, -0.92, 0.39)) * w_tip).normalized()
        pts_f.append(p_rim)
        nrms_f.append(n_rim)
        hws_f.append(0.0052)
    pts_f, nrms_f, hws_f, _ = _subdivide_polyline(pts_f, nrms_f, hws_f, max_step=0.007, closed=True)
    _sweep_stepped_plate(bm, pts_f, nrms_f, hws_f, mat_index=MAT_BRONZE,
                         thick_edge=0.0044, thick_groove=0.0022, thick_ridge=0.0064,
                         closed=True)

    # 2 bold rivets per side on the toe-cap curved bronze arch (Image 0!)
    for sgn in (-1.0, 1.0):
        for au in (0.58, 0.84):
            u_r = sgn * au
            phi = u_r * (0.50 * math.pi)
            y_r = y_toe + 0.062 + 0.022 * (u_r ** 2)
            p_r = _foot_anat_point(y_r, phi, cfg, side=side, r_off=0.0094)
            n_r = _foot_anat_normal(y_r, phi, cfg, side=side)
            add_rivet(bm, p_r, n_r, radius=0.0026, height=0.0019, segs=8, mat_index=MAT_BRONZE)

    # Part 2: Intermediate Faceted Amber Vamp Collar behind toe cap, seated cleanly into sole welt & under 1st lame!
    g_out2, g_in2 = [], []
    for iv in range(3):
        v_t = iv / 2.0
        row_o, row_i = [], []
        for iu in range(nu + 1):
            u_t = -1.0 + 2.0 * (iu / nu)
            phi = u_t * (0.50 * math.pi)
            y0 = y_toe + 0.062 + 0.022 * (u_t ** 2)
            y1 = y_toe + 0.088 + 0.028 * abs(u_t)
            y = y0 + v_t * (y1 - y0)
            r_v = 0.0024 if abs(u_t) < 0.99 else -0.0010
            p_o = _foot_anat_point(y, phi, cfg, side=side, r_off=r_v)
            if abs(u_t) > 0.99:
                p_o.z -= 0.0025  # Seat cleanly inside bronze sole welt
            p_i = _foot_anat_point(y, phi, cfg, side=side, r_off=-0.0030)
            row_o.append(bm.verts.new(p_o))
            row_i.append(bm.verts.new(p_i))
        g_out2.append(row_o)
        g_in2.append(row_i)
    if side < 0:
        g_out2 = [r[::-1] for r in g_out2]
        g_in2 = [r[::-1] for r in g_in2]
    _add_solid_patch(bm, g_out2, g_in2, MAT_CRYSTAL, MAT_DARK_BRONZE, MAT_DARK_BRONZE)


# ==============================================================================
# PIECE D: 3 DIAGONAL ARTICULATED INSTEP SABATON LAMES (~42° TILTED, IMAGE 0!)
# ==============================================================================
def _build_sabaton_lames(bm, cfg, side=1.0):
    """
    3 distinct DIAGONAL (~42° perpendicular to instep!) overlapping faceted amber sabaton plates
    matching Dream PROFILE (`Image 0`) 1:1:
      - Each lame wraps over the dorsal ridge and tilts BACKWARD & DOWNWARD toward the arch waist!
      - Clean rectangular bronze-framed lateral tabs over the dark stitched leather gusset
      - 2 bold bronze rivets seated right on the bronze lateral tab of each lame (`Image 0`!)
    """
    y_toe = cfg["y_toe"] - 0.024
    # (y_center_front, y_center_back, phi_max, diag_sweep_back, base_off)
    # `diag_sweep_back` tilts the lateral ends BACKWARD (+Y) as |phi| increases -> 42° diagonal lames!
    lames = [
        (y_toe + 0.088, y_toe + 0.116, 0.40 * math.pi, 0.030, 0.0044),
        (y_toe + 0.114, y_toe + 0.144, 0.38 * math.pi, 0.036, 0.0054),
        (y_toe + 0.142, y_toe + 0.174, 0.36 * math.pi, 0.042, 0.0064),
    ]
    for idx, (y_f0, y_b0, phi_span, diag_back, base_off) in enumerate(lames):
        nu, nv = 6, 3
        g_out, g_in = [], []
        for iv in range(nv):
            v_t = iv / (nv - 1)
            row_o, row_i = [], []
            for iu in range(nu + 1):
                u_t = -1.0 + 2.0 * (iu / nu)
                phi = u_t * phi_span
                # Diagonal backward sweep (`abs(u_t) * diag_back`) makes each lame perpendicular to the instep!
                y_shift = abs(u_t) * diag_back
                y = (y_f0 + y_shift) + v_t * (y_b0 - y_f0)
                overlap = 0.0022 * (1.0 - v_t)
                keel = 0.0038 * (1.0 - abs(u_t))
                p_o = _foot_anat_point(y, phi, cfg, side=side, r_off=base_off + overlap + keel)
                p_i = _foot_anat_point(y, phi, cfg, side=side, r_off=base_off - 0.0042)
                row_o.append(bm.verts.new(p_o))
                row_i.append(bm.verts.new(p_i))
            g_out.append(row_o)
            g_in.append(row_i)

        if side < 0:
            g_out = [r[::-1] for r in g_out]
            g_in = [r[::-1] for r in g_in]
        _add_solid_patch(bm, g_out, g_in, MAT_CRYSTAL, MAT_DARK_BRONZE, MAT_DARK_BRONZE)

        # Closed channeled bronze perimeter frame around each diagonal lame (with crisp rectangular ends!)
        pts_l, nrms_l, hws_l = [], [], []
        # Front/lower overlapping lip: left -> right
        for k in range(13):
            u_t = -1.0 + 2.0 * (k / 12.0)
            phi = u_t * phi_span
            y = y_f0 + abs(u_t) * diag_back
            keel = 0.0038 * (1.0 - abs(u_t))
            pts_l.append(_foot_anat_point(y, phi, cfg, side=side, r_off=base_off + 0.0022 + keel))
            nrms_l.append(_foot_anat_normal(y, phi, cfg, side=side))
            hws_l.append(0.0052)
        # Right lateral tab edge (front -> back)
        for v_s in (0.5, 1.0):
            phi = phi_span
            y = y_f0 + diag_back + v_s * (y_b0 - y_f0)
            pts_l.append(_foot_anat_point(y, phi, cfg, side=side, r_off=base_off + 0.0022 * (1.0 - v_s)))
            nrms_l.append(_foot_anat_normal(y, phi, cfg, side=side))
            hws_l.append(0.0056)
        # Rear/upper lip: right -> left
        for k in range(1, 13):
            u_t = 1.0 - 2.0 * (k / 12.0)
            phi = u_t * phi_span
            y = y_b0 + abs(u_t) * diag_back
            keel = 0.0038 * (1.0 - abs(u_t))
            pts_l.append(_foot_anat_point(y, phi, cfg, side=side, r_off=base_off + keel))
            nrms_l.append(_foot_anat_normal(y, phi, cfg, side=side))
            hws_l.append(0.0040)
        # Left lateral tab edge (back -> front)
        phi = -phi_span
        y = y_f0 + diag_back + 0.5 * (y_b0 - y_f0)
        pts_l.append(_foot_anat_point(y, phi, cfg, side=side, r_off=base_off + 0.0011))
        nrms_l.append(_foot_anat_normal(y, phi, cfg, side=side))
        hws_l.append(0.0056)

        pts_l, nrms_l, hws_l, _ = _subdivide_polyline(pts_l, nrms_l, hws_l, max_step=0.007, closed=True)
        _sweep_stepped_plate(bm, pts_l, nrms_l, hws_l, mat_index=MAT_BRONZE,
                             thick_edge=0.0042, thick_groove=0.0022, thick_ridge=0.0062,
                             closed=True)

        # 2 BOLD bronze rivets seated flush ON the rectangular lateral bronze tab of each lame (`Image 0`!)
        for sgn in (-1.0, 1.0):
            phi_r = sgn * (phi_span * 0.96)
            for v_r in (0.24, 0.76):
                y_r = y_f0 + 0.96 * diag_back + v_r * (y_b0 - y_f0)
                p_r = _foot_anat_point(y_r, phi_r, cfg, side=side, r_off=base_off + 0.0068)
                n_r = _foot_anat_normal(y_r, phi_r, cfg, side=side)
                add_rivet(bm, p_r, n_r, radius=0.0028, height=0.0021, segs=8, mat_index=MAT_BRONZE)

            # Sculpted organic diagonal dark-leather gusset strap continuing flush INTO the bronze sole welt (`Image 0`!)
            pts_g, nrms_g, hws_g = [], [], []
            for s_i in range(7):
                u_s = s_i / 6.0
                phi_g = sgn * ((phi_span - 0.04) + u_s * (0.50 * math.pi - (phi_span - 0.04)))
                y_g = 0.5 * (y_f0 + y_b0) + diag_back + u_s * 0.024
                r_g = 0.0002 if s_i < 6 else -0.0014
                p_g = _foot_anat_point(y_g, phi_g, cfg, side=side, r_off=r_g)
                if s_i == 6:
                    p_g.z -= 0.0022  # Tuck cleanly INTO the bronze sole welt (ZERO gap, ZERO overhang below!)
                pts_g.append(p_g)
                nrms_g.append(_foot_anat_normal(y_g, phi_g, cfg, side=side))
                hws_g.append(0.0085)
            _sweep_stepped_plate(bm, pts_g, nrms_g, hws_g, mat_index=MAT_LEATHER,
                                 thick_edge=0.0016, thick_groove=0.0010, thick_ridge=0.0022,
                                 closed=False, groove_mat=MAT_LEATHER, skirt_depth=-0.0025)


# ==============================================================================
# PIECE E & F: FRONT SHIN GREAVE + SPEARHEAD SPINE + SHIELD KNEECAP
# ==============================================================================
def _shin_outer_theta(h_norm):
    """
    Pronounced SHARP Gothic elbow/arch contour (`Image 2`!) of the FRONT shin greave:
      - Starts ABOVE the circular ankle medallion arch (`h=0.29`, `th=1.48`)
      - Sweeps boldly BACKWARD to a razor-sharp Gothic wing elbow (`h=0.64`, `th=1.84`!)
      - Angles sharply FORWARD-UP to the upper knee cheek corner (`h=0.84`, `th=1.38`)
    """
    pts = [
        (0.26, 1.46),
        (0.40, 1.50),
        (0.54, 1.66),
        (0.64, 1.84),  # SHARP pronounced Gothic rear-sweeping elbow (Image 2!)
        (0.75, 1.56),
        (0.85, 1.38),  # Sharp upper cheek corner meeting kneecap crown!
    ]
    if h_norm <= pts[0][0]:
        return pts[0][1]
    for i in range(len(pts) - 1):
        h0, t0 = pts[i]
        h1, t1 = pts[i + 1]
        if h_norm <= h1:
            u = (h_norm - h0) / max(1e-6, h1 - h0)
            return t0 + u * (t1 - t0)
    return pts[-1][1]


def _shin_top_h(u_lat):
    """
    Pronounced Gothic arch separating kneecap & shin (matching Dream Target macro Image 0):
      - Drops steeply into the central junction (`u_lat=0`, `h=0.668`),
      - Curves boldly upward & outward in a convex-up Gothic arch to `h=0.838` at outer cheek!
    """
    return 0.668 + 0.170 * (1.0 - (1.0 - u_lat) ** 2.35)


def _shin_bot_h(u_lat):
    """
    Lower boundary of the front shin greave (`Image 0`):
      - Crisp inverted-V arch at center ankle (`u_lat=0`, `h=0.278`),
      - Drops to `h=0.238` at `u_lat=0.72`, then ARCHES UP OVER the circular ankle medallion
        (`h=0.296` at `u_lat=1.00`) so the bronze border hugs the medallion's upper rim (NEVER overlaps underneath!)
    """
    if u_lat <= 0.72:
        s = u_lat / 0.72
        return 0.278 - 0.040 * (s ** 1.05)
    else:
        s = (u_lat - 0.72) / 0.28
        # Concave-down semicircular arch rising cleanly over the circular medallion (`Image 0`!)
        return 0.238 + 0.058 * (s ** 0.78)


def _build_shin_junction_boss(bm, cfg, side=1.0):
    """
    1:1 Heraldic Gothic Junction Plate matching Dream Target macro crop (`Image 0`):
      - Crisp sharp triangular spear-tip pointing UP into the kneecap bottom V (`h = 0.752`)
      - Broad burnished antique-bronze body with sharp central vertical bevel roof (`^`)
      - Twin stepped lateral shoulder-ears ("wings") jutting out at `h = 0.642..0.678`
        with 1 bold bronze rivet centered in each ear!
      - Smooth concave lower waist merging seamlessly into the thick central shin spine.
    """
    z_pk = cfg["z_peak"]
    # Profile table: (h_norm, theta_half_width, ridge_height_extra)
    # Sharp heraldic Gothic silhouette matching Dream Target macro Image 0:
    # narrow spine -> sharp angular ear wings -> inward notch -> sharp spearhead tip!
    prof = [
        (0.560, 0.085, 0.0004),  # merges into central spine
        (0.605, 0.105, 0.0010),
        (0.632, 0.155, 0.0018),  # lower ear concave sweep
        (0.662, 0.275, 0.0024),  # SHARP angular ear wing tip!
        (0.688, 0.205, 0.0026),  # upper ear shoulder
        (0.700, 0.160, 0.0026),  # inward notch meeting the Gothic arch
        (0.720, 0.168, 0.0028),  # spearhead shoulder
        (0.742, 0.088, 0.0024),  # tapering cleanly to tip
        (0.764, 0.003, 0.0014),  # razor spearhead apex!
    ]

    # Build a crisp beveled 3D solid plate with sharp >45° central roof ridge & beveled border lip
    col_spec = [
        (-1.02, -0.0035, MAT_DARK_BRONZE),
        (-0.96,  0.0052, MAT_DARK_BRONZE),
        (-0.88,  0.0076, MAT_BRONZE),
        (-0.74,  0.0072, MAT_BRONZE),
        ( 0.00,  0.0124, MAT_BRONZE),   # crisp sharp vertical central roof crest (^)
        ( 0.74,  0.0072, MAT_BRONZE),
        ( 0.88,  0.0076, MAT_BRONZE),
        ( 0.96,  0.0052, MAT_DARK_BRONZE),
        ( 1.02, -0.0035, MAT_DARK_BRONZE),
    ]

    rows = []
    for h, th_hw, r_ex in prof:
        z = h * z_pk
        row = []
        for uf, hf, _ in col_spec:
            th = uf * th_hw
            h_eff = hf + (r_ex if abs(uf) < 0.89 else (r_ex * 0.4 if abs(uf) < 0.97 else 0.0))
            p = _shaft_point(th, z, cfg, side=side, r_off=0.0046 + h_eff)
            row.append(bm.verts.new(p))
        rows.append(row)

    nr = len(rows)
    nc = len(col_spec)
    for r in range(nr - 1):
        for c in range(nc - 1):
            q = (rows[r][c], rows[r][c + 1], rows[r + 1][c + 1], rows[r + 1][c])
            if side < 0:
                q = q[::-1]
            # Bright raised outer bevel lips (c=1,6) & sharp center ridge (c=3,4) vs darker patinated fill (c=2,5)!
            if c in (1, 3, 4, 6):
                m = MAT_BRONZE
            else:
                m = MAT_DARK_BRONZE
            bm.faces.new(q).material_index = m
    # Close bottom & back caps
    bm.faces.new(rows[0][::-1] if side > 0 else rows[0]).material_index = MAT_DARK_BRONZE
    bm.faces.new(rows[-1] if side > 0 else rows[-1][::-1]).material_index = MAT_BRONZE
    for r in range(nr - 1):
        q = (rows[r][0], rows[r + 1][0], rows[r + 1][-1], rows[r][-1])
        if side < 0:
            q = q[::-1]
        bm.faces.new(q).material_index = MAT_DARK_BRONZE

    # Two signature rivets centered cleanly ON TOP of the stepped shoulder-ears (Image 0!)
    # Ear plateau surface is at r_off = 0.0046 + 0.0072 + 0.0024 = 0.0142 -> seat at 0.0148!
    for sgn in (-1.0, 1.0):
        th_r = sgn * 0.180
        z_r = 0.664 * z_pk
        p_r = _shaft_point(th_r, z_r, cfg, side=side, r_off=0.0148)
        n_r = _shaft_normal(th_r, z_r, cfg, side=side)
        add_rivet(bm, p_r, n_r, radius=0.0032, height=0.0024, segs=8, mat_index=MAT_BRONZE)


def _build_shin_greave(bm, cfg, side=1.0):
    """
    Front Shin Greave matching Dream FRONT & macro Image 0:
      1. Twin symmetric broad-faceted amber crystal panels (`MAT_CRYSTAL`, clean architectural quads)
      2. Thick vertical central bronze spine + 1:1 sculpted Heraldic Junction Boss (`_build_shin_junction_boss`)
      3. Bold wide closed channeled bronze perimeter frame (`closed=True`) with pronounced Gothic upper arch
    """
    z_pk = cfg["z_peak"]

    # 1. Twin symmetric faceted amber crystal panels (left & right of central spine)
    for half_sgn in (-1.0, 1.0):
        nu, nv = 4, 7
        g_out, g_in = [], []
        for iv in range(nv):
            v_t = iv / (nv - 1)
            row_o, row_i = [], []
            for iu in range(nu):
                u_t = iu / (nu - 1)  # 0 at center spine, 1 at outer wing frame
                h0 = _shin_bot_h(u_t)
                h1 = _shin_top_h(u_t)
                h = h0 + v_t * (h1 - h0)
                th_max = _shin_outer_theta(h)
                th = half_sgn * (0.045 + u_t * (th_max - 0.045))
                z = h * z_pk

                # Architectural cut-gemstone crown along mid-panel (clean flat quads!)
                crown = 0.0052 * math.sin(math.pi * u_t) * (0.50 + 0.50 * math.sin(math.pi * v_t))
                p_o = _shaft_point(th, z, cfg, side=side, r_off=0.0030 + crown)
                p_i = _shaft_point(th, z, cfg, side=side, r_off=-0.0032)
                row_o.append(bm.verts.new(p_o))
                row_i.append(bm.verts.new(p_i))
            g_out.append(row_o)
            g_in.append(row_i)

        flip_cols = (half_sgn * side < 0.0)
        if flip_cols:
            g_out = [r[::-1] for r in g_out]
            g_in = [r[::-1] for r in g_in]
        _add_solid_patch(bm, g_out, g_in, MAT_CRYSTAL, MAT_DARK_BRONZE, MAT_DARK_BRONZE)

    # 2. Thick Continuous Central Bronze Spine (from ankle V up into the sculpted junction boss)
    pts_sp, nrms_sp, hws_sp, boosts_sp = [], [], [], []
    n_sp = 20
    for i in range(n_sp):
        s = i / (n_sp - 1)
        h = 0.272 + s * (0.615 - 0.272)
        z = h * z_pk
        pts_sp.append(_shaft_point(0.0, z, cfg, side=side, r_off=0.0046))
        nrms_sp.append(_shaft_normal(0.0, z, cfg, side=side))
        hws_sp.append(0.0086 + 0.0014 * s)
        boosts_sp.append(0.0012)

    _sweep_stepped_plate(bm, pts_sp, nrms_sp, hws_sp, mat_index=MAT_BRONZE,
                         thick_edge=0.0054, thick_groove=0.0036, thick_ridge=0.0086,
                         ridge_boosts=boosts_sp, closed=False, groove_mat=MAT_BRONZE)

    # Sculpted 1:1 heraldic spearhead + stepped shoulder-ears junction plate!
    _build_shin_junction_boss(bm, cfg, side=side)

    # 3. Bold Closed Channeled Bronze Perimeter Frame for the ENTIRE Front Shin Greave (`closed=True`)
    loop_th_h = []
    # Bottom right (center V -> right ankle medallion)
    for k in range(7):
        u = k / 6.0
        h = _shin_bot_h(u)
        loop_th_h.append((u * _shin_outer_theta(h), h, 0.0092 if u < 0.35 else 0.0084))
    # Right outer edge (ankle -> wing -> knee cheek)
    for k in range(1, 13):
        v = k / 12.0
        h = _shin_bot_h(1.0) + v * (_shin_top_h(1.0) - _shin_bot_h(1.0))
        hw = 0.0096 if abs(h - 0.69) < 0.06 else 0.0084
        loop_th_h.append((_shin_outer_theta(h), h, hw))
    # Top right Gothic arch (right knee cheek -> center junction)
    for k in range(1, 11):
        u = 1.0 - k / 10.0
        h = _shin_top_h(u)
        loop_th_h.append((u * _shin_outer_theta(h), h, 0.0094))
    # Top left Gothic arch (center junction -> left knee cheek)
    for k in range(1, 11):
        u = k / 10.0
        h = _shin_top_h(u)
        loop_th_h.append((-u * _shin_outer_theta(h), h, 0.0094))
    # Left outer edge (left knee cheek -> left wing -> left ankle)
    for k in range(1, 13):
        v = 1.0 - k / 12.0
        h = _shin_bot_h(1.0) + v * (_shin_top_h(1.0) - _shin_bot_h(1.0))
        hw = 0.0096 if abs(h - 0.69) < 0.06 else 0.0084
        loop_th_h.append((-_shin_outer_theta(h), h, hw))
    # Bottom left (left ankle -> bottom center)
    for k in range(1, 6):
        u = 1.0 - k / 6.0
        h = _shin_bot_h(u)
        loop_th_h.append((-u * _shin_outer_theta(h), h, 0.0092 if u < 0.35 else 0.0084))

    pts_fr, nrms_fr, hws_fr = [], [], []
    for th, h, hw in loop_th_h:
        z = h * z_pk
        pts_fr.append(_shaft_point(th, z, cfg, side=side, r_off=0.0042))
        nrms_fr.append(_shaft_normal(th, z, cfg, side=side))
        hws_fr.append(hw)

    pts_fr, nrms_fr, hws_fr, _ = _subdivide_polyline(pts_fr, nrms_fr, hws_fr, max_step=0.008, closed=True)
    _sweep_stepped_plate(bm, pts_fr, nrms_fr, hws_fr, mat_index=MAT_BRONZE,
                         thick_edge=0.0054, thick_groove=0.0028, thick_ridge=0.0082,
                         closed=True)

    # Rivets along both outer vertical frames (5 per side: medallion arch, lower, mid, SHARP elbow tip, upper cheek!)
    for sgn in (-1.0, 1.0):
        for h_r in (0.36, 0.50, 0.64, 0.835):
            th_r = sgn * _shin_outer_theta(h_r)
            z_r = h_r * z_pk
            p_r = _shaft_point(th_r, z_r, cfg, side=side, r_off=0.0128)
            n_r = _shaft_normal(th_r, z_r, cfg, side=side)
            add_rivet(bm, p_r, n_r, radius=0.0029, height=0.0022, segs=8, mat_index=MAT_BRONZE)
        # Rivet seated at the front point of the medallion arch (`Image 0`!)
        h_ma = _shin_bot_h(0.72)
        th_ma = sgn * (0.72 * _shin_outer_theta(h_ma))
        p_ma = _shaft_point(th_ma, h_ma * z_pk, cfg, side=side, r_off=0.0124)
        n_ma = _shaft_normal(th_ma, h_ma * z_pk, cfg, side=side)
        add_rivet(bm, p_ma, n_ma, radius=0.0027, height=0.0020, segs=8, mat_index=MAT_BRONZE)


def _build_kneecap(bm, cfg, side=1.0):
    """
    1:1 Gothic Scalloped-Crown Shield Kneecap matching Dream Target macro crops (`Image 0 & 1`):
      - Sharp Gothic top peak (`h=1.000`) with crisp mitered wide bronze band (`hw=11.5 mm`)
      - Angular shoulder corners (`u=±0.78`, `h=0.918`) with bold rivets seated inside each corner
      - Subtle concave scalloped side cheeks (`u=±0.78..1.00`) flaring cleanly to the lateral cheek corners (`h=0.838`)
      - Lower edge follows `_shin_top_h` Gothic arch cleanly tucked behind the wide bronze arch (ZERO poke-through!)
    """
    z_pk = cfg["z_peak"]
    nu = 6
    nv = 4

    def _knee_top_h_th(u_t):
        au = abs(u_t)
        sgn = 1.0 if u_t >= 0.0 else -1.0
        # 1) Top Gothic peak (0, 1.000) -> crisp angular shoulder corner (0.76, 0.916, th=0.88)
        if au <= 0.76:
            s = au / 0.76
            # Slight concave Gothic sweep along upper roof
            h = 1.000 - 0.084 * (s ** 0.92)
            th = sgn * (0.88 * s)
        # 2) Concave scalloped side cheek from shoulder (0.76, 0.916) -> cheek corner (1.00, 0.838, th=1.38)
        else:
            s = (au - 0.76) / 0.24
            h = 0.916 - 0.078 * s
            scallop_in = -0.055 * math.sin(math.pi * s)
            th = sgn * (0.88 + 0.50 * s + scallop_in)
        return th, h

    def _knee_bot_h_th(u_t):
        # Shares exact pronounced Gothic arch curve with `_shin_top_h`, tucked slightly inside the bronze arch!
        au = abs(u_t)
        h = _shin_top_h(au) + 0.004 * (1.0 - au)
        th = (1.0 if u_t >= 0 else -1.0) * (au * _shin_outer_theta(h))
        return th, h

    g_out, g_in = [], []
    for iv in range(nv):
        v_t = iv / (nv - 1)
        row_o, row_i = [], []
        for iu in range(nu + 1):
            u_t = -1.0 + 2.0 * (iu / nu)
            th_b, h_b = _knee_bot_h_th(u_t)
            th_t, h_t = _knee_top_h_th(u_t)
            th = th_b + v_t * (th_t - th_b)
            h = h_b + v_t * (h_t - h_b)
            z = h * z_pk

            # Prominent forward pyramidal facet protrusion — cleanly zeroed at perimeter (v_t=0 or 1, |u_t|=1)
            # so ZERO crystal slivers ever poke through the bronze arch!
            dx = abs(u_t)
            dy = abs(v_t - 0.50) / 0.50
            edge_fade = math.sin(math.pi * v_t) * max(0.0, 1.0 - dx ** 2)
            pyramid = max(0.0, 1.0 - max(dx * 0.92, dy * 0.90))
            protrude = 0.0032 + 0.0210 * (pyramid ** 1.05) * (0.35 + 0.65 * edge_fade)
            p_o = _shaft_point(th, z, cfg, side=side, r_off=protrude)
            p_i = _shaft_point(th, z, cfg, side=side, r_off=-0.0025)
            row_o.append(bm.verts.new(p_o))
            row_i.append(bm.verts.new(p_i))
        g_out.append(row_o)
        g_in.append(row_i)

    if side < 0:
        g_out = [r[::-1] for r in g_out]
        g_in = [r[::-1] for r in g_in]
    _add_solid_patch(bm, g_out, g_in, MAT_CRYSTAL, MAT_DARK_BRONZE, MAT_DARK_BRONZE)

    # Bold Wide Gothic Crown Frame (Image 1!) — razor peak miter + angular shoulder corners + scalloped cheeks
    pts_k, nrms_k, hws_k, boosts_k = [], [], [], []
    u_samples = [
        -1.00, -0.94, -0.88, -0.82, -0.76,
        -0.58, -0.38, -0.18, 0.0, 0.18, 0.38, 0.58,
        0.76, 0.82, 0.88, 0.94, 1.00,
    ]
    for u_t in u_samples:
        th, h = _knee_top_h_th(u_t)
        au = abs(u_t)
        end_k = smoothstep((au - 0.88) / 0.12)
        r_off_k = 0.0056 * (1.0 - end_k) + 0.0042 * end_k
        pts_k.append(_shaft_point(th, h * z_pk, cfg, side=side, r_off=r_off_k))
        nrms_k.append(_shaft_normal(th, h * z_pk, cfg, side=side))
        is_pk = au < 0.04
        is_sh = abs(au - 0.76) < 0.04
        hw_k = 0.0124 if is_pk else (0.0110 if is_sh else 0.0098)
        hws_k.append(hw_k * (1.0 - end_k) + 0.0088 * end_k)
        boosts_k.append((0.0034 if is_pk else 0.0012) * (1.0 - end_k))

    pts_k, nrms_k, hws_k, boosts_k = _subdivide_polyline(
        pts_k, nrms_k, hws_k, boosts=boosts_k, max_step=0.008, closed=False
    )
    _sweep_stepped_plate(bm, pts_k, nrms_k, hws_k, mat_index=MAT_BRONZE,
                         thick_edge=0.0058, thick_groove=0.0032, thick_ridge=0.0088,
                         ridge_boosts=boosts_k, closed=False)

    # 2 bold rivets centered right ON TOP of the angular shoulder corners (Image 1!)
    # Crown surface at shoulder is r_off=0.0056 + thick_ridge=0.0088 + boost=0.0012 = 0.0156 -> seat at 0.0152!
    for sgn in (-1.0, 1.0):
        th_r, h_r = _knee_top_h_th(sgn * 0.75)
        p_r = _shaft_point(th_r, (h_r - 0.003) * z_pk, cfg, side=side, r_off=0.0152)
        n_r = _shaft_normal(th_r, (h_r - 0.003) * z_pk, cfg, side=side)
        add_rivet(bm, p_r, n_r, radius=0.0032, height=0.0024, segs=8, mat_index=MAT_BRONZE)


# ==============================================================================
# PIECE G: CIRCULAR STEPPED ANKLE MEDALLIONS (LATERAL & MEDIAL)
# ==============================================================================
def _build_ankle_medallions(bm, cfg, side=1.0):
    """
    High-Detail Sculpted Concentric Bronze Ankle Medallion (`Image 0`!):
      - Bold outer beveled rim (`MAT_BRONZE`)
      - Deep dark-bronze shadow channel (`MAT_DARK_BRONZE`)
      - Broad domed middle bronze ring (`MAT_BRONZE`)
      - Crisp inner shadow ring (`MAT_DARK_BRONZE`)
      - Prominent burnished domed central boss (`MAT_BRONZE`)
      - Seated cleanly UNDER the arched greave borders (zero frame cutting through it!)
    """
    z_m = 0.236 * cfg["z_peak"]
    r_outer = 0.0305
    segs = 28

    for th_m in (1.48, -1.48):
        center = _shaft_point(th_m, z_m, cfg, side=side, r_off=0.0056)
        nrm = _shaft_normal(th_m, z_m, cfg, side=side)
        up = Vector((0.0, 0.0, 1.0))
        tx = up.cross(nrm).normalized()
        ty = nrm.cross(tx).normalized()

        # Rich multi-tiered sculptural medallion profile matching Dream macro Image 0!
        prof = [
            (1.04, -0.0045, MAT_DARK_BRONZE),
            (1.00,  0.0056, MAT_BRONZE),      # outer raised lip
            (0.90,  0.0074, MAT_BRONZE),      # outer lip crown
            (0.84,  0.0020, MAT_DARK_BRONZE), # deep outer shadow groove
            (0.74,  0.0020, MAT_DARK_BRONZE),
            (0.68,  0.0072, MAT_BRONZE),      # broad domed middle ring
            (0.54,  0.0082, MAT_BRONZE),
            (0.48,  0.0024, MAT_DARK_BRONZE), # crisp inner shadow collar
            (0.42,  0.0024, MAT_DARK_BRONZE),
            (0.38,  0.0094, MAT_BRONZE),      # prominent central boss wall
            (0.24,  0.0128, MAT_BRONZE),      # central boss dome
            (0.10,  0.0144, MAT_BRONZE),
        ]
        rings = []
        for rf, hf, _ in prof:
            row = []
            for i in range(segs):
                a = (i / segs) * 2.0 * math.pi
                d = (tx * math.cos(a) + ty * math.sin(a)) * (r_outer * rf)
                row.append(bm.verts.new(center + d + nrm * hf))
            rings.append(row)

        apex = bm.verts.new(center + nrm * 0.0150)
        for p_idx in range(len(prof) - 1):
            m_idx = prof[p_idx + 1][2]
            for i in range(segs):
                i2 = (i + 1) % segs
                bm.faces.new((rings[p_idx][i], rings[p_idx][i2], rings[p_idx + 1][i2], rings[p_idx + 1][i])).material_index = m_idx
        for i in range(segs):
            i2 = (i + 1) % segs
            bm.faces.new((rings[-1][i], rings[-1][i2], apex)).material_index = MAT_BRONZE


# ==============================================================================
# PIECE H: INDEPENDENT REAR CALF SHELL + FACETED HEEL COUNTER (BACK & PROFILE)
# ==============================================================================
def _build_rear_greave_and_heel(bm, cfg, side=1.0):
    """
    Independent Rear Calf Shell wrapping behind the Front Shin Greave (`Image 1`!):
      - Recessed `-2.4 mm` beneath the Front Shin's sharp overlapping side frame so the
        front greave visibly overlaps & clamps over the rear shell in PROFILE!
      - Lower rear border ARCHES UP OVER the circular ankle medallion (`Image 0`!)
      - Twin broad-faceted amber calf panels (`nu=4, nv=7`) + flared T-junction spine + heel spur
    """
    z_pk = cfg["z_peak"]
    rear_shell_inset = -0.0024  # Independent mold hugging underneath the front greave overlap!

    def _rear_top_h(u_lat):
        # Crisp deep Gothic V-dip at center back (`u_lat=0`, `h=0.768`) rising cleanly under front cheek (`h=0.834`)
        return 0.768 + 0.066 * (u_lat ** 0.92)

    def _rear_bot_h(u_lat):
        # Sharp inverted-V arch (`^`) at center back (`u_lat=0`, `h=0.302`) -> drops to `0.242` at `u=0.72`
        # -> ARCHES UP OVER the circular ankle medallion (`0.296` at `u=1.00`, matching Image 0!)
        if u_lat <= 0.72:
            s = u_lat / 0.72
            return 0.302 - 0.060 * (s ** 0.95)
        else:
            s = (u_lat - 0.72) / 0.28
            return 0.242 + 0.054 * (s ** 0.78)

    # 1. Twin broad-faceted rear calf crystal panels (tucked cleanly under front greave overlap, ZERO leather poke!)
    for half_sgn in (-1.0, 1.0):
        nu, nv = 7, 8
        g_out, g_in = [], []
        for iv in range(nv):
            v_t = iv / (nv - 1)
            row_o, row_i = [], []
            for iu in range(nu):
                u_t = iu / (nu - 1)  # 0 at center-back spine, 1 tucked under front greave seam
                h0 = _rear_bot_h(u_t)
                h1 = _rear_top_h(u_t)
                h = h0 + v_t * (h1 - h0)
                # Extend slightly forward (`-0.06 rad`) under the front bronze frame so ZERO gap ever opens!
                th_side = _shin_outer_theta(h) - 0.06
                th_abs = math.pi - 0.045 - u_t * (math.pi - 0.045 - th_side)
                th = half_sgn * th_abs
                z = h * z_pk
                crown = 0.0046 * math.sin(math.pi * u_t) * math.sin(math.pi * v_t)
                p_o = _shaft_point(th, z, cfg, side=side, r_off=0.0054 + rear_shell_inset + crown)
                p_i = _shaft_point(th, z, cfg, side=side, r_off=-0.0045)
                row_o.append(bm.verts.new(p_o))
                row_i.append(bm.verts.new(p_i))
            g_out.append(row_o)
            g_in.append(row_i)

        flip_cols = (half_sgn * side > 0.0)
        if flip_cols:
            g_out = [r[::-1] for r in g_out]
            g_in = [r[::-1] for r in g_in]
        _add_solid_patch(bm, g_out, g_in, MAT_CRYSTAL, MAT_DARK_BRONZE, MAT_DARK_BRONZE)

    # 2. Chiseled Rear Central Vertical Bronze Spine — Hourglass Flare at Both 3-Way T-Junctions
    pts_rb, nrms_rb, hws_rb, boosts_rb = [], [], [], []
    for k in range(24):
        s = k / 23.0
        h = 0.296 + s * (0.774 - 0.296)
        z = h * z_pk
        pts_rb.append(_shaft_point(math.pi, z, cfg, side=side, r_off=0.0044 + rear_shell_inset))
        nrms_rb.append(_shaft_normal(math.pi, z, cfg, side=side))
        top_flare = 0.0098 * (max(0.0, (s - 0.55) / 0.45) ** 2.2)
        bot_flare = 0.0078 * (max(0.0, (0.40 - s) / 0.40) ** 2.2)
        hws_rb.append(0.0076 + top_flare + bot_flare)
        boosts_rb.append(0.0028 + 0.0012 * (top_flare + bot_flare) / 0.0098)
    _sweep_stepped_plate(bm, pts_rb, nrms_rb, hws_rb, mat_index=MAT_BRONZE,
                         thick_edge=0.0052, thick_groove=0.0032, thick_ridge=0.0092,
                         ridge_boosts=boosts_rb, closed=False, groove_mat=MAT_DARK_BRONZE)

    # 3. Independent Rear Top V-Dip Cuff Rim & Lower Rear Arch Collar (tucked cleanly under front greave!)
    for is_top in (True, False):
        pts_bf, nrms_bf, hws_bf = [], [], []
        for k in range(25):
            u = -1.0 + 2.0 * (k / 24.0)
            au = abs(u)
            h = _rear_top_h(au) if is_top else _rear_bot_h(au)
            th_side = _shin_outer_theta(h) - (0.04 if is_top else 0.0)
            th = (1.0 if u >= 0 else -1.0) * (math.pi - au * (math.pi - th_side))
            z = h * z_pk
            pts_bf.append(_shaft_point(th, z, cfg, side=side, r_off=0.0040 + rear_shell_inset))
            nrms_bf.append(_shaft_normal(th, z, cfg, side=side))
            if is_top:
                hw = 0.0148 * ((1.0 - au) ** 1.6) + 0.0084 * (1.0 - (1.0 - au) ** 1.6)
            else:
                hw = 0.0138 * ((1.0 - au) ** 1.6) + 0.0080 * (1.0 - (1.0 - au) ** 1.6)
            hws_bf.append(hw)
        pts_bf, nrms_bf, hws_bf, _ = _subdivide_polyline(pts_bf, nrms_bf, hws_bf, max_step=0.008, closed=False)
        _sweep_stepped_plate(bm, pts_bf, nrms_bf, hws_bf, mat_index=MAT_BRONZE,
                             thick_edge=0.0052, thick_groove=0.0028, thick_ridge=0.0082,
                             closed=False)

        # Rivet on the rear side of the medallion arch (`Image 0`!)
        if not is_top:
            for sgn in (-1.0, 1.0):
                h_ra = _rear_bot_h(0.72)
                th_ra = sgn * (math.pi - 0.72 * (math.pi - _shin_outer_theta(h_ra)))
                p_ra = _shaft_point(th_ra, h_ra * z_pk, cfg, side=side, r_off=0.0102)
                n_ra = _shaft_normal(th_ra, h_ra * z_pk, cfg, side=side)
                add_rivet(bm, p_ra, n_ra, radius=0.0026, height=0.0020, segs=8, mat_index=MAT_BRONZE)

    # 4. Chiseled Faceted Amber Heel Counter (inset cleanly inside its bronze frame -> ZERO orange corner poke!)
    nu_h, nv_h = 6, 4
    g_out, g_in = [], []
    ang_span = 0.44 * math.pi
    ang_span_crys = 0.415 * math.pi
    for iv in range(nv_h):
        v_t = iv / (nv_h - 1)
        row_o, row_i = [], []
        for iu in range(nu_h + 1):
            u_t = -1.0 + 2.0 * (iu / nu_h)
            ang = math.pi + u_t * ang_span_crys
            tv_top = (0.78 - 0.28 * (u_t ** 2)) - 0.035
            tv = 0.035 + v_t * max(0.05, tv_top - 0.035)
            # Sharp central vertical keel (Image 0!) + facet crown fading strictly to 0 at edges
            keel_h = 0.0042 * (1.0 - abs(u_t)) * math.sin(math.pi * v_t)
            crown = 0.0040 * (1.0 - (u_t ** 2)) * math.sin(math.pi * v_t)
            p_o = _foot_surface_point(ang, tv, cfg, side=side, r_off=0.0032 + crown + keel_h)
            p_i = _foot_surface_point(ang, tv, cfg, side=side, r_off=-0.0028)
            row_o.append(bm.verts.new(p_o))
            row_i.append(bm.verts.new(p_i))
        g_out.append(row_o)
        g_in.append(row_i)

    if side < 0:
        g_out = [r[::-1] for r in g_out]
        g_in = [r[::-1] for r in g_in]
    _add_solid_patch(bm, g_out, g_in, MAT_CRYSTAL, MAT_DARK_BRONZE, MAT_DARK_BRONZE)

    # Bold Closed Bronze Arch Frame around heel counter (seated flush into sole welt, ZERO gap!)
    pts_hc, nrms_hc, hws_hc = [], [], []
    for k in range(15):
        u_t = -1.0 + 2.0 * (k / 14.0)
        ang = math.pi + u_t * ang_span
        tv_top = 0.78 - 0.28 * (u_t ** 2)
        pts_hc.append(_foot_surface_point(ang, tv_top, cfg, side=side, r_off=0.0046))
        nrms_hc.append(_foot_surface_normal(ang, tv_top, cfg, side=side))
        hws_hc.append(0.0086 if abs(u_t) < 0.75 else 0.0066)
    for k in range(1, 14):
        u_t = 1.0 - 2.0 * (k / 14.0)
        ang = math.pi + u_t * ang_span
        pts_hc.append(_foot_surface_point(ang, 0.00, cfg, side=side, r_off=0.0046))
        nrms_hc.append(_foot_surface_normal(ang, 0.00, cfg, side=side))
        hws_hc.append(0.0070)
    pts_hc, nrms_hc, hws_hc, _ = _subdivide_polyline(pts_hc, nrms_hc, hws_hc, max_step=0.008, closed=True)
    _sweep_stepped_plate(bm, pts_hc, nrms_hc, hws_hc, mat_index=MAT_BRONZE,
                         thick_edge=0.0048, thick_groove=0.0026, thick_ridge=0.0072,
                         closed=True)

    # 5. Sculpted Gothic Bronze Heel-Base Spur/Cusp Plate (`Image 0`!)
    # Rises cleanly from the heel welt (`tv = 0.00`) to a sharp roof-creased point (`tv = 0.45`) at `ang = pi`,
    # sweeping concavely down to both sides (`ang = pi ± 0.34π`) with bright outer bevel & darker inner fill!
    spur_prof = [
        (0.00, 0.34 * math.pi, 0.0010),
        (0.08, 0.28 * math.pi, 0.0016),
        (0.18, 0.19 * math.pi, 0.0022),
        (0.28, 0.13 * math.pi, 0.0026),
        (0.38, 0.08 * math.pi, 0.0024),
        (0.46, 0.004,          0.0014),  # sharp cusp apex!
    ]
    spur_cols = [
        (-1.02, -0.0035, MAT_DARK_BRONZE),
        (-0.94,  0.0056, MAT_BRONZE),      # bright raised outer bevel lip
        (-0.80,  0.0068, MAT_BRONZE),
        (-0.68,  0.0048, MAT_DARK_BRONZE), # recessed darker bronze fill
        ( 0.00,  0.0098, MAT_BRONZE),      # sharp bright central vertical ridge (^)
        ( 0.68,  0.0048, MAT_DARK_BRONZE),
        ( 0.80,  0.0068, MAT_BRONZE),
        ( 0.94,  0.0056, MAT_BRONZE),
        ( 1.02, -0.0035, MAT_DARK_BRONZE),
    ]
    s_rows = []
    for tv_s, ang_hw, r_ex in spur_prof:
        row = []
        for uf, hf, _ in spur_cols:
            ang = math.pi + uf * ang_hw
            h_eff = hf + (r_ex if abs(uf) < 0.85 else 0.0)
            p = _foot_surface_point(ang, tv_s, cfg, side=side, r_off=0.0052 + h_eff)
            row.append(bm.verts.new(p))
        s_rows.append(row)

    nsr = len(s_rows)
    nsc = len(spur_cols)
    for r in range(nsr - 1):
        for c in range(nsc - 1):
            q = (s_rows[r][c], s_rows[r][c + 1], s_rows[r + 1][c + 1], s_rows[r + 1][c])
            if side < 0:
                q = q[::-1]
            # Bright bronze on outer bevel lips & center ridge, darker patinated bronze in the recessed fill!
            m = MAT_DARK_BRONZE if c in (0, 2, 3, 4, 5, 7) and c not in (1, 6) else MAT_BRONZE
            if c in (3, 4):
                m = MAT_BRONZE  # crisp central bevel ridge
            elif c in (2, 5):
                m = MAT_DARK_BRONZE  # darker patinated fill
            elif c in (1, 6):
                m = MAT_BRONZE  # bright raised outer border lip
            else:
                m = MAT_DARK_BRONZE
            bm.faces.new(q).material_index = m
    bm.faces.new(s_rows[0][::-1] if side > 0 else s_rows[0]).material_index = MAT_DARK_BRONZE
    bm.faces.new(s_rows[-1] if side > 0 else s_rows[-1][::-1]).material_index = MAT_BRONZE


# ==============================================================================
# MASTER BOOT ASSEMBLY
# ==============================================================================
def _build_one_boot(bm, cfg, side=1.0):
    _build_leather_chassis(bm, cfg, side=side)
    _build_sole_and_heel(bm, cfg, side=side)
    _build_toe_cap(bm, cfg, side=side)
    _build_sabaton_lames(bm, cfg, side=side)
    _build_shin_greave(bm, cfg, side=side)
    _build_kneecap(bm, cfg, side=side)
    _build_ankle_medallions(bm, cfg, side=side)
    _build_rear_greave_and_heel(bm, cfg, side=side)


def build_amber_boots(rig_id="girl", offset_x=0.0, collection=None, bake_mode=False):
    cfg = RIG_BOOT_CFG[rig_id]
    col = collection or bpy.context.scene.collection
    mats = get_amber_armor_materials(bake_mode=bake_mode)
    mat_list = [
        mats["amber_crystal"],
        mats["bronze"],
        mats["dark_bronze"],
        mats["leather"],
        mats["gambeson"],
    ]

    obj_name = f"AmberBoots_{rig_id.capitalize()}"
    old = bpy.data.objects.get(obj_name)
    if old:
        bpy.data.objects.remove(old, do_unlink=True)

    bm = bmesh.new()
    _build_one_boot(bm, cfg, side=-1.0)
    _build_one_boot(bm, cfg, side=+1.0)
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

    # Smooth bronze & leather cleanly at 38 deg, then force FLAT shading ONLY on MAT_CRYSTAL (AmberHelmet v23 rule!)
    set_smooth(obj, angle_deg=38.0)
    for poly in obj.data.polygons:
        if poly.material_index == MAT_CRYSTAL:
            poly.use_smooth = False
    obj.data.update()

    obj.location.x = offset_x

    vg = obj.vertex_groups.new(name="CRYSTAL_GLOW")
    if crystal_verts:
        vg.add(sorted(crystal_verts), 1.0, "REPLACE")

    return obj
