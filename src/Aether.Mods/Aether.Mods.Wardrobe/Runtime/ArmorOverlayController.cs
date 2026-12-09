using System;
using System.Collections.Generic;
using UnityEngine;
using UObject = UnityEngine.Object;

namespace Aether.Mods.Wardrobe
{
    /// <summary>
    /// Mounts real 3D skinned armor overlays (Hat, Torso, Legs, Boots) and 3D jewelry (Necklace, Ring on ring_01_r)
    /// onto the bound 3rd-person player rig with per-slot Mix &amp; Match, Voxel-GI lighting, and KinesisRigBridge sync.
    /// </summary>
    internal sealed class ArmorOverlayController
    {
        private readonly Dictionary<string, Mesh> _meshCache = new Dictionary<string, Mesh>(StringComparer.OrdinalIgnoreCase);

        private SkinnedMeshRenderer _hatSmr;
        private SkinnedMeshRenderer _torsoSmr;
        private SkinnedMeshRenderer _legsSmr;
        private SkinnedMeshRenderer _bootsSmr;
        private SkinnedMeshRenderer _neckSmr;
        private GameObject _ringObj;
        private MeshFilter _ringFilter;
        private MeshRenderer _ringRenderer;

        private string _activeHatKey = string.Empty;
        private string _activeTorsoKey = string.Empty;
        private string _activeLegsKey = string.Empty;
        private string _activeBootsKey = string.Empty;
        private string _activeNeckKey = string.Empty;
        private string _activeRingKey = string.Empty;

        private Material _vertexColorMat;
        private MaterialPropertyBlock _mpb;

        public bool Has3dHat => _hatSmr != null && _hatSmr.gameObject.activeSelf;
        public bool Has3dTorso => _torsoSmr != null && _torsoSmr.gameObject.activeSelf;
        public bool Has3dBoots => _bootsSmr != null && _bootsSmr.gameObject.activeSelf;

        public void ResetForNewRig()
        {
            DestroySlots();
            ClearMeshCache();
        }

        public void Dispose()
        {
            DestroySlots();
            ClearMeshCache();
            if (_vertexColorMat != null) { try { UObject.Destroy(_vertexColorMat); } catch { } _vertexColorMat = null; }
        }

