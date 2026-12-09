"""
Render 4-view (Front / Profile R / Back 3/4 / Top-Down) Blender 4.5 Workbench/EEVEE preview sheets
of baked AWM2 armors & jewelry mounted on the real GirlPlayer and ManPlayer meshes.
"""
import bpy
import json
import math
import os
import struct
from mathutils import Vector

SCRATCH_RIGS = "/home/ultimaibrahim/.gemini/antigravity/brain/03d840b8-b0d5-4720-88c8-d33e7d64d600/scratch/game_models"
SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
BIN_PATH = os.path.normpath(os.path.join(SCRIPT_DIR, "..", "Resources", "wardrobe_armors.bin"))
OUT_DIR = "/home/ultimaibrahim/.gemini/antigravity/brain/406b02a2-86d5-4c54-ba33-f8a5a54f5884/scratch/wardrobe_previews"


def read_awm2(path):
    records = {}
    with open(path, "rb") as f:
        magic = f.read(4)
        assert magic == b"AWM2", f"Bad magic: {magic}"
        (count,) = struct.unpack("<I", f.read(4))
        for _ in range(count):
            klen, mode = struct.unpack("<HB", f.read(3))
            key = f.read(klen).decode("utf-8")
            (bcount,) = struct.unpack("<H", f.read(2))
            bones = []
            for _ in range(bcount):
                (blen,) = struct.unpack("<H", f.read(2))
                bones.append(f.read(blen).decode("utf-8"))
            (vcount,) = struct.unpack("<I", f.read(4))
            pos, nrm, col = [], [], []
            for _ in range(vcount):
                px, py, pz, nx, ny, nz, cr, cg, cb, ca = struct.unpack("<3f3f4B", f.read(28))
                f.read(20)  # skip bone weights
                pos.append((px * 100.0, py * 100.0, pz * 100.0))
                nrm.append((nx, ny, nz))
                col.append((cr / 255.0, cg / 255.0, cb / 255.0, 1.0))
            (tcount,) = struct.unpack("<I", f.read(4))
            tris = list(struct.unpack(f"<{tcount}H", f.read(tcount * 2)))
            records[key] = (mode, pos, col, tris)
    return records


def add_body_mesh(rig_file, hide_accessories=True):
    rig = json.load(open(os.path.join(SCRATCH_RIGS, rig_file), "r", encoding="utf-8"))
    mat_body = bpy.data.materials.new("BodyBase")
    mat_body.use_nodes = True
    bsdf = mat_body.node_tree.nodes.get("Principled BSDF")
    bsdf.inputs["Base Color"].default_value = (0.28, 0.25, 0.23, 1.0)
    bsdf.inputs["Roughness"].default_value = 0.85

    mat_skin = bpy.data.materials.new("HeadSkin")
    mat_skin.use_nodes = True
    bsdf2 = mat_skin.node_tree.nodes.get("Principled BSDF")
    bsdf2.inputs["Base Color"].default_value = (0.76, 0.58, 0.46, 1.0)
    bsdf2.inputs["Roughness"].default_value = 0.7

    for m in rig["meshes"]:
        mn = m["name"]
        if hide_accessories and any(k in mn for k in ("Hood", "Pauldron", "Belt", "Bracer")):
            continue
        verts = [(v[0] * 100.0, v[1] * 100.0, v[2] * 100.0) for v in m["verts"]]
        tris = m["tris"]
        faces = [tuple(t) for t in tris] if (tris and isinstance(tris[0], list)) else [(tris[i], tris[i+1], tris[i+2]) for i in range(0, len(tris)-2, 3)]
        me = bpy.data.meshes.new(mn)
        me.from_pydata(verts, [], faces)
        me.update()
        obj = bpy.data.objects.new(mn, me)
        bpy.context.collection.objects.link(obj)
        obj.data.materials.append(mat_skin if "Superhero" in mn or "SuperHero" in mn else mat_body)


def add_awm2_part(records, key):
    mode, pos, col, tris = records[key]
    faces = [(tris[i], tris[i + 1], tris[i + 2]) for i in range(0, len(tris) - 2, 3)]
    me = bpy.data.meshes.new(key)
    me.from_pydata(pos, [], faces)
    me.update()

    # Vertex color attribute
    vcol = me.color_attributes.new(name="Col", type='BYTE_COLOR', domain='CORNER')
    for poly in me.polygons:
        for li in poly.loop_indices:
            vi = me.loops[li].vertex_index
            vcol.data[li].color = col[vi]

    mat = bpy.data.materials.new(key + "_Mat")
    mat.use_nodes = True
    nt = mat.node_tree
    bsdf = nt.nodes.get("Principled BSDF")
    attr = nt.nodes.new("ShaderNodeVertexColor")
    attr.layer_name = "Col"
    nt.links.new(attr.outputs["Color"], bsdf.inputs["Base Color"])
    bsdf.inputs["Metallic"].default_value = 0.35
    bsdf.inputs["Roughness"].default_value = 0.42

    obj = bpy.data.objects.new(key, me)
    bpy.context.collection.objects.link(obj)
    obj.data.materials.append(mat)
    return obj


