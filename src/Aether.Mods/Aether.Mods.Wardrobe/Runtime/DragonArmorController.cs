using System;
using System.Collections.Generic;
using System.IO;
using System.IO.Compression;
using System.Reflection;
using System.Text;
using UnityEngine;
using UnityEngine.Rendering;
using UObject = UnityEngine.Object;

namespace Aether.Mods.Wardrobe
{
    /// <summary>
    /// Mounts the 4-piece Hybrid AAA 3D PBR Dragon Armor Set (Dragon Helmet, Dragon Armor,
    /// Dragon Pants + auto-hiding knee scales, Dragon Boots) from embedded Resources/dragon_armor_set.bin
    /// (AWP1 format) onto GirlPlayer and ManPlayer's 65-bone SkinnedMeshRenderer rig.
    /// Supports per-slot Mix &amp; Match, Voxel-GI lighting, and automatic knee/boot de-clipping.
    /// </summary>
    internal sealed class DragonArmorController
    {
        private sealed class MeshRecord
        {
            public string Key;
            public string[] BoneNames;
            public Vector3[] Positions;
            public Vector3[] Normals;
            public Vector2[] Uvs;
            public byte[] BoneIdx0, BoneIdx1, BoneIdx2, BoneIdx3;
            public float[] Weight0, Weight1, Weight2, Weight3;
            public byte[] SpringChannel;
            public byte[] SpringWeight;
            public int[] Triangles;
        }

        private static Dictionary<string, MeshRecord> _records;
        private static bool _packLoaded;
        private static readonly Dictionary<string, Texture2D> _texCache = new Dictionary<string, Texture2D>(StringComparer.OrdinalIgnoreCase);

        private readonly Dictionary<string, Mesh> _meshCache = new Dictionary<string, Mesh>(StringComparer.OrdinalIgnoreCase);
        private readonly Dictionary<string, Material> _matCache = new Dictionary<string, Material>(StringComparer.OrdinalIgnoreCase);

        private SkinnedMeshRenderer _hatSmr;
        private SkinnedMeshRenderer _torsoSmr;
        private SkinnedMeshRenderer _torsoHemSmr;
        private SkinnedMeshRenderer _legsSmr;
        private SkinnedMeshRenderer _beltSmr;
        private SkinnedMeshRenderer _legsKneeSmr;
        private SkinnedMeshRenderer _legsSpineCordSmr;
        private SkinnedMeshRenderer _bootsSmr;

        private readonly ArmorSpringPhysics _torsoSpring = new ArmorSpringPhysics();
        private readonly ArmorSpringPhysics _torsoHemSpring = new ArmorSpringPhysics();
        private readonly ArmorSpringPhysics _legsSpring = new ArmorSpringPhysics();
        private readonly ArmorSpringPhysics _legsSpineCordSpring = new ArmorSpringPhysics();

        private string _activeHatKey = string.Empty;
        private string _activeTorsoKey = string.Empty;
        private string _activeTorsoHemKey = string.Empty;
        private string _activeLegsKey = string.Empty;
        private string _activeBeltKey = string.Empty;
        private string _activeLegsKneeKey = string.Empty;
        private string _activeLegsSpineCordKey = string.Empty;
        private string _activeBootsKey = string.Empty;

        private MaterialPropertyBlock _mpb;
        private MaterialPropertyBlock _hatMpb;
        private Transform _boundModelRoot;

        public bool HasActiveHat => _hatSmr != null && _hatSmr.gameObject.activeSelf;
        public bool HasActiveTorso => _torsoSmr != null && _torsoSmr.gameObject.activeSelf;
        public bool HasActiveLegs => _legsSmr != null && _legsSmr.gameObject.activeSelf;
        public bool HasActiveBoots => _bootsSmr != null && _bootsSmr.gameObject.activeSelf;

