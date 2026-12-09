"""
Bake Lote 1 real 3D sculpted armor sets (Warrior, Dragon, MinerHelmet) and real 3D jewelry
(Necklace Life/Spirit, Rings Basic/Air/Mistic/Dragon) onto Block Story's exact 65-bone
GirlPlayer and ManPlayer rigs, exporting Resources/wardrobe_armors.bin (AWM2 format).

Run with Blender 4.5:
  /home/ultimaibrahim/.local/bin/blender --background --python \
    "aether-loader/src/Aether.Mods/Aether.Mods.Wardrobe/Tools/bake_wardrobe_armors.py"
"""
import bpy
import bmesh
import json
import math
import os
import struct
from mathutils import Vector, Matrix, Euler
from mathutils.kdtree import KDTree

SCRATCH_RIGS = "/home/ultimaibrahim/.gemini/antigravity/brain/03d840b8-b0d5-4720-88c8-d33e7d64d600/scratch/game_models"
SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
RES_DIR = os.path.normpath(os.path.join(SCRIPT_DIR, "..", "Resources"))
OUT_BIN = os.path.join(RES_DIR, "wardrobe_armors.bin")

# Mode flags in AWM2
MODE_SKINNED = 0
MODE_RIGID_RING01R = 2


def load_rig_json(fname):
    return json.load(open(os.path.join(SCRATCH_RIGS, fname), "r", encoding="utf-8"))


def leaf_bone_name(path: str) -> str:
    return path.rsplit("/", 1)[-1]


def build_ref_mesh_and_kdtree(rig_data, mesh_substr):
    """Reconstructs a Block Story reference mesh in meters (*100) + KDTree for exact 65-bone weight transfer."""
    target = None
    for m in rig_data["meshes"]:
        if mesh_substr in m["name"] and "Belt" not in m["name"] and "Bracer" not in m["name"] and "Pauldron" not in m["name"]:
            target = m
            break
    if target is None:
        raise RuntimeError(f"Reference mesh containing '{mesh_substr}' not found")

    verts = [Vector((v[0] * 100.0, v[1] * 100.0, v[2] * 100.0)) for v in target["verts"]]
    tris = target["tris"]
    bones = [leaf_bone_name(b) for b in target["bones"]]
    weights = target["weights"]
    indices = target["indices"]

    # Build Blender mesh in meters
    me = bpy.data.meshes.new(target["name"] + "_ref")
    if tris and isinstance(tris[0], (list, tuple)):
        faces = [tuple(t) for t in tris]
    else:
        faces = [(tris[i], tris[i + 1], tris[i + 2]) for i in range(0, len(tris) - 2, 3)]
    me.from_pydata(verts, [], faces)
    me.update()

    # Build KDTree for nearest-vertex weight lookup
    kd = KDTree(len(verts))
    for i, co in enumerate(verts):
        kd.insert(co, i)
    kd.balance()

    # Pre-pack weights per vertex
    v_weights = []
    for i in range(len(verts)):
        w4 = weights[i]
        idx4 = indices[i]
        pairs = []
        for k in range(4):
            if w4[k] > 1e-4:
                pairs.append((int(idx4[k]), float(w4[k])))
        if not pairs:
            pairs = [(0, 1.0)]
        s = sum(w for _, w in pairs)
        pairs = [(bi, w / s) for bi, w in pairs]
        while len(pairs) < 4:
            pairs.append((0, 0.0))
        v_weights.append(pairs[:4])

    return me, kd, bones, v_weights


def _paint_new_faces(bm, before_faces, color):
    col_layer = bm.loops.layers.color.verify()
    for f in bm.faces:
        if f not in before_faces:
            for lp in f.loops:
                lp[col_layer] = color


