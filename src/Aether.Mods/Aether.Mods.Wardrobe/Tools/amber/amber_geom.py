"""
Shared Geometry Helpers & Rig Anatomical Constants for Amber Armor Set
=======================================================================
Exact GirlPlayer / ManPlayer rig measurements derived from `GirlPlayer_rig.json`
and `ManPlayer_rig.json`, plus reusable beveled forged-bronze rib, rivet,
medallion, piecewise cubic Bezier, and multi-material mesh assembly helpers.
"""
import math
import bpy
import bmesh
from mathutils import Vector

RIG_DIR = "/home/ultimaibrahim/.gemini/antigravity/brain/03d840b8-b0d5-4720-88c8-d33e7d64d600/scratch/game_models"

RIG_HEAD_CFG = {
    "girl": {
        "rig_file": "GirlPlayer_rig.json",
        "head_mesh": "Superhero_Female",
        "cx": 0.0,
        "cy": 0.004,
        "z_brow": 1.676,
        "z_top": 1.798,
        "rx": 0.106,
        "ry_front": 0.114,
        "ry_back": 0.122,
        "z_eye": 1.648,
        "z_chin": 1.545,
        "face_scale": 1.00,
        "horn_scale": 0.96,
    },
    "man": {
        "rig_file": "ManPlayer_rig.json",
        "head_mesh": "SuperHero_Male",
        "cx": 0.0,
        "cy": 0.002,
        "z_brow": 1.718,
        "z_top": 1.842,
        "rx": 0.109,
        "ry_front": 0.117,
        "ry_back": 0.122,
        "z_eye": 1.688,
        "z_chin": 1.584,
        "face_scale": 1.03,
        "horn_scale": 1.02,
    },
}