        public void ResetForNewRig()
        {
            _torsoSpring.ResetState();
            _torsoHemSpring.ResetState();
            _legsSpring.ResetState();
            _legsSpineCordSpring.ResetState();
            DestroySlots();
            ClearMeshCache();
            _boundModelRoot = null;
        }

        public void Dispose()
        {
            _torsoSpring.ResetState();
            _torsoHemSpring.ResetState();
            _legsSpring.ResetState();
            _legsSpineCordSpring.ResetState();
            DestroySlots();
            ClearMeshCache();
            foreach (var kv in _matCache)
            {
                if (kv.Value != null) { try { UObject.Destroy(kv.Value); } catch { } }
            }
            _matCache.Clear();
            _boundModelRoot = null;
        }

        public bool Update(PlayerRigBinder rig, WardrobeLoadout lo, bool bodyVisible, Color voxelLight,
            Vector3 worldVelocity, bool flying, bool swimming, float dt)
        {
            if (rig == null || !rig.IsBound) return false;

            if (_boundModelRoot != rig.ModelRoot)
            {
                ResetForNewRig();
                _boundModelRoot = rig.ModelRoot;
            }

            bool masterOn = WardrobeConfig.Enabled.Value && WardrobeConfig.Show3dArmor.Value && bodyVisible;
            if (!masterOn)
                return SetAllActive(false);

            EnsurePackLoaded();
            if (_records == null || _records.Count == 0)
                return false;

            string ov = WardrobeConfig.ArmorSet3dOverride.Value ?? "Auto";
            bool isAuto = string.IsNullOrEmpty(ov) || ov.Equals("Auto", StringComparison.OrdinalIgnoreCase);
            bool forceDragon = ov.Equals("Dragon", StringComparison.OrdinalIgnoreCase);
            bool isNone = ov.Equals("None", StringComparison.OrdinalIgnoreCase);

            string headOv = WardrobeConfig.HeadGearOverride.Value ?? "Auto";
            bool headOverriddenOther = !string.IsNullOrEmpty(headOv) && !headOv.Equals("Auto", StringComparison.OrdinalIgnoreCase);

            bool wantHat   = !isNone && !headOverriddenOther && (forceDragon || (isAuto && lo.HatStyle == ArmorStyleId.Dragon));
            bool wantTorso = !isNone && (forceDragon || (isAuto && lo.ShirtStyle == ArmorStyleId.Dragon));
            bool wantLegs  = !isNone && (forceDragon || (isAuto && lo.PantsStyle == ArmorStyleId.Dragon));
            bool wantBoots = !isNone && (forceDragon || (isAuto && lo.BootsStyle == ArmorStyleId.Dragon));

            // Automatic Mix & Match modular visibility:
            // 1. Hide Dragon Armor's lower front V-hem when Dragon Pants are equipped so the skull belt is prioritized!
            bool wantTorsoHem = wantTorso && !wantLegs;
            // 2. Hide Dragon Pants' front knee-cap scales when Dragon Boots are equipped!
            bool wantLegsKnee = wantLegs && !wantBoots;
            // 3. Connect hip cords UP to Dragon Armor's black dorsal spines ONLY when BOTH Dragon Armor & Dragon Pants are equipped!
            bool wantSpineCord = wantLegs && wantTorso;

            string g = rig.IsFemale ? "F:" : "M:";
            string gl = rig.IsFemale ? "f" : "m";

            bool changed = false;
            changed |= UpdateSlot(ref _hatSmr, ref _activeHatKey, wantHat ? g + "Hat" : string.Empty,
                "AetherWardrobe_Dragon_Hat", "dragon_helm", rig.ReferenceBodySmr, rig.ModelRoot, null);
            changed |= UpdateSlot(ref _torsoSmr, ref _activeTorsoKey, wantTorso ? g + "Torso" : string.Empty,
                "AetherWardrobe_Dragon_Torso", "dragon_armor_" + gl, rig.ReferenceBodySmr, rig.ModelRoot, _torsoSpring);
            changed |= UpdateSlot(ref _torsoHemSmr, ref _activeTorsoHemKey, wantTorsoHem ? g + "TorsoHem" : string.Empty,
                "AetherWardrobe_Dragon_TorsoHem", "dragon_armor_" + gl, rig.ReferenceBodySmr, rig.ModelRoot, _torsoHemSpring);
            changed |= UpdateSlot(ref _legsSmr, ref _activeLegsKey, wantLegs ? g + "Legs" : string.Empty,
                "AetherWardrobe_Dragon_Legs", "dragon_pants_" + gl, rig.ReferenceLegsSmr ?? rig.ReferenceBodySmr, rig.ModelRoot, _legsSpring);
            changed |= UpdateSlot(ref _beltSmr, ref _activeBeltKey, wantLegs ? g + "Belt" : string.Empty,
                "AetherWardrobe_Dragon_Belt", "dragon_pants_" + gl, rig.ReferenceLegsSmr ?? rig.ReferenceBodySmr, rig.ModelRoot, null);
            changed |= UpdateSlot(ref _legsKneeSmr, ref _activeLegsKneeKey, wantLegsKnee ? g + "LegsKnee" : string.Empty,
                "AetherWardrobe_Dragon_LegsKnee", "dragon_pants_" + gl, rig.ReferenceLegsSmr ?? rig.ReferenceBodySmr, rig.ModelRoot, null);
            changed |= UpdateSlot(ref _legsSpineCordSmr, ref _activeLegsSpineCordKey, wantSpineCord ? g + "LegsSpineCord" : string.Empty,
                "AetherWardrobe_Dragon_LegsSpineCord", "dragon_pants_" + gl, rig.ReferenceBodySmr, rig.ModelRoot, _legsSpineCordSpring);
            changed |= UpdateSlot(ref _bootsSmr, ref _activeBootsKey, wantBoots ? g + "Boots" : string.Empty,
                "AetherWardrobe_Dragon_Boots", "dragon_boots_" + gl, rig.ReferenceBootsSmr ?? rig.ReferenceBodySmr, rig.ModelRoot, null);

            // Step Genshin-style secondary spring physics (ropes, velvet collar in fast flight, hem tips, underwater buoyancy!)
            if (WardrobeConfig.ArmorSpringPhysics.Value)
            {
                if (_torsoSmr != null && _torsoSmr.gameObject.activeSelf)
                    _torsoSpring.Tick(rig.ModelRoot, worldVelocity, flying, swimming, dt);
                if (_torsoHemSmr != null && _torsoHemSmr.gameObject.activeSelf)
                    _torsoHemSpring.Tick(rig.ModelRoot, worldVelocity, flying, swimming, dt);
                if (_legsSmr != null && _legsSmr.gameObject.activeSelf)
                    _legsSpring.Tick(rig.ModelRoot, worldVelocity, flying, swimming, dt);
                if (_legsSpineCordSmr != null && _legsSpineCordSmr.gameObject.activeSelf)
                    _legsSpineCordSpring.Tick(rig.ModelRoot, worldVelocity, flying, swimming, dt);
            }
            else
            {
                _torsoSpring.ResetState();
                _torsoHemSpring.ResetState();
                _legsSpring.ResetState();
                _legsSpineCordSpring.ResetState();
            }

            if (_mpb == null) _mpb = new MaterialPropertyBlock();
            if (_hatMpb == null) _hatMpb = new MaterialPropertyBlock();
            bool giOn = WardrobeConfig.VoxelGiEnabled.Value;
            float giFill = giOn ? Mathf.Clamp(WardrobeConfig.VoxelGiFill.Value, 0f, 0.85f) : 0.16f;
            float giBoost = giOn
                ? Mathf.Clamp(0.78f + WardrobeConfig.VoxelGiFill.Value * 0.45f, 0.60f, 1.18f)
                : 0.96f;
            Color lit = new Color(
                Mathf.Clamp01(voxelLight.r * giBoost),
                Mathf.Clamp01(voxelLight.g * giBoost),
                Mathf.Clamp01(voxelLight.b * giBoost),
                1f);
            Color emBody = new Color(
                Mathf.Clamp01(voxelLight.r * giFill * 0.82f),
                Mathf.Clamp01(voxelLight.g * giFill * 0.82f),
                Mathf.Clamp01(voxelLight.b * giFill * 0.82f),
                1f);
            // Dark forged steel helmet needs a slightly higher Voxel-GI emission fill to match the leather/scale armor in Block Story's no-IBL lighting
            Color emHat = new Color(
                Mathf.Clamp01(voxelLight.r * giFill * 1.12f),
                Mathf.Clamp01(voxelLight.g * giFill * 1.12f),
                Mathf.Clamp01(voxelLight.b * giFill * 1.12f),
                1f);

            _mpb.SetColor("_Color", lit);
            _mpb.SetColor("_BaseColor", lit);
            _mpb.SetColor("_EmissionColor", emBody);

            _hatMpb.SetColor("_Color", lit);
            _hatMpb.SetColor("_BaseColor", lit);
            _hatMpb.SetColor("_EmissionColor", emHat);

            ApplyMpb(_hatSmr, _hatMpb);
            ApplyMpb(_torsoSmr, _mpb);
            ApplyMpb(_torsoHemSmr, _mpb);
            ApplyMpb(_legsSmr, _mpb);
            ApplyMpb(_beltSmr, _mpb);
            ApplyMpb(_legsKneeSmr, _mpb);
            ApplyMpb(_legsSpineCordSmr, _mpb);
            ApplyMpb(_bootsSmr, _mpb);

            return changed;
        }

