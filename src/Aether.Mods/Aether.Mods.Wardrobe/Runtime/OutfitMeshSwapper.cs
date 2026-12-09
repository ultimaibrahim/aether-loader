using System;
using System.Collections.Generic;
using System.IO;
using System.Reflection;
using System.Text;
using UnityEngine;
using UObject = UnityEngine.Object;

namespace Aether.Mods.Wardrobe
{
    /// <summary>
    /// Swaps the player's structural SkinnedMeshRenderers (Torso, Arms, Legs, Boots) between
    /// Block Story's vanilla Ranger outfit and the CC0 Quaternius Peasant ("unarmored base") outfit
    /// baked into embedded Resources/peasant_meshes.bin, reusing the rig's exact 65-bone bindposes.
    /// </summary>
    internal sealed class OutfitMeshSwapper
    {
        private sealed class BakedMeshRecord
        {
            public string Key;
            public string[] BoneNames;
            public Vector3[] Positions;
            public Vector3[] Normals;
            public Vector2[] Uvs;
            public byte[] BoneIdx0, BoneIdx1, BoneIdx2, BoneIdx3;
            public float[] Weight0, Weight1, Weight2, Weight3;
            public int[] Triangles;
        }

        private static Dictionary<string, BakedMeshRecord> _records;
        private static Texture2D _peasantTex;
        private static bool _loadedResources;

        private readonly Dictionary<SkinnedMeshRenderer, Mesh> _originalMeshes = new Dictionary<SkinnedMeshRenderer, Mesh>();
        private readonly Dictionary<SkinnedMeshRenderer, Mesh> _builtSwappedMeshes = new Dictionary<SkinnedMeshRenderer, Mesh>();
        private Material _peasantMaterial;
        private bool _isPeasantActive;

        public bool IsPeasantActive => _isPeasantActive;
        public Material PeasantMaterial => _peasantMaterial;

        public void ResetForNewRig()
        {
            RestoreOriginalMeshes();
            DestroyBuiltMeshes();
            _originalMeshes.Clear();
            _isPeasantActive = false;
        }

        public void Dispose()
        {
            RestoreOriginalMeshes();
            DestroyBuiltMeshes();
            _originalMeshes.Clear();
            if (_peasantMaterial != null) { try { UObject.Destroy(_peasantMaterial); } catch { } _peasantMaterial = null; }
            _isPeasantActive = false;
        }

        /// <summary>
        /// Applies or restores the CC0 Peasant base outfit. Returns true if any SkinnedMeshRenderer changed.
        /// </summary>
        public bool Apply(PlayerRigBinder rig)
        {
            if (rig == null || !rig.IsBound) return false;

            bool wantPeasant = WardrobeConfig.Enabled.Value
                && string.Equals(WardrobeConfig.BaseOutfitMode.Value, "Peasant", StringComparison.OrdinalIgnoreCase);

            if (!wantPeasant)
            {
                if (_isPeasantActive)
                {
                    RestoreOriginalMeshes();
                    _isPeasantActive = false;
                    return true;
                }
                return false;
            }

            EnsureResourcesLoaded();
            if (_records == null || _records.Count == 0) return false;

            if (_peasantMaterial == null)
                _peasantMaterial = CreatePeasantMaterial();

            string genderPrefix = rig.IsFemale ? "F:" : "M:";
            bool changed = false;

            for (int i = 0; i < rig.Parts.Count; i++)
            {
                var (smr, role) = rig.Parts[i];
                if (smr == null) continue;

                // Only swap the 4 structural clothing pieces (BodyBase = head stays untouched!)
                string roleKey = RoleToKey(role);
                if (roleKey == null) continue;

                if (!_originalMeshes.ContainsKey(smr))
                    _originalMeshes[smr] = smr.sharedMesh;

                if (!_builtSwappedMeshes.TryGetValue(smr, out Mesh swapped) || swapped == null)
                {
                    if (_records.TryGetValue(genderPrefix + roleKey, out BakedMeshRecord rec))
                    {
                        swapped = BuildRemappedMesh(rec, smr, _originalMeshes[smr]);
                        if (swapped != null)
                            _builtSwappedMeshes[smr] = swapped;
                    }
                }

                if (swapped != null && smr.sharedMesh != swapped)
                {
                    smr.sharedMesh = swapped;
                    changed = true;
                }
            }

            _isPeasantActive = true;
            return changed;
        }

