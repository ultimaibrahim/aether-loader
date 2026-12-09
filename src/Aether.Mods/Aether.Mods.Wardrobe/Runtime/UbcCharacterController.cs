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
    /// Integrates Quaternius Universal Base Characters (CC0) 1:1 onto Block Story's 65-bone rig:
    /// - FullBody unarmored base character (Superhero_Female_FullBody / Superhero_Male_FullBody)
    /// - 4 professional rigged hairstyles (Long, Buns, Parted, Buzzed) + independent Beard toggle
    /// - Customizable hair color tint + full Voxel-GI responsiveness
    /// </summary>
    internal sealed class UbcCharacterController
    {
        private sealed class Record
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

        private static Dictionary<string, Record> _records;
        private static Texture2D _hairTex1;
        private static Texture2D _hairTex2;
        private static Texture2D _bodyTexF;
        private static Texture2D _bodyTexM;
        private static Texture2D _eyesTex;
        private static bool _loaded;

        private readonly Dictionary<string, Mesh> _meshCache = new Dictionary<string, Mesh>(StringComparer.OrdinalIgnoreCase);

        private SkinnedMeshRenderer _fullBodySmr;
        private SkinnedMeshRenderer _eyesSmr;
        private SkinnedMeshRenderer _eyebrowsSmr;
        private SkinnedMeshRenderer _hairSmr;
        private SkinnedMeshRenderer _beardSmr;

        private string _activeFullBodyKey = string.Empty;
        private string _activeEyesKey = string.Empty;
        private string _activeEyebrowsKey = string.Empty;
        private string _activeHairKey = string.Empty;
        private string _activeBeardKey = string.Empty;

        private Material _fullBodyMatF;
        private Material _fullBodyMatM;
        private Material _eyesMat;
        private Material _hairMat1;
        private Material _hairMat2;
        private MaterialPropertyBlock _mpb;

        public bool IsFullBodyActive => _fullBodySmr != null && _fullBodySmr.gameObject.activeSelf;

        public void ResetForNewRig()
        {
            DestroySlots();
            ClearMeshCache();
        }

        public void Dispose()
        {
            DestroySlots();
            ClearMeshCache();
            DestroyMat(ref _fullBodyMatF);
            DestroyMat(ref _fullBodyMatM);
            DestroyMat(ref _eyesMat);
            DestroyMat(ref _hairMat1);
            DestroyMat(ref _hairMat2);
        }

        /// <summary>
        /// Updates FullBody, Eyes, Eyebrows, Hair and Beard overlays. Returns true if any renderer or visibility changed.
        /// </summary>
        public bool Update(PlayerRigBinder rig, bool bodyVisible, bool hoodOrHelmetCoveringHead, Color voxelLight)
        {
            if (rig == null || !rig.IsBound) return false;

            bool masterOn = WardrobeConfig.Enabled.Value && bodyVisible;
            if (!masterOn)
            {
                bool any = false;
                any |= SetSmrActive(_fullBodySmr, false);
                any |= SetSmrActive(_eyesSmr, false);
                any |= SetSmrActive(_eyebrowsSmr, false);
                any |= SetSmrActive(_hairSmr, false);
                any |= SetSmrActive(_beardSmr, false);
                return any;
            }

            EnsureLoaded();
            EnsureMaterials();
            if (_mpb == null) _mpb = new MaterialPropertyBlock();

            string g = rig.IsFemale ? "F:" : "M:";
            bool changed = false;

            // 1. Optional FullBody base character + Eyes + Eyebrows
            bool wantFullBody = string.Equals(WardrobeConfig.BaseOutfitMode.Value, "FullBody", StringComparison.OrdinalIgnoreCase);
            string fbKey = wantFullBody ? (g + "FullBody") : string.Empty;
            string eyesKey = wantFullBody ? (g + "Eyes") : string.Empty;
            string browsKey = wantFullBody ? (g + "Eyebrows") : string.Empty;
            Material fbMat = rig.IsFemale ? _fullBodyMatF : _fullBodyMatM;
            changed |= UpdateSlot(ref _fullBodySmr, ref _activeFullBodyKey, fbKey,
                "AetherWardrobe_UBC_FullBody_Legs", rig.ReferenceBodySmr, rig.ModelRoot, fbMat);
            changed |= UpdateSlot(ref _eyesSmr, ref _activeEyesKey, eyesKey,
                "AetherWardrobe_UBC_Eyes", rig.ReferenceBodySmr, rig.ModelRoot, _eyesMat);
            changed |= UpdateSlot(ref _eyebrowsSmr, ref _activeEyebrowsKey, browsKey,
                "AetherWardrobe_UBC_Eyebrows", rig.ReferenceBodySmr, rig.ModelRoot, _hairMat1);

            // 2. Professional Quaternius Hairstyles (visible when hood & helmet are off)
            string hairKey = ResolveHairKey(g, rig.IsFemale, hoodOrHelmetCoveringHead);
            Material hairMat = (hairKey.EndsWith("Long", StringComparison.OrdinalIgnoreCase) || hairKey.EndsWith("Buns", StringComparison.OrdinalIgnoreCase))
                ? _hairMat2 : _hairMat1;
            changed |= UpdateSlot(ref _hairSmr, ref _activeHairKey, hairKey,
                "AetherWardrobe_UBC_Hair", rig.ReferenceBodySmr, rig.ModelRoot, hairMat);

            // 3. Independent Beard toggle (works with any hairstyle or even with hood)
            string beardKey = WardrobeConfig.BeardEnabled.Value ? (g + "Hair:Beard") : string.Empty;
            changed |= UpdateSlot(ref _beardSmr, ref _activeBeardKey, beardKey,
                "AetherWardrobe_UBC_Beard", rig.ReferenceBodySmr, rig.ModelRoot, _hairMat1);

            // Apply Voxel-GI lighting + selected hair color tint
            float giFill = WardrobeConfig.VoxelGiEnabled.Value ? Mathf.Clamp(WardrobeConfig.VoxelGiFill.Value, 0f, 0.85f) : 0f;
            Color hairTint = GetHairTint(WardrobeConfig.HairColorPreset.Value);

            UpdateMatLighting(_fullBodyMatF, Color.white, voxelLight, giFill);
            UpdateMatLighting(_fullBodyMatM, Color.white, voxelLight, giFill);
            UpdateMatLighting(_eyesMat, Color.white, voxelLight, giFill);
            UpdateMatLighting(_hairMat1, hairTint, voxelLight, giFill);
            UpdateMatLighting(_hairMat2, hairTint, voxelLight, giFill);

            return changed;
        }

        private static string ResolveHairKey(string g, bool isFemale, bool covered)
        {
            if (covered) return string.Empty;
            string pref = WardrobeConfig.HairStyle.Value;
            if (string.Equals(pref, "None", StringComparison.OrdinalIgnoreCase)) return string.Empty;
            if (string.Equals(pref, "Long", StringComparison.OrdinalIgnoreCase)) return g + "Hair:Long";
            if (string.Equals(pref, "Buns", StringComparison.OrdinalIgnoreCase)) return g + "Hair:Buns";
            if (string.Equals(pref, "Parted", StringComparison.OrdinalIgnoreCase)) return g + "Hair:Parted";
            if (string.Equals(pref, "Buzzed", StringComparison.OrdinalIgnoreCase)) return g + "Hair:Buzzed";
            // Auto
            return isFemale ? (g + "Hair:Long") : (g + "Hair:Parted");
        }

        private bool UpdateSlot(ref SkinnedMeshRenderer smr, ref string activeKey, string wantKey,
            string goName, SkinnedMeshRenderer refSmr, Transform modelRoot, Material mat)
        {
            if (string.IsNullOrEmpty(wantKey) || refSmr == null)
            {
                if (smr != null && smr.gameObject.activeSelf)
                {
                    smr.gameObject.SetActive(false);
                    activeKey = string.Empty;
                    return true;
                }
                return false;
            }

            bool changed = false;
            if (smr == null)
            {
                var go = new GameObject(goName)
                {
                    hideFlags = HideFlags.DontSave,
                    layer = modelRoot.gameObject.layer
                };
                go.transform.SetParent(refSmr.transform.parent, false);
                go.transform.localPosition = refSmr.transform.localPosition;
                go.transform.localRotation = refSmr.transform.localRotation;
                go.transform.localScale = refSmr.transform.localScale;

                smr = go.AddComponent<SkinnedMeshRenderer>();
                smr.bones = refSmr.bones;
                smr.rootBone = refSmr.rootBone;
                smr.sharedMaterial = mat;
                smr.updateWhenOffscreen = true;
                changed = true;
            }

            if (smr.sharedMaterial != mat && mat != null)
                smr.sharedMaterial = mat;

            if (!string.Equals(activeKey, wantKey, StringComparison.Ordinal))
            {
                Mesh mesh = GetOrBuildMesh(wantKey, refSmr);
                if (mesh != null)
                {
                    smr.sharedMesh = mesh;
                    activeKey = wantKey;
                    WardrobeTelemetry.Log("UBC", $"Mounted {goName} <- '{wantKey}' ({mesh.vertexCount} verts)");
                    changed = true;
                }
            }

            if (smr.sharedMesh != null && !smr.gameObject.activeSelf)
            {
                smr.gameObject.SetActive(true);
                changed = true;
            }
            return changed;
        }

        private Mesh GetOrBuildMesh(string key, SkinnedMeshRenderer refSmr)
        {
            if (_meshCache.TryGetValue(key, out Mesh cached) && cached != null)
                return cached;

            if (_records == null || !_records.TryGetValue(key, out Record rec))
                return null;

            Transform[] smrBones = refSmr.bones;
            if (smrBones == null || smrBones.Length == 0 || refSmr.sharedMesh == null) return null;

            var boneMap = new Dictionary<string, int>(smrBones.Length, StringComparer.OrdinalIgnoreCase);
            for (int i = 0; i < smrBones.Length; i++)
                if (smrBones[i] != null && !boneMap.ContainsKey(smrBones[i].name))
                    boneMap[smrBones[i].name] = i;

            int fallback = boneMap.TryGetValue("Head", out int hIdx) ? hIdx
                : (boneMap.TryGetValue("pelvis", out int pIdx) ? pIdx : 0);

            int[] remap = new int[rec.BoneNames.Length];
            for (int i = 0; i < rec.BoneNames.Length; i++)
                remap[i] = boneMap.TryGetValue(rec.BoneNames[i], out int mapped) ? mapped : fallback;

            int vCount = rec.Positions.Length;
            var weights = new BoneWeight[vCount];
            for (int i = 0; i < vCount; i++)
            {
                weights[i] = new BoneWeight
                {
                    boneIndex0 = rec.BoneIdx0[i] < remap.Length ? remap[rec.BoneIdx0[i]] : fallback,
                    weight0 = rec.Weight0[i],
                    boneIndex1 = rec.BoneIdx1[i] < remap.Length ? remap[rec.BoneIdx1[i]] : fallback,
                    weight1 = rec.Weight1[i],
                    boneIndex2 = rec.BoneIdx2[i] < remap.Length ? remap[rec.BoneIdx2[i]] : fallback,
                    weight2 = rec.Weight2[i],
                    boneIndex3 = rec.BoneIdx3[i] < remap.Length ? remap[rec.BoneIdx3[i]] : fallback,
                    weight3 = rec.Weight3[i]
                };
            }

            // Double-sided for hair so inner strands never disappear from below
            bool makeDouble = key.IndexOf(":Hair:", StringComparison.OrdinalIgnoreCase) >= 0;
            var mesh = new Mesh
            {
                name = $"AetherWardrobe_UBC_{key}",
                hideFlags = HideFlags.HideAndDontSave
            };

            if (makeDouble)
            {
                var dsPos = new Vector3[vCount * 2];
                var dsNrm = new Vector3[vCount * 2];
                var dsUv = new Vector2[vCount * 2];
                var dsW = new BoneWeight[vCount * 2];
                for (int i = 0; i < vCount; i++)
                {
                    dsPos[i] = rec.Positions[i]; dsNrm[i] = rec.Normals[i]; dsUv[i] = rec.Uvs[i]; dsW[i] = weights[i];
                    int b = vCount + i;
                    dsPos[b] = rec.Positions[i]; dsNrm[b] = -rec.Normals[i]; dsUv[b] = rec.Uvs[i]; dsW[b] = weights[i];
                }
                int tLen = rec.Triangles.Length;
                var dsTris = new int[tLen * 2];
                for (int i = 0; i < tLen; i += 3)
                {
                    dsTris[i] = rec.Triangles[i]; dsTris[i + 1] = rec.Triangles[i + 1]; dsTris[i + 2] = rec.Triangles[i + 2];
                    dsTris[tLen + i] = vCount + rec.Triangles[i]; dsTris[tLen + i + 1] = vCount + rec.Triangles[i + 2]; dsTris[tLen + i + 2] = vCount + rec.Triangles[i + 1];
                }
                mesh.vertices = dsPos; mesh.normals = dsNrm; mesh.uv = dsUv; mesh.triangles = dsTris; mesh.boneWeights = dsW;
            }
            else
            {
                mesh.vertices = rec.Positions;
                mesh.normals = rec.Normals;
                mesh.uv = rec.Uvs;
                mesh.triangles = rec.Triangles;
                mesh.boneWeights = weights;
            }

            mesh.bindposes = refSmr.sharedMesh.bindposes;
            mesh.RecalculateBounds();
            _meshCache[key] = mesh;
            return mesh;
        }

        private void EnsureMaterials()
        {
            Shader sh = Shader.Find("Standard") ?? Shader.Find("Legacy Shaders/Diffuse") ?? Shader.Find("Diffuse");
            if (_fullBodyMatF == null) _fullBodyMatF = CreateGiMat(sh, "UBC_BodyF", _bodyTexF, 0.12f);
            if (_fullBodyMatM == null) _fullBodyMatM = CreateGiMat(sh, "UBC_BodyM", _bodyTexM, 0.12f);
            if (_eyesMat == null) _eyesMat = CreateGiMat(sh, "UBC_Eyes", _eyesTex, 0.55f);
            if (_hairMat1 == null) _hairMat1 = CreateGiMat(sh, "UBC_Hair1", _hairTex1, 0.22f);
            if (_hairMat2 == null) _hairMat2 = CreateGiMat(sh, "UBC_Hair2", _hairTex2, 0.22f);
        }

        private static Material CreateGiMat(Shader sh, string name, Texture2D tex, float gloss)
        {
            var mat = new Material(sh)
            {
                name = name,
                hideFlags = HideFlags.HideAndDontSave,
                color = Color.white,
                mainTexture = tex
            };
            if (mat.HasProperty("_Glossiness")) mat.SetFloat("_Glossiness", gloss);
            if (mat.HasProperty("_Metallic")) mat.SetFloat("_Metallic", 0f);
            if (mat.HasProperty("_EmissionColor"))
            {
                mat.EnableKeyword("_EMISSION");
                if (mat.HasProperty("_EmissionMap") && tex != null)
                    mat.SetTexture("_EmissionMap", tex);
            }
            return mat;
        }

        private static void UpdateMatLighting(Material mat, Color tint, Color voxelLight, float giFill)
        {
            if (mat == null) return;
            if (mat.HasProperty("_Color")) mat.SetColor("_Color", tint);
            if (mat.HasProperty("_EmissionColor"))
            {
                mat.SetColor("_EmissionColor", new Color(
                    tint.r * voxelLight.r * giFill,
                    tint.g * voxelLight.g * giFill,
                    tint.b * voxelLight.b * giFill,
                    1f));
            }
        }

        private static Color GetHairTint(string preset)
        {
            if (string.IsNullOrEmpty(preset)) return Color.white;
            switch (preset.ToLowerInvariant())
            {
                case "black": return new Color(0.24f, 0.24f, 0.28f, 1f);
                case "brown": return new Color(0.62f, 0.42f, 0.26f, 1f);
                case "blonde": return new Color(1.00f, 0.88f, 0.56f, 1f);
                case "ginger": return new Color(0.92f, 0.42f, 0.20f, 1f);
                case "silver": return new Color(0.92f, 0.94f, 1.00f, 1f);
                case "blue": return new Color(0.38f, 0.66f, 1.00f, 1f);
                case "crimson": return new Color(0.86f, 0.22f, 0.26f, 1f);
                default: return Color.white; // Natural texture color
            }
        }

        private static bool SetSmrActive(SkinnedMeshRenderer smr, bool active)
        {
            if (smr != null && smr.gameObject.activeSelf != active)
            {
                smr.gameObject.SetActive(active);
                return true;
            }
            return false;
        }

        private void DestroySlots()
        {
            DestroySmr(ref _fullBodySmr); _activeFullBodyKey = string.Empty;
            DestroySmr(ref _eyesSmr); _activeEyesKey = string.Empty;
            DestroySmr(ref _eyebrowsSmr); _activeEyebrowsKey = string.Empty;
            DestroySmr(ref _hairSmr); _activeHairKey = string.Empty;
            DestroySmr(ref _beardSmr); _activeBeardKey = string.Empty;
        }

        private static void DestroySmr(ref SkinnedMeshRenderer smr)
        {
            if (smr != null && smr.gameObject != null) try { UObject.Destroy(smr.gameObject); } catch { }
            smr = null;
        }

        private static void DestroyMat(ref Material m)
        {
            if (m != null) { try { UObject.Destroy(m); } catch { } m = null; }
        }

        private void ClearMeshCache()
        {
            foreach (var kv in _meshCache)
                if (kv.Value != null) try { UObject.Destroy(kv.Value); } catch { }
            _meshCache.Clear();
        }

        private static void EnsureLoaded()
        {
            if (_loaded) return;
            _loaded = true;
            _records = new Dictionary<string, Record>(16, StringComparer.OrdinalIgnoreCase);

            Assembly asm = typeof(UbcCharacterController).Assembly;
            _hairTex1 = LoadEmbeddedTex(asm, "ubc_hair1.png");
            _hairTex2 = LoadEmbeddedTex(asm, "ubc_hair2.png");
            _bodyTexF = LoadEmbeddedTex(asm, "ubc_body_f.png");
            _bodyTexM = LoadEmbeddedTex(asm, "ubc_body_m.png");
            _eyesTex = LoadEmbeddedTex(asm, "ubc_eyes.png");

            using (Stream bs = FindStream(asm, "ubc_meshes.bin"))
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
                        var rec = new Record();
                        ushort klen = br.ReadUInt16();
                        rec.Key = Encoding.UTF8.GetString(br.ReadBytes(klen));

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
            WardrobeTelemetry.Log("UBC", $"Loaded {_records.Count} Quaternius Universal Base Characters meshes.");
        }

        private static Texture2D LoadEmbeddedTex(Assembly asm, string suffix)
        {
            using (Stream s = FindStream(asm, suffix))
            {
                if (s == null) return null;
                using (var ms = new MemoryStream())
                {
                    s.CopyTo(ms);
                    var tex = new Texture2D(2, 2, TextureFormat.RGBA32, true)
                    {
                        name = "AetherWardrobe_" + suffix,
                        hideFlags = HideFlags.HideAndDontSave
                    };
                    if (tex.LoadImage(ms.ToArray(), false)) return tex;
                    UObject.Destroy(tex);
                    return null;
                }
            }
        }

        private static Stream FindStream(Assembly asm, string suffix)
        {
            string[] names = asm.GetManifestResourceNames();
            for (int i = 0; i < names.Length; i++)
                if (names[i].EndsWith(suffix, StringComparison.OrdinalIgnoreCase))
                    return asm.GetManifestResourceStream(names[i]);
            return null;
        }
    }
}
