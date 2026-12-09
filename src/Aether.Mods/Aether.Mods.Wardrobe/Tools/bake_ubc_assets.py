"""
Bake CC0 Quaternius Universal Base Characters[Standard].zip:
  - Superhero_Female_FullBody & Superhero_Male_FullBody (65-bone exact match)
  - 5 professional rigged hairstyles (Hair_Long, Hair_Buns, Hair_SimpleParted, Hair_Buzzed, Hair_Beard)
    calibrated for BOTH GirlPlayer and ManPlayer head heights!
  - Downscaled 512x512 albedo textures (ubc_hair1.png, ubc_hair2.png, ubc_body_f.png, ubc_body_m.png)

Outputs: Resources/ubc_meshes.bin (AWM1 format) + Resources/ubc_*.png
"""
import bpy
import bmesh
import os
import struct
import tempfile
import zipfile

ZIP_PATH = os.path.expanduser("~/Downloads/Universal Base Characters[Standard].zip")
SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
RES_DIR = os.path.normpath(os.path.join(SCRIPT_DIR, "..", "Resources"))
OUT_BIN = os.path.join(RES_DIR, "ubc_meshes.bin")

BASE_PREFIX = "Universal Base Characters[Standard]"

TEXTURES = [
    (f"{BASE_PREFIX}/Hairstyles/Textures/T_Hair_1_BaseColor.png", "ubc_hair1.png", 256),
    (f"{BASE_PREFIX}/Hairstyles/Textures/T_Hair_2_BaseColor.png", "ubc_hair2.png", 256),
    (f"{BASE_PREFIX}/Base Characters/Textures/T_Superhero_Female_Light_BaseColor.png", "ubc_body_f.png", 512),
    (f"{BASE_PREFIX}/Base Characters/Textures/T_Superhero_Male_Ligh.png", "ubc_body_m.png", 512),
    (f"{BASE_PREFIX}/Base Characters/Textures/T_Eye_Brown.png", "ubc_eyes.png", 128),
]

FULLBODY_ENTRIES = [
    ("F:FullBody", f"{BASE_PREFIX}/Base Characters/Unity/Superhero_Female_FullBody.fbx", "Superhero_Female"),
    ("F:Eyes",     f"{BASE_PREFIX}/Base Characters/Unity/Superhero_Female_FullBody.fbx", "Eyes"),
    ("F:Eyebrows", f"{BASE_PREFIX}/Base Characters/Unity/Superhero_Female_FullBody.fbx", "Eyebrows"),
    ("M:FullBody", f"{BASE_PREFIX}/Base Characters/Unity/Superhero_Male_FullBody.fbx", "SuperHero_Male"),
    ("M:Eyes",     f"{BASE_PREFIX}/Base Characters/Unity/Superhero_Male_FullBody.fbx", "Eyes"),
    ("M:Eyebrows", f"{BASE_PREFIX}/Base Characters/Unity/Superhero_Male_FullBody.fbx", "Eyebrows"),
]

# (key_suffix, fbx_filename, native_gender, z_delta_other_gender)
# Female head top is ~1.767m, Male head top is ~1.810m -> delta = +0.043m (F->M) or -0.043m (M->F)
HAIR_ENTRIES = [
    ("Long",   "Hair_Long.fbx",         "F", +0.043),
    ("Buns",   "Hair_Buns.fbx",         "F", +0.043),
    ("Parted", "Hair_SimpleParted.fbx", "M", -0.043),
    ("Buzzed", "Hair_Buzzed.fbx",       "M", -0.043),
    ("Beard",  "Hair_Beard.fbx",        "M", -0.043),
]


def export_mesh(obj, z_offset_m=0.0, normal_inflate_m=0.0):
    me = obj.data
    bm = bmesh.new()
    bm.from_mesh(me)
    bmesh.ops.triangulate(bm, faces=bm.faces[:])
    if normal_inflate_m > 0.0:
        bm.normal_update()
        for v in bm.verts:
            v.co += v.normal * normal_inflate_m
    tmp_me = bpy.data.meshes.new(obj.name + "_tri")
    bm.to_mesh(tmp_me)
    bm.free()

    vgroups = [vg.name for vg in obj.vertex_groups]
    orig_weights = []
    for v in me.vertices:
        pairs = []
        for g in v.groups:
            if g.weight > 1e-4 and g.group < len(vgroups):
                pairs.append((g.group, float(g.weight)))
        pairs.sort(key=lambda p: p[1], reverse=True)
        pairs = pairs[:4]
        total = sum(w for _, w in pairs)
        if total > 1e-6:
            pairs = [(idx, w / total) for idx, w in pairs]
        else:
            pairs = [(0, 1.0)]
        while len(pairs) < 4:
            pairs.append((0, 0.0))
        orig_weights.append(pairs)

    uv_layer = tmp_me.uv_layers.active.data if tmp_me.uv_layers.active else None

    vert_map = {}
    out_pos, out_nrm, out_uv, out_bw, out_tris = [], [], [], [], []

    for poly in tmp_me.polygons:
        if len(poly.loop_indices) != 3:
            continue
        tri = []
        for li in poly.loop_indices:
            loop = tmp_me.loops[li]
            vi = loop.vertex_index
            v = tmp_me.vertices[vi]
            n = v.normal
            uv = uv_layer[li].uv if uv_layer else (0.0, 0.0)
            key = (vi, round(uv[0], 4), round(uv[1], 4))
            idx = vert_map.get(key)
            if idx is None:
                idx = len(out_pos)
                vert_map[key] = idx
                # Exact Quaternius Blender -> Block Story Unity transform: (-x*0.01, y*0.01, (z+dz)*0.01)
                out_pos.append((-v.co.x * 0.01, v.co.y * 0.01, (v.co.z + z_offset_m) * 0.01))
                out_nrm.append((-n.x, n.y, n.z))
                out_uv.append((uv[0], uv[1]))
                out_bw.append(orig_weights[vi] if vi < len(orig_weights) else [(0, 1.0), (0, 0.0), (0, 0.0), (0, 0.0)])
            tri.append(idx)
        out_tris.extend((tri[0], tri[2], tri[1]))

    bpy.data.meshes.remove(tmp_me)
    return vgroups, out_pos, out_nrm, out_uv, out_bw, out_tris