        private bool UpdateSlot(
            ref SkinnedMeshRenderer smr,
            ref string activeKey,
            string desiredKey,
            string objName,
            string matPrefix,
            SkinnedMeshRenderer refSmr,
            Transform modelRoot,
            ArmorSpringPhysics spring)
        {
            if (string.IsNullOrEmpty(desiredKey) || refSmr == null || modelRoot == null)
            {
                if (smr != null && smr.gameObject.activeSelf)
                {
                    smr.gameObject.SetActive(false);
                    activeKey = string.Empty;
                    spring?.ResetState();
                    return true;
                }
                return false;
            }

            if (!_records.TryGetValue(desiredKey, out MeshRecord rec))
                return false;

            bool changed = false;
            if (smr == null)
            {
                var go = new GameObject(objName);
                go.transform.SetParent(modelRoot, false);
                go.layer = refSmr.gameObject.layer;
                smr = go.AddComponent<SkinnedMeshRenderer>();
                smr.bones = refSmr.bones;
                smr.rootBone = refSmr.rootBone;
                smr.updateWhenOffscreen = true;
                smr.shadowCastingMode = ShadowCastingMode.On;
                smr.receiveShadows = true;
                changed = true;
            }

            if (!string.Equals(activeKey, desiredKey, StringComparison.OrdinalIgnoreCase) || smr.sharedMesh == null)
            {
                if (!_meshCache.TryGetValue(desiredKey, out Mesh mesh) || mesh == null)
                {
                    mesh = BuildSkinnedMesh(rec, refSmr);
                    if (mesh == null) return changed;
                    _meshCache[desiredKey] = mesh;
                }
                smr.sharedMesh = mesh;
                smr.sharedMaterial = GetOrCreatePbrMaterial(matPrefix);
                spring?.Bind(mesh, rec.Positions, rec.SpringChannel, rec.SpringWeight);
                activeKey = desiredKey;
                changed = true;
            }

            if (!smr.gameObject.activeSelf)
            {
                smr.gameObject.SetActive(true);
                changed = true;
            }
            return changed;
        }

