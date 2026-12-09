using System;
using System.Collections.Generic;
using UnityEngine;

namespace Aether.Mods.Wardrobe
{
    /// <summary>
    /// Mounts Block Story's native 3D Goblin Armor pieces directly from Resources.Load("models/goblin/goblin_prefab")
    /// onto GirlPlayer and ManPlayer's 65-bone rig with exact calibrated bone-local transforms (0 KB DLL overhead).
    /// Supports per-slot Mix &amp; Match: Hat (Goblin Helmet), Shirt (Goblin Armor), Pants (Goblin Pants).
    /// </summary>
    internal sealed class NativeGoblinArmorController
    {
        private const string GoblinPrefabPath = "models/goblin/goblin_prefab";

        private readonly struct GoblinPieceSpec
        {
            public readonly string InstanceName;
            public readonly string SourceName;
            public readonly string BoneName;
            public readonly int Slot; // 0 = Hat, 1 = Shirt, 2 = Pants
            public readonly Vector3 LocalPos;
            public readonly Quaternion LocalRot;
            public readonly Vector3 LocalScale;
            public readonly Vector3 MeshCenterOffset;

            public GoblinPieceSpec(string instanceName, string sourceName, string boneName, int slot,
                Vector3 localPos, Quaternion localRot, Vector3 localScale, Vector3 meshCenterOffset)
            {
                InstanceName = instanceName;
                SourceName = sourceName;
                BoneName = boneName;
                Slot = slot;
                LocalPos = localPos;
                LocalRot = localRot;
                LocalScale = localScale;
                MeshCenterOffset = meshCenterOffset;
            }
        }

        // Exact bone-local transforms computed from GirlPlayer_rig.json / ManPlayer_rig.json
        // matching the Blender 4.5 v3 preview + Ibrahim's +2.2cm pauldron elevation fix.
        private static readonly GoblinPieceSpec[] GirlSpecs =
        {
            new GoblinPieceSpec("helmet",          "helmet",          "Head",       0, new Vector3(+0.000000f, +0.001508f, +0.000202f), new Quaternion(-0.609012f, +0.000000f, +0.000000f, +0.793161f), new Vector3(-0.006400f, +0.007200f, +0.007200f), new Vector3(-0.00000f, +0.10930f, -0.60380f)),
            new GoblinPieceSpec("chest_armor",     "chest_armor",     "spine_03",   1, new Vector3(+0.000000f, +0.000075f, +0.001379f), new Quaternion(-0.592567f, +0.000000f, +0.000000f, +0.805521f), new Vector3(-0.009800f, +0.009400f, +0.009800f), new Vector3(-0.00000f, +0.14920f, -0.20110f)),
            new GoblinPieceSpec("back_armor",      "back_armor",      "spine_03",   1, new Vector3(-0.000000f, +0.000687f, -0.001171f), new Quaternion(-0.667044f, +0.000000f, +0.000000f, +0.745018f), new Vector3(-0.009800f, +0.009400f, +0.009800f), new Vector3(-0.00000f, -0.21010f, -0.19950f)),
            new GoblinPieceSpec("sholder_armor_r", "sholder_armor",   "upperarm_r", 1, new Vector3(-0.000659f, +0.001003f, +0.000082f), new Quaternion(+0.450198f, +0.546689f, -0.536613f, -0.458801f), new Vector3(-0.008400f, +0.008400f, +0.008400f), new Vector3(+0.27890f, -0.04560f, -0.36580f)),
            new GoblinPieceSpec("sholder_armor_l", "sholder_armor",   "upperarm_l", 1, new Vector3(+0.000659f, +0.001003f, +0.000082f), new Quaternion(-0.450198f, +0.546690f, -0.536612f, +0.458802f), new Vector3(+0.008400f, +0.008400f, +0.008400f), new Vector3(+0.27890f, -0.04560f, -0.36580f)),
            new GoblinPieceSpec("skirt",           "skirt",           "pelvis",     2, new Vector3(+0.000000f, -0.000194f, +0.001983f), new Quaternion(-0.808978f, +0.000000f, +0.000000f, +0.587839f), new Vector3(-0.009600f, +0.009200f, +0.009600f), new Vector3(-0.00000f, +0.15990f, +0.27590f)),
            new GoblinPieceSpec("right_leg_armor", "left_leg_armor",  "thigh_r",    2, new Vector3(+0.001066f, +0.001616f, -0.000492f), new Quaternion(+0.723293f, -0.024083f, -0.025258f, +0.689659f), new Vector3(-0.009600f, +0.009200f, +0.009400f), new Vector3(+0.24050f, -0.00140f, +0.17280f)),
            new GoblinPieceSpec("left_leg_armor",  "right_leg_armor", "thigh_l",    2, new Vector3(-0.001066f, +0.001616f, -0.000492f), new Quaternion(+0.723293f, +0.024083f, +0.025258f, +0.689659f), new Vector3(-0.009600f, +0.009200f, +0.009400f), new Vector3(-0.23160f, -0.00100f, +0.17280f)),
        };

