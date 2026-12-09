"""
Warrior Helmet (Skeletone_Helmet) — Procedural AAA Builder for Blender 4.5+
===========================================================================
Matches Dream-Loop turnaround `dream_warrior_helmet_target_1796317090188.jpg`:
  - Brushed steel skullcap dome fitted to real GirlPlayer / ManPlayer head mesh
  - Raised central longitudinal crest strip (front diamond -> crown -> rear band)
  - 360-degree raised brow band with subtle inverted-V dip over the nose bridge
  - Beveled central diamond emblem on forehead
  - Sculpted skull-mask faceplate (angled almond eye cutouts, raised cheek/brow
    ridge, anatomical nose guard, open mouth arch, twin pointed cheek fangs)
  - Twin curved steel horns with beveled socket collars (lyre/U silhouette)
  - Clean Z-up native geometry, manifold thickness, auto-smooth normals, AO shader

Can be imported directly inside live BlenderMCP (`127.0.0.1:9876`) for ~1-2s
interactive rebuilds, or invoked during final AWP2 bake.
"""
import bpy
import bmesh
import math
import json
import os
from mathutils import Vector, Matrix, Euler
from mathutils.bvhtree import BVHTree

RIG_DIR = "/home/ultimaibrahim/.gemini/antigravity/brain/03d840b8-b0d5-4720-88c8-d33e7d64d600/scratch/game_models"

# Head fit parameters derived from GirlPlayer (Superhero_Female) & ManPlayer (SuperHero_Male)
RIG_HEAD_CFG = {
    "girl": {
        "rig_file": "GirlPlayer_rig.json",
        "head_mesh": "Superhero_Female",
        "cx": 0.0,
        "cy": 0.004,          # slight back bias to center over cranium
        "z_brow": 1.676,      # bottom edge of brow band / top of eye sockets
        "z_top": 1.798,       # outer crown top (head top is 1.767)
        "rx": 0.106,          # dome X half-width (head max X is 0.089)
        "ry_front": 0.114,    # dome front radius (-Y)
        "ry_back": 0.122,     # dome back radius (+Y, covers occiput)
        "z_eye": 1.648,       # vertical center of eye cutouts
        "z_nose_tip": 1.608,  # tip of nose guard
        "z_fang_tip": 1.540,  # bottom tip of cheek fangs
        "face_scale": 1.00,
        "horn_scale": 0.96,
    },
    "man": {
        "rig_file": "ManPlayer_rig.json",
        "head_mesh": "SuperHero_Male",
        "cx": 0.0,
        "cy": 0.002,
        "z_brow": 1.718,      # head top is 1.810, eyes ~1.688
        "z_top": 1.842,
        "rx": 0.109,          # head max X is 0.091
        "ry_front": 0.117,
        "ry_back": 0.122,
        "z_eye": 1.688,
        "z_nose_tip": 1.648,
        "z_fang_tip": 1.578,
        "face_scale": 1.03,
        "horn_scale": 1.02,
    },
}


# ---------------------------------------------------------------------------
# Material: Brushed Forged Steel + Contact AO (looks great in EEVEE & Cycles)
# ---------------------------------------------------------------------------
def get_or_create_warrior_steel_mat(name="Warrior_BrushedSteel", dark=False):
    if name in bpy.data.materials:
        mat = bpy.data.materials[name]
    else:
        mat = bpy.data.materials.new(name)
    mat.use_nodes = True
    nt = mat.node_tree
    nt.nodes.clear()

    out = nt.nodes.new("ShaderNodeOutputMaterial")
    out.location = (650, 0)

    bsdf = nt.nodes.new("ShaderNodeBsdfPrincipled")
    bsdf.location = (350, 0)
    nt.links.new(bsdf.outputs["BSDF"], out.inputs["Surface"])

    # Texture coordinates (Object space for seamless procedural brushed grain)
    tex_coord = nt.nodes.new("ShaderNodeTexCoord")
    tex_coord.location = (-850, 0)

    # Stretched noise for brushed metal streaks
    mapping = nt.nodes.new("ShaderNodeMapping")
    mapping.location = (-650, 120)
    mapping.inputs["Scale"].default_value = (18.0, 18.0, 65.0)
    nt.links.new(tex_coord.outputs["Object"], mapping.inputs["Vector"])

    noise_brush = nt.nodes.new("ShaderNodeTexNoise")
    noise_brush.location = (-430, 150)
    noise_brush.inputs["Scale"].default_value = 4.5
    noise_brush.inputs["Detail"].default_value = 8.0
    noise_brush.inputs["Roughness"].default_value = 0.65
    nt.links.new(mapping.outputs["Vector"], noise_brush.inputs["Vector"])

    # Macro wear / smudge variation
    noise_macro = nt.nodes.new("ShaderNodeTexNoise")
    noise_macro.location = (-430, -100)
    noise_macro.inputs["Scale"].default_value = 9.0
    noise_macro.inputs["Detail"].default_value = 5.0
    noise_macro.inputs["Roughness"].default_value = 0.55
    nt.links.new(tex_coord.outputs["Object"], noise_macro.inputs["Vector"])

    # Color ramp for brushed steel albedo
    ramp = nt.nodes.new("ShaderNodeValToRGB")
    ramp.location = (-180, 160)
    if dark:
        ramp.color_ramp.elements[0].color = (0.14, 0.15, 0.17, 1.0)
        ramp.color_ramp.elements[1].color = (0.28, 0.30, 0.33, 1.0)
    else:
        ramp.color_ramp.elements[0].color = (0.34, 0.36, 0.39, 1.0)
        ramp.color_ramp.elements[1].color = (0.64, 0.66, 0.70, 1.0)
    nt.links.new(noise_brush.outputs["Fac"], ramp.inputs["Fac"])

    # Ambient Occlusion node to darken crevices (sockets, brow seam, eye rims)
    ao = nt.nodes.new("ShaderNodeAmbientOcclusion")
    ao.location = (-180, -80)
    ao.samples = 8
    ao.inputs["Distance"].default_value = 0.035

    ao_gamma = nt.nodes.new("ShaderNodeGamma")
    ao_gamma.location = (0, -80)
    ao_gamma.inputs["Gamma"].default_value = 1.8
    nt.links.new(ao.outputs["AO"], ao_gamma.inputs["Color"])

    mix_ao = nt.nodes.new("ShaderNodeMix")
    mix_ao.data_type = "RGBA"
    mix_ao.blend_type = "MULTIPLY"
    mix_ao.location = (130, 120)
    mix_ao.inputs["Factor"].default_value = 0.72
    nt.links.new(ramp.outputs["Color"], mix_ao.inputs["A"])
    nt.links.new(ao_gamma.outputs["Color"], mix_ao.inputs["B"])
    nt.links.new(mix_ao.outputs["Result"], bsdf.inputs["Base Color"])

    # Roughness variation (crisp brushed metal highlights)
    rough_map = nt.nodes.new("ShaderNodeMapRange")
    rough_map.location = (80, -140)
    rough_map.inputs["From Min"].default_value = 0.25
    rough_map.inputs["From Max"].default_value = 0.75
    rough_map.inputs["To Min"].default_value = 0.24 if not dark else 0.35
    rough_map.inputs["To Max"].default_value = 0.44 if not dark else 0.55
    nt.links.new(noise_macro.outputs["Fac"], rough_map.inputs["Value"])
    nt.links.new(rough_map.outputs["Result"], bsdf.inputs["Roughness"])

    # Metallic (0.72 in live viewport for authentic steel look; clamped to <=0.28 on game bake)
    bsdf.inputs["Metallic"].default_value = 0.72 if not dark else 0.55

    # Subtle bump from brushed streaks
    bump = nt.nodes.new("ShaderNodeBump")
    bump.location = (130, -320)
    bump.inputs["Strength"].default_value = 0.06
    bump.inputs["Distance"].default_value = 0.002
    nt.links.new(noise_brush.outputs["Fac"], bump.inputs["Height"])
    nt.links.new(bump.outputs["Normal"], bsdf.inputs["Normal"])

    return mat