def create_bmesh_box(bm, center, size, rot_euler=(0, 0, 0), bevel_amt=0.0, color=(0.6, 0.6, 0.6, 0.0)):
    before = set(bm.faces)
    mat = Matrix.Translation(center) @ Euler(rot_euler, 'XYZ').to_matrix().to_4x4() @ Matrix.Diagonal((size[0], size[1], size[2], 1.0))
    ret = bmesh.ops.create_cube(bm, size=1.0, matrix=mat)
    verts = ret["verts"]
    if bevel_amt > 0.0:
        edges = list({e for v in verts for e in v.link_edges})
        bmesh.ops.bevel(bm, geom=edges, offset=bevel_amt, segments=1, affect='EDGES', clamp_overlap=True)
    _paint_new_faces(bm, before, color)


def create_bmesh_cylinder(bm, center, r1, r2, depth, segs=12, rot_euler=(0, 0, 0), color=(0.6, 0.6, 0.6, 0.0)):
    before = set(bm.faces)
    mat = Matrix.Translation(center) @ Euler(rot_euler, 'XYZ').to_matrix().to_4x4()
    bmesh.ops.create_cone(bm, cap_ends=True, cap_tris=False, segments=segs, radius1=r1, radius2=r2, depth=depth, matrix=mat)
    _paint_new_faces(bm, before, color)


def create_bmesh_sphere(bm, center, scale, segs=12, rings=8, rot_euler=(0, 0, 0), color=(0.6, 0.6, 0.6, 0.0)):
    before = set(bm.faces)
    mat = Matrix.Translation(center) @ Euler(rot_euler, 'XYZ').to_matrix().to_4x4() @ Matrix.Diagonal((scale[0], scale[1], scale[2], 1.0))
    bmesh.ops.create_uvsphere(bm, u_segments=segs, v_segments=rings, radius=1.0, matrix=mat)
    _paint_new_faces(bm, before, color)


def create_pauldron_cap(bm, center, scale, rot_euler, color, trim_color):
    """Creates a sleek arched shoulder-plate pauldron (upper hemisphere shell, not a bulky ball)."""
    before = set(bm.faces)
    mat = Matrix.Translation(center) @ Euler(rot_euler, 'XYZ').to_matrix().to_4x4() @ Matrix.Diagonal((scale[0], scale[1], scale[2], 1.0))
    ret = bmesh.ops.create_uvsphere(bm, u_segments=12, v_segments=8, radius=1.0, matrix=mat)
    # Delete lower half faces so it arches cleanly over the deltoid like real plate armor
    inv = mat.inverted()
    to_del = [f for f in bm.faces if f not in before and (inv @ f.calc_center_median()).z < -0.18]
    if to_del:
        bmesh.ops.delete(bm, geom=to_del, context='FACES')
    col_layer = bm.loops.layers.color.verify()
    for f in bm.faces:
        if f not in before:
            lz = (inv @ f.calc_center_median()).z
            c = trim_color if lz < 0.08 else color
            for lp in f.loops:
                lp[col_layer] = c


def create_curved_horn(bm, start, dirs, radii, segs=8, color=(0.22, 0.20, 0.24, 0.0), tip_color=(0.88, 0.68, 0.28, 0.0)):
    """Builds a sculpted curved dragon horn from a polyline of (pos, radius)."""
    rings = []
    for i, (pt, rad) in enumerate(zip(dirs, radii)):
        if i == 0:
            tan = (dirs[1] - dirs[0]).normalized()
        elif i == len(dirs) - 1:
            tan = (dirs[-1] - dirs[-2]).normalized()
        else:
            tan = (dirs[i + 1] - dirs[i - 1]).normalized()
        up = Vector((0, 0, 1)) if abs(tan.z) < 0.9 else Vector((1, 0, 0))
        side = tan.cross(up).normalized()
        up2 = side.cross(tan).normalized()
        ring = []
        for s in range(segs):
            ang = (2.0 * math.pi * s) / segs
            p = start + pt + (side * math.cos(ang) + up2 * math.sin(ang)) * rad
            v = bm.verts.new(p)
            ring.append(v)
        rings.append(ring)

    col_layer = bm.loops.layers.color.verify()
    for i in range(len(rings) - 1):
        t = i / max(1, len(rings) - 2)
        c = tuple(color[k] * (1 - t) + tip_color[k] * t for k in range(4))
        for s in range(segs):
            s2 = (s + 1) % segs
            f = bm.faces.new((rings[i][s], rings[i][s2], rings[i + 1][s2], rings[i + 1][s]))
            for lp in f.loops:
                lp[col_layer] = c
    # Cap tip
    tip_v = bm.verts.new(start + dirs[-1] + (dirs[-1] - dirs[-2]).normalized() * 0.015)
    for s in range(segs):
        s2 = (s + 1) % segs
        f = bm.faces.new((rings[-1][s], rings[-1][s2], tip_v))
        for lp in f.loops:
            lp[col_layer] = tip_color