def setup_scene_and_render(out_sheet, rig_file, keys):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    scene = bpy.context.scene
    scene.render.engine = 'BLENDER_WORKBENCH'
    scene.display.shading.light = 'STUDIO'
    scene.display.shading.color_type = 'VERTEX'
    scene.render.resolution_x = 420
    scene.render.resolution_y = 480
    scene.render.image_settings.file_format = 'PNG'
    scene.world = bpy.data.worlds.new("W")
    scene.world.color = (0.12, 0.13, 0.16)

    add_body_mesh(rig_file, hide_accessories=True)
    records = read_awm2(BIN_PATH)
    for k in keys:
        if k in records:
            add_awm2_part(records, k)

    cam_data = bpy.data.cameras.new("Cam")
    cam_data.lens = 45.0
    cam = bpy.data.objects.new("Cam", cam_data)
    bpy.context.collection.objects.link(cam)
    scene.camera = cam

    target = Vector((0.0, 0.0, 0.98))
    views = [
        ("front", Vector((0.0, -2.55, 1.05))),
        ("profile", Vector((2.55, 0.0, 1.05))),
        ("back34", Vector((-1.95, 1.85, 1.20))),
        ("top", Vector((0.0, -1.30, 2.75))),
    ]

    imgs = []
    for tag, pos in views:
        cam.location = pos
        direction = target - pos
        cam.rotation_euler = direction.to_track_quat('-Z', 'Y').to_euler()
        p = os.path.join(OUT_DIR, f"_tmp_{tag}.png")
        scene.render.filepath = p
        bpy.ops.render.render(write_still=True)
        imgs.append(p)

    # Stitch 2x2 contact sheet using venv Python (which has Pillow)
    import subprocess
    venv_py = "/home/ultimaibrahim/.gemini/antigravity/brain/03d840b8-b0d5-4720-88c8-d33e7d64d600/scratch/game_models/venv/bin/python"
    stitch_code = (
        "from PIL import Image, ImageDraw; import sys; "
        "imgs=[Image.open(p) for p in sys.argv[1:5]]; w,h=imgs[0].size; "
        "sh=Image.new('RGB',(w*2,h*2),(24,24,28)); d=ImageDraw.Draw(sh); "
        "pos=[(0,0),(w,0),(0,h),(w,h)]; lbl=['FRONT','PROFILE R','BACK 3/4','TOP-DOWN']; "
        "[ (sh.paste(im,p), d.rectangle([p[0]+6,p[1]+6,p[0]+96,p[1]+26],fill=(15,15,18)), d.text((p[0]+12,p[1]+10),l,fill=(245,220,150))) for im,p,l in zip(imgs,pos,lbl) ]; "
        "sh.save(sys.argv[5])"
    )
    subprocess.run([venv_py, "-c", stitch_code, *imgs, out_sheet], check=True)
    print("Rendered:", out_sheet)


def main():
    os.makedirs(OUT_DIR, exist_ok=True)
    setup_scene_and_render(
        os.path.join(OUT_DIR, "girl_warrior.png"),
        "GirlPlayer_rig.json",
        ["F:Warrior:Hat", "F:Warrior:Torso", "F:Warrior:Legs", "F:Warrior:Boots"]
    )
    setup_scene_and_render(
        os.path.join(OUT_DIR, "man_warrior.png"),
        "ManPlayer_rig.json",
        ["M:Warrior:Hat", "M:Warrior:Torso", "M:Warrior:Legs", "M:Warrior:Boots"]
    )
    setup_scene_and_render(
        os.path.join(OUT_DIR, "girl_dragon.png"),
        "GirlPlayer_rig.json",
        ["F:Dragon:Hat", "F:Dragon:Torso", "F:Dragon:Legs", "F:Dragon:Boots"]
    )
    setup_scene_and_render(
        os.path.join(OUT_DIR, "man_dragon.png"),
        "ManPlayer_rig.json",
        ["M:Dragon:Hat", "M:Dragon:Torso", "M:Dragon:Legs", "M:Dragon:Boots"]
    )
    setup_scene_and_render(
        os.path.join(OUT_DIR, "girl_miner_neck.png"),
        "GirlPlayer_rig.json",
        ["F:Miner:Hat", "F:Neck:Life"]
    )


if __name__ == "__main__":
    main()