# ---------------------------------------------------------------------------
# Geometry helpers
# ---------------------------------------------------------------------------
def _dome_point(theta, phi, cfg, r_offset=0.0):
    """
    Parametric point on helmet skullcap dome.
    theta: azimuth angle in [-pi, pi], 0 = front (-Y), +pi/2 = right (+X), pi = back (+Y)
    phi:   elevation from 0 (brow line) to pi/2 (crown top)
    """
    rx = cfg["rx"] + r_offset
    ry_f = cfg["ry_front"] + r_offset
    ry_b = cfg["ry_back"] + r_offset
    h = (cfg["z_top"] - cfg["z_brow"]) + r_offset

    # Blend front/back Y radius smoothly across sides
    c_t = math.cos(theta)
    s_t = math.sin(theta)
    ry = ry_f if c_t >= 0.0 else ry_b

    # Slightly fuller upper dome profile (super-ellipsoid feel like medieval spangenhelm)
    c_p = math.cos(phi)
    s_p = math.sin(phi)
    # Fullness boost around mid-crown
    fullness = 1.0 + 0.04 * math.sin(2.0 * phi)

    x = cfg["cx"] + rx * s_t * c_p * fullness
    y = cfg["cy"] - ry * c_t * c_p * fullness
    z = cfg["z_brow"] + h * math.copysign(abs(s_p) ** 0.94, s_p)
    return Vector((x, y, z))


def _set_smooth(obj, angle_deg=38.0):
    mesh = obj.data
    for p in mesh.polygons:
        p.use_smooth = True
    # Blender 4.5: use Smooth by Angle via normals/edge-sharp marking cleanly in bmesh
    bm = bmesh.new()
    bm.from_mesh(mesh)
    thresh = math.radians(angle_deg)
    for e in bm.edges:
        if len(e.link_faces) == 2:
            ang = e.calc_face_angle(0.0)
            e.smooth = (ang < thresh)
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
    _set_smooth(obj, 40.0)
    return obj


# ---------------------------------------------------------------------------
# Part 1: Main Skullcap Dome (closed thickness, clean lower rim)
# ---------------------------------------------------------------------------
def build_dome(cfg, mat, col, prefix):
    bm = bmesh.new()
    n_u = 48
    n_v = 16
    thick = 0.0055

    # Build outer shell from phi = -0.06 (slightly tucked under brow band) to pi/2
    rings_out = []
    rings_in = []
    for iv in range(n_v):
        t = iv / (n_v - 1)
        phi = -0.05 + t * (math.pi * 0.5 - 0.03 + 0.05)
        r_out = []
        r_in = []
        for iu in range(n_u):
            theta = (iu / n_u) * 2.0 * math.pi - math.pi
            # Slight downward skirt in the back (-0.014 m) matching side profile
            back_drop = 0.0
            if math.cos(theta) < 0.0 and iv == 0:
                back_drop = -0.012 * (-math.cos(theta)) ** 0.7
            p_out = _dome_point(theta, phi, cfg, r_offset=0.0)
            p_out.z += back_drop
            p_in = _dome_point(theta, phi, cfg, r_offset=-thick)
            p_in.z += back_drop
            r_out.append(bm.verts.new(p_out))
            r_in.append(bm.verts.new(p_in))
        rings_out.append(r_out)
        rings_in.append(r_in)

    # Crown apex vertices
    apex_out = bm.verts.new(_dome_point(0.0, math.pi * 0.5, cfg, r_offset=0.0))
    apex_in = bm.verts.new(_dome_point(0.0, math.pi * 0.5, cfg, r_offset=-thick))

    # Outer & inner quads
    for iv in range(n_v - 1):
        for iu in range(n_u):
            iu2 = (iu + 1) % n_u
            bm.faces.new((rings_out[iv][iu], rings_out[iv][iu2], rings_out[iv + 1][iu2], rings_out[iv + 1][iu]))
            bm.faces.new((rings_in[iv][iu2], rings_in[iv][iu], rings_in[iv + 1][iu], rings_in[iv + 1][iu2]))

    # Cap crown
    for iu in range(n_u):
        iu2 = (iu + 1) % n_u
        bm.faces.new((rings_out[-1][iu], rings_out[-1][iu2], apex_out))
        bm.faces.new((rings_in[-1][iu2], rings_in[-1][iu], apex_in))

    # Close bottom rim
    for iu in range(n_u):
        iu2 = (iu + 1) % n_u
        bm.faces.new((rings_in[0][iu], rings_in[0][iu2], rings_out[0][iu2], rings_out[0][iu]))

    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    return _make_obj(f"{prefix}_Dome", bm, mat, col)