def paint_verts(bm, color, only_unpainted=False):
    col_layer = bm.loops.layers.color.verify()
    for f in bm.faces:
        if only_unpainted:
            # Default color is (0,0,0,0) when unpainted
            c0 = f.loops[0][col_layer]
            if c0[0] > 1e-4 or c0[1] > 1e-4 or c0[2] > 1e-4 or c0[3] > 1e-4:
                continue
        for lp in f.loops:
            lp[col_layer] = color


def shell_from_ref_mesh(ref_me, offset_m, z_min, z_max, color, trim_color=None, decimate_ratio=0.55):
    """Creates a clean outward-displaced armor shell directly from the real player body mesh (zero clipping)."""
    obj = bpy.data.objects.new("tmp_shell", ref_me.copy())
    bpy.context.collection.objects.link(obj)

    bm = bmesh.new()
    bm.from_mesh(obj.data)
    # Keep only faces inside [z_min, z_max]
    to_del = [f for f in bm.faces if f.calc_center_median().z < z_min or f.calc_center_median().z > z_max]
    if to_del:
        bmesh.ops.delete(bm, geom=to_del, context='FACES')
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces[:])
    bm.normal_update()

    # Push vertices outward along smooth normal
    for v in bm.verts:
        v.co += v.normal * offset_m

    bm.to_mesh(obj.data)
    bm.free()

    if 0.1 < decimate_ratio < 0.98 and len(obj.data.polygons) > 180:
        mod = obj.modifiers.new("Dec", 'DECIMATE')
        mod.ratio = decimate_ratio
        bpy.context.view_layer.objects.active = obj
        bpy.ops.object.modifier_apply(modifier=mod.name)

    bm2 = bmesh.new()
    bm2.from_mesh(obj.data)
    col_layer = bm2.loops.layers.color.verify()
    for f in bm2.faces:
        cz = f.calc_center_median().z
        is_edge_band = trim_color is not None and (cz < z_min + 0.032 or cz > z_max - 0.032)
        c = trim_color if is_edge_band else color
        for lp in f.loops:
            lp[col_layer] = c

    bpy.data.objects.remove(obj, do_unlink=True)
    return bm2


def merge_bmesh(dst_bm, src_bm):
    """Copies all geometry + loop colors from src_bm into dst_bm."""
    src_col = src_bm.loops.layers.color.verify()
    dst_col = dst_bm.loops.layers.color.verify()
    vmap = {}
    for v in src_bm.verts:
        vmap[v.index] = dst_bm.verts.new(v.co)
    for f in src_bm.faces:
        try:
            nf = dst_bm.faces.new([vmap[v.index] for v in f.verts])
            for slp, dlp in zip(f.loops, nf.loops):
                dlp[dst_col] = slp[src_col]
        except ValueError:
            pass


# ===================== LOTE 1 ARMOR & JEWELRY GENERATORS =====================

