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
    /// Mounts the 4-piece AAA Forged Gothic 3D PBR Warrior Armor Set (Warrior Helmet v2,
    /// Warrior Armor v10c, Warrior Pants + Tassets v2, Warrior Boots v4) from embedded
    /// Resources/warrior_armor_set.bin (AWP2 format) onto GirlPlayer and ManPlayer's 65-bone
    /// SkinnedMeshRenderer rig. Supports per-slot Mix &amp; Match, Voxel-GI lighting, and
    /// Genshin-style secondary spring physics on tasset hems and lower-hem straps.
    /// </summary>
    internal sealed class WarriorArmorController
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
        private SkinnedMeshRenderer _legsSmr;
        private SkinnedMeshRenderer _beltSmr;
        private SkinnedMeshRenderer _bootsSmr;

        private readonly ArmorSpringPhysics _torsoSpring = new ArmorSpringPhysics();
        private readonly ArmorSpringPhysics _beltSpring = new ArmorSpringPhysics();

        private string _activeHatKey = string.Empty;
        private string _activeTorsoKey = string.Empty;
        private string _activeLegsKey = string.Empty;
        private string _activeBeltKey = string.Empty;
        private string _activeBootsKey = string.Empty;

        private MaterialPropertyBlock _mpb;
        private MaterialPropertyBlock _hatMpb;
        private Transform _boundModelRoot;

        // Pose-Space Deformation (PSD) cached hip bones & pelvis rest basis (0 per-frame GC!)
        private Transform _pelvisBone;
        private Transform _thighLBone;
        private Transform _calfLBone;
        private Transform _thighRBone;
        private Transform _calfRBone;
        private Vector3 _pelvisLocalDown;
        private Vector3 _pelvisLocalFwd;
        private bool _psdBonesBound;

        public bool HasActiveHat => _hatSmr != null && _hatSmr.gameObject.activeSelf;
        public bool HasActiveTorso => _torsoSmr != null && _torsoSmr.gameObject.activeSelf;
        public bool HasActiveLegs => _legsSmr != null && _legsSmr.gameObject.activeSelf;
        public bool HasActiveBoots => _bootsSmr != null && _bootsSmr.gameObject.activeSelf;

        public void ResetForNewRig()
        {
            _torsoSpring.ResetState();
            _beltSpring.ResetState();
            DestroySlots();
            ClearMeshCache();
            _boundModelRoot = null;
            _psdBonesBound = false;
            _pelvisBone = _thighLBone = _calfLBone = _thighRBone = _calfRBone = null;
        }

        public void Dispose()
        {
            _torsoSpring.ResetState();
            _beltSpring.ResetState();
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
            bool forceWarrior = ov.Equals("Warrior", StringComparison.OrdinalIgnoreCase);
            bool isNone = ov.Equals("None", StringComparison.OrdinalIgnoreCase);

            string headOv = WardrobeConfig.HeadGearOverride.Value ?? "Auto";
            bool headOverriddenOther = !string.IsNullOrEmpty(headOv) && !headOv.Equals("Auto", StringComparison.OrdinalIgnoreCase);

            bool syncEq = WardrobeConfig.AutoSyncEquipment.Value;
            bool wantHat   = !isNone && !headOverriddenOther && (forceWarrior || (isAuto && syncEq && (lo.HatStyle == ArmorStyleId.Warrior || lo.HasSkeletonHelmet)));
            bool wantTorso = !isNone && (forceWarrior || (isAuto && syncEq && lo.ShirtStyle == ArmorStyleId.Warrior));
            bool wantLegs  = !isNone && (forceWarrior || (isAuto && syncEq && lo.PantsStyle == ArmorStyleId.Warrior));
            bool wantBoots = !isNone && (forceWarrior || (isAuto && syncEq && lo.BootsStyle == ArmorStyleId.Warrior));

            string g = rig.IsFemale ? "F:" : "M:";
            string gl = rig.IsFemale ? "f" : "m";

            bool changed = false;
            changed |= UpdateSlot(ref _hatSmr, ref _activeHatKey, wantHat ? g + "Hat" : string.Empty,
                "AetherWardrobe_Warrior_Hat", "warrior_helm_" + gl, rig.ReferenceBodySmr, rig.ModelRoot, null);
            changed |= UpdateSlot(ref _torsoSmr, ref _activeTorsoKey, wantTorso ? g + "Torso" : string.Empty,
                "AetherWardrobe_Warrior_Torso", "warrior_armor_" + gl, rig.ReferenceBodySmr, rig.ModelRoot, _torsoSpring);
            changed |= UpdateSlot(ref _legsSmr, ref _activeLegsKey, wantLegs ? g + "Legs" : string.Empty,
                "AetherWardrobe_Warrior_Legs", "warrior_pants_" + gl, rig.ReferenceLegsSmr ?? rig.ReferenceBodySmr, rig.ModelRoot, null);
            changed |= UpdateSlot(ref _beltSmr, ref _activeBeltKey, wantLegs ? g + "Belt" : string.Empty,
                "AetherWardrobe_Warrior_Belt", "warrior_pants_" + gl, rig.ReferenceLegsSmr ?? rig.ReferenceBodySmr, rig.ModelRoot, _beltSpring);
            changed |= UpdateSlot(ref _bootsSmr, ref _activeBootsKey, wantBoots ? g + "Boots" : string.Empty,
                "AetherWardrobe_Warrior_Boots", "warrior_boots_" + gl, rig.ReferenceBootsSmr ?? rig.ReferenceBodySmr, rig.ModelRoot, null);

            if (WardrobeConfig.ArmorSpringPhysics.Value)
            {
                if (_torsoSmr != null && _torsoSmr.gameObject.activeSelf)
                    _torsoSpring.Tick(rig.ModelRoot, worldVelocity, flying, swimming, dt);
                if (_beltSmr != null && _beltSmr.gameObject.activeSelf)
                    _beltSpring.Tick(rig.ModelRoot, worldVelocity, flying, swimming, dt);
            }
            else
            {
                _torsoSpring.ResetState();
                _beltSpring.ResetState();
            }

            // Native GPU Pose-Space Deformation (PSD): drives glute volume preservation & inguinal
            // anti-pinch BlendShapes from real pelvis->thigh flexion angle (0 GC, 0 CPU vertex upload!)
            UpdateLegsPoseSpaceDeformation(rig.ReferenceLegsSmr ?? rig.ReferenceBodySmr);

            if (_mpb == null) _mpb = new MaterialPropertyBlock();
            if (_hatMpb == null) _hatMpb = new MaterialPropertyBlock();
            bool giOn = WardrobeConfig.VoxelGiEnabled.Value;
            float giFill = giOn ? Mathf.Clamp(WardrobeConfig.VoxelGiFill.Value, 0f, 0.85f) : 0.16f;
            float giBoost = giOn
                ? Mathf.Clamp(0.80f + WardrobeConfig.VoxelGiFill.Value * 0.45f, 0.62f, 1.20f)
                : 0.96f;
            Color lit = new Color(
                Mathf.Clamp01(voxelLight.r * giBoost),
                Mathf.Clamp01(voxelLight.g * giBoost),
                Mathf.Clamp01(voxelLight.b * giBoost),
                1f);
            Color emBody = new Color(
                Mathf.Clamp01(voxelLight.r * giFill * 0.84f),
                Mathf.Clamp01(voxelLight.g * giFill * 0.84f),
                Mathf.Clamp01(voxelLight.b * giFill * 0.84f),
                1f);
            Color emHat = new Color(
                Mathf.Clamp01(voxelLight.r * giFill * 0.98f),
                Mathf.Clamp01(voxelLight.g * giFill * 0.98f),
                Mathf.Clamp01(voxelLight.b * giFill * 0.98f),
                1f);

            _mpb.SetColor("_Color", lit);
            _mpb.SetColor("_BaseColor", lit);
            _mpb.SetColor("_EmissionColor", emBody);

            _hatMpb.SetColor("_Color", lit);
            _hatMpb.SetColor("_BaseColor", lit);
            _hatMpb.SetColor("_EmissionColor", emHat);

            ApplyMpb(_hatSmr, _hatMpb);
            ApplyMpb(_torsoSmr, _mpb);
            ApplyMpb(_legsSmr, _mpb);
            ApplyMpb(_beltSmr, _mpb);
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
                name = $"AetherWardrobe_Warrior_{rec.Key}",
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

            if (rec.Key != null && rec.Key.EndsWith(":Legs", StringComparison.OrdinalIgnoreCase))
                AddLegsHipFlexBlendShapes(mesh, rec.Positions);

            mesh.RecalculateTangents();
            mesh.RecalculateBounds();
            return mesh;
        }

        private static void AddLegsHipFlexBlendShapes(Mesh mesh, Vector3[] rawPositions)
        {
            const float RawPerMeter = 0.01f;
            int n = rawPositions.Length;
            var deltaL = new Vector3[n];
            var deltaR = new Vector3[n];

            for (int i = 0; i < n; i++)
            {
                // Convert AWP2 raw (1/100 m, Z-up, -Y=front, +Y=back) to meters
                float x = rawPositions[i].x * 100f;
                float y = rawPositions[i].y * 100f;
                float z = rawPositions[i].z * 100f;
                float ax = Mathf.Abs(x);

                if (z < 0.85f || z > 1.04f) continue;

                // Smooth side masks (-X = left thigh_l, +X = right thigh_r)
                float sideL = Mathf.SmoothStep(0f, 1f, Mathf.InverseLerp(-0.005f, -0.028f, x));
                float sideR = Mathf.SmoothStep(0f, 1f, Mathf.InverseLerp(0.005f, 0.028f, x));
                if (sideL <= 1e-4f && sideR <= 1e-4f) continue;

                Vector3 dMeters = Vector3.zero;
                // 1) Back glute LBS volume-collapse compensation at 90° flexion (+Y back, +Z up)
                if (y > 0.030f)
                {
                    float backW = Mathf.SmoothStep(0f, 1f, Mathf.InverseLerp(0.030f, 0.095f, y));
                    float gz = (z - 0.955f) / 0.060f;
                    float gx = (ax - 0.072f) / 0.062f;
                    float bell = Mathf.Exp(-(gz * gz + gx * gx)) * backW;
                    dMeters.y += 0.014f * bell;
                    dMeters.z += 0.012f * bell;
                }
                // 2) Front inguinal anti-pinch push (-Y forward/outward) at deep hip flexion
                else if (y < -0.010f && z >= 0.895f && z <= 0.995f)
                {
                    float frontW = Mathf.SmoothStep(0f, 1f, Mathf.InverseLerp(-0.010f, -0.065f, y));
                    float fz = (z - 0.945f) / 0.038f;
                    float fx = (ax - 0.068f) / 0.065f;
                    float bell = Mathf.Exp(-(fz * fz + fx * fx)) * frontW;
                    dMeters.y -= 0.006f * bell;
                }

                if (dMeters.sqrMagnitude > 1e-10f)
                {
                    Vector3 dRaw = dMeters * RawPerMeter;
                    if (sideL > 1e-4f) deltaL[i] = dRaw * sideL;
                    if (sideR > 1e-4f) deltaR[i] = dRaw * sideR;
                }
            }

            mesh.AddBlendShapeFrame("PSD_HipFlex_L", 100f, deltaL, null, null);
            mesh.AddBlendShapeFrame("PSD_HipFlex_R", 100f, deltaR, null, null);
        }

        private void UpdateLegsPoseSpaceDeformation(SkinnedMeshRenderer refSmr)
        {
            if (_legsSmr == null || !_legsSmr.gameObject.activeSelf || _legsSmr.sharedMesh == null || _legsSmr.sharedMesh.blendShapeCount < 2)
                return;

            if (!_psdBonesBound && refSmr != null && refSmr.bones != null && refSmr.sharedMesh != null)
            {
                _psdBonesBound = true;
                Transform[] bones = refSmr.bones;
                Matrix4x4[] bindposes = refSmr.sharedMesh.bindposes;
                int pelvisIdx = -1;
                for (int i = 0; i < bones.Length; i++)
                {
                    Transform b = bones[i];
                    if (b == null) continue;
                    string bn = b.name;
                    if (bn.Equals("pelvis", StringComparison.OrdinalIgnoreCase)) { _pelvisBone = b; pelvisIdx = i; }
                    else if (bn.Equals("thigh_l", StringComparison.OrdinalIgnoreCase)) _thighLBone = b;
                    else if (bn.Equals("calf_l", StringComparison.OrdinalIgnoreCase)) _calfLBone = b;
                    else if (bn.Equals("thigh_r", StringComparison.OrdinalIgnoreCase)) _thighRBone = b;
                    else if (bn.Equals("calf_r", StringComparison.OrdinalIgnoreCase)) _calfRBone = b;
                }
                if (pelvisIdx >= 0 && bindposes != null && pelvisIdx < bindposes.Length)
                {
                    // Transform mesh-space rest Down (0,0,-1) and Forward (0,-1,0) into pelvis bone-local space!
                    Matrix4x4 bp = bindposes[pelvisIdx];
                    _pelvisLocalDown = bp.MultiplyVector(new Vector3(0f, 0f, -1f)).normalized;
                    _pelvisLocalFwd = bp.MultiplyVector(new Vector3(0f, -1f, 0f)).normalized;
                }
                else
                {
                    _pelvisLocalDown = Vector3.down;
                    _pelvisLocalFwd = Vector3.forward;
                }
            }

            if (_pelvisBone == null) return;

            float wL = 0f;
            if (_thighLBone != null && _calfLBone != null)
            {
                float flexL = ComputeHipFlexionDeg(_pelvisBone, _thighLBone, _calfLBone, _pelvisLocalDown, _pelvisLocalFwd);
                wL = Mathf.SmoothStep(0f, 100f, Mathf.InverseLerp(15f, 95f, flexL));
            }
            float wR = 0f;
            if (_thighRBone != null && _calfRBone != null)
            {
                float flexR = ComputeHipFlexionDeg(_pelvisBone, _thighRBone, _calfRBone, _pelvisLocalDown, _pelvisLocalFwd);
                wR = Mathf.SmoothStep(0f, 100f, Mathf.InverseLerp(15f, 95f, flexR));
            }

            _legsSmr.SetBlendShapeWeight(0, wL);
            _legsSmr.SetBlendShapeWeight(1, wR);
        }

        private static float ComputeHipFlexionDeg(Transform pelvis, Transform thigh, Transform calf,
            Vector3 pelvisLocalDown, Vector3 pelvisLocalFwd)
        {
            Vector3 femurWorld = calf.position - thigh.position;
            if (femurWorld.sqrMagnitude < 1e-6f) return 0f;
            Vector3 femurLocal = pelvis.InverseTransformDirection(femurWorld.normalized);
            float downDot = Vector3.Dot(femurLocal, pelvisLocalDown);
            float fwdDot = Vector3.Dot(femurLocal, pelvisLocalFwd);
            return Mathf.Atan2(fwdDot, downDot) * Mathf.Rad2Deg;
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
                Assembly asm = typeof(WarriorArmorController).Assembly;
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
                Assembly asm = typeof(WarriorArmorController).Assembly;
                string resName = null;
                foreach (string n in asm.GetManifestResourceNames())
                {
                    if (n.EndsWith("warrior_armor_set.bin", StringComparison.OrdinalIgnoreCase))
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
            any |= SetSlotActive(_legsSmr, active, ref _activeLegsKey);
            any |= SetSlotActive(_beltSmr, active, ref _activeBeltKey);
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
            DestroySmr(ref _legsSmr);
            DestroySmr(ref _beltSmr);
            DestroySmr(ref _bootsSmr);
            _activeHatKey = _activeTorsoKey = _activeLegsKey = _activeBeltKey = _activeBootsKey = string.Empty;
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