# ---------------------------------------------------------------------------
# Part 2: Raised 360-degree Brow Band (with front V-dip & beveled edges)
# ---------------------------------------------------------------------------
def build_brow_band(cfg, mat, col, prefix):
    bm = bmesh.new()
    n_u = 64
    band_h = 0.024
    r_raise = 0.0055
    r_in_off = -0.002

    # Profile of band cross-section (6 points for crisp beveled top/bottom edges)
    prof = [
        (r_in_off, 0.000),
        (r_raise * 0.72, 0.000),
        (r_raise, 0.0035),
        (r_raise, band_h - 0.0035),
        (r_raise * 0.72, band_h),
        (r_in_off, band_h),
    ]

    rings = []
    for iu in range(n_u):
        theta = (iu / n_u) * 2.0 * math.pi - math.pi
        c_t = math.cos(theta)
        # Pronounced front V-dip over nose bridge & horizontal rear rim drop
        front_dip = -0.015 * max(0.0, c_t) ** 6.0
        rear_drop = -0.011 * max(0.0, -c_t) ** 0.8
        z_shift = front_dip + rear_drop

        ring = []
        for r_off, dz in prof:
            # Map dz to dome phi approximately
            phi = max(-0.08, dz / (cfg["z_top"] - cfg["z_brow"]) * 0.95)
            p = _dome_point(theta, phi, cfg, r_offset=r_off)
            p.z = cfg["z_brow"] - 0.004 + dz + z_shift
            ring.append(bm.verts.new(p))
        rings.append(ring)

    np = len(prof)
    for iu in range(n_u):
        iu2 = (iu + 1) % n_u
        for ip in range(np):
            ip2 = (ip + 1) % np
            bm.faces.new((rings[iu][ip], rings[iu2][ip], rings[iu2][ip2], rings[iu][ip2]))

    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    return _make_obj(f"{prefix}_BrowBand", bm, mat, col)


# ---------------------------------------------------------------------------
# Part 3: Raised Central Crest Strip (runs front -> crown -> rear)
# ---------------------------------------------------------------------------
def build_crest_strip(cfg, mat, col, prefix):
    bm = bmesh.new()
    n_s = 36
    half_w = 0.0125
    r_raise = 0.0065

    # Cross-section in local (u_width, v_radial)
    prof = [
        (-half_w, -0.002),
        (-half_w, r_raise * 0.65),
        (-half_w * 0.72, r_raise),
        (half_w * 0.72, r_raise),
        (half_w, r_raise * 0.65),
        (half_w, -0.002),
    ]

    rings = []
    # Sweep alpha from -pi/2 (front brow) through 0 (crown) to +pi/2 (rear brow)
    for i in range(n_s):
        t = i / (n_s - 1)
        alpha = -0.47 * math.pi + t * (0.94 * math.pi)
        if alpha <= 0.0:
            theta = 0.0
            phi = math.pi * 0.5 + alpha
        else:
            theta = math.pi
            phi = math.pi * 0.5 - alpha

        p_base = _dome_point(theta, max(0.0, phi), cfg, r_offset=0.0)
        p_out = _dome_point(theta, max(0.0, phi), cfg, r_offset=0.01)
        normal = (p_out - p_base).normalized()
        right = Vector((1.0, 0.0, 0.0))

        # Subtle width taper slightly narrower at crown, wider at brow
        w_scale = 1.0 + 0.16 * (abs(alpha) / (0.5 * math.pi)) ** 2
        ring = []
        for u, vr in prof:
            p = p_base + right * (u * w_scale) + normal * vr
            ring.append(bm.verts.new(p))
        rings.append(ring)

    np = len(prof)
    for i in range(n_s - 1):
        for ip in range(np):
            ip2 = (ip + 1) % np
            bm.faces.new((rings[i][ip], rings[i][ip2], rings[i + 1][ip2], rings[i + 1][ip]))

    # Cap ends
    bm.faces.new(rings[0][::-1])
    bm.faces.new(rings[-1])
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    return _make_obj(f"{prefix}_CrestStrip", bm, mat, col)


# ---------------------------------------------------------------------------
# Part 4: Central Forehead Diamond Emblem (beveled gem + outer frame)
# ---------------------------------------------------------------------------
def build_forehead_diamond(cfg, mat, col, prefix):
    bm = bmesh.new()
    p0 = _dome_point(0.0, 0.05, cfg, r_offset=0.006)
    p0.z = cfg["z_brow"] + 0.004

    # Outer beveled diamond frame + raised inner faceted diamond (matches turnaround)
    for scale, depth, z_off in ((1.0, 0.0055, 0.0), (0.68, 0.0125, 0.0)):
        hw = 0.0155 * scale
        hh = 0.0235 * scale
        v_top = bm.verts.new(p0 + Vector((0.0, -depth * 0.30, hh + z_off)))
        v_bot = bm.verts.new(p0 + Vector((0.0, -depth * 0.30, -hh + z_off)))
        v_r = bm.verts.new(p0 + Vector((hw, -depth * 0.15, z_off)))
        v_l = bm.verts.new(p0 + Vector((-hw, -depth * 0.15, z_off)))
        v_apex = bm.verts.new(p0 + Vector((0.0, -depth, z_off)))
        v_back = bm.verts.new(p0 + Vector((0.0, 0.006, z_off)))

        for a, b in ((v_top, v_r), (v_r, v_bot), (v_bot, v_l), (v_l, v_top)):
            bm.faces.new((a, b, v_apex))
            bm.faces.new((b, a, v_back))

    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    return _make_obj(f"{prefix}_Diamond", bm, mat, col)


