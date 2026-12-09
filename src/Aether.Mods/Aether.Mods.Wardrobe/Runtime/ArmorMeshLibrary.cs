using System;
using System.Collections.Generic;
using System.IO;
using System.Reflection;
using System.Text;
using UnityEngine;

namespace Aether.Mods.Wardrobe
{
    /// <summary>
    /// Loads baked 3D sculpted armor &amp; jewelry meshes from embedded Resources/wardrobe_armors.bin (AWM2 format)
    /// and builds double-sided Unity Meshes remapped 1:1 to Block Story's 65-bone SkinnedMeshRenderer bindposes.
    /// </summary>
    internal sealed class ArmorMeshLibrary
    {
        public sealed class Record
        {
            public string Key;
            public byte Mode; // 0=Skinned65, 2=RigidRing01R
            public string[] BoneNames;
            public Vector3[] Positions;
            public Vector3[] Normals;
            public Color32[] Colors;
            public byte[] BoneIdx0, BoneIdx1, BoneIdx2, BoneIdx3;
            public float[] Weight0, Weight1, Weight2, Weight3;
            public int[] Triangles;
        }

        private static Dictionary<string, Record> _records;
        private static bool _loaded;

        public static bool TryGet(string key, out Record rec)
        {
            EnsureLoaded();
            if (_records != null && _records.TryGetValue(key, out rec))
                return true;
            rec = null;
            return false;
        }

        public static Mesh BuildSkinnedMesh(Record rec, SkinnedMeshRenderer refSmr)
        {
            if (rec == null || refSmr == null || refSmr.sharedMesh == null) return null;
            Transform[] smrBones = refSmr.bones;
            if (smrBones == null || smrBones.Length == 0) return null;

            var boneIndexByName = new Dictionary<string, int>(smrBones.Length, StringComparer.OrdinalIgnoreCase);
            for (int i = 0; i < smrBones.Length; i++)
            {
                if (smrBones[i] != null && !boneIndexByName.ContainsKey(smrBones[i].name))
                    boneIndexByName[smrBones[i].name] = i;
            }

            int fallback = boneIndexByName.TryGetValue("spine_02", out int sp) ? sp
                : (boneIndexByName.TryGetValue("pelvis", out int pel) ? pel : 0);

            int[] remap = new int[rec.BoneNames.Length];
            for (int i = 0; i < rec.BoneNames.Length; i++)
            {
                remap[i] = boneIndexByName.TryGetValue(rec.BoneNames[i], out int idx) ? idx : fallback;
            }

            int vCount = rec.Positions.Length;
            var dsPos = new Vector3[vCount * 2];
            var dsNrm = new Vector3[vCount * 2];
            var dsCol = new Color32[vCount * 2];
            var dsWeights = new BoneWeight[vCount * 2];

            for (int i = 0; i < vCount; i++)
            {
                int b0 = rec.BoneIdx0[i] < remap.Length ? remap[rec.BoneIdx0[i]] : fallback;
                int b1 = rec.BoneIdx1[i] < remap.Length ? remap[rec.BoneIdx1[i]] : fallback;
                int b2 = rec.BoneIdx2[i] < remap.Length ? remap[rec.BoneIdx2[i]] : fallback;
                int b3 = rec.BoneIdx3[i] < remap.Length ? remap[rec.BoneIdx3[i]] : fallback;
                var bw = new BoneWeight
                {
                    boneIndex0 = b0, weight0 = rec.Weight0[i],
                    boneIndex1 = b1, weight1 = rec.Weight1[i],
                    boneIndex2 = b2, weight2 = rec.Weight2[i],
                    boneIndex3 = b3, weight3 = rec.Weight3[i]
                };

                Color32 c = rec.Colors[i];
                // Keep full alpha=255 for opaque vertex-color shaders (emissive hint encoded in original a)
                Color32 opaqueC = new Color32(c.r, c.g, c.b, 255);
                Color32 backC = new Color32((byte)(c.r * 0.78f), (byte)(c.g * 0.78f), (byte)(c.b * 0.78f), 255);

                dsPos[i] = rec.Positions[i];
                dsNrm[i] = rec.Normals[i];
                dsCol[i] = opaqueC;
                dsWeights[i] = bw;

                int back = vCount + i;
                dsPos[back] = rec.Positions[i];
                dsNrm[back] = -rec.Normals[i];
                dsCol[back] = backC;
                dsWeights[back] = bw;
            }

            int tLen = rec.Triangles.Length;
            var dsTris = new int[tLen * 2];
            for (int i = 0; i < tLen; i += 3)
            {
                dsTris[i] = rec.Triangles[i];
                dsTris[i + 1] = rec.Triangles[i + 1];
                dsTris[i + 2] = rec.Triangles[i + 2];

                dsTris[tLen + i] = vCount + rec.Triangles[i];
                dsTris[tLen + i + 1] = vCount + rec.Triangles[i + 2];
                dsTris[tLen + i + 2] = vCount + rec.Triangles[i + 1];
            }

            var mesh = new Mesh
            {
                name = $"AetherWardrobe_AWM2_{rec.Key}",
                hideFlags = HideFlags.HideAndDontSave
            };
            mesh.vertices = dsPos;
            mesh.normals = dsNrm;
            mesh.colors32 = dsCol;
            mesh.triangles = dsTris;
            mesh.boneWeights = dsWeights;
            mesh.bindposes = refSmr.sharedMesh.bindposes;
            mesh.RecalculateBounds();
            return mesh;
        }