        private static readonly GoblinPieceSpec[] ManSpecs =
        {
            new GoblinPieceSpec("helmet",          "helmet",          "Head",       0, new Vector3(+0.000000f, +0.001530f, +0.000250f), new Quaternion(-0.613320f, +0.000000f, +0.000000f, +0.789835f), new Vector3(-0.006800f, +0.007600f, +0.007600f), new Vector3(-0.00000f, +0.10930f, -0.60380f)),
            new GoblinPieceSpec("chest_armor",     "chest_armor",     "spine_03",   1, new Vector3(+0.000000f, +0.000217f, +0.001467f), new Quaternion(-0.594986f, +0.000000f, +0.000000f, +0.803736f), new Vector3(-0.011000f, +0.010400f, +0.010600f), new Vector3(-0.00000f, +0.14920f, -0.20110f)),
            new GoblinPieceSpec("back_armor",      "back_armor",      "spine_03",   1, new Vector3(-0.000000f, +0.000959f, -0.001307f), new Quaternion(-0.649603f, +0.000000f, +0.000000f, +0.760274f), new Vector3(-0.011000f, +0.010400f, +0.010600f), new Vector3(-0.00000f, -0.21010f, -0.19950f)),
            new GoblinPieceSpec("sholder_armor_r", "sholder_armor",   "upperarm_r", 1, new Vector3(-0.000745f, +0.000975f, +0.000204f), new Quaternion(+0.447564f, +0.549796f, -0.533430f, -0.461372f), new Vector3(-0.009200f, +0.009200f, +0.009200f), new Vector3(+0.27890f, -0.04560f, -0.36580f)),
            new GoblinPieceSpec("sholder_armor_l", "sholder_armor",   "upperarm_l", 1, new Vector3(+0.000745f, +0.000975f, +0.000204f), new Quaternion(-0.447562f, +0.549798f, -0.533428f, +0.461374f), new Vector3(+0.009200f, +0.009200f, +0.009200f), new Vector3(+0.27890f, -0.04560f, -0.36580f)),
            new GoblinPieceSpec("skirt",           "skirt",           "pelvis",     2, new Vector3(+0.000000f, +0.000019f, +0.001985f), new Quaternion(-0.815983f, +0.000000f, +0.000000f, +0.578076f), new Vector3(-0.010800f, +0.010200f, +0.010200f), new Vector3(-0.00000f, +0.15990f, +0.27590f)),
            new GoblinPieceSpec("right_leg_armor", "left_leg_armor",  "thigh_r",    2, new Vector3(+0.001374f, +0.001612f, -0.000410f), new Quaternion(+0.706595f, -0.024681f, -0.024675f, +0.706757f), new Vector3(-0.010000f, +0.009600f, +0.009800f), new Vector3(+0.24050f, -0.00140f, +0.17280f)),
            new GoblinPieceSpec("left_leg_armor",  "right_leg_armor", "thigh_l",    2, new Vector3(-0.001374f, +0.001612f, -0.000410f), new Quaternion(+0.706595f, +0.024680f, +0.024675f, +0.706757f), new Vector3(-0.010000f, +0.009600f, +0.009800f), new Vector3(-0.23160f, -0.00100f, +0.17280f)),
        };

        private static bool _catalogLoaded;
        private static readonly Dictionary<string, Mesh> _sourceMeshes = new Dictionary<string, Mesh>(StringComparer.OrdinalIgnoreCase);
        private static Material _sourceMaterial;

        private sealed class MountedPiece
        {
            public GameObject Pivot;
            public MeshRenderer Renderer;
            public int Slot;
        }

        private readonly List<MountedPiece> _mounted = new List<MountedPiece>(8);
        private Material _runtimeMaterial;
        private Transform _boundModelRoot;
        private bool _lastHatActive;
        private bool _lastShirtActive;
        private bool _lastPantsActive;
        private bool _lastVisible;