# ---------------------------------------------------------------------------
# Part 5: Sculpted Skull-Mask Faceplate (with real eye cutouts & cheek fangs)
# ---------------------------------------------------------------------------
def build_skull_faceplate(cfg, mat, col, prefix):
    """
    Builds the sculpted Viking/Warrior skull-mask faceplate on a high-res
    cylindrical/ellipsoidal surface over the front half of the face, cleanly
    carving out the angled almond eye openings, open mouth arch, and tapered
    cheek fangs, then adding real solid thickness (5.5 mm) + sculpted ridges.
    """
    bm = bmesh.new()
    fs = cfg["face_scale"]

    # Grid resolution over front arc: theta in [-1.32, +1.32] rad (~±76 deg), z from fang tip to brow
    n_u = 88
    n_v = 50
    z_top = cfg["z_brow"] + 0.006
    z_bot = cfg["z_fang_tip"]

    def mask_keep(theta, z):
        """Signed mask field: > 0 means solid metal, <= 0 means cutout/outside."""
        # Normalized coordinates
        # Horizontal distance along arc (meters approx)
        ax = abs(theta) * cfg["rx"]
        zn = (z - z_bot) / (z_top - z_bot)  # 0 at fang tip, 1 at brow

        # 1) Outer silhouette envelope (wide at temples, tapers down to cheek fangs)
        # Side edge sweeps forward from temple (|theta|~1.28) to fang tip (|theta|~0.62)
        if zn > 0.68:
            max_th = 1.28
        else:
            # Smooth curve from temple down to cheek fang outer edge
            t_side = (0.68 - zn) / 0.68
            max_th = 1.28 - 0.64 * (t_side ** 1.15)
        if abs(theta) > max_th:
            return -1.0

        # 2) Cheek fang inner edge & open mouth arch + nose guard
        # Nose guard sits at |theta| < 0.16, extending down to z_nose_tip
        z_nose = cfg["z_nose_tip"]
        # Mouth arch rises smoothly from fang tip (|theta| ~ 0.56, z = z_bot)
        # up to cheek arch peak (|theta| ~ 0.25, z = z_nose + 0.015), then dips for nose tip!
        if abs(theta) < 0.22:
            # Nose bridge & rounded nose tip
            u_n = abs(theta) / 0.22
            z_lower = z_nose + 0.016 * (u_n ** 2.2)
        elif abs(theta) < 0.58:
            # Open mouth arch curving down to the pointed fang tip
            u_a = (abs(theta) - 0.22) / (0.58 - 0.22)
            # Arch peaks near u_a=0.15 then drops steeply to fang tip
            z_lower = (z_nose + 0.016) - (z_nose + 0.016 - z_bot) * (u_a ** 1.65)
        else:
            # Outer side of fang tip curves slightly up
            u_f = (abs(theta) - 0.58) / max(0.05, (max_th - 0.58))
            z_lower = z_bot + 0.018 * (u_f ** 1.4)

        if z < z_lower:
            return -1.0

        # 3) Eye openings are carved cleanly via smooth Boolean cutters after Solidify
        # (prevents grid stair-stepping around almond eye contours)
        return 1.0

    def face_surface_point(theta, z):
        """3D point on sculpted skull faceplate conforming closely to the face."""
        zn = (z - z_bot) / (z_top - z_bot)
        c_t = math.cos(theta)
        s_t = math.sin(theta)

        # Base radial envelope tapers gently from temples/brow down toward jaw
        rx = cfg["rx"] * (0.86 + 0.14 * (zn ** 0.7))
        ry = cfg["ry_front"] * (0.92 + 0.08 * (zn ** 0.6))

        # Sculpted skull-mask relief features (matching turnaround front & side):
        relief = 0.0

        # a) Prominent sculpted nose bridge + rounded nasal tip
        nose_w = math.exp(-((theta / 0.14) ** 2))
        nose_z = math.exp(-(((z - (cfg["z_nose_tip"] + 0.016)) / 0.030) ** 2))
        relief += 0.019 * nose_w * nose_z

        # b) Subtle smooth orbital elevation (sharp beveled rim is added as clean 36-seg loop)
        ex = (abs(theta) - 0.43) / 0.255
        ez = (z - cfg["z_eye"]) / 0.0185
        ez_rot = ez - 0.32 * ex
        eye_r = math.sqrt((ex * ex) + (ez_rot * (1.24 if ez_rot > 0 else 0.90)) ** 2)
        rim_band = math.exp(-(((eye_r - 1.15) / 0.32) ** 2))
        relief += 0.0045 * rim_band

        # c) Angular zygomatic / cheekbone wing crest (signature spiky cheek flare in profile!)
        cheek_t = math.exp(-(((abs(theta) - 0.72) / 0.16) ** 2))
        cheek_z = math.exp(-(((z - (cfg["z_eye"] - 0.018)) / 0.014) ** 2))
        relief += 0.0135 * cheek_t * cheek_z

        # d) Fierce V-shaped brow ridge overhang sweeping from nose bridge to outer eye
        brow_z_curve = cfg["z_eye"] + 0.018 + 0.014 * min(1.0, abs(theta) / 0.65)
        brow_t = math.exp(-(((abs(theta) - 0.38) / 0.36) ** 2))
        brow_z = math.exp(-(((z - brow_z_curve) / 0.010) ** 2))
        relief += 0.0085 * brow_t * brow_z

        # e) Subtle hollowing under cheekbone & inward curl on cheek fang tips
        hollow_t = math.exp(-(((abs(theta) - 0.56) / 0.18) ** 2))
        hollow_z = math.exp(-(((z - (cfg["z_nose_tip"] - 0.012)) / 0.018) ** 2))
        relief -= 0.0045 * hollow_t * hollow_z
        fang_curl = -0.009 * max(0.0, 0.35 - zn) / 0.35

        x = cfg["cx"] + (rx + relief * 0.75 + fang_curl) * s_t
        y = cfg["cy"] - (ry + relief) * c_t
        return Vector((x, y, z))

    # Build grid vertices
    grid = [[None] * n_u for _ in range(n_v)]
    keep_grid = [[False] * n_u for _ in range(n_v)]
    for iv in range(n_v):
        z = z_bot + (z_top - z_bot) * (iv / (n_v - 1))
        for iu in range(n_u):
            theta = -1.32 + 2.64 * (iu / (n_u - 1))
            if mask_keep(theta, z) > 0.0:
                keep_grid[iv][iu] = True
                grid[iv][iu] = bm.verts.new(face_surface_point(theta, z))

    # Create quad faces where all 4 corners are solid
    for iv in range(n_v - 1):
        for iu in range(n_u - 1):
            v00 = grid[iv][iu]
            v10 = grid[iv][iu + 1]
            v11 = grid[iv + 1][iu + 1]
            v01 = grid[iv + 1][iu]
            if v00 and v10 and v11 and v01:
                bm.faces.new((v00, v10, v11, v01))

    # Remove isolated vertices not belonging to any face
    loose = [v for v in bm.verts if not v.link_faces]
    bmesh.ops.delete(bm, geom=loose, context='VERTS')

    # Smooth boundary jaggedness (10 passes of gentle Laplacian smoothing on boundary verts)
    for _ in range(10):
        b_verts = [v for v in bm.verts if v.is_boundary]
        updates = {}
        for v in b_verts:
            nbrs = [e.other_vert(v) for e in v.link_edges if e.is_boundary]
            if len(nbrs) == 2:
                avg = (nbrs[0].co + nbrs[1].co) * 0.5
                updates[v] = v.co.lerp(avg, 0.52)
        for v, pos in updates.items():
            v.co = pos

    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    obj = _make_obj(f"{prefix}_Faceplate", bm, mat, col)

    # Add real metal thickness via Solidify
    mod_sol = obj.modifiers.new("Solidify", "SOLIDIFY")
    mod_sol.thickness = 0.0055 * fs
    mod_sol.offset = -1.0  # solidify inward so outer silhouette stays exact
    mod_sol.use_even_offset = True

    # Build smooth 36-segment almond eye cutters for laser-clean eye cutouts
    bm_cut = bmesh.new()
    n_seg = 36
    for side in (-1.0, 1.0):
        ring_f = []
        ring_b = []
        for k in range(n_seg):
            ang = (k / n_seg) * 2.0 * math.pi
            # Almond eye curve in normalized (ex, ez) space
            ex_local = math.cos(ang) * 0.93
            ez_local = math.sin(ang) * 0.93
            # Flatten brow slightly and curve cheekbone
            if ez_local > 0.0:
                ez_local /= 1.22
            else:
                ez_local /= 0.92
            # Apply fierce slant (inner corner lower, outer corner higher)
            ez_slanted = ez_local + 0.30 * ex_local
            th = side * (0.43 + ex_local * 0.245)
            zz = cfg["z_eye"] + ez_slanted * 0.0185

            # Project along radial ray from head center through face surface
            p_mid = face_surface_point(th, zz)
            r_dir = Vector((p_mid.x - cfg["cx"], p_mid.y - cfg["cy"], 0.0)).normalized()
            ring_f.append(bm_cut.verts.new(p_mid + r_dir * 0.04))
            ring_b.append(bm_cut.verts.new(p_mid - r_dir * 0.05))

        for k in range(n_seg):
            k2 = (k + 1) % n_seg
            bm_cut.faces.new((ring_f[k], ring_f[k2], ring_b[k2], ring_b[k]))
        bm_cut.faces.new(ring_f)
        bm_cut.faces.new(ring_b[::-1])

    bmesh.ops.recalc_face_normals(bm_cut, faces=bm_cut.faces)
    cut_mesh = bpy.data.meshes.new(f"{prefix}_EyeCut")
    bm_cut.to_mesh(cut_mesh)
    bm_cut.free()
    cut_obj = bpy.data.objects.new(f"{prefix}_EyeCut", cut_mesh)
    col.objects.link(cut_obj)

    mod_bool = obj.modifiers.new("EyeCutBool", "BOOLEAN")
    mod_bool.operation = "DIFFERENCE"
    mod_bool.solver = "EXACT"
    mod_bool.object = cut_obj

    # Apply solidify + boolean so mesh is clean manifold geometry
    deps = bpy.context.evaluated_depsgraph_get()
    eval_obj = obj.evaluated_get(deps)
    new_mesh = bpy.data.meshes.new_from_object(eval_obj)
    obj.modifiers.clear()
    old_mesh = obj.data
    obj.data = new_mesh
    bpy.data.meshes.remove(old_mesh)
    bpy.data.objects.remove(cut_obj, do_unlink=True)
    bpy.data.meshes.remove(cut_mesh)

    # Add smooth 48-segment beveled eye-frame trim rings around each eye opening
    # (completely eliminates Boolean stair-stepping and gives razor-sharp skull rims)
    bm_rim = bmesh.new()
    n_trim = 48
    # Cross-section of beveled trim ring: (radial_out_from_hole, normal_out_from_surface)
    trim_prof = [
        (-0.0010, -0.0052 * fs),
        (-0.0010,  0.0018 * fs),
        ( 0.0022,  0.0038 * fs),
        ( 0.0055,  0.0030 * fs),
        ( 0.0072, -0.0008 * fs),
        ( 0.0040, -0.0052 * fs),
    ]
    for side in (-1.0, 1.0):
        rings = []
        for k in range(n_trim):
            ang = (k / n_trim) * 2.0 * math.pi
            ex_l = math.cos(ang) * 0.94
            ez_l = math.sin(ang) * 0.94
            ez_d = (ez_l / 1.22) if ez_l > 0.0 else (ez_l / 0.92)
            ez_sl = ez_d + 0.30 * ex_l
            th = side * (0.43 + ex_l * 0.245)
            zz = cfg["z_eye"] + ez_sl * 0.0185

            p_c = face_surface_point(th, zz)
            n_out = Vector((p_c.x - cfg["cx"], p_c.y - cfg["cy"], 0.0)).normalized()
            # Outward vector along surface away from eye center
            p_eye_ctr = face_surface_point(side * 0.43, cfg["z_eye"])
            rad_dir = (p_c - p_eye_ctr)
            rad_dir = (rad_dir - n_out * rad_dir.dot(n_out)).normalized()

            ring = []
            for d_rad, d_nrm in trim_prof:
                pt = p_c + rad_dir * d_rad + n_out * d_nrm
                ring.append(bm_rim.verts.new(pt))
            rings.append(ring)

        np_t = len(trim_prof)
        for k in range(n_trim):
            k2 = (k + 1) % n_trim
            for ip in range(np_t):
                ip2 = (ip + 1) % np_t
                bm_rim.faces.new((rings[k][ip], rings[k2][ip], rings[k2][ip2], rings[k][ip2]))

    bmesh.ops.recalc_face_normals(bm_rim, faces=bm_rim.faces)
    # Return faceplate + separate bright-steel eye-rim object (joined in master builder with distinct materials!)
    _set_smooth(obj, 42.0)
    return obj, _make_obj(f"{prefix}_EyeRims", bm_rim, get_or_create_warrior_steel_mat("Warrior_BrushedSteel", dark=False), col)