        private static Mesh BuildSkinnedMesh(MeshRecord rec, SkinnedMeshRenderer refSmr)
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
                remap[i] = boneIndexByName.TryGetValue(rec.BoneNames[i], out int idx) ? idx : fallback;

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

            var mesh = new Mesh
            {
                name = $"AetherWardrobe_Dragon_{rec.Key}",
                hideFlags = HideFlags.HideAndDontSave
            };
            if (vCount > 65000)
                mesh.indexFormat = IndexFormat.UInt32;

            mesh.vertices = rec.Positions;
            mesh.normals = rec.Normals;
            mesh.uv = rec.Uvs;
            mesh.triangles = rec.Triangles;
            mesh.boneWeights = weights;
            mesh.bindposes = refSmr.sharedMesh.bindposes;
            mesh.RecalculateTangents();
            mesh.RecalculateBounds();
            return mesh;
        }

        private Material GetOrCreatePbrMaterial(string prefix)
        {
            if (_matCache.TryGetValue(prefix, out Material existing) && existing != null)
                return existing;

            Shader sh = Shader.Find("Standard") ?? Shader.Find("Legacy Shaders/Diffuse") ?? Shader.Find("Diffuse");
            var mat = new Material(sh)
            {
                name = "AetherWardrobe_" + prefix,
                hideFlags = HideFlags.HideAndDontSave,
                color = Color.white
            };

            Texture2D texBc = LoadEmbeddedTexture(prefix + "_bc.jpg", linear: false)
                           ?? LoadEmbeddedTexture(prefix + "_bc.png", linear: false);
            Texture2D texN  = LoadEmbeddedTexture(prefix + "_n.png",  linear: true);
            Texture2D texMs = LoadEmbeddedTexture(prefix + "_ms.png", linear: true);

            if (texBc != null)
            {
                mat.mainTexture = texBc;
                // Enable Voxel-GI _EMISSION fill (matching VoxelGiLighting.cs) so metallic & dark armor never turns black in Block Story's no-IBL lighting!
                if (mat.HasProperty("_EmissionColor"))
                {
                    mat.EnableKeyword("_EMISSION");
                    if (mat.HasProperty("_EmissionMap"))
                        mat.SetTexture("_EmissionMap", texBc);
                    mat.SetColor("_EmissionColor", Color.black);
                }
            }

            if (texN != null && mat.HasProperty("_BumpMap"))
            {
                mat.SetTexture("_BumpMap", texN);
                mat.EnableKeyword("_NORMALMAP");
                if (mat.HasProperty("_BumpScale")) mat.SetFloat("_BumpScale", 1.0f);
            }

            if (texMs != null && mat.HasProperty("_MetallicGlossMap"))
            {
                mat.SetTexture("_MetallicGlossMap", texMs);
                mat.EnableKeyword("_METALLICGLOSSMAP");
                if (mat.HasProperty("_GlossMapScale")) mat.SetFloat("_GlossMapScale", 1.0f);
            }
            else
            {
                if (mat.HasProperty("_Metallic")) mat.SetFloat("_Metallic", 0.0f);
                if (mat.HasProperty("_Glossiness")) mat.SetFloat("_Glossiness", 0.25f);
            }

            _matCache[prefix] = mat;
            return mat;
        }