        private static string RoleToKey(BodyPartRole role)
        {
            switch (role)
            {
                case BodyPartRole.Torso: return "Torso";
                case BodyPartRole.Arms: return "Arms";
                case BodyPartRole.Legs: return "Legs";
                case BodyPartRole.Boots: return "Boots";
                default: return null;
            }
        }

        private static Mesh BuildRemappedMesh(BakedMeshRecord rec, SkinnedMeshRenderer smr, Mesh origMesh)
        {
            if (rec == null || smr == null || origMesh == null) return null;
            Transform[] smrBones = smr.bones;
            if (smrBones == null || smrBones.Length == 0) return null;

            // Map leaf bone name (case-insensitive) -> index in smr.bones
            var boneIndexByName = new Dictionary<string, int>(smrBones.Length, StringComparer.OrdinalIgnoreCase);
            for (int i = 0; i < smrBones.Length; i++)
            {
                if (smrBones[i] != null && !boneIndexByName.ContainsKey(smrBones[i].name))
                    boneIndexByName[smrBones[i].name] = i;
            }

            // Remap table from baked vertex group index -> smr.bones index
            int[] remap = new int[rec.BoneNames.Length];
            int fallback = boneIndexByName.TryGetValue("pelvis", out int pelIdx) ? pelIdx : 0;
            for (int i = 0; i < rec.BoneNames.Length; i++)
            {
                remap[i] = boneIndexByName.TryGetValue(rec.BoneNames[i], out int mapped) ? mapped : fallback;
            }

            int vCount = rec.Positions.Length;
            var weights = new BoneWeight[vCount];
            for (int i = 0; i < vCount; i++)
            {
                int b0 = rec.BoneIdx0[i] < remap.Length ? remap[rec.BoneIdx0[i]] : fallback;
                int b1 = rec.BoneIdx1[i] < remap.Length ? remap[rec.BoneIdx1[i]] : fallback;
                int b2 = rec.BoneIdx2[i] < remap.Length ? remap[rec.BoneIdx2[i]] : fallback;
                int b3 = rec.BoneIdx3[i] < remap.Length ? remap[rec.BoneIdx3[i]] : fallback;
                weights[i] = new BoneWeight
                {
                    boneIndex0 = b0, weight0 = rec.Weight0[i],
                    boneIndex1 = b1, weight1 = rec.Weight1[i],
                    boneIndex2 = b2, weight2 = rec.Weight2[i],
                    boneIndex3 = b3, weight3 = rec.Weight3[i]
                };
            }

            // Build double-sided geometry so sleeves, hems and collars never look hollow from low/high angles
            var dsPos = new Vector3[vCount * 2];
            var dsNrm = new Vector3[vCount * 2];
            var dsUv = new Vector2[vCount * 2];
            var dsWeights = new BoneWeight[vCount * 2];
            for (int i = 0; i < vCount; i++)
            {
                dsPos[i] = rec.Positions[i];
                dsNrm[i] = rec.Normals[i];
                dsUv[i] = rec.Uvs[i];
                dsWeights[i] = weights[i];

                int b = vCount + i;
                dsPos[b] = rec.Positions[i];
                dsNrm[b] = -rec.Normals[i];
                dsUv[b] = rec.Uvs[i];
                dsWeights[b] = weights[i];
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
                name = $"AetherWardrobe_Peasant_{rec.Key}",
                hideFlags = HideFlags.HideAndDontSave
            };
            mesh.vertices = dsPos;
            mesh.normals = dsNrm;
            mesh.uv = dsUv;
            mesh.triangles = dsTris;
            mesh.boneWeights = dsWeights;
            mesh.bindposes = origMesh.bindposes;
            mesh.RecalculateBounds();
            return mesh;
        }