# ---------------------------------------------------------------------------
# Part 6: Twin Curved Organic BONE Horns + Forged 4-Lobe Steel Socket Collars
# ---------------------------------------------------------------------------
def build_horns_and_sockets(cfg, mat_steel, mat_bone, col, prefix):
    bm_sock = bmesh.new()
    bm_horn = bmesh.new()
    col_layer = bm_horn.loops.layers.color.new("BoneGradient")
    hs = cfg["horn_scale"]

    # Anchor on side of dome just above brow band
    z_anchor = cfg["z_brow"] + 0.024
    y_anchor = cfg["cy"] - 0.006

    for side in (-1.0, 1.0):
        x_anchor = cfg["cx"] + side * (cfg["rx"] - 0.006)
        p_anchor = Vector((x_anchor, y_anchor, z_anchor))

        # --- A) Forged 4-Lobe Steel Socket Collar (matches pauldron bone-horn sockets!) ---
        n_ring = 28
        axis = Vector((side * 0.94, 0.05, 0.33)).normalized()
        up_ref = Vector((0.0, 0.0, 1.0))
        u_ax = axis.cross(up_ref).normalized()
        v_ax = axis.cross(u_ax).normalized()

        collar_prof = [
            (-0.009, 0.031 * hs, 0.14),
            ( 0.003, 0.032 * hs, 0.12),
            ( 0.011, 0.030 * hs, 0.08),
            ( 0.016, 0.025 * hs, 0.03),
            ( 0.016, 0.020 * hs, 0.00),
        ]
        c_rings = []
        for d_ax, rad, lobe_amp in collar_prof:
            ring = []
            c_center = p_anchor + axis * d_ax
            for k in range(n_ring):
                ang = (k / n_ring) * 2.0 * math.pi
                # 4 forged Gothic petal lobes around the socket rim
                r_cur = rad * (1.0 + lobe_amp * (0.5 + 0.5 * math.cos(4.0 * ang)))
                pt = c_center + (u_ax * math.cos(ang) + v_ax * math.sin(ang)) * r_cur
                ring.append(bm_sock.verts.new(pt))
            c_rings.append(ring)

        for i in range(len(c_rings) - 1):
            for k in range(n_ring):
                k2 = (k + 1) % n_ring
                bm_sock.faces.new((c_rings[i][k], c_rings[i][k2], c_rings[i + 1][k2], c_rings[i + 1][k]))

        # 4 small forged rivets around the socket collar
        for k_riv in range(4):
            ang = (k_riv / 4.0) * 2.0 * math.pi
            p_riv = p_anchor + axis * 0.005 + (u_ax * math.cos(ang) + v_ax * math.sin(ang)) * (0.033 * hs)
            bmesh.ops.create_icosphere(bm_sock, subdivisions=1, radius=0.0024 * hs, matrix=Matrix.Translation(p_riv))

        # --- B) Curved Lyre-Shaped Organic BONE Horn (with basal growth ridges + BoneGradient!) ---
        pts = [
            p_anchor + axis * 0.008,
            p_anchor + Vector((side * 0.068 * hs, 0.008 * hs, 0.006 * hs)),
            p_anchor + Vector((side * 0.106 * hs, 0.014 * hs, 0.056 * hs)),
            p_anchor + Vector((side * 0.084 * hs, 0.006 * hs, 0.132 * hs)),
            p_anchor + Vector((side * 0.098 * hs, -0.004 * hs, 0.188 * hs)),
        ]

        def eval_bezier4(t):
            u = 1.0 - t
            return (
                pts[0] * (u ** 4)
                + pts[1] * (4.0 * (u ** 3) * t)
                + pts[2] * (6.0 * (u ** 2) * (t ** 2))
                + pts[3] * (4.0 * u * (t ** 3))
                + pts[4] * (t ** 4)
            )

        n_seg = 32
        n_circ = 20
        h_rings = []
        h_ts = []
        prev_u = None
        for i in range(n_seg):
            t = i / (n_seg - 1)
            c = eval_bezier4(t)
            t0 = max(0.0, t - 0.01)
            t1 = min(1.0, t + 0.01)
            tang = (eval_bezier4(t1) - eval_bezier4(t0)).normalized()

            if prev_u is None:
                ref = Vector((0.0, 1.0, 0.0))
                bu = tang.cross(ref).normalized()
            else:
                bu = (prev_u - tang * prev_u.dot(tang)).normalized()
            bv = tang.cross(bu).normalized()
            prev_u = bu

            # Organic bone taper + subtle transverse growth rings near root
            base_rad = (0.0225 * ((1.0 - t) ** 0.78) + 0.0018 * t) * hs
            growth_ring = 1.0 + 0.048 * math.sin(t * 36.0) * ((1.0 - t) ** 1.6)
            rad = (0.0012 * hs) if (i == n_seg - 1) else (base_rad * growth_ring)

            ring = []
            for k in range(n_circ):
                ang = (k / n_circ) * 2.0 * math.pi
                # Subtle organic fluting along the horn
                flute = 1.0 + 0.022 * math.cos(5.0 * ang + t * 2.5) * (1.0 - t)
                pt = c + (bu * math.cos(ang) + bv * math.sin(ang)) * (rad * flute)
                ring.append(bm_horn.verts.new(pt))
            h_rings.append(ring)
            h_ts.append(t)

        def _bone_col(t):
            # Dark weathered ochre root (t=0) -> warm ivory mid (t=0.55) -> polished pale tip (t=1.0)
            if t < 0.45:
                u = t / 0.45
                return (0.42 + 0.48 * u, 0.34 + 0.54 * u, 0.24 + 0.60 * u, 1.0)
            else:
                u = (t - 0.45) / 0.55
                return (0.90 + 0.10 * u, 0.88 + 0.10 * u, 0.84 + 0.12 * u, 1.0)

        for i in range(n_seg - 1):
            c0 = _bone_col(h_ts[i])
            c1 = _bone_col(h_ts[i + 1])
            for k in range(n_circ):
                k2 = (k + 1) % n_circ
                f = bm_horn.faces.new((h_rings[i][k], h_rings[i][k2], h_rings[i + 1][k2], h_rings[i + 1][k]))
                for lp, col_v in zip(f.loops, (c0, c0, c1, c1)):
                    lp[col_layer] = col_v

        tip_v = bm_horn.verts.new(pts[-1] + (pts[-1] - pts[-2]).normalized() * (0.004 * hs))
        c_tip = _bone_col(1.0)
        for k in range(n_circ):
            k2 = (k + 1) % n_circ
            f = bm_horn.faces.new((h_rings[-1][k], h_rings[-1][k2], tip_v))
            for lp in f.loops:
                lp[col_layer] = c_tip

    bmesh.ops.recalc_face_normals(bm_sock, faces=bm_sock.faces)
    bmesh.ops.recalc_face_normals(bm_horn, faces=bm_horn.faces)
    return [
        _make_obj(f"{prefix}_HornSockets", bm_sock, mat_steel, col),
        _make_obj(f"{prefix}_BoneHorns", bm_horn, mat_bone, col),
    ]