def build_warrior_hat(is_female):
    bm = bmesh.new()
    z0 = 1.635 if is_female else 1.675
    steel = (0.62, 0.66, 0.72, 0.0)
    dark_steel = (0.28, 0.31, 0.36, 0.0)
    visor_slot = (0.06, 0.07, 0.09, 0.0)
    gold = (0.88, 0.72, 0.30, 0.0)

    # Main knight dome
    create_bmesh_sphere(bm, Vector((0, 0.002, z0 + 0.035)), (0.122, 0.132, 0.128), segs=16, rings=10, color=steel)
    # Lower cheek/jaw guard cylinder
    create_bmesh_cylinder(bm, Vector((0, 0.004, z0 - 0.038)), 0.118, 0.120, 0.115, segs=16, color=dark_steel)
    # Front T-visor faceplate
    create_bmesh_box(bm, Vector((0, -0.116, z0 - 0.015)), (0.145, 0.026, 0.115), bevel_amt=0.005, color=steel)
    # Dark eye slit + vertical breath slit
    create_bmesh_box(bm, Vector((0, -0.128, z0 + 0.005)), (0.118, 0.012, 0.022), color=visor_slot)
    create_bmesh_box(bm, Vector((0, -0.128, z0 - 0.035)), (0.022, 0.012, 0.065), color=visor_slot)
    # Brow gold trim band
    create_bmesh_box(bm, Vector((0, -0.120, z0 + 0.036)), (0.175, 0.035, 0.020), bevel_amt=0.004, color=gold)
    # Knight top crest (front-to-back fin)
    create_bmesh_box(bm, Vector((0, 0.010, z0 + 0.155)), (0.024, 0.215, 0.068), bevel_amt=0.006, color=gold)
    create_bmesh_box(bm, Vector((0, 0.010, z0 + 0.185)), (0.016, 0.180, 0.030), bevel_amt=0.004, color=(0.76, 0.18, 0.16, 0.0))
    return bm


def build_warrior_torso(ref_body, is_female):
    steel = (0.58, 0.62, 0.68, 0.0)
    dark = (0.28, 0.31, 0.37, 0.0)
    gold = (0.86, 0.70, 0.30, 0.0)

    z_min = 1.00 if is_female else 1.02
    z_max = 1.50 if is_female else 1.56
    bm = shell_from_ref_mesh(ref_body, 0.018, z_min, z_max, steel, trim_color=gold, decimate_ratio=0.52)

    z_chest = 1.32 if is_female else 1.37
    y_front = -0.145 if is_female else -0.140
    # Sculpted chest emblem plate
    create_bmesh_box(bm, Vector((0, y_front, z_chest)), (0.14, 0.030, 0.13), rot_euler=(0.12, 0, 0), bevel_amt=0.008, color=gold)
    create_bmesh_box(bm, Vector((0, y_front - 0.010, z_chest)), (0.09, 0.022, 0.09), rot_euler=(0.12, 0, 0), bevel_amt=0.005, color=dark)

    # Layered arched knight pauldrons (sleek plate shells, not balls)
    sx = 0.185 if is_female else 0.215
    sz = 1.440 if is_female else 1.490
    for sign in (-1.0, 1.0):
        create_pauldron_cap(bm, Vector((sign * sx, 0.005, sz)), (0.105, 0.108, 0.095), (0, sign * 0.32, 0), steel, gold)
        create_pauldron_cap(bm, Vector((sign * (sx + 0.024), 0.005, sz - 0.035)), (0.092, 0.095, 0.072), (0, sign * 0.48, 0), dark, gold)

    # Armored waist belt + gold buckle
    z_belt = 1.06 if is_female else 1.09
    create_bmesh_cylinder(bm, Vector((0, 0.005, z_belt)), 0.165 if is_female else 0.180, 0.160 if is_female else 0.175, 0.068, segs=16, color=dark)
    create_bmesh_box(bm, Vector((0, -0.168 if is_female else -0.180, z_belt)), (0.082, 0.032, 0.064), bevel_amt=0.005, color=gold)
    return bm


def build_warrior_legs(ref_legs, is_female):
    steel = (0.50, 0.54, 0.60, 0.0)
    gold = (0.86, 0.70, 0.30, 0.0)
    bm = shell_from_ref_mesh(ref_legs, 0.015, 0.45, 0.98, steel, trim_color=gold, decimate_ratio=0.65)
    # Sculpted knee cop plates
    kx = 0.095 if is_female else 0.105
    for sign in (-1.0, 1.0):
        create_bmesh_sphere(bm, Vector((sign * kx, -0.095, 0.515)), (0.062, 0.045, 0.068), segs=10, rings=6, color=gold)
    return bm


