"""
Bake CC0 Quaternius Peasant outfit (Female & Male: Body, Arms, Legs, Feet) into a compact
binary mesh pack (Resources/peasant_meshes.bin) + 512x512 albedo texture (Resources/peasant_albedo.png)
for Aether.Mods.Wardrobe runtime SkinnedMeshRenderer swapping.

Run with Blender 4.5:
  /home/ultimaibrahim/.local/bin/blender --background --python \
    "aether-loader/src/Aether.Mods/Aether.Mods.Wardrobe/Tools/bake_peasant_outfit.py"
"""
import bpy
import bmesh
import os
import struct
import tempfile
import zipfile

ZIP_PATH = os.path.expanduser("~/Downloads/oldDownloads/cc0_blockstory_kit/quaternius_fantasy_outfits.zip")
SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
RES_DIR = os.path.normpath(os.path.join(SCRIPT_DIR, "..", "Resources"))
OUT_BIN = os.path.join(RES_DIR, "peasant_meshes.bin")
OUT_TEX = os.path.join(RES_DIR, "peasant_albedo.png")

FBX_ENTRIES = [
    ("F", "Modular Character Outfits - Fantasy[Standard]/Exports/FBX (Unity)/Outfits/Female_Peasant.fbx"),
    ("M", "Modular Character Outfits - Fantasy[Standard]/Exports/FBX (Unity)/Outfits/Male_Peasant.fbx"),
]
TEX_ENTRY = "Modular Character Outfits - Fantasy[Standard]/Exports/glTF (Godot-Unreal)/Modular Parts/T_Peasant_BaseColor.png"

ROLE_MAP = {
    "Body": "Torso",
    "Arms": "Arms",
    "Legs": "Legs",
    "Feet": "Boots",
}


def classify_part(obj_name: str):
    for suffix, role in ROLE_MAP.items():
        if obj_name.endswith("_" + suffix):
            return role
    return None


def export_mesh(obj):
    me = obj.data
    # Triangulate copy in bmesh so UVs & loops are clean
    bm = bmesh.new()
    bm.from_mesh(me)
    bmesh.ops.triangulate(bm, faces=bm.faces[:])
    tmp_me = bpy.data.meshes.new(obj.name + "_tri")
    bm.to_mesh(tmp_me)
    bm.free()

    # Collect vertex group names (bone names)
    vgroups = [vg.name for vg in obj.vertex_groups]

    # Pre-read per-original-vertex 4 strongest bone weights from source mesh
    # Note: bmesh.ops.triangulate preserves vertex indices 1:1 with me.vertices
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
        while len(pairs) < 4:
            pairs.append((0, 0.0))
        orig_weights.append(pairs)

    uv_layer = tmp_me.uv_layers.active.data if tmp_me.uv_layers.active else None

    # Deduplicate by (vert_index, rounded_uv, rounded_normal) for compact indexed mesh
    vert_map = {}
    out_pos = []
    out_nrm = []
    out_uv = []
    out_bw = []
    out_tris = []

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
                # Exact Quaternius Blender -> Block Story Unity transform: (-x*0.01, y*0.01, z*0.01)
                out_pos.append((-v.co.x * 0.01, v.co.y * 0.01, v.co.z * 0.01))
                out_nrm.append((-n.x, n.y, n.z))
                out_uv.append((uv[0], uv[1]))
                out_bw.append(orig_weights[vi] if vi < len(orig_weights) else [(0, 1.0), (0, 0.0), (0, 0.0), (0, 0.0)])
            tri.append(idx)
        # Flip winding for X-mirror (RH -> LH)
        out_tris.extend((tri[0], tri[2], tri[1]))

    bpy.data.meshes.remove(tmp_me)
    return vgroups, out_pos, out_nrm, out_uv, out_bw, out_tris


def main():
    os.makedirs(RES_DIR, exist_ok=True)
    records = []

    with tempfile.TemporaryDirectory() as td:
        with zipfile.ZipFile(ZIP_PATH) as z:
            # 1. Extract & downscale albedo texture to 512x512
            z.extract(TEX_ENTRY, td)
            src_tex = os.path.join(td, TEX_ENTRY)
            img = bpy.data.images.load(src_tex)
            img.scale(512, 512)
            img.filepath_raw = OUT_TEX
            img.file_format = "PNG"
            img.save()
            print(f"Saved texture: {OUT_TEX} ({os.path.getsize(OUT_TEX)} bytes)")

            # 2. Extract & bake Female and Male Peasant meshes
            for gender, entry in FBX_ENTRIES:
                z.extract(entry, td)
                fbx_path = os.path.join(td, entry)
                bpy.ops.wm.read_factory_settings(use_empty=True)
                bpy.ops.import_scene.fbx(filepath=fbx_path)
                for obj in bpy.data.objects:
                    if obj.type != "MESH":
                        continue
                    role = classify_part(obj.name)
                    if not role:
                        continue
                    key = f"{gender}:{role}"
                    vgroups, pos, nrm, uv, bw, tris = export_mesh(obj)
                    records.append((key, vgroups, pos, nrm, uv, bw, tris))
                    print(f"Baked {key:10s} ({obj.name}): {len(pos)} verts, {len(tris)//3} tris, {len(vgroups)} bone groups")

    # Write compact binary:
    # Header: b'AWM1', uint32 recordCount
    # Per record:
    #   utf8 string key (uint16 len + bytes)
    #   uint16 boneCount + boneNames (uint16 len + bytes)
    #   uint32 vertCount + pos(3f) + nrm(3f) + uv(2f) + bw(4B idx + 4f weight)
    #   uint32 triIndexCount + uint16[] indices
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