        public bool HasActiveHat => _lastHatActive;
        public bool HasActiveTorso => _lastShirtActive;

        public void ResetForNewRig()
        {
            DestroyMounted();
            _boundModelRoot = null;
            _lastHatActive = _lastShirtActive = _lastPantsActive = _lastVisible = false;
        }

        public void Dispose()
        {
            ResetForNewRig();
            if (_runtimeMaterial != null)
            {
                UnityEngine.Object.Destroy(_runtimeMaterial);
                _runtimeMaterial = null;
            }
        }

        public bool Update(PlayerRigBinder rig, WardrobeLoadout loadout, bool bodyVisible, Color voxelLight)
        {
            if (rig == null || !rig.IsBound)
                return false;

            if (_boundModelRoot != rig.ModelRoot)
            {
                ResetForNewRig();
                _boundModelRoot = rig.ModelRoot;
            }

            bool masterOn = WardrobeConfig.Enabled.Value && WardrobeConfig.Show3dArmor.Value;
            string ov = WardrobeConfig.ArmorSet3dOverride.Value ?? "Auto";

            bool wantHat, wantShirt, wantPants;
            if (!masterOn || string.Equals(ov, "None", StringComparison.OrdinalIgnoreCase))
            {
                wantHat = wantShirt = wantPants = false;
            }
            else if (string.Equals(ov, "Goblin", StringComparison.OrdinalIgnoreCase))
            {
                wantHat = wantShirt = wantPants = true;
            }
            else if (WardrobeConfig.AutoSyncEquipment.Value)
            {
                wantHat = loadout.HatStyle == ArmorStyleId.Goblin;
                wantShirt = loadout.ShirtStyle == ArmorStyleId.Goblin;
                wantPants = loadout.PantsStyle == ArmorStyleId.Goblin;
            }
            else
            {
                wantHat = wantShirt = wantPants = false;
            }

            bool anyWant = wantHat || wantShirt || wantPants;
            if (anyWant && _mounted.Count == 0)
            {
                EnsureMounted(rig);
            }

            bool stateChanged = wantHat != _lastHatActive
                || wantShirt != _lastShirtActive
                || wantPants != _lastPantsActive
                || bodyVisible != _lastVisible;

            if (_mounted.Count > 0)
            {
                for (int i = 0; i < _mounted.Count; i++)
                {
                    var mp = _mounted[i];
                    if (mp.Pivot == null) continue;
                    bool slotOn = mp.Slot == 0 ? wantHat : (mp.Slot == 1 ? wantShirt : wantPants);
                    bool show = bodyVisible && slotOn;
                    if (mp.Pivot.activeSelf != show)
                        mp.Pivot.SetActive(show);
                }

                UpdateVoxelGi(voxelLight);
            }

            if (stateChanged && (wantHat || wantShirt || wantPants || _lastHatActive || _lastShirtActive || _lastPantsActive))
            {
                WardrobeTelemetry.Log("GOBLIN3D", $"Hat={wantHat} Shirt={wantShirt} Pants={wantPants} Vis={bodyVisible} Mounted={_mounted.Count}");
            }

            _lastHatActive = wantHat;
            _lastShirtActive = wantShirt;
            _lastPantsActive = wantPants;
            _lastVisible = bodyVisible;
            return stateChanged;
        }