# ---------------------------------------------------------------------------
# Part 7: Gothic Silver Dome Filigree + Browband Rivets + Articulated Nape Guard
# ---------------------------------------------------------------------------
def _dome_normal(theta, phi, cfg):
    p0 = _dome_point(theta, phi, cfg, 0.0)
    p1 = _dome_point(theta, phi, cfg, 0.01)
    return (p1 - p0).normalized()


def _add_helmet_rib(bm, pts, nrms, width=0.0085, thick=0.0040, peak_ratio=1.25,
                    taper_start=0.55, taper_end=0.55):
    n = len(pts)
    if n < 2:
        return
    prof = [
        (-1.00, -0.15),
        (-0.88,  0.45),
        (-0.42,  0.95),
        ( 0.00,  peak_ratio),
        ( 0.42,  0.95),
        ( 0.88,  0.45),
        ( 1.00, -0.15),
    ]
    rings = []
    for i in range(n):
        t = i / (n - 1)
        tw = 1.0
        if taper_start < 1.0 and t < 0.22:
            u = t / 0.22
            tw *= taper_start + (1.0 - taper_start) * (u * u * (3.0 - 2.0 * u))
        if taper_end < 1.0 and t > 0.78:
            u = (1.0 - t) / 0.22
            tw *= taper_end + (1.0 - taper_end) * (u * u * (3.0 - 2.0 * u))
        hw = width * tw * 0.5
        ht = thick * (0.65 + 0.35 * tw)
        p = pts[i]
        nrm = nrms[i].normalized()
        tang = (pts[min(n - 1, i + 1)] - pts[max(0, i - 1)]).normalized()
        sax = tang.cross(nrm).normalized()
        rings.append([bm.verts.new(p + sax * (wf * hw) + nrm * (hf * ht)) for wf, hf in prof])
    np_p = len(prof)
    for i in range(n - 1):
        for k in range(np_p):
            k2 = (k + 1) % np_p
            bm.faces.new((rings[i][k], rings[i][k2], rings[i + 1][k2], rings[i + 1][k]))
    bm.faces.new(rings[0][::-1])
    bm.faces.new(rings[-1])