        private void RestoreOriginalMeshes()
        {
            foreach (var kv in _originalMeshes)
            {
                if (kv.Key != null && kv.Value != null)
                {
                    try { kv.Key.sharedMesh = kv.Value; } catch { }
                }
            }
        }

        private void DestroyBuiltMeshes()
        {
            foreach (var kv in _builtSwappedMeshes)
            {
                if (kv.Value != null) try { UObject.Destroy(kv.Value); } catch { }
            }
            _builtSwappedMeshes.Clear();
        }

        private static Material CreatePeasantMaterial()
        {
            Shader sh = Shader.Find("Standard") ?? Shader.Find("Legacy Shaders/Diffuse") ?? Shader.Find("Diffuse");
            var mat = new Material(sh)
            {
                name = "AetherWardrobe_PeasantMat",
                hideFlags = HideFlags.HideAndDontSave,
                color = Color.white,
                mainTexture = _peasantTex
            };
            if (mat.HasProperty("_Glossiness")) mat.SetFloat("_Glossiness", 0.08f);
            if (mat.HasProperty("_Metallic")) mat.SetFloat("_Metallic", 0.0f);
            return mat;
        }

        private static void EnsureResourcesLoaded()
        {
            if (_loadedResources) return;
            _loadedResources = true;
            _records = new Dictionary<string, BakedMeshRecord>(8, StringComparer.OrdinalIgnoreCase);

            Assembly asm = typeof(OutfitMeshSwapper).Assembly;

            // Load embedded 512x512 Peasant albedo texture
            using (Stream ts = FindEmbeddedStream(asm, "peasant_albedo.png"))
            {
                if (ts != null)
                {
                    using (var ms = new MemoryStream())
                    {
                        ts.CopyTo(ms);
                        var tex = new Texture2D(2, 2, TextureFormat.RGBA32, true)
                        {
                            name = "AetherWardrobe_PeasantAlbedo",
                            hideFlags = HideFlags.HideAndDontSave
                        };
                        if (tex.LoadImage(ms.ToArray(), false))
                            _peasantTex = tex;
                        else
                            UObject.Destroy(tex);
                    }
                }
            }

            // Load embedded binary meshes (AWM1)
            using (Stream bs = FindEmbeddedStream(asm, "peasant_meshes.bin"))
            {
                if (bs == null) return;
                using (var br = new BinaryReader(bs, Encoding.UTF8))
                {
                    byte[] magic = br.ReadBytes(4);
                    if (magic.Length < 4 || magic[0] != 'A' || magic[1] != 'W' || magic[2] != 'M' || magic[3] != '1')
                        return;

                    uint count = br.ReadUInt32();
                    for (uint r = 0; r < count; r++)
                    {
                        var rec = new BakedMeshRecord();
                        ushort keyLen = br.ReadUInt16();
                        rec.Key = Encoding.UTF8.GetString(br.ReadBytes(keyLen));

                        ushort boneCount = br.ReadUInt16();
                        rec.BoneNames = new string[boneCount];
                        for (int b = 0; b < boneCount; b++)
                        {
                            ushort blen = br.ReadUInt16();
                            rec.BoneNames[b] = Encoding.UTF8.GetString(br.ReadBytes(blen));
                        }

                        uint vCount = br.ReadUInt32();
                        rec.Positions = new Vector3[vCount];
                        rec.Normals = new Vector3[vCount];
                        rec.Uvs = new Vector2[vCount];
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
                            rec.Uvs[v] = new Vector2(br.ReadSingle(), br.ReadSingle());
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
            }
        }

        private static Stream FindEmbeddedStream(Assembly asm, string suffix)
        {
            string[] names = asm.GetManifestResourceNames();
            for (int i = 0; i < names.Length; i++)
            {
                if (names[i].EndsWith(suffix, StringComparison.OrdinalIgnoreCase))
                    return asm.GetManifestResourceStream(names[i]);
            }
            return null;
        }
    }
}