RIG_BOOT_CFG = {
    "girl": {
        "cx_foot": 0.130,
        "cx_calf": 0.118,
        "rx_foot": 0.054,
        "rx_ankle": 0.052,
        "rx_calf": 0.072,
        "cy_ankle": 0.068,
        "cy_calf": 0.044,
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

RIG_PANTS_CFG = {
    "girl": {
        "z_bot": 0.425,
        "z_knee": 0.568,
        "z_split": 0.916,
        "z_waist": 1.146,
        "cx_thigh": 0.096,
        "rx_thigh": 0.083,
        "ry_thigh": 0.089,
        "cy_thigh": 0.030,
        "rx_pelvis": 0.178,
        "ry_pelvis_f": 0.092,
        "ry_pelvis_b": 0.114,
        "cy_pelvis": 0.025,
        "cy_waist": -0.012,
        "rx_waist": 0.122,
        "ry_waist_f": 0.097,
        "ry_waist_b": 0.098,
    },
    "man": {
        "z_bot": 0.430,
        "z_knee": 0.576,
        "z_split": 0.934,
        "z_waist": 1.166,
        "cx_thigh": 0.092,
        "rx_thigh": 0.084,
        "ry_thigh": 0.091,
        "cy_thigh": 0.030,
        "rx_pelvis": 0.174,
        "ry_pelvis_f": 0.091,
        "ry_pelvis_b": 0.124,
        "cy_pelvis": 0.025,
        "cy_waist": -0.002,
        "rx_waist": 0.148,
        "ry_waist_f": 0.100,
        "ry_waist_b": 0.104,
    },
}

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


def get_amber_boot_cuff_bounds(rig_id="girl"):
    c = RIG_BOOT_CFG[rig_id]
    return {
        "cx": c["cx_calf"],
        "cy": c["cy_calf"],
        "rx_inner": c["rx_calf"] - 0.007,
        "ry_inner": c["ry_calf"] - 0.007,
        "z_top": c["z_top"],
    }


def smoothstep(t: float) -> float:
    x = max(0.0, min(1.0, t))
    return x * x * (3.0 - 2.0 * x)


def ss(edge0: float, edge1: float, x: float) -> float:
    return smoothstep((x - edge0) / (edge1 - edge0)) if abs(edge1 - edge0) > 1e-9 else 0.0


def sample_cubic_bezier(p0, p1, p2, p3, n_samples=14):
    pts = []
    for i in range(n_samples):
        t = i / (n_samples - 1) if n_samples > 1 else 0.0
        u = 1.0 - t
        b0 = u * u * u
        b1 = 3.0 * u * u * t
        b2 = 3.0 * u * t * t
        b3 = t * t * t
        pts.append((
            b0 * p0[0] + b1 * p1[0] + b2 * p2[0] + b3 * p3[0],
            b0 * p0[1] + b1 * p1[1] + b2 * p2[1] + b3 * p3[1],
        ))
    return pts


def sample_piecewise_bezier(segments, samples_per_seg=12):
    out = []
    for idx, seg in enumerate(segments):
        pts = sample_cubic_bezier(*seg, n_samples=samples_per_seg)
        if idx > 0 and pts:
            pts = pts[1:]
        out.extend(pts)
    return out


def set_smooth(obj, angle_deg=38.0):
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


def make_obj(name, bm, mats, col, angle_deg=38.0):
    mesh = bpy.data.meshes.new(name)
    bm.normal_update()
    bm.to_mesh(mesh)
    bm.free()
    obj = bpy.data.objects.new(name, mesh)
    col.objects.link(obj)
    if isinstance(mats, (list, tuple)):
        for m in mats:
            obj.data.materials.append(m)
    else:
        obj.data.materials.append(mats)
    set_smooth(obj, angle_deg)
    return obj


def append_bmesh(dst_bm, src_bm, mat_index=0):
    """Merge `src_bm` into `dst_bm` assigning `mat_index` to all copied faces."""
    vmap = {}
    for v in src_bm.verts:
        vmap[v] = dst_bm.verts.new(v.co)
    for f in src_bm.faces:
        try:
            nf = dst_bm.faces.new([vmap[v] for v in f.verts])
            nf.material_index = mat_index
        except ValueError:
            pass


def add_forged_rib(bm, pts, normals, width=0.011, thick=0.0052, peak_ratio=1.22,
                   taper_start=0.0, taper_end=0.0, closed=False, mat_index=0):
    """
    Sweep a crisp chamfered/forged 3D rib profile along `pts` with optional cyclic
    closure (`closed=True`) and smooth end tapers (`taper_start` / `taper_end` in [0..0.5]).
    """
    if closed and len(pts) > 2 and (pts[0] - pts[-1]).length < 1e-4:
        pts = pts[:-1]
        normals = normals[:-1]
    n = len(pts)
    if n < 2:
        return
    prof = [
        (-1.00, -0.22),
        (-0.88,  0.40),
        (-0.32,  0.96),
        ( 0.00,  peak_ratio),
        ( 0.32,  0.96),
        ( 0.88,  0.40),
        ( 1.00, -0.22),
    ]
    rings = []
    for i in range(n):
        u = (i / n) if closed else (i / (n - 1))
        p = pts[i]
        nrm = normals[i].normalized()
        if closed:
            tang = pts[(i + 1) % n] - pts[(i - 1) % n]
        else:
            tang = pts[min(n - 1, i + 1)] - pts[max(0, i - 1)]
        tang = Vector((0.0, 0.0, 1.0)) if tang.length < 1e-6 else tang.normalized()
        sax = tang.cross(nrm)
        sax = Vector((1.0, 0.0, 0.0)) if sax.length < 1e-6 else sax.normalized()

        rw = 0.5 * width
        rh = thick
        sink = 0.0
        if not closed:
            if taper_start > 1e-4 and u < taper_start:
                k = smoothstep(u / taper_start)
                rw *= (0.42 + 0.58 * k)
                rh *= (0.20 + 0.80 * k)
                sink = -0.0014 * (1.0 - k)
            if taper_end > 1e-4 and (1.0 - u) < taper_end:
                k = smoothstep((1.0 - u) / taper_end)
                rw *= (0.42 + 0.58 * k)
                rh *= (0.20 + 0.80 * k)
                sink = min(sink, -0.0014 * (1.0 - k))

        ring = [bm.verts.new(p + sax * (wf * rw) + nrm * (hf * rh + sink)) for wf, hf in prof]
        rings.append(ring)

    np_p = len(prof)
    segs = n if closed else (n - 1)
    for i in range(segs):
        i2 = (i + 1) % n
        for k in range(np_p):
            k2 = (k + 1) % np_p
            f = bm.faces.new((rings[i][k], rings[i][k2], rings[i2][k2], rings[i2][k]))
            f.material_index = mat_index
    if not closed:
        f0 = bm.faces.new(rings[0][::-1])
        f0.material_index = mat_index
        f1 = bm.faces.new(rings[-1])
        f1.material_index = mat_index


def add_rivet(bm, pos, nrm, radius=0.0038, height=0.0024, segs=8, mat_index=0):
    """Low-budget 8-sided domed bronze rivet seated flush on surface."""
    nrm = nrm.normalized()
    up = Vector((0.0, 0.0, 1.0)) if abs(nrm.z) < 0.9 else Vector((1.0, 0.0, 0.0))
    tx = nrm.cross(up).normalized()
    ty = nrm.cross(tx).normalized()
    base = []
    mid = []
    for i in range(segs):
        a = (i / segs) * 2.0 * math.pi
        ca, sa = math.cos(a), math.sin(a)
        rad_dir = tx * ca + ty * sa
        base.append(bm.verts.new(pos - nrm * 0.0008 + rad_dir * radius))
        mid.append(bm.verts.new(pos + nrm * (height * 0.68) + rad_dir * (radius * 0.72)))
    apex = bm.verts.new(pos + nrm * height)
    for i in range(segs):
        i2 = (i + 1) % segs
        f1 = bm.faces.new((base[i], base[i2], mid[i2], mid[i]))
        f1.material_index = mat_index
        f2 = bm.faces.new((mid[i], mid[i2], apex))
        f2.material_index = mat_index


def add_faceted_crystal_gem(bm, pos, nrm, rx, ry, height, sides=6, mat_crystal=0, mat_bezel=1):
    """
    Build a bezel-framed faceted amber crystal gem (hexagonal chest core, diamond shin/knee boss).
    """
    nrm = nrm.normalized()
    ref = Vector((0.0, 0.0, 1.0)) if abs(nrm.z) < 0.92 else Vector((0.0, 1.0, 0.0))
    tx = ref.cross(nrm).normalized()
    ty = nrm.cross(tx).normalized()

    # Bezel rim (8 or 6 sides)
    bz_out_b, bz_out_t, bz_in_t = [], [], []
    gem_base, gem_crown = [], []
    for i in range(sides):
        a = (i / sides) * 2.0 * math.pi + (math.pi / sides if sides == 4 else 0.0)
        ca, sa = math.cos(a), math.sin(a)
        d = tx * (ca * rx) + ty * (sa * ry)
        bz_out_b.append(bm.verts.new(pos - nrm * 0.0020 + d * 1.24))
        bz_out_t.append(bm.verts.new(pos + nrm * (height * 0.48) + d * 1.18))
        bz_in_t.append(bm.verts.new(pos + nrm * (height * 0.56) + d * 0.96))
        gem_base.append(bm.verts.new(pos + nrm * (height * 0.35) + d * 1.00))
        gem_crown.append(bm.verts.new(pos + nrm * (height * 0.92) + d * 0.60))
    gem_apex = bm.verts.new(pos + nrm * (height * 1.12))

    for i in range(sides):
        i2 = (i + 1) % sides
        for quad in (
            (bz_out_b[i], bz_out_b[i2], bz_out_t[i2], bz_out_t[i]),
            (bz_out_t[i], bz_out_t[i2], bz_in_t[i2], bz_in_t[i]),
        ):
            f = bm.faces.new(quad)
            f.material_index = mat_bezel
        f_g1 = bm.faces.new((gem_base[i], gem_base[i2], gem_crown[i2], gem_crown[i]))
        f_g1.material_index = mat_crystal
        f_g2 = bm.faces.new((gem_crown[i], gem_crown[i2], gem_apex))
        f_g2.material_index = mat_crystal


# ==============================================================================
# GLOBAL AMBER PLATE ENGINE (SINGLE SOURCE OF TRUTH — ZERO PROTRUSION / ZERO GAPS)
# ==============================================================================
def subdivide_polyline(pts, nrms, hws, boosts=None, max_step=0.008, closed=False):
    n = len(pts)
    if boosts is None:
        boosts = [0.0] * n
    out_p, out_n, out_w, out_b = [], [], [], []
    seg_count = n if closed else (n - 1)
    for i in range(seg_count):
        i2 = (i + 1) % n
        p0, p1 = pts[i], pts[i2]
        n0, n1 = nrms[i], nrms[i2]
        w0, w1 = hws[i], hws[i2]
        b0, b1 = boosts[i], boosts[i2]
        dist = (p1 - p0).length
        steps = max(1, int(math.ceil(dist / max_step)))
        for s in range(steps):
            t = s / steps
            out_p.append(p0.lerp(p1, t))
            nm = n0.lerp(n1, t)
            out_n.append(nm.normalized() if nm.length > 1e-6 else n0)
            out_w.append(w0 + (w1 - w0) * t)
            out_b.append(b0 + (b1 - b0) * t)
    if not closed:
        out_p.append(pts[-1])
        out_n.append(nrms[-1])
        out_w.append(hws[-1])
        out_b.append(boosts[-1])
    return out_p, out_n, out_w, out_b


def sweep_stepped_plate(bm, pts, nrms, half_widths, mat_index=1,
                        thick_edge=0.0046, thick_groove=0.0022, thick_ridge=0.0070,
                        closed=False, ridge_boosts=None,
                        groove_mat=2, skirt_depth=-0.0035):
    """
    Universal two-tone forged antique bronze molding shared by ALL Amber armor pieces:
      - Bright raised outer bevel lips & center crest (`mat_index`)
      - Contrasting blackened obsidian-iron recessed channel (`groove_mat`)
      - Embedded lower skirt (`skirt_depth`) so moldings NEVER float.
    """
    n = len(pts)
    if n < 2:
        return
    if ridge_boosts is None:
        ridge_boosts = [0.0] * n

    base_prof = [
        (-1.02, -1.0),
        (-1.00,  0.0),
        (-0.96,  0.90),
        (-0.78,  1.05),
        (-0.68,  0.42),
        (-0.24,  0.42),
        (-0.14,  1.02),
        ( 0.00,  1.28),
        ( 0.14,  1.02),
        ( 0.24,  0.42),
        ( 0.68,  0.42),
        ( 0.78,  1.05),
        ( 0.96,  0.90),
        ( 1.00,  0.0),
        ( 1.02, -1.0),
    ]
    seg_mats = [
        groove_mat,
        mat_index,
        mat_index,
        mat_index,
        groove_mat,
        groove_mat,
        mat_index,
        mat_index,
        groove_mat,
        groove_mat,
        mat_index,
        mat_index,
        mat_index,
        groove_mat,
        groove_mat,
    ]

    rings = []
    for i in range(n):
        p = pts[i]
        nrm = nrms[i].normalized()
        if closed:
            t_in = pts[i] - pts[(i - 1) % n]
            t_out = pts[(i + 1) % n] - pts[i]
        else:
            t_in = (pts[i] - pts[i - 1]) if i > 0 else (pts[1] - pts[0])
            t_out = (pts[i + 1] - pts[i]) if i < n - 1 else (pts[-1] - pts[-2])
        t_in = t_in.normalized() if t_in.length > 1e-6 else Vector((0, 0, 1))
        t_out = t_out.normalized() if t_out.length > 1e-6 else Vector((0, 0, 1))
        t_in = (t_in - nrm * t_in.dot(nrm))
        t_out = (t_out - nrm * t_out.dot(nrm))
        t_in = t_in.normalized() if t_in.length > 1e-6 else Vector((0, 0, 1))
        t_out = t_out.normalized() if t_out.length > 1e-6 else Vector((0, 0, 1))

        s_in = nrm.cross(t_in)
        s_out = nrm.cross(t_out)
        s_in = s_in.normalized() if s_in.length > 1e-6 else Vector((1, 0, 0))
        s_out = s_out.normalized() if s_out.length > 1e-6 else Vector((1, 0, 0))
        sax = s_in + s_out
        if sax.length < 1e-5:
            sax = s_in
            miter_scale = 1.0
        else:
            sax.normalize()
            cos_h = max(0.45, sax.dot(s_in))
            miter_scale = min(1.85, 1.0 / cos_h)

        hw = half_widths[i] * miter_scale
        r_boost = ridge_boosts[i]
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


def add_solid_patch(bm, grid_out, grid_in, mat_front, mat_back=2, mat_side=2):
    nr = len(grid_out)
    nc = len(grid_out[0])
    for r in range(nr - 1):
        for c in range(nc - 1):
            bm.faces.new((grid_out[r][c], grid_out[r][c + 1], grid_out[r + 1][c + 1], grid_out[r + 1][c])).material_index = mat_front
            bm.faces.new((grid_in[r][c], grid_in[r + 1][c], grid_in[r + 1][c + 1], grid_in[r][c + 1])).material_index = mat_back
    for c in range(nc - 1):
        bm.faces.new((grid_out[0][c], grid_in[0][c], grid_in[0][c + 1], grid_out[0][c + 1])).material_index = mat_side
        bm.faces.new((grid_out[-1][c + 1], grid_in[-1][c + 1], grid_in[-1][c], grid_out[-1][c])).material_index = mat_side
    for r in range(nr - 1):
        bm.faces.new((grid_out[r + 1][0], grid_in[r + 1][0], grid_in[r][0], grid_out[r][0])).material_index = mat_side
        bm.faces.new((grid_out[r][-1], grid_in[r][-1], grid_in[r + 1][-1], grid_out[r + 1][-1])).material_index = mat_side


def add_buckle(bm, center, nrm, tang_along, width=0.018, height=0.022, thick=0.0045,
               mat_index=1, mat_dark=2):
    """Add a crisp forged bronze rectangular strap buckle seated on leather."""
    n = nrm.normalized()
    t = (tang_along - n * tang_along.dot(n)).normalized()
    b = n.cross(t).normalized()
    hw, hh = width * 0.5, height * 0.5
    bar = 0.0032
    bars = [
        (center - t * hw, center + t * hw, b * hh),
        (center - t * hw, center + t * hw, -b * hh),
        (center - b * hh, center + b * hh, -t * hw),
        (center - b * hh, center + b * hh,  t * hw),
        (center - b * hh, center + b * hh, Vector((0, 0, 0))),
    ]
    for p0, p1, off in bars:
        a = p0 + off
        c = p1 + off
        d = (c - a)
        if d.length < 1e-5:
            continue
        dt = d.normalized()
        db = n.cross(dt).normalized()
        r = bar * 0.55
        vs = [
            bm.verts.new(a - db * r - n * 0.001),
            bm.verts.new(a + db * r - n * 0.001),
            bm.verts.new(a + db * r + n * thick),
            bm.verts.new(a - db * r + n * thick),
            bm.verts.new(c - db * r - n * 0.001),
            bm.verts.new(c + db * r - n * 0.001),
            bm.verts.new(c + db * r + n * thick),
            bm.verts.new(c - db * r + n * thick),
        ]
        bm.faces.new((vs[0], vs[1], vs[5], vs[4])).material_index = mat_dark
        bm.faces.new((vs[2], vs[3], vs[7], vs[6])).material_index = mat_index
        bm.faces.new((vs[1], vs[2], vs[6], vs[5])).material_index = mat_index
        bm.faces.new((vs[3], vs[0], vs[4], vs[7])).material_index = mat_index
        bm.faces.new((vs[0], vs[3], vs[2], vs[1])).material_index = mat_index
        bm.faces.new((vs[4], vs[5], vs[6], vs[7])).material_index = mat_index


def add_framed_amber_plate(bm, poly_uv, eval_pt, eval_nrm, r_base_fn,
                           crown=0.010, frame_hw=0.0068,
                           thick_edge=0.0046, thick_groove=0.0022, thick_ridge=0.0072,
                           back_depth=0.0048, rings_frac=(0.95, 0.66, 0.32),
                           subdiv_per_edge=3, flip_winding=False,
                           mat_crystal=0, mat_bronze=1, mat_dark=2):
    """
    UNIVERSAL AMBER PLATE RULE (Zero protrusion, zero gaps, zero spaghetti!):
      Builds BOTH the closed stepped double-gold frame AND the faceted amber crystal
      from the EXACT SAME 2D polygon `poly_uv = [(u0, v0), (u1, v1), ...]`:
        1. Outer gold frame sweeps directly along the subdivided `poly_uv` at `r_base + 0.0020`.
        2. Amber crystal is generated as concentric scaled rings of `poly_uv` (`0.95 -> 0.66 -> 0.32 -> center`),
           with outer rim seated at `r_base + 0.0010` (strictly INSIDE & BELOW the inner gold bezel lip!)
           rising smoothly to `r_base + 0.0010 + crown` at the center apex.
        3. Solid dark-iron backing plate closes the underside at `r_base - back_depth`.
      Result: Mathematically IMPOSSIBLE for the amber gem to ever poke outside corners
      or leave empty gaps against the gold frame on ANY piece (belt, groin, tassets,
      faulds, kneecaps, chestplate, pauldrons, helmet, boots)!
    """
    if not callable(r_base_fn):
        _rb_val = float(r_base_fn)
        r_base_fn = lambda u, v: _rb_val

    # 1. Subdivide polygon edges in (u, v) so crystal & frame share the EXACT same curve topology
    n_orig = len(poly_uv)
    sub_uv = []
    for i in range(n_orig):
        u0, v0 = poly_uv[i]
        u1, v1 = poly_uv[(i + 1) % n_orig]
        steps = max(1, subdiv_per_edge)
        for s in range(steps):
            t = s / steps
            sub_uv.append((u0 + (u1 - u0) * t, v0 + (v1 - v0) * t))

    m = len(sub_uv)
    uc = sum(u for u, _ in poly_uv) / n_orig
    vc = sum(v for _, v in poly_uv) / n_orig

    # 2. Concentric faceted crystal rings + center apex (strictly inside 0.95 * poly_uv!)
    c_rings = []
    for s in rings_frac:
        # Rim (s=0.95) sits cleanly below the frame's inner gold lip; inner rings rise to faceted crown!
        h_frac = max(0.0, 1.0 - (s / rings_frac[0]) ** 1.35)
        ring = []
        for u, v in sub_uv:
            ui = uc + (u - uc) * s
            vi = vc + (v - vc) * s
            rb = r_base_fn(ui, vi)
            ring.append(bm.verts.new(eval_pt(ui, vi, rb + 0.0012 + crown * h_frac)))
        c_rings.append(ring)

    rb_c = r_base_fn(uc, vc)
    v_apex = bm.verts.new(eval_pt(uc, vc, rb_c + 0.0012 + crown * 1.06))

    # Connect concentric crystal rings
    for ri in range(len(c_rings) - 1):
        r0, r1 = c_rings[ri], c_rings[ri + 1]
        for i in range(m):
            i2 = (i + 1) % m
            q = (r0[i], r0[i2], r1[i2], r1[i])
            if flip_winding:
                q = q[::-1]
            bm.faces.new(q).material_index = mat_crystal
    # Connect innermost ring to apex
    r_in = c_rings[-1]
    for i in range(m):
        i2 = (i + 1) % m
        tri = (r_in[i], r_in[i2], v_apex)
        if flip_winding:
            tri = tri[::-1]
        bm.faces.new(tri).material_index = mat_crystal

    # 3. Solid dark-iron backing plate (`r_base - back_depth`) so undersides never look hollow
    b_ring = []
    for u, v in sub_uv:
        ui = uc + (u - uc) * rings_frac[0]
        vi = vc + (v - vc) * rings_frac[0]
        rb = r_base_fn(ui, vi)
        b_ring.append(bm.verts.new(eval_pt(ui, vi, rb - back_depth)))
    v_back_c = bm.verts.new(eval_pt(uc, vc, rb_c - back_depth))
    for i in range(m):
        i2 = (i + 1) % m
        tri = (b_ring[i2], b_ring[i], v_back_c)
        if flip_winding:
            tri = tri[::-1]
        bm.faces.new(tri).material_index = mat_dark
        # Side skirt bridging outer crystal rim to backing rim
        sq = (c_rings[0][i2], c_rings[0][i], b_ring[i], b_ring[i2])
        if flip_winding:
            sq = sq[::-1]
        bm.faces.new(sq).material_index = mat_dark

    # 4. Closed two-tone forged bronze perimeter frame directly along `sub_uv`
    pts_f, nrms_f, hws_f = [], [], []
    for u, v in sub_uv:
        rb = r_base_fn(u, v)
        pts_f.append(eval_pt(u, v, rb + 0.0020))
        nrms_f.append(eval_nrm(u, v))
        hws_f.append(frame_hw(u, v) if callable(frame_hw) else frame_hw)
    sweep_stepped_plate(
        bm, pts_f, nrms_f, hws_f,
        mat_index=mat_bronze,
        thick_edge=thick_edge, thick_groove=thick_groove, thick_ridge=thick_ridge,
        closed=True, groove_mat=mat_dark, skirt_depth=-back_depth,
    )