        /// <summary>
        /// Updates all 6 armor/jewelry slots. Returns true if any slot mesh or visibility changed.
        /// </summary>
        public bool Update(PlayerRigBinder rig, WardrobeLoadout lo, bool bodyVisible, Color voxelLight)
        {
            if (rig == null || !rig.IsBound) return false;

            bool masterOn = WardrobeConfig.Enabled.Value && WardrobeConfig.Show3dArmor.Value && bodyVisible;
            if (!masterOn)
            {
                bool any = SetAllActive(false);
                return any;
            }

            EnsureMaterial();
            if (_mpb == null) _mpb = new MaterialPropertyBlock();

            string g = rig.IsFemale ? "F:" : "M:";
            string setOv = WardrobeConfig.ArmorSet3dOverride.Value;
            bool isAutoSet = string.IsNullOrEmpty(setOv) || setOv.Equals("Auto", StringComparison.OrdinalIgnoreCase);
            bool isNoneSet = string.Equals(setOv, "None", StringComparison.OrdinalIgnoreCase);

            // Resolve per-slot Mix & Match keys
            string hatKey = ResolveHatKey(g, lo, isAutoSet, isNoneSet, setOv);
            string torsoKey = ResolveArmorSlotKey(g, "Torso", lo.ShirtStyle, isAutoSet, isNoneSet, setOv);
            string legsKey = ResolveArmorSlotKey(g, "Legs", lo.PantsStyle, isAutoSet, isNoneSet, setOv);
            string bootsKey = ResolveArmorSlotKey(g, "Boots", lo.BootsStyle, isAutoSet, isNoneSet, setOv);
            string neckKey = ResolveNeckKey(g, lo);
            string ringKey = ResolveRingKey(lo);

            bool changed = false;
            changed |= UpdateSkinnedSlot(ref _hatSmr, ref _activeHatKey, hatKey, "AetherWardrobe_Armor_Hat", rig.ReferenceBodySmr, rig.ModelRoot);
            changed |= UpdateSkinnedSlot(ref _torsoSmr, ref _activeTorsoKey, torsoKey, "AetherWardrobe_Armor_Torso", rig.ReferenceBodySmr, rig.ModelRoot);
            changed |= UpdateSkinnedSlot(ref _legsSmr, ref _activeLegsKey, legsKey, "AetherWardrobe_Armor_Legs", rig.ReferenceLegsSmr ?? rig.ReferenceBodySmr, rig.ModelRoot);
            changed |= UpdateSkinnedSlot(ref _bootsSmr, ref _activeBootsKey, bootsKey, "AetherWardrobe_Armor_Boots", rig.ReferenceBootsSmr ?? rig.ReferenceBodySmr, rig.ModelRoot);
            changed |= UpdateSkinnedSlot(ref _neckSmr, ref _activeNeckKey, neckKey, "AetherWardrobe_Jewelry_Neck", rig.ReferenceBodySmr, rig.ModelRoot);
            changed |= UpdateRingSlot(rig, ringKey);

            // Apply responsive Voxel-GI lighting to all active 3D armor & jewelry renderers
            float giBoost = WardrobeConfig.VoxelGiEnabled.Value
                ? Mathf.Clamp(0.68f + WardrobeConfig.VoxelGiFill.Value * 0.58f, 0.50f, 1.18f)
                : 0.92f;
            Color lit = new Color(
                Mathf.Clamp01(voxelLight.r * giBoost),
                Mathf.Clamp01(voxelLight.g * giBoost),
                Mathf.Clamp01(voxelLight.b * giBoost),
                1f);
            _mpb.SetColor("_Color", lit);
            _mpb.SetColor("_BaseColor", lit);

            ApplyMpb(_hatSmr);
            ApplyMpb(_torsoSmr);
            ApplyMpb(_legsSmr);
            ApplyMpb(_bootsSmr);
            ApplyMpb(_neckSmr);
            if (_ringRenderer != null && _ringObj != null && _ringObj.activeSelf)
                _ringRenderer.SetPropertyBlock(_mpb);

            return changed;
        }

        private static string ResolveHatKey(string g, WardrobeLoadout lo, bool isAutoSet, bool isNoneSet, string setOv)
        {
            string headOv = WardrobeConfig.HeadGearOverride.Value;
            if (string.Equals(headOv, "MinerHelmet", StringComparison.OrdinalIgnoreCase))
                return g + "Miner:Hat";
            if (!string.IsNullOrEmpty(headOv) && !headOv.Equals("Auto", StringComparison.OrdinalIgnoreCase))
                return string.Empty; // VikingHelmet/MageHat/None handled by VanillaAssetGear

            if (isNoneSet) return string.Empty;
            if (!isAutoSet) return MapStyleToKey(g, "Hat", setOv);

            if (!WardrobeConfig.AutoSyncEquipment.Value) return string.Empty;
            if (lo.HasMinerHelmet) return g + "Miner:Hat";
            return MapStyleToKey(g, "Hat", lo.HatStyle.ToString());
        }

        private static string ResolveArmorSlotKey(string g, string slot, ArmorStyleId equipped, bool isAutoSet, bool isNoneSet, string setOv)
        {
            if (isNoneSet) return string.Empty;
            if (!isAutoSet) return MapStyleToKey(g, slot, setOv);
            if (!WardrobeConfig.AutoSyncEquipment.Value) return string.Empty;
            return MapStyleToKey(g, slot, equipped.ToString());
        }

        private static string MapStyleToKey(string g, string slot, string styleName)
        {
            // Warrior and Dragon sets are now handled by dedicated AAA PBR AWP2 controllers
            // (WarriorArmorController & DragonArmorController), so legacy vertex-color overlays yield cleanly.
            return string.Empty;
        }