def build_dome_gothic_filigree(cfg, mat_steel, col, prefix):
    """
    Forged silver Gothic arches & filigree framing the dark-steel skullcap dome:
      - Sweeping front-to-crown Gothic arch ribs on both sides of the central crest
      - Rear diagonal Gothic brace ribs framing the occiput
      - Crisp forged rivets along the 360° brow band
    """
    bm = bmesh.new()

    for side in (-1.0, 1.0):
        # 1) Sweeping front-temple -> upper-crown Gothic arch rib
        arch1_pts, arch1_nrms = [], []
        for i in range(24):
            t = i / 23.0
            # Starts above eyebrow (th=0.38, phi=0.04), sweeps out then curves gracefully into central crest!
            th = side * (0.36 + 0.52 * math.sin(t * math.pi * 0.78) * (1.0 - 0.68 * t))
            phi = 0.04 + 1.18 * (t ** 0.88)
            arch1_pts.append(_dome_point(th, phi, cfg, r_offset=0.0008))
            arch1_nrms.append(_dome_normal(th, phi, cfg))
        _add_helmet_rib(bm, arch1_pts, arch1_nrms, width=0.0085, thick=0.0040, peak_ratio=1.28,
                        taper_start=0.70, taper_end=0.35)

        # 2) Outer temple-to-rear sweeping Gothic wing rib (fused into browband -> sweeps over horn socket -> fuses into rear browband!)
        arch2_pts, arch2_nrms = [], []
        for i in range(28):
            t = i / 27.0
            th = side * (1.02 + 1.92 * t)
            phi = 0.03 + 0.88 * math.sin(t * math.pi)
            arch2_pts.append(_dome_point(th, phi, cfg, r_offset=0.0008))
            arch2_nrms.append(_dome_normal(th, phi, cfg))
        _add_helmet_rib(bm, arch2_pts, arch2_nrms, width=0.0080, thick=0.0038, peak_ratio=1.25,
                        taper_start=0.70, taper_end=0.70)

        # 3) Delicate Gothic spur / barb branching off Arch 1 (echoes chestplate filigree hooks!)
        spur_pts, spur_nrms = [], []
        for i in range(12):
            t = i / 11.0
            th = side * (0.64 + 0.34 * t)
            phi = 0.56 - 0.14 * (t ** 1.4)
            spur_pts.append(_dome_point(th, phi, cfg, r_offset=0.0008))
            spur_nrms.append(_dome_normal(th, phi, cfg))
        _add_helmet_rib(bm, spur_pts, spur_nrms, width=0.0060, thick=0.0032, peak_ratio=1.25,
                        taper_start=0.80, taper_end=0.22)

    # 4) Forged silver rivets evenly spaced around the brow band
    for th_r in (-2.65, -2.05, -0.92, -0.45, +0.45, +0.92, +2.05, +2.65):
        p_r = _dome_point(th_r, 0.03, cfg, r_offset=0.0072)
        bmesh.ops.create_icosphere(bm, subdivisions=1, radius=0.0024, matrix=Matrix.Translation(p_r))

    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    return _make_obj(f"{prefix}_GothicFiligree", bm, mat_steel, col)