        private static Texture2D LoadEmbeddedTexture(string fileName, bool linear)
        {
            if (_texCache.TryGetValue(fileName, out Texture2D cached) && cached != null)
                return cached;

            try
            {
                Assembly asm = typeof(DragonArmorController).Assembly;
                string resName = null;
                foreach (string n in asm.GetManifestResourceNames())
                {
                    if (n.EndsWith(fileName, StringComparison.OrdinalIgnoreCase))
                    {
                        resName = n;
                        break;
                    }
                }
                if (resName == null) return null;

                using (Stream s = asm.GetManifestResourceStream(resName))
                {
                    if (s == null) return null;
                    byte[] bytes = new byte[s.Length];
                    int read = 0;
                    while (read < bytes.Length)
                    {
                        int n = s.Read(bytes, read, bytes.Length - read);
                        if (n <= 0) break;
                        read += n;
                    }
                    var tex = new Texture2D(2, 2, TextureFormat.RGBA32, true, linear)
                    {
                        name = fileName,
                        hideFlags = HideFlags.HideAndDontSave,
                        wrapMode = TextureWrapMode.Clamp,
                        filterMode = FilterMode.Bilinear
                    };
                    if (tex.LoadImage(bytes, false))
                    {
                        tex.Apply(true, true);
                        _texCache[fileName] = tex;
                        return tex;
                    }
                    UObject.Destroy(tex);
                }
            }
            catch { }
            return null;
        }