        private void EnsureMounted(PlayerRigBinder rig)
        {
            EnsureSourceCatalogLoaded();
            if (_sourceMeshes.Count == 0)
                return;

            if (_runtimeMaterial == null && _sourceMaterial != null)
            {
                _runtimeMaterial = new Material(_sourceMaterial);
                _runtimeMaterial.name = "AetherWardrobe_GoblinArmorMat";
                if (_runtimeMaterial.HasProperty("_Color"))
                    _runtimeMaterial.SetColor("_Color", Color.white);
            }

            var specs = rig.IsFemale ? GirlSpecs : ManSpecs;
            int layer = rig.ModelRoot.gameObject.layer;

            for (int i = 0; i < specs.Length; i++)
            {
                var spec = specs[i];
                if (!_sourceMeshes.TryGetValue(spec.SourceName, out Mesh mesh) || mesh == null)
                    continue;

                Transform bone = ResolveBone(rig, spec.BoneName);
                if (bone == null)
                    continue;

                var pivot = new GameObject("AetherGoblin_" + spec.InstanceName);
                pivot.layer = layer;
                pivot.transform.SetParent(bone, false);
                pivot.transform.localPosition = spec.LocalPos;
                pivot.transform.localRotation = spec.LocalRot;
                pivot.transform.localScale = spec.LocalScale;

                var meshGo = new GameObject("Mesh");
                meshGo.layer = layer;
                meshGo.transform.SetParent(pivot.transform, false);
                meshGo.transform.localPosition = spec.MeshCenterOffset;
                meshGo.transform.localRotation = Quaternion.identity;
                meshGo.transform.localScale = Vector3.one;

                var mf = meshGo.AddComponent<MeshFilter>();
                bool isSkirt = string.Equals(spec.SourceName, "skirt", StringComparison.OrdinalIgnoreCase);
                Mesh useMesh = isSkirt ? TryMakeDoubleSided(mesh) : mesh;
                mf.sharedMesh = useMesh;

                var mr = meshGo.AddComponent<MeshRenderer>();
                mr.sharedMaterial = _runtimeMaterial != null ? _runtimeMaterial : _sourceMaterial;
                mr.shadowCastingMode = UnityEngine.Rendering.ShadowCastingMode.On;
                mr.receiveShadows = true;

                // Fallback when Unity marks the native skirt mesh non-readable: mirror X (-1) on a sibling renderer
                // so Unity flips triangle winding and renders the inner/back face cleanly with its original texture.
                if (isSkirt && useMesh == mesh)
                {
                    var backGo = new GameObject("Mesh_Back");
                    backGo.layer = layer;
                    backGo.transform.SetParent(pivot.transform, false);
                    backGo.transform.localPosition = new Vector3(
                        -spec.MeshCenterOffset.x,
                        spec.MeshCenterOffset.y + 0.003f,
                        spec.MeshCenterOffset.z);
                    backGo.transform.localRotation = Quaternion.identity;
                    backGo.transform.localScale = new Vector3(-1f, 1f, 1f);

                    var bmf = backGo.AddComponent<MeshFilter>();
                    bmf.sharedMesh = mesh;
                    var bmr = backGo.AddComponent<MeshRenderer>();
                    bmr.sharedMaterial = _runtimeMaterial != null ? _runtimeMaterial : _sourceMaterial;
                    bmr.shadowCastingMode = UnityEngine.Rendering.ShadowCastingMode.Off;
                    bmr.receiveShadows = true;
                }

                pivot.SetActive(false);
                _mounted.Add(new MountedPiece { Pivot = pivot, Renderer = mr, Slot = spec.Slot });
            }

            WardrobeTelemetry.Log("GOBLIN3D", $"Mounted {_mounted.Count}/{specs.Length} native goblin armor pieces on {(rig.IsFemale ? "GirlPlayer" : "ManPlayer")}");
        }

        private void UpdateVoxelGi(Color voxelLight)
        {
            if (_runtimeMaterial == null || !WardrobeConfig.VoxelGiEnabled.Value)
                return;

            float fill = Mathf.Clamp01(WardrobeConfig.VoxelGiFill.Value) * 0.42f;
            if (_runtimeMaterial.HasProperty("_EmissionColor"))
            {
                _runtimeMaterial.EnableKeyword("_EMISSION");
                _runtimeMaterial.SetColor("_EmissionColor", new Color(
                    voxelLight.r * fill,
                    voxelLight.g * fill,
                    voxelLight.b * fill,
                    1f));
            }
        }

        private static Transform ResolveBone(PlayerRigBinder rig, string boneName)
        {
            switch (boneName)
            {
                case "Head": return rig.Head;
                case "spine_03": return rig.Spine03;
                case "upperarm_l": return rig.UpperArmL;
                case "upperarm_r": return rig.UpperArmR;
                case "pelvis": return rig.Pelvis;
                case "thigh_l": return rig.ThighL;
                case "thigh_r": return rig.ThighR;
                default: return null;
            }
        }