def main():
    os.makedirs(RES_DIR, exist_ok=True)
    records = []

    with tempfile.TemporaryDirectory() as td:
        with zipfile.ZipFile(ZIP_PATH) as z:
            # 1. Textures
            for src_entry, out_name, size in TEXTURES:
                z.extract(src_entry, td)
                img = bpy.data.images.load(os.path.join(td, src_entry))
                img.scale(size, size)
                out_p = os.path.join(RES_DIR, out_name)
                img.filepath_raw = out_p
                img.file_format = "PNG"
                img.save()
                print(f"Saved {out_name}: {os.path.getsize(out_p)} bytes ({size}x{size})")

            # 2. FullBody Female & Male
            for rec_key, fbx_entry, mesh_name in FULLBODY_ENTRIES:
                z.extract(fbx_entry, td)
                bpy.ops.wm.read_factory_settings(use_empty=True)
                bpy.ops.import_scene.fbx(filepath=os.path.join(td, fbx_entry))
                obj = bpy.data.objects.get(mesh_name)
                if obj is None:
                    raise RuntimeError(f"Mesh {mesh_name} not found in {fbx_entry}")
                vgroups, pos, nrm, uv, bw, tris = export_mesh(obj, 0.0)
                records.append((rec_key, vgroups, pos, nrm, uv, bw, tris))
                print(f"Baked {rec_key:16s}: {len(pos):5d} verts, {len(tris)//3:5d} tris, {len(vgroups)} bones")

            # 3. Hairstyles (baked for BOTH F and M with exact head-height calibration)
            for suffix, fname, native_g, other_dz in HAIR_ENTRIES:
                fbx_entry = f"{BASE_PREFIX}/Hairstyles/Rigged to Head Bone/FBX (Unity)/{fname}"
                z.extract(fbx_entry, td)
                bpy.ops.wm.read_factory_settings(use_empty=True)
                bpy.ops.import_scene.fbx(filepath=os.path.join(td, fbx_entry))
                mesh_objs = [o for o in bpy.data.objects if o.type == "MESH"]
                obj = mesh_objs[0]

                # Also use dedicated Hair_BuzzedFemale for F:Hair:Buzzed
                for g in ("F", "M"):
                    if suffix == "Buzzed" and g == "F":
                        continue
                    dz = 0.0 if g == native_g else other_dz
                    inflate = 0.0035 if suffix == "Buzzed" else 0.0
                    rec_key = f"{g}:Hair:{suffix}"
                    vgroups, pos, nrm, uv, bw, tris = export_mesh(obj, dz, inflate)
                    records.append((rec_key, vgroups, pos, nrm, uv, bw, tris))
                    print(f"Baked {rec_key:16s}: {len(pos):5d} verts, {len(tris)//3:5d} tris (dz={dz:+.3f}m, inf={inflate:.4f})")

            # Dedicated Hair_BuzzedFemale for F:Hair:Buzzed (with +3.5mm inflate to eliminate skull Z-fighting)
            bf_entry = f"{BASE_PREFIX}/Hairstyles/Rigged to Head Bone/FBX (Unity)/Hair_BuzzedFemale.fbx"
            z.extract(bf_entry, td)
            bpy.ops.wm.read_factory_settings(use_empty=True)
            bpy.ops.import_scene.fbx(filepath=os.path.join(td, bf_entry))
            obj = [o for o in bpy.data.objects if o.type == "MESH"][0]
            vgroups, pos, nrm, uv, bw, tris = export_mesh(obj, 0.0, 0.0035)
            records.append(("F:Hair:Buzzed", vgroups, pos, nrm, uv, bw, tris))
            print(f"Baked {'F:Hair:Buzzed':16s}: {len(pos):5d} verts, {len(tris)//3:5d} tris (native)")

    # Write AWM1 binary
    with open(OUT_BIN, "wb") as f:
        f.write(b"AWM1")
        f.write(struct.pack("<I", len(records)))
        for key, vgroups, pos, nrm, uv, bw, tris in records:
            kb = key.encode("utf-8")
            f.write(struct.pack("<H", len(kb)))
            f.write(kb)

            f.write(struct.pack("<H", len(vgroups)))
            for bn in vgroups:
                bb = bn.encode("utf-8")
                f.write(struct.pack("<H", len(bb)))
                f.write(bb)

            f.write(struct.pack("<I", len(pos)))
            for i in range(len(pos)):
                f.write(struct.pack("<3f3f2f", pos[i][0], pos[i][1], pos[i][2],
                                    nrm[i][0], nrm[i][1], nrm[i][2], uv[i][0], uv[i][1]))
                b0, b1, b2, b3 = bw[i]
                f.write(struct.pack("<4B4f", b0[0], b1[0], b2[0], b3[0], b0[1], b1[1], b2[1], b3[1]))

            f.write(struct.pack("<I", len(tris)))
            for ti in tris:
                f.write(struct.pack("<H", ti))

    print(f"Wrote {OUT_BIN}: {os.path.getsize(OUT_BIN)} bytes ({len(records)} meshes)")


if __name__ == "__main__":
    main()