        private static void EnsurePackLoaded()
        {
            if (_packLoaded) return;
            _packLoaded = true;
            _records = new Dictionary<string, MeshRecord>(12, StringComparer.OrdinalIgnoreCase);

            try
            {
                Assembly asm = typeof(DragonArmorController).Assembly;
                string resName = null;
                foreach (string n in asm.GetManifestResourceNames())
                {
                    if (n.EndsWith("dragon_armor_set.bin", StringComparison.OrdinalIgnoreCase))
                    {
                        resName = n;
                        break;
                    }
                }
                if (resName == null) return;

                using (Stream raw = asm.GetManifestResourceStream(resName))
                {
                    if (raw == null) return;
                    byte[] hdr = new byte[2];
                    int hRead = raw.Read(hdr, 0, 2);
                    bool isGz = hRead == 2 && hdr[0] == 0x1F && hdr[1] == 0x8B;
                    Stream dataStream;
                    if (isGz)
                    {
                        var ms = new MemoryStream();
                        ms.Write(hdr, 0, 2);
                        raw.CopyTo(ms);
                        ms.Position = 0;
                        dataStream = new GZipStream(ms, CompressionMode.Decompress, leaveOpen: false);
                    }
                    else
                    {
                        var ms = new MemoryStream();
                        if (hRead > 0) ms.Write(hdr, 0, hRead);
                        raw.CopyTo(ms);
                        ms.Position = 0;
                        dataStream = ms;
                    }
                    using (dataStream)
                    using (var br = new BinaryReader(dataStream, Encoding.UTF8))
                    {
                    byte[] magic = br.ReadBytes(4);
                    bool isV2 = magic.Length == 4 && magic[0] == 'A' && magic[1] == 'W' && magic[2] == 'P' && magic[3] == '2';
                    bool isV1 = magic.Length == 4 && magic[0] == 'A' && magic[1] == 'W' && magic[2] == 'P' && magic[3] == '1';
                    if (!isV2 && !isV1)
                        return;

                    uint count = br.ReadUInt32();
                    for (uint m = 0; m < count; m++)
                    {
                        ushort keyLen = br.ReadUInt16();
                        string key = Encoding.UTF8.GetString(br.ReadBytes(keyLen));

                        ushort boneCount = br.ReadUInt16();
                        var boneNames = new string[boneCount];
                        for (int b = 0; b < boneCount; b++)
                        {
                            ushort bl = br.ReadUInt16();
                            boneNames[b] = Encoding.UTF8.GetString(br.ReadBytes(bl));
                        }

                        uint vCount = br.ReadUInt32();
                        var pos = new Vector3[vCount];
                        var nrm = new Vector3[vCount];
                        var uvs = new Vector2[vCount];
                        var b0 = new byte[vCount];
                        var b1 = new byte[vCount];
                        var b2 = new byte[vCount];
                        var b3 = new byte[vCount];
                        var w0 = new float[vCount];
                        var w1 = new float[vCount];
                        var w2 = new float[vCount];
                        var w3 = new float[vCount];
                        var spCh = isV2 ? new byte[vCount] : null;
                        var spW = isV2 ? new byte[vCount] : null;

                        for (uint i = 0; i < vCount; i++)
                        {
                            pos[i] = new Vector3(br.ReadSingle(), br.ReadSingle(), br.ReadSingle());
                            nrm[i] = new Vector3(br.ReadSingle(), br.ReadSingle(), br.ReadSingle());
                            uvs[i] = new Vector2(br.ReadSingle(), br.ReadSingle());
                            b0[i] = br.ReadByte();
                            b1[i] = br.ReadByte();
                            b2[i] = br.ReadByte();
                            b3[i] = br.ReadByte();
                            w0[i] = br.ReadSingle();
                            w1[i] = br.ReadSingle();
                            w2[i] = br.ReadSingle();
                            w3[i] = br.ReadSingle();
                            if (isV2)
                            {
                                spCh[i] = br.ReadByte();
                                spW[i] = br.ReadByte();
                            }
                        }

                        uint tCount = br.ReadUInt32();
                        var tris = new int[tCount];
                        for (uint i = 0; i < tCount; i++)
                            tris[i] = (int)br.ReadUInt32();

                        _records[key] = new MeshRecord
                        {
                            Key = key,
                            BoneNames = boneNames,
                            Positions = pos,
                            Normals = nrm,
                            Uvs = uvs,
                            BoneIdx0 = b0, BoneIdx1 = b1, BoneIdx2 = b2, BoneIdx3 = b3,
                            Weight0 = w0, Weight1 = w1, Weight2 = w2, Weight3 = w3,
                            SpringChannel = spCh,
                            SpringWeight = spW,
                            Triangles = tris
                        };
                    }
                    }
                }
            }
            catch { }
        }