def build_rear_neck_guard(cfg, mat_dark, mat_steel, col, prefix):
    """
    Articulated 3-lame dark-steel lobster-tail nape guard with bright forged silver
    lower trim & rivets — covers the back of the head/nape cleanly!
    """
    bm_dark = bmesh.new()
    bm_trim = bmesh.new()

    lames = [
        (cfg["z_brow"] - 0.006, cfg["z_brow"] - 0.028, 0.001, 0.005),
        (cfg["z_brow"] - 0.024, cfg["z_brow"] - 0.048, 0.005, 0.011),
        (cfg["z_brow"] - 0.044, cfg["z_brow"] - 0.068, 0.010, 0.018),
    ]
    n_u = 28
    th_span = 1.45  # covers back arc from +- (pi - 1.45) around pi

    for li, (z_top, z_bot, fl_top, fl_bot) in enumerate(lames):
        r_to, r_bo, r_ti, r_bi = [], [], [], []
        for iu in range(n_u):
            u = (iu / (n_u - 1)) * 2.0 - 1.0
            th = math.pi + u * th_span
            # Slight Gothic dip in center of nape (u=0)
            dip = -0.010 * (1.0 - u * u)
            # Base point at brow level
            p_base = _dome_point(th, 0.0, cfg, r_offset=0.0)
            n_out = Vector((p_base.x - cfg["cx"], p_base.y - cfg["cy"], 0.0)).normalized()

            p_to = Vector((p_base.x, p_base.y, z_top + dip * 0.5)) + n_out * (fl_top + 0.003)
            p_bo = Vector((p_base.x, p_base.y, z_bot + dip)) + n_out * (fl_bot + 0.003)
            p_ti = p_to - n_out * 0.0042
            p_bi = p_bo - n_out * 0.0042
            r_to.append(bm_dark.verts.new(p_to))
            r_bo.append(bm_dark.verts.new(p_bo))
            r_ti.append(bm_dark.verts.new(p_ti))
            r_bi.append(bm_dark.verts.new(p_bi))

        for iu in range(n_u - 1):
            bm_dark.faces.new((r_to[iu], r_to[iu + 1], r_bo[iu + 1], r_bo[iu]))
            bm_dark.faces.new((r_ti[iu + 1], r_ti[iu], r_bi[iu], r_bi[iu + 1]))
            bm_dark.faces.new((r_bo[iu], r_bo[iu + 1], r_bi[iu + 1], r_bi[iu]))
            bm_dark.faces.new((r_ti[iu], r_ti[iu + 1], r_to[iu + 1], r_to[iu]))
        # Side caps
        bm_dark.faces.new((r_ti[0], r_to[0], r_bo[0], r_bi[0]))
        bm_dark.faces.new((r_to[-1], r_ti[-1], r_bi[-1], r_bo[-1]))

        # Bright silver beveled bottom edge on each lame + rivets
        t_pts, t_nrms = [], []
        for iu in range(n_u):
            u = (iu / (n_u - 1)) * 2.0 - 1.0
            th = math.pi + u * th_span
            dip = -0.010 * (1.0 - u * u)
            p_base = _dome_point(th, 0.0, cfg, r_offset=0.0)
            n_out = Vector((p_base.x - cfg["cx"], p_base.y - cfg["cy"], 0.0)).normalized()
            t_pts.append(Vector((p_base.x, p_base.y, z_bot + dip)) + n_out * (fl_bot + 0.003))
            t_nrms.append(n_out)
        _add_helmet_rib(bm_trim, t_pts, t_nrms, width=0.0055 if li < 2 else 0.0085,
                        thick=0.0028 if li < 2 else 0.0038, peak_ratio=1.18,
                        taper_start=0.75, taper_end=0.75)

        for u_riv in (-0.72, 0.0, +0.72):
            th = math.pi + u_riv * th_span
            dip = -0.010 * (1.0 - u_riv * u_riv)
            p_base = _dome_point(th, 0.0, cfg, r_offset=0.0)
            n_out = Vector((p_base.x - cfg["cx"], p_base.y - cfg["cy"], 0.0)).normalized()
            p_riv = Vector((p_base.x, p_base.y, 0.5 * (z_top + z_bot) + dip * 0.75)) + n_out * (0.5 * (fl_top + fl_bot) + 0.0046)
            bmesh.ops.create_icosphere(bm_trim, subdivisions=1, radius=0.0021, matrix=Matrix.Translation(p_riv))

    bmesh.ops.recalc_face_normals(bm_dark, faces=bm_dark.faces)
    bmesh.ops.recalc_face_normals(bm_trim, faces=bm_trim.faces)
    return [
        _make_obj(f"{prefix}_NapeGuard", bm_dark, mat_dark, col),
        _make_obj(f"{prefix}_NapeTrim", bm_trim, mat_steel, col),
    ]


# ---------------------------------------------------------------------------
# Master Builder: Joins all sub-parts into 1 clean Warrior Helmet v2 object
# ---------------------------------------------------------------------------
def build_warrior_helmet(rig_id="girl", offset_x=0.0, collection=None):
    cfg = RIG_HEAD_CFG[rig_id]
    col = collection or bpy.context.scene.collection
    from build_warrior_armor import get_warrior_armor_materials
    amats = get_warrior_armor_materials()
    mat_steel = amats["steel"]        # Bright forged silver trims/crest/brow/sockets
    mat_dark = amats["dark_steel"]    # Rich dark gunmetal steel dome/faceplate/nape
    mat_bone = amats["bone"]          # Organic weathered dragon-bone horns!
    prefix = f"WarriorHelmet_{rig_id.capitalize()}"

    # Remove previous object if rebuilding live
    if prefix in bpy.data.objects:
        old = bpy.data.objects[prefix]
        bpy.data.objects.remove(old, do_unlink=True)

    fp_obj, eye_rims_obj = build_skull_faceplate(cfg, mat_dark, col, prefix)
    parts = [
        build_dome(cfg, mat_dark, col, prefix),
        build_brow_band(cfg, mat_steel, col, prefix),
        build_crest_strip(cfg, mat_steel, col, prefix),
        build_forehead_diamond(cfg, mat_steel, col, prefix),
        fp_obj,
        eye_rims_obj,
        build_dome_gothic_filigree(cfg, mat_steel, col, prefix),
    ]
    parts.extend(build_rear_neck_guard(cfg, mat_dark, mat_steel, col, prefix))
    parts.extend(build_horns_and_sockets(cfg, mat_steel, mat_bone, col, prefix))

    # Join all parts into one clean mesh
    bpy.ops.object.select_all(action='DESELECT')
    for p in parts:
        p.select_set(True)
    bpy.context.view_layer.objects.active = parts[0]
    bpy.ops.object.join()

    helmet = bpy.context.view_layer.objects.active
    helmet.name = prefix
    helmet.data.name = prefix
    helmet.location.x = offset_x
    _set_smooth(helmet, 40.0)

    # Quick quantitative poke-through check against real head mesh (if loaded)
    head_obj_name = f"{rig_id.capitalize()}_{cfg['head_mesh']}"
    poke_count = -1
    if head_obj_name in bpy.data.objects:
        h_obj = bpy.data.objects[head_obj_name]
        mw_h = h_obj.matrix_world
        poke_count = 0
        for v in h_obj.data.vertices:
            p = mw_h @ v.co
            dx = p.x - offset_x - cfg["cx"]
            dy = p.y - cfg["cy"]
            dz = p.z - cfg["z_brow"]
            if dz > 0.015:
                rx = cfg["rx"] - 0.005
                ry = (cfg["ry_front"] if dy < 0 else cfg["ry_back"]) - 0.005
                hz = cfg["z_top"] - cfg["z_brow"] - 0.005
                ell = (dx / rx) ** 2 + (dy / ry) ** 2 + (dz / hz) ** 2
                if ell > 1.0:
                    poke_count += 1

    print(f"[WarriorHelmet v2] Built {prefix}: verts={len(helmet.data.vertices)}, faces={len(helmet.data.polygons)}, dome_poke={poke_count}")
    return helmet