def build_warrior_boots(ref_feet, is_female):
    steel = (0.46, 0.50, 0.56, 0.0)
    gold = (0.84, 0.68, 0.28, 0.0)
    bm = shell_from_ref_mesh(ref_feet, 0.018, 0.01, 0.44, steel, trim_color=gold, decimate_ratio=0.55)
    return bm


def build_dragon_hat(is_female):
    bm = bmesh.new()
    z0 = 1.640 if is_female else 1.680
    obs = (0.16, 0.15, 0.20, 0.0)
    scale_col = (0.24, 0.22, 0.28, 0.0)
    gold = (0.92, 0.66, 0.22, 0.0)
    ember = (1.00, 0.46, 0.12, 0.95)  # Emissive dragon gem

    # Angular dragon helm dome
    create_bmesh_sphere(bm, Vector((0, 0.005, z0 + 0.032)), (0.122, 0.134, 0.124), segs=12, rings=8, color=obs)
    create_bmesh_cylinder(bm, Vector((0, 0.006, z0 - 0.030)), 0.116, 0.120, 0.098, segs=12, color=scale_col)
    # Sharp nasal guard & glowing forehead gem
    create_bmesh_box(bm, Vector((0, -0.122, z0 - 0.005)), (0.030, 0.028, 0.115), bevel_amt=0.005, color=gold)
    create_bmesh_sphere(bm, Vector((0, -0.132, z0 + 0.055)), (0.022, 0.018, 0.028), segs=8, rings=6, color=ember)
    # Sleek swept brow-wings (no boxy side blocks)
    for sign in (-1.0, 1.0):
        create_bmesh_box(bm, Vector((sign * 0.088, -0.098, z0 + 0.042)), (0.075, 0.024, 0.022), rot_euler=(0, sign * -0.25, sign * -0.35), bevel_amt=0.004, color=gold)

    # Twin curved dragon horns swept back & up!
    for sign in (-1.0, 1.0):
        pts = [
            Vector((sign * 0.095, -0.020, z0 + 0.065)),
            Vector((sign * 0.155,  0.035, z0 + 0.115)),
            Vector((sign * 0.195,  0.115, z0 + 0.175)),
            Vector((sign * 0.205,  0.205, z0 + 0.245)),
            Vector((sign * 0.185,  0.275, z0 + 0.300)),
        ]
        rads = [0.034, 0.028, 0.022, 0.014, 0.005]
        create_curved_horn(bm, Vector((0, 0, 0)), pts, rads, segs=8, color=obs, tip_color=gold)

    # Central dorsal crest spines
    for i in range(3):
        create_bmesh_box(bm, Vector((0, -0.02 + i * 0.065, z0 + 0.155 - i * 0.015)),
                         (0.018, 0.048, 0.065), rot_euler=(-0.45, 0, 0), bevel_amt=0.003, color=gold)
    return bm


def build_dragon_torso(ref_body, is_female):
    obs = (0.17, 0.16, 0.22, 0.0)
    gold = (0.92, 0.66, 0.22, 0.0)
    ember = (1.00, 0.48, 0.14, 0.95)

    z_min = 0.99 if is_female else 1.01
    z_max = 1.50 if is_female else 1.56
    bm = shell_from_ref_mesh(ref_body, 0.020, z_min, z_max, obs, trim_color=gold, decimate_ratio=0.50)

    # Glowing dragon core on chest (-Y)
    z_chest = 1.33 if is_female else 1.38
    y_front = -0.152 if is_female else -0.148
    create_bmesh_sphere(bm, Vector((0, y_front, z_chest)), (0.048, 0.024, 0.062), segs=8, rings=6, color=gold)
    create_bmesh_sphere(bm, Vector((0, y_front - 0.012, z_chest)), (0.030, 0.018, 0.042), segs=8, rings=6, color=ember)

    # Spiked arched dragon pauldrons
    sx = 0.188 if is_female else 0.218
    sz = 1.448 if is_female else 1.498
    for sign in (-1.0, 1.0):
        create_pauldron_cap(bm, Vector((sign * sx, 0.005, sz)), (0.110, 0.114, 0.092), (0, sign * 0.30, 0), obs, gold)
        # 2 curved spikes per shoulder
        for k, (dy, dz, rx) in enumerate([(-0.02, 0.068, 0.15), (0.04, 0.058, -0.25)]):
            pts = [
                Vector((sign * (sx + 0.015), dy, sz + dz * 0.4)),
                Vector((sign * (sx + 0.070), dy + 0.03, sz + dz + 0.04)),
                Vector((sign * (sx + 0.115), dy + 0.07, sz + dz + 0.085)),
            ]
            create_curved_horn(bm, Vector((0, 0, 0)), pts, [0.022, 0.013, 0.004], segs=6, color=obs, tip_color=gold)

    # 4 dorsal dragon ridge fins on the back (+Y)
    y_back = 0.155 if is_female else 0.165
    for i in range(4):
        z_fin = (1.42 if is_female else 1.47) - i * 0.095
        create_bmesh_box(bm, Vector((0, y_back + 0.025, z_fin)), (0.022, 0.075, 0.055),
                         rot_euler=(0.45, 0, 0), bevel_amt=0.004, color=gold)
    return bm