        private static void ApplyMpb(SkinnedMeshRenderer smr, MaterialPropertyBlock mpb)
        {
            if (smr != null && smr.gameObject.activeSelf && mpb != null)
                smr.SetPropertyBlock(mpb);
        }

        private bool SetAllActive(bool active)
        {
            bool any = false;
            any |= SetSlotActive(_hatSmr, active, ref _activeHatKey);
            any |= SetSlotActive(_torsoSmr, active, ref _activeTorsoKey);
            any |= SetSlotActive(_torsoHemSmr, active, ref _activeTorsoHemKey);
            any |= SetSlotActive(_legsSmr, active, ref _activeLegsKey);
            any |= SetSlotActive(_beltSmr, active, ref _activeBeltKey);
            any |= SetSlotActive(_legsKneeSmr, active, ref _activeLegsKneeKey);
            any |= SetSlotActive(_legsSpineCordSmr, active, ref _activeLegsSpineCordKey);
            any |= SetSlotActive(_bootsSmr, active, ref _activeBootsKey);
            return any;
        }

        private static bool SetSlotActive(SkinnedMeshRenderer smr, bool active, ref string key)
        {
            if (smr != null && smr.gameObject.activeSelf != active)
            {
                smr.gameObject.SetActive(active);
                if (!active) key = string.Empty;
                return true;
            }
            return false;
        }

        private void DestroySlots()
        {
            DestroySmr(ref _hatSmr);
            DestroySmr(ref _torsoSmr);
            DestroySmr(ref _torsoHemSmr);
            DestroySmr(ref _legsSmr);
            DestroySmr(ref _beltSmr);
            DestroySmr(ref _legsKneeSmr);
            DestroySmr(ref _legsSpineCordSmr);
            DestroySmr(ref _bootsSmr);
            _activeHatKey = _activeTorsoKey = _activeTorsoHemKey = _activeLegsKey = _activeBeltKey = _activeLegsKneeKey = _activeLegsSpineCordKey = _activeBootsKey = string.Empty;
        }

        private static void DestroySmr(ref SkinnedMeshRenderer smr)
        {
            if (smr != null)
            {
                try { UObject.Destroy(smr.gameObject); } catch { }
                smr = null;
            }
        }

        private void ClearMeshCache()
        {
            foreach (var kv in _meshCache)
            {
                if (kv.Value != null) { try { UObject.Destroy(kv.Value); } catch { } }
            }
            _meshCache.Clear();
        }
    }
}