        private static void EnsureSourceCatalogLoaded()
        {
            if (_catalogLoaded) return;
            _catalogLoaded = true;

            GameObject prefab = null;
            try { prefab = Resources.Load<GameObject>(GoblinPrefabPath); } catch { }
            if (prefab == null)
            {
                WardrobeTelemetry.Log("GOBLIN3D", $"Resources.Load failed for '{GoblinPrefabPath}'");
                return;
            }

            var mfs = prefab.GetComponentsInChildren<MeshFilter>(true);
            for (int i = 0; i < mfs.Length; i++)
            {
                var mf = mfs[i];
                if (mf == null || mf.sharedMesh == null) continue;
                string n = mf.gameObject.name;
                if (IsWantedPiece(n) && !_sourceMeshes.ContainsKey(n))
                {
                    _sourceMeshes[n] = mf.sharedMesh;
                    if (_sourceMaterial == null)
                    {
                        var mr = mf.GetComponent<MeshRenderer>();
                        if (mr != null && mr.sharedMaterial != null)
                            _sourceMaterial = mr.sharedMaterial;
                    }
                }
            }

            var smrs = prefab.GetComponentsInChildren<SkinnedMeshRenderer>(true);
            for (int i = 0; i < smrs.Length; i++)
            {
                var smr = smrs[i];
                if (smr == null || smr.sharedMesh == null) continue;
                string n = smr.gameObject.name;
                if (string.Equals(n, "skirt", StringComparison.OrdinalIgnoreCase) && !_sourceMeshes.ContainsKey(n))
                {
                    _sourceMeshes[n] = smr.sharedMesh;
                    if (_sourceMaterial == null && smr.sharedMaterial != null)
                        _sourceMaterial = smr.sharedMaterial;
                }
            }

            WardrobeTelemetry.Log("GOBLIN3D", $"Loaded {_sourceMeshes.Count} native meshes from '{GoblinPrefabPath}', mat={(_sourceMaterial != null ? _sourceMaterial.name : "NULL")}");
        }

        private static bool IsWantedPiece(string name)
        {
            return string.Equals(name, "helmet", StringComparison.OrdinalIgnoreCase)
                || string.Equals(name, "chest_armor", StringComparison.OrdinalIgnoreCase)
                || string.Equals(name, "back_armor", StringComparison.OrdinalIgnoreCase)
                || string.Equals(name, "sholder_armor", StringComparison.OrdinalIgnoreCase)
                || string.Equals(name, "left_leg_armor", StringComparison.OrdinalIgnoreCase)
                || string.Equals(name, "right_leg_armor", StringComparison.OrdinalIgnoreCase);
        }

        private static Mesh _doubleSidedSkirtMesh;

        private static Mesh TryMakeDoubleSided(Mesh src)
        {
            if (src == null || !src.isReadable) return src;
            if (_doubleSidedSkirtMesh != null) return _doubleSidedSkirtMesh;

            Vector3[] v0 = src.vertices;
            Vector3[] n0 = src.normals;
            Vector2[] uv0 = src.uv;
            int[] t0 = src.triangles;
            if (v0 == null || v0.Length == 0 || t0 == null || t0.Length == 0)
                return src;

            int vc = v0.Length;
            var v = new Vector3[vc * 2];
            var n = new Vector3[vc * 2];
            var uv = new Vector2[vc * 2];
            var t = new int[t0.Length * 2];

            for (int i = 0; i < vc; i++)
            {
                v[i] = v0[i];
                Vector3 norm = (n0 != null && i < n0.Length) ? n0[i] : Vector3.forward;
                n[i] = norm;
                Vector2 u = (uv0 != null && i < uv0.Length) ? uv0[i] : Vector2.zero;
                uv[i] = u;

                v[vc + i] = v0[i] - norm * 0.002f;
                n[vc + i] = -norm;
                uv[vc + i] = u;
            }

            for (int i = 0; i < t0.Length; i += 3)
            {
                t[i] = t0[i];
                t[i + 1] = t0[i + 1];
                t[i + 2] = t0[i + 2];

                int bi = t0.Length + i;
                t[bi] = vc + t0[i];
                t[bi + 1] = vc + t0[i + 2];
                t[bi + 2] = vc + t0[i + 1];
            }

            var dst = new Mesh { name = src.name + "_DoubleSided" };
            dst.vertices = v;
            dst.normals = n;
            dst.uv = uv;
            dst.triangles = t;
            dst.RecalculateBounds();
            _doubleSidedSkirtMesh = dst;
            return dst;
        }

        private void DestroyMounted()
        {
            for (int i = 0; i < _mounted.Count; i++)
            {
                if (_mounted[i].Pivot != null)
                    UnityEngine.Object.Destroy(_mounted[i].Pivot);
            }
            _mounted.Clear();
        }
    }
}