def build_dragon_legs(ref_legs, is_female):
    obs = (0.17, 0.16, 0.22, 0.0)
    gold = (0.92, 0.66, 0.22, 0.0)
    bm = shell_from_ref_mesh(ref_legs, 0.016, 0.45, 0.98, obs, trim_color=gold, decimate_ratio=0.65)
    kx = 0.095 if is_female else 0.105
    for sign in (-1.0, 1.0):
        create_bmesh_box(bm, Vector((sign * kx, -0.105, 0.52)), (0.055, 0.055, 0.085), rot_euler=(0.35, 0, 0), bevel_amt=0.006, color=gold)
    return bm


def build_dragon_boots(ref_feet, is_female):
    obs = (0.15, 0.14, 0.20, 0.0)
    gold = (0.92, 0.66, 0.22, 0.0)
    bm = shell_from_ref_mesh(ref_feet, 0.018, 0.01, 0.44, obs, trim_color=gold, decimate_ratio=0.55)
    # Heel dragon spurs (+Y)
    fx = 0.095 if is_female else 0.100
    for sign in (-1.0, 1.0):
        create_bmesh_cylinder(bm, Vector((sign * fx, 0.145, 0.10)), 0.018, 0.004, 0.085, segs=6, rot_euler=(-1.2, 0, 0), color=gold)
    return bm


def build_miner_helmet(is_female):
    bm = bmesh.new()
    z0 = 1.682 if is_female else 1.722
    yellow = (0.92, 0.70, 0.16, 0.0)
    bronze = (0.34, 0.26, 0.18, 0.0)
    lens = (1.00, 0.96, 0.72, 1.00)  # Full emissive lamp lens!

    # Rounded hard-hat dome
    create_bmesh_sphere(bm, Vector((0, 0.004, z0 + 0.032)), (0.125, 0.135, 0.105), segs=16, rings=10, color=yellow)
    # Protective brim
    create_bmesh_cylinder(bm, Vector((0, -0.015, z0 - 0.005)), 0.145, 0.132, 0.022, segs=16, color=yellow)
    # Top reinforcement ridge
    create_bmesh_box(bm, Vector((0, 0.004, z0 + 0.132)), (0.042, 0.185, 0.028), bevel_amt=0.005, color=bronze)
    # Headlamp housing + bright emissive lens on front (-Y)
    create_bmesh_cylinder(bm, Vector((0, -0.138, z0 + 0.048)), 0.038, 0.044, 0.055, segs=12, rot_euler=(math.pi * 0.5, 0, 0), color=bronze)
    create_bmesh_cylinder(bm, Vector((0, -0.166, z0 + 0.048)), 0.034, 0.034, 0.010, segs=12, rot_euler=(math.pi * 0.5, 0, 0), color=lens)
    return bm