        private static string ResolveNeckKey(string g, WardrobeLoadout lo)
        {
            string ov = WardrobeConfig.NecklaceOverride.Value;
            if (string.Equals(ov, "None", StringComparison.OrdinalIgnoreCase)) return string.Empty;
            if (string.Equals(ov, "Life", StringComparison.OrdinalIgnoreCase)) return g + "Neck:Life";
            if (string.Equals(ov, "Spirit", StringComparison.OrdinalIgnoreCase)) return g + "Neck:Spirit";

            if (!WardrobeConfig.AutoSyncEquipment.Value) return string.Empty;
            if (lo.EquippedNecklace == NecklaceId.Life) return g + "Neck:Life";
            if (lo.EquippedNecklace == NecklaceId.Spirit) return g + "Neck:Spirit";
            return string.Empty;
        }

        private static string ResolveRingKey(WardrobeLoadout lo)
        {
            string ov = WardrobeConfig.RingOverride.Value;
            if (string.Equals(ov, "None", StringComparison.OrdinalIgnoreCase)) return string.Empty;
            if (string.Equals(ov, "Basic", StringComparison.OrdinalIgnoreCase)) return "Ring:Basic";
            if (string.Equals(ov, "Air", StringComparison.OrdinalIgnoreCase)) return "Ring:Air";
            if (string.Equals(ov, "Mistic", StringComparison.OrdinalIgnoreCase)) return "Ring:Mistic";
            if (string.Equals(ov, "Dragon", StringComparison.OrdinalIgnoreCase)) return "Ring:Dragon";

            if (!WardrobeConfig.AutoSyncEquipment.Value) return string.Empty;
            switch (lo.EquippedRing)
            {
                case RingId.Basic: return "Ring:Basic";
                case RingId.Air: return "Ring:Air";
                case RingId.Mistic: return "Ring:Mistic";
                case RingId.Dragon: return "Ring:Dragon";
                default: return string.Empty;
            }
        }

        private bool UpdateSkinnedSlot(ref SkinnedMeshRenderer smr, ref string activeKey, string wantKey,
            string goName, SkinnedMeshRenderer refSmr, Transform modelRoot)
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
                // Parent alongside reference SkinnedMeshRenderer so local transform & scale match 1:1
                go.transform.SetParent(refSmr.transform.parent, false);
                go.transform.localPosition = refSmr.transform.localPosition;
                go.transform.localRotation = refSmr.transform.localRotation;
                go.transform.localScale = refSmr.transform.localScale;

                smr = go.AddComponent<SkinnedMeshRenderer>();
                smr.bones = refSmr.bones;
                smr.rootBone = refSmr.rootBone;
                smr.sharedMaterial = _vertexColorMat;
                smr.updateWhenOffscreen = true;
                changed = true;
            }