        public static Mesh BuildRigidMesh(Record rec, float scaleFactor = 100f)
        {
            if (rec == null) return null;
            int vCount = rec.Positions.Length;
            var pos = new Vector3[vCount];
            var col = new Color32[vCount];
            for (int i = 0; i < vCount; i++)
            {
                pos[i] = rec.Positions[i] * scaleFactor;
                Color32 c = rec.Colors[i];
                col[i] = new Color32(c.r, c.g, c.b, 255);
            }

            var mesh = new Mesh
            {
                name = $"AetherWardrobe_Rigid_{rec.Key}",
                hideFlags = HideFlags.HideAndDontSave
            };
            mesh.vertices = pos;
            mesh.normals = rec.Normals;
            mesh.colors32 = col;
            mesh.triangles = rec.Triangles;
            mesh.RecalculateBounds();
            return mesh;
        }

        private static void EnsureLoaded()
        {
            if (_loaded) return;
            _loaded = true;
            _records = new Dictionary<string, Record>(32, StringComparer.OrdinalIgnoreCase);

            Assembly asm = typeof(ArmorMeshLibrary).Assembly;
            string[] names = asm.GetManifestResourceNames();
            Stream stream = null;
            for (int i = 0; i < names.Length; i++)
            {
                if (names[i].EndsWith("wardrobe_armors.bin", StringComparison.OrdinalIgnoreCase))
                {
                    stream = asm.GetManifestResourceStream(names[i]);
                    break;
                }
            }
            if (stream == null) return;

            using (stream)
            using (var br = new BinaryReader(stream, Encoding.UTF8))
            {
                byte[] magic = br.ReadBytes(4);
                if (magic.Length < 4 || magic[0] != 'A' || magic[1] != 'W' || magic[2] != 'M' || magic[3] != '2')
                    return;

                uint count = br.ReadUInt32();
                for (uint r = 0; r < count; r++)
                {
                    var rec = new Record();
                    ushort keyLen = br.ReadUInt16();
                    rec.Mode = br.ReadByte();
                    rec.Key = Encoding.UTF8.GetString(br.ReadBytes(keyLen));

                    ushort bCount = br.ReadUInt16();
                    rec.BoneNames = new string[bCount];
                    for (int b = 0; b < bCount; b++)
                    {
                        ushort blen = br.ReadUInt16();
                        rec.BoneNames[b] = Encoding.UTF8.GetString(br.ReadBytes(blen));
                    }

                    uint vCount = br.ReadUInt32();
                    rec.Positions = new Vector3[vCount];
                    rec.Normals = new Vector3[vCount];
                    rec.Colors = new Color32[vCount];
                    rec.BoneIdx0 = new byte[vCount];
                    rec.BoneIdx1 = new byte[vCount];
                    rec.BoneIdx2 = new byte[vCount];
                    rec.BoneIdx3 = new byte[vCount];
                    rec.Weight0 = new float[vCount];
                    rec.Weight1 = new float[vCount];
                    rec.Weight2 = new float[vCount];
                    rec.Weight3 = new float[vCount];

                    for (uint v = 0; v < vCount; v++)
                    {
                        rec.Positions[v] = new Vector3(br.ReadSingle(), br.ReadSingle(), br.ReadSingle());
                        rec.Normals[v] = new Vector3(br.ReadSingle(), br.ReadSingle(), br.ReadSingle());
                        rec.Colors[v] = new Color32(br.ReadByte(), br.ReadByte(), br.ReadByte(), br.ReadByte());
                        rec.BoneIdx0[v] = br.ReadByte();
                        rec.BoneIdx1[v] = br.ReadByte();
                        rec.BoneIdx2[v] = br.ReadByte();
                        rec.BoneIdx3[v] = br.ReadByte();
                        rec.Weight0[v] = br.ReadSingle();
                        rec.Weight1[v] = br.ReadSingle();
                        rec.Weight2[v] = br.ReadSingle();
                        rec.Weight3[v] = br.ReadSingle();
                    }

                    uint tCount = br.ReadUInt32();
                    rec.Triangles = new int[tCount];
                    for (uint t = 0; t < tCount; t++)
                        rec.Triangles[t] = br.ReadUInt16();

                    _records[rec.Key] = rec;
                }
            }

            WardrobeTelemetry.Log("AWM2", $"Loaded {_records.Count} baked 3D armor & jewelry meshes from wardrobe_armors.bin.");
        }
    }
}