def build_necklace(is_female, gem_color):
    bm = bmesh.new()
    gold = (0.92, 0.74, 0.28, 0.0)
    z_neck = 1.465 if is_female else 1.515
    y_front = -0.140 if is_female else -0.136

    # Collar chain ring hugging the upper chest / neck base
    segs = 18
    r_x = 0.095 if is_female else 0.105
    r_y = 0.105 if is_female else 0.112
    for i in range(segs):
        a0 = (2.0 * math.pi * i) / segs
        a1 = (2.0 * math.pi * (i + 1)) / segs
        am = 0.5 * (a0 + a1)
        dip = -0.045 * max(0.0, -math.sin(am))  # Dip forward onto chest (-Y)
        p = Vector((math.cos(am) * r_x, math.sin(am) * r_y, z_neck + dip))
        create_bmesh_sphere(bm, p, (0.011, 0.011, 0.011), segs=6, rings=4, color=gold)

    # Octagonal gold pendant bezel + glowing gem on center chest (-Y)
    p_med = Vector((0, y_front - 0.008, z_neck - 0.078))
    create_bmesh_cylinder(bm, p_med, 0.038, 0.034, 0.016, segs=8, rot_euler=(math.pi * 0.5 + 0.15, 0, 0), color=gold)
    create_bmesh_sphere(bm, p_med + Vector((0, -0.010, 0)), (0.025, 0.014, 0.030), segs=8, rings=6, color=gem_color)
    return bm


def build_ring(band_color, gem_color):
    """Stylized RPG ring centered at ring_01_r bone origin (in meters, scaled to 0.01 on export)."""
    bm = bmesh.new()
    # Slightly stylized thickness (~1.8cm diameter, 0.7cm band) so it's visible in 3rd-person
    segs = 14
    r = 0.014
    for i in range(segs):
        ang = (2.0 * math.pi * i) / segs
        p = Vector((math.cos(ang) * r, math.sin(ang) * r, 0.0))
        create_bmesh_sphere(bm, p, (0.0045, 0.0045, 0.0055), segs=6, rings=4, color=band_color)
    # Gem bezel + glowing gem on top of finger
    create_bmesh_cylinder(bm, Vector((0, r + 0.005, 0)), 0.009, 0.011, 0.008, segs=6, rot_euler=(math.pi * 0.5, 0, 0), color=band_color)
    create_bmesh_sphere(bm, Vector((0, r + 0.011, 0)), (0.009, 0.009, 0.010), segs=8, rings=6, color=gem_color)
    return bm


# ===================== EXPORT AWM2 =====================

def pack_bmesh_record(key, mode, bm, kd=None, bones=None, v_weights=None, rigid_bone_name=None):
    bmesh.ops.triangulate(bm, faces=bm.faces[:])
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces[:])
    bm.normal_update()

    col_layer = bm.loops.layers.color.verify()

    out_pos = []
    out_nrm = []
    out_col = []
    out_bw = []
    out_tris = []

    if mode == MODE_SKINNED and rigid_bone_name is not None:
        bone_names = [rigid_bone_name]
    elif mode == MODE_SKINNED:
        bone_names = list(bones)
    else:
        bone_names = ["ring_01_r"]

    # Emit per-face vertices (preserves crisp hard edges & exact per-face colors)
    for f in bm.faces:
        if len(f.loops) != 3:
            continue
        base_idx = len(out_pos)
        for lp in f.loops:
            v = lp.vert
            n = f.normal if f.normal.length > 1e-5 else v.normal
            c = lp[col_layer]
            # Keep exact Block Story vertex space (scale 0.01, same axes as GirlPlayer_rig.json!)
            # Note: since we built directly in GirlPlayer_rig.json*100 coordinates, we divide by 100 directly (NO X-flip!).
            out_pos.append((v.co.x * 0.01, v.co.y * 0.01, v.co.z * 0.01))
            out_nrm.append((n.x, n.y, n.z))
            out_col.append((
                max(0, min(255, int(c[0] * 255))),
                max(0, min(255, int(c[1] * 255))),
                max(0, min(255, int(c[2] * 255))),
                max(0, min(255, int(c[3] * 255))),
            ))
            if mode == MODE_SKINNED and rigid_bone_name is not None:
                out_bw.append([(0, 1.0), (0, 0.0), (0, 0.0), (0, 0.0)])
            elif mode == MODE_SKINNED:
                _, idx, _ = kd.find(v.co)
                out_bw.append(v_weights[idx])
            else:
                out_bw.append([(0, 1.0), (0, 0.0), (0, 0.0), (0, 0.0)])
        out_tris.extend((base_idx, base_idx + 1, base_idx + 2))

    return (key, mode, bone_names, out_pos, out_nrm, out_col, out_bw, out_tris)