            if (!string.Equals(activeKey, wantKey, StringComparison.Ordinal))
            {
                Mesh mesh = GetOrBuildSkinnedMesh(wantKey, refSmr);
                if (mesh != null)
                {
                    smr.sharedMesh = mesh;
                    activeKey = wantKey;
                    WardrobeTelemetry.Log("ARMOR3D", $"Mounted {goName} <- '{wantKey}' ({mesh.vertexCount} verts)");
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

        private bool UpdateRingSlot(PlayerRigBinder rig, string wantKey)
        {
            if (string.IsNullOrEmpty(wantKey) || rig.Ring01R == null)
            {
                if (_ringObj != null && _ringObj.activeSelf)
                {
                    _ringObj.SetActive(false);
                    _activeRingKey = string.Empty;
                    return true;
                }
                return false;
            }

            bool changed = false;
            if (_ringObj == null)
            {
                _ringObj = new GameObject("AetherWardrobe_Jewelry_Ring")
                {
                    hideFlags = HideFlags.DontSave,
                    layer = rig.ModelRoot.gameObject.layer
                };
                _ringFilter = _ringObj.AddComponent<MeshFilter>();
                _ringRenderer = _ringObj.AddComponent<MeshRenderer>();
                _ringRenderer.sharedMaterial = _vertexColorMat;
                _ringRenderer.shadowCastingMode = UnityEngine.Rendering.ShadowCastingMode.Off;
                changed = true;
            }

            if (!string.Equals(_activeRingKey, wantKey, StringComparison.Ordinal))
            {
                if (!_meshCache.TryGetValue(wantKey, out Mesh mesh) || mesh == null)
                {
                    if (ArmorMeshLibrary.TryGet(wantKey, out var rec))
                    {
                        mesh = ArmorMeshLibrary.BuildRigidMesh(rec, 100f);
                        if (mesh != null) _meshCache[wantKey] = mesh;
                    }
                }
                if (mesh != null)
                {
                    _ringFilter.sharedMesh = mesh;
                    _activeRingKey = wantKey;
                    WardrobeTelemetry.Log("RING3D", $"Mounted '{wantKey}' on {rig.Ring01R.name}@{rig.Ring01R.position:F3}");
                    changed = true;
                }
            }

            if (_ringFilter.sharedMesh != null)
            {
                if (!_ringObj.activeSelf) { _ringObj.SetActive(true); changed = true; }
                // Wrap band around the proximal phalanx of ring_01_r with gem facing the back of the hand
                _ringObj.transform.position = rig.Ring01R.position + rig.Ring01R.up * 0.008f;
                _ringObj.transform.rotation = rig.Ring01R.rotation * Quaternion.Euler(90f, 0f, 0f);
                _ringObj.transform.localScale = Vector3.one * 0.78f;
            }
            return changed;
        }

        private Mesh GetOrBuildSkinnedMesh(string key, SkinnedMeshRenderer refSmr)
        {
            if (_meshCache.TryGetValue(key, out Mesh cached) && cached != null)
                return cached;

            if (!ArmorMeshLibrary.TryGet(key, out var rec))
                return null;

            Mesh built = ArmorMeshLibrary.BuildSkinnedMesh(rec, refSmr);
            if (built != null)
                _meshCache[key] = built;
            return built;
        }

        private void EnsureMaterial()
        {
            if (_vertexColorMat != null) return;
            // Particles/Standard Surface supports BOTH vertex colors (Mesh.colors32) AND 3D directional lighting!
            Shader sh = Shader.Find("Particles/Standard Surface")
                ?? Shader.Find("Sprites/Default")
                ?? Shader.Find("Legacy Shaders/Diffuse");
            _vertexColorMat = new Material(sh)
            {
                name = "AetherWardrobe_Armor3DMat",
                hideFlags = HideFlags.HideAndDontSave,
                color = Color.white
            };
            if (_vertexColorMat.HasProperty("_Glossiness")) _vertexColorMat.SetFloat("_Glossiness", 0.42f);
            if (_vertexColorMat.HasProperty("_Metallic")) _vertexColorMat.SetFloat("_Metallic", 0.30f);
        }

        private void ApplyMpb(SkinnedMeshRenderer smr)
        {
            if (smr != null && smr.gameObject.activeSelf && _mpb != null)
                smr.SetPropertyBlock(_mpb);
        }

        private bool SetAllActive(bool active)
        {
            bool changed = false;
            changed |= SetGo(_hatSmr, active);
            changed |= SetGo(_torsoSmr, active);
            changed |= SetGo(_legsSmr, active);
            changed |= SetGo(_bootsSmr, active);
            changed |= SetGo(_neckSmr, active);
            if (_ringObj != null && _ringObj.activeSelf != active) { _ringObj.SetActive(active); changed = true; }
            return changed;
        }

        private static bool SetGo(SkinnedMeshRenderer smr, bool active)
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
            DestroySmr(ref _hatSmr); _activeHatKey = string.Empty;
            DestroySmr(ref _torsoSmr); _activeTorsoKey = string.Empty;
            DestroySmr(ref _legsSmr); _activeLegsKey = string.Empty;
            DestroySmr(ref _bootsSmr); _activeBootsKey = string.Empty;
            DestroySmr(ref _neckSmr); _activeNeckKey = string.Empty;
            if (_ringObj != null) { try { UObject.Destroy(_ringObj); } catch { } _ringObj = null; }
            _ringFilter = null;
            _ringRenderer = null;
            _activeRingKey = string.Empty;
        }

        private static void DestroySmr(ref SkinnedMeshRenderer smr)
        {
            if (smr != null && smr.gameObject != null)
                try { UObject.Destroy(smr.gameObject); } catch { }
            smr = null;
        }

        private void ClearMeshCache()
        {
            foreach (var kv in _meshCache)
                if (kv.Value != null) try { UObject.Destroy(kv.Value); } catch { }
            _meshCache.Clear();
        }
    }
}