def main():
    os.makedirs(RES_DIR, exist_ok=True)
    records = []

    for gender, rig_file in [("F", "GirlPlayer_rig.json"), ("M", "ManPlayer_rig.json")]:
        bpy.ops.wm.read_factory_settings(use_empty=True)
        rig = load_rig_json(rig_file)
        is_f = (gender == "F")

        ref_body, kd_body, bones_body, w_body = build_ref_mesh_and_kdtree(rig, "Body")

        # Only real 3D Jewelry (Necklaces) — NO fabricated procedural armors!
        for slot, bm, kd, bns, ws, rbone in [
            ("Neck:Life", build_necklace(is_f, (0.95, 0.16, 0.22, 0.92)), kd_body, bones_body, w_body, None),
            ("Neck:Spirit", build_necklace(is_f, (0.22, 0.78, 1.00, 0.95)), kd_body, bones_body, w_body, None),
        ]:
            key = f"{gender}:{slot}"
            rec = pack_bmesh_record(key, MODE_SKINNED, bm, kd, bns, ws, rigid_bone_name=rbone)
            bm.free()
            records.append(rec)
            print(f"Baked {key:18s}: {len(rec[3]):5d} verts, {len(rec[7])//3:5d} tris")

    # Rings (gender-independent, mounted directly on ring_01_r bone)
    for rname, bcol, gcol in [
        ("Ring:Basic",  (0.88, 0.72, 0.30, 0.0), (0.95, 0.95, 1.00, 0.80)),
        ("Ring:Air",    (0.76, 0.84, 0.92, 0.0), (0.45, 0.92, 1.00, 0.95)),
        ("Ring:Mistic", (0.72, 0.58, 0.90, 0.0), (0.78, 0.28, 1.00, 0.98)),
        ("Ring:Dragon", (0.22, 0.20, 0.26, 0.0), (1.00, 0.44, 0.12, 0.98)),
    ]:
        bm = build_ring(bcol, gcol)
        rec = pack_bmesh_record(rname, MODE_RIGID_RING01R, bm)
        bm.free()
        records.append(rec)
        print(f"Baked {rname:18s}: {len(rec[3]):5d} verts, {len(rec[7])//3:5d} tris")

    # Write AWM2 binary
    with open(OUT_BIN, "wb") as f:
        f.write(b"AWM2")
        f.write(struct.pack("<I", len(records)))
        for key, mode, bone_names, pos, nrm, col, bw, tris in records:
            kb = key.encode("utf-8")
            f.write(struct.pack("<HB", len(kb), mode))
            f.write(kb)

            f.write(struct.pack("<H", len(bone_names)))
            for bn in bone_names:
                bb = bn.encode("utf-8")
                f.write(struct.pack("<H", len(bb)))
                f.write(bb)

            f.write(struct.pack("<I", len(pos)))
            for i in range(len(pos)):
                f.write(struct.pack("<3f3f4B", pos[i][0], pos[i][1], pos[i][2],
                                    nrm[i][0], nrm[i][1], nrm[i][2],
                                    col[i][0], col[i][1], col[i][2], col[i][3]))
                b0, b1, b2, b3 = bw[i]
                f.write(struct.pack("<4B4f", b0[0], b1[0], b2[0], b3[0], b0[1], b1[1], b2[1], b3[1]))

            f.write(struct.pack("<I", len(tris)))
            for ti in tris:
                f.write(struct.pack("<H", ti))

    print(f"Wrote {OUT_BIN}: {os.path.getsize(OUT_BIN)} bytes ({len(records)} meshes)")


if __name__ == "__main__":
    main()
