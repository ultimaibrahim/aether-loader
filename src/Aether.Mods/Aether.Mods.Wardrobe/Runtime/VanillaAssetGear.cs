using System;
using UnityEngine;
using UObject = UnityEngine.Object;

namespace Aether.Mods.Wardrobe
{
    public enum HeadGearId
    {
        None = 0,
        VikingHelmet = 1,
        MageHat = 2
    }

    /// <summary>
    /// Clones and mounts REAL 3D assets verified in Block Story's own Resources:
    /// - Back: Angel Goblin Phantom Wings, JetPack, Knight Cape (with subtle motion sway), Bronze/Magic Shields.
    /// - Head: Viking Helmet, Mage Hat.
    /// - Hair: Real 3D hair meshes (models/peasants/male/prefabs/hairs/hair_01..05) mounted on head when hood is hidden
    ///   so the character never looks bald.
    /// Automatically hides AetherKinesis_SpringCape while Wardrobe back gear is active.
    /// </summary>
    internal sealed class VanillaAssetGear
    {
        private GameObject _backRoot;
        private Renderer[] _backRenderers;
        private BackGearId _activeBack = BackGearId.None;
        private float _capeSwayPhase;
        private float _wingDeploy = 0.36f;
        private float _wingIntensity = 1.8f;

        private GameObject _headRoot;
        private Renderer[] _headRenderers;
        private HeadGearId _activeHead = HeadGearId.None;

        private GameObject _hairRoot;
        private Renderer[] _hairRenderers;
        private string _activeHairKey = string.Empty;

        private GameObject _kinesisCapeCached;
        private float _nextCapeLookup;
        private bool _hidKinesisCape;

        private MaterialPropertyBlock _mpb;

        public bool HasActiveHeadGear => _activeHead != HeadGearId.None && _headRoot != null && _headRoot.activeSelf;
        public bool HasActiveBackGear => _activeBack != BackGearId.None && _backRoot != null && _backRoot.activeSelf;

        public void Dispose(KinesisBridgeClient bridge = null)
        {
            if (bridge != null && bridge.IsAvailable)
                bridge.SetExternalCapeOverride(false);
            else
                RestoreKinesisCape();
            DestroyBack();
            DestroyHead();
            DestroyHair();
            _kinesisCapeCached = null;
        }

        public void Update(
            PlayerRigBinder rig,
            WardrobeLoadout loadout,
            bool bodyVisible,
            bool hoodHidden,
            bool flying,
            bool grounded,
            float verticalVel,
            float speed,
            Color voxelLight,
            float dt,
            KinesisBridgeClient bridge)
        {
            if (rig == null || !rig.IsBound) return;

            bool masterOn = WardrobeConfig.Enabled.Value && bodyVisible;
            if (!masterOn)
            {
                if (_backRoot != null && _backRoot.activeSelf) _backRoot.SetActive(false);
                if (_headRoot != null && _headRoot.activeSelf) _headRoot.SetActive(false);
                if (_hairRoot != null && _hairRoot.activeSelf) _hairRoot.SetActive(false);
                if (bridge != null && bridge.IsAvailable)
                    bridge.SetExternalCapeOverride(false);
                else
                    RestoreKinesisCape();
                return;
            }

            if (_mpb == null) _mpb = new MaterialPropertyBlock();

            // 1. Back Gear (REAL Block Story Phantom Wings, JetPack, Knight Cape, Shields)
            BackGearId wantBack = EquipmentTracker.ParseBackGearOverride(
                WardrobeConfig.BackGearOverride.Value, loadout.EquippedBackGear);
            UpdateBack(rig, wantBack, flying, grounded, verticalVel, speed, voxelLight, dt);

            if (bridge != null && bridge.IsAvailable)
            {
                bridge.SetExternalCapeOverride(wantBack != BackGearId.None);
            }
            else if (wantBack != BackGearId.None)
            {
                SuppressKinesisCape();
            }
            else
            {
                RestoreKinesisCape();
            }

            // Non-player NPC headgear (Viking/Mage) removed from active flow
            if (_headRoot != null && _headRoot.activeSelf) _headRoot.SetActive(false);
            if (_hairRoot != null && _hairRoot.activeSelf) _hairRoot.SetActive(false);
        }

        private void SuppressKinesisCape()
        {
            if (_kinesisCapeCached == null && Time.unscaledTime >= _nextCapeLookup)
            {
                _nextCapeLookup = Time.unscaledTime + 1.0f;
                try { _kinesisCapeCached = GameObject.Find("AetherKinesis_SpringCape"); } catch { }
            }
            if (_kinesisCapeCached != null && _kinesisCapeCached.activeSelf)
            {
                _kinesisCapeCached.SetActive(false);
                _hidKinesisCape = true;
            }
        }

        private void RestoreKinesisCape()
        {
            if (_hidKinesisCape && _kinesisCapeCached != null)
            {
                try { _kinesisCapeCached.SetActive(true); } catch { }
            }
            _hidKinesisCape = false;
        }

        private static HeadGearId ResolveHeadGear()
        {
            string ov = WardrobeConfig.HeadGearOverride.Value;
            if (string.IsNullOrEmpty(ov) || ov.Equals("Auto", StringComparison.OrdinalIgnoreCase)
                || ov.Equals("None", StringComparison.OrdinalIgnoreCase))
                return HeadGearId.None;

            if (Enum.TryParse(ov, true, out HeadGearId parsed))
                return parsed;
            return HeadGearId.None;
        }

        private void UpdateBack(PlayerRigBinder rig, BackGearId gear, bool flying, bool grounded, float verticalVel, float speed, Color voxelLight, float dt)
        {
            if (gear == BackGearId.None || rig.Spine03 == null)
            {
                if (_backRoot != null && _backRoot.activeSelf) _backRoot.SetActive(false);
                return;
            }

            if (_activeBack != gear || _backRoot == null)
                BuildBack(gear, rig.ModelRoot.gameObject.layer);

            if (_backRoot == null) return;
            if (!_backRoot.activeSelf) _backRoot.SetActive(true);

            // +ModelRoot.forward = character BACK, -ModelRoot.forward = character FRONT
            Vector3 backDir = rig.ModelRoot.forward;
            Quaternion backRot = Quaternion.LookRotation(backDir, Vector3.up);

            float backOffset = 0.14f;
            float upOffset = 0.04f;
            switch (gear)
            {
                case BackGearId.AngelWings: backOffset = 0.16f; upOffset = 0.24f; break;
                case BackGearId.JetPack: backOffset = 0.17f; upOffset = -0.04f; break;
                case BackGearId.KnightCape: backOffset = 0.15f; upOffset = -0.26f; break;
                case BackGearId.BronzeShield:
                case BackGearId.MagicShield: backOffset = 0.16f; upOffset = -0.02f; break;
            }

            _backRoot.transform.position = rig.Spine03.position + backDir * backOffset + Vector3.up * upOffset;

            if (gear == BackGearId.KnightCape)
            {
                _capeSwayPhase += Mathf.Min(dt, 0.05f) * (2.4f + Mathf.Min(speed, 10f) * 0.6f);
                float liftPitch = Mathf.Clamp(speed * 3.8f + (flying ? 18f : 0f), 0f, 38f) + Mathf.Sin(_capeSwayPhase) * (1.8f + speed * 0.45f);
                float rollSway = Mathf.Cos(_capeSwayPhase * 0.7f) * (1.2f + speed * 0.35f);
                _backRoot.transform.rotation = backRot * Quaternion.Euler(liftPitch, 0f, rollSway);
                _backRoot.transform.localScale = Vector3.one;
            }
            else if (gear == BackGearId.AngelWings)
            {
                // 3-state smooth wing deployment:
                // 1) Grounded/idle: tucked & soft (0.36x, low glow)
                // 2) High fall (!grounded && verticalVel < -4.5): partially spread (0.72x, medium glow)
                // 3) Flying: fully open (1.15x, full glow + gentle breathing)
                // IMPORTANT: Keep _wing_speed CONSTANT (0.50f) so Mindblocks/Wing UV never glitches UV phase!
                bool highFall = !flying && !grounded && verticalVel < -4.5f;
                float targetDeploy = flying ? 1.15f : (highFall ? 0.72f : 0.36f);
                float targetIntensity = flying ? 5.8f : (highFall ? 3.8f : 1.7f);

                float smooth = 1f - Mathf.Exp(-Mathf.Min(dt, 0.05f) * 5.5f);
                _wingDeploy = Mathf.Lerp(_wingDeploy, targetDeploy, smooth);
                _wingIntensity = Mathf.Lerp(_wingIntensity, targetIntensity, smooth);

                _capeSwayPhase += Mathf.Min(dt, 0.05f) * (flying ? 3.0f : 1.4f);
                float gentlePitch = flying ? (6f + Mathf.Sin(_capeSwayPhase) * 4.5f) : (highFall ? 12f : -10f);

                _backRoot.transform.rotation = backRot * Quaternion.Euler(gentlePitch, 0f, 0f);
                _backRoot.transform.localScale = new Vector3(_wingDeploy, _wingDeploy * (flying ? 1.0f : 0.88f), _wingDeploy);
                UpdatePhantomWingShader(_wingIntensity);
            }
            else
            {
                _backRoot.transform.rotation = backRot;
                _backRoot.transform.localScale = Vector3.one;
            }

            if (gear != BackGearId.AngelWings)
                ApplyLightToRenderers(_backRenderers, voxelLight);
        }

        private void UpdatePhantomWingShader(float intensity)
        {
            if (_backRenderers == null || _mpb == null) return;
            _mpb.Clear();
            // Keep UV speed constant at 0.50f to avoid phase jumps when accelerating/stopping!
            _mpb.SetFloat("_wing_speed", 0.50f);
            _mpb.SetFloat("_wing_main_speed", 0.50f);
            _mpb.SetFloat("_intensity", intensity);
            _mpb.SetFloat("_dust_speed", 0.85f);
            for (int i = 0; i < _backRenderers.Length; i++)
            {
                Renderer r = _backRenderers[i];
                if (r != null && r.enabled)
                    r.SetPropertyBlock(_mpb);
            }
        }

        private void UpdateHead(PlayerRigBinder rig, HeadGearId head, Color voxelLight)
        {
            if (head == HeadGearId.None || rig.Head == null)
            {
                if (_headRoot != null && _headRoot.activeSelf) _headRoot.SetActive(false);
                return;
            }

            if (_activeHead != head || _headRoot == null)
                BuildHead(head, rig.ModelRoot.gameObject.layer);

            if (_headRoot == null) return;
            if (!_headRoot.activeSelf) _headRoot.SetActive(true);

            Vector3 frontDir = -rig.ModelRoot.forward;
            float yOff = (head == HeadGearId.MageHat) ? 0.23f : 0.165f;
            _headRoot.transform.position = rig.Head.position + Vector3.up * yOff;
            _headRoot.transform.rotation = Quaternion.LookRotation(frontDir, Vector3.up);

            ApplyLightToRenderers(_headRenderers, voxelLight);
        }

        private void UpdateHair(PlayerRigBinder rig, bool wantHair, Color voxelLight)
        {
            if (_hairRoot != null && _hairRoot.activeSelf) _hairRoot.SetActive(false);
        }

        private static string ResolveHairPath(string pref, bool isFemale)
        {
            if (string.Equals(pref, "Hair1", StringComparison.OrdinalIgnoreCase)) return "models/peasants/male/prefabs/hairs/hair_01";
            if (string.Equals(pref, "Hair2", StringComparison.OrdinalIgnoreCase)) return "models/peasants/male/prefabs/hairs/hair_02";
            if (string.Equals(pref, "Hair3", StringComparison.OrdinalIgnoreCase)) return "models/peasants/male/prefabs/hairs/hair_03";
            if (string.Equals(pref, "Hair4", StringComparison.OrdinalIgnoreCase)) return "models/peasants/male/prefabs/hairs/hair_04";
            if (string.Equals(pref, "Hair5", StringComparison.OrdinalIgnoreCase)) return "models/peasants/male/prefabs/hairs/hair_05";
            // Auto default
            return isFemale
                ? "models/peasants/male/prefabs/hairs/hair_03"
                : "models/peasants/male/prefabs/hairs/hair_01";
        }

        private void BuildBack(BackGearId gear, int layer)
        {
            DestroyBack();
            _activeBack = gear;

            _backRoot = new GameObject($"AetherWardrobe_RealBack_{gear}")
            {
                hideFlags = HideFlags.DontSave,
                layer = layer
            };

            switch (gear)
            {
                case BackGearId.JetPack:
                {
                    GameObject src = LoadFirstPrefab(out string hitPath, "models/jetpack/jetpack", "vehicles/jetpack");
                    Bounds rb = default; bool hb = false; float sc = 1f;
                    if (src != null)
                        MountNormalizedClone(src, _backRoot.transform, targetMaxExtent: 0.52f, layer: layer, localEuler: new Vector3(0f, 180f, 0f), out rb, out hb, out sc);
                    _backRenderers = _backRoot.GetComponentsInChildren<Renderer>(true);
                    WardrobeTelemetry.DumpLoadAttempt("BACK:JetPack", hitPath ?? "models/jetpack/jetpack", src, _backRoot, _backRenderers, rb, hb, sc);
                    return;
                }
                case BackGearId.AngelWings:
                {
                    GameObject src = LoadFirstPrefab(out string hitPath, "models/goblin/phantom wings/phantomwings");
                    Bounds rb = default; bool hb = false; float sc = 1f;
                    if (src != null)
                        MountNormalizedClone(src, _backRoot.transform, targetMaxExtent: 1.35f, layer: layer, localEuler: Vector3.zero, out rb, out hb, out sc);
                    _backRenderers = _backRoot.GetComponentsInChildren<Renderer>(true);
                    WardrobeTelemetry.DumpLoadAttempt("BACK:AngelWings", hitPath ?? "models/goblin/phantom wings/phantomwings", src, _backRoot, _backRenderers, rb, hb, sc);
                    return;
                }
                case BackGearId.KnightCape:
                {
                    GameObject src = LoadFirstPrefab(out string hitPath, "models/skeletondata/equipment/cloak/cape");
                    Bounds rb = default; bool hb = false; float sc = 1f;
                    if (src != null)
                        MountNormalizedClone(src, _backRoot.transform, targetMaxExtent: 0.96f, layer: layer, localEuler: new Vector3(0f, 180f, 0f), out rb, out hb, out sc);
                    _backRenderers = _backRoot.GetComponentsInChildren<Renderer>(true);
                    WardrobeTelemetry.DumpLoadAttempt("BACK:KnightCape", hitPath ?? "models/skeletondata/equipment/cloak/cape", src, _backRoot, _backRenderers, rb, hb, sc);
                    return;
                }
                case BackGearId.BronzeShield:
                case BackGearId.MagicShield:
                {
                    string path = gear == BackGearId.BronzeShield
                        ? "models/skeletondata/equipment/shields/bronzeshield"
                        : "models/skeletondata/equipment/shields/magicshield";
                    GameObject src = LoadFirstPrefab(out string hitPath, path);
                    Bounds rb = default; bool hb = false; float sc = 1f;
                    if (src != null)
                        MountNormalizedClone(src, _backRoot.transform, targetMaxExtent: 0.58f, layer: layer, localEuler: new Vector3(0f, 0f, -15f), out rb, out hb, out sc);
                    _backRenderers = _backRoot.GetComponentsInChildren<Renderer>(true);
                    WardrobeTelemetry.DumpLoadAttempt($"BACK:{gear}", hitPath ?? path, src, _backRoot, _backRenderers, rb, hb, sc);
                    return;
                }
            }

            _backRenderers = _backRoot.GetComponentsInChildren<Renderer>(true);
        }

        private void BuildHead(HeadGearId head, int layer)
        {
            DestroyHead();
            _activeHead = head;

            string path = head == HeadGearId.MageHat
                ? "models/skeletondata/equipment/hat/hatr"
                : "models/skeletondata/equipment/helmet/vhelmet";
            float extent = head == HeadGearId.MageHat ? 0.48f : 0.43f;
            // hatr is baked Z-up in resources.assets (verified via wardrobe_telemetry.log rawCenter=(0,0,0.307))
            Vector3 headEuler = head == HeadGearId.MageHat ? new Vector3(-90f, 180f, 0f) : Vector3.zero;

            GameObject src = LoadFirstPrefab(out string hitPath, path);
            if (src == null)
            {
                WardrobeTelemetry.DumpLoadAttempt($"HEAD:{head}", path, null, null, null, default, false, 0f);
                return;
            }

            _headRoot = new GameObject($"AetherWardrobe_RealHead_{head}")
            {
                hideFlags = HideFlags.DontSave,
                layer = layer
            };
            MountNormalizedClone(src, _headRoot.transform, targetMaxExtent: extent, layer: layer, localEuler: headEuler, out Bounds rb, out bool hb, out float sc);
            _headRenderers = _headRoot.GetComponentsInChildren<Renderer>(true);
            WardrobeTelemetry.DumpLoadAttempt($"HEAD:{head}", hitPath ?? path, src, _headRoot, _headRenderers, rb, hb, sc);
        }

        private void BuildHair(string resourcePath, int layer)
        {
            DestroyHair();
            _activeHairKey = resourcePath;

            GameObject src = LoadFirstPrefab(out string hitPath, resourcePath);
            if (src == null)
            {
                WardrobeTelemetry.DumpLoadAttempt("HAIR", resourcePath, null, null, null, default, false, 0f);
                return;
            }

            // Peasant hair prefabs are Z-up (verified via wardrobe_telemetry.log rawCenter.z=1.703)
            SkinnedMeshRenderer smr = src.GetComponentInChildren<SkinnedMeshRenderer>(true);
            if (smr != null && smr.sharedMesh != null)
            {
                _hairRoot = new GameObject("AetherWardrobe_RealHair")
                {
                    hideFlags = HideFlags.DontSave,
                    layer = layer
                };

                var pivot = new GameObject("HairPivot") { hideFlags = HideFlags.DontSave, layer = layer };
                pivot.transform.SetParent(_hairRoot.transform, false);
                pivot.transform.localPosition = Vector3.zero;
                pivot.transform.localEulerAngles = new Vector3(-90f, 180f, 0f);

                var child = new GameObject("HairMesh") { hideFlags = HideFlags.DontSave, layer = layer };
                child.transform.SetParent(pivot.transform, false);
                var mf = child.AddComponent<MeshFilter>();
                mf.sharedMesh = smr.sharedMesh;
                var mr = child.AddComponent<MeshRenderer>();
                mr.sharedMaterials = smr.sharedMaterials;

                Bounds b = smr.sharedMesh.bounds;
                float maxDim = Mathf.Max(b.size.x, b.size.y, b.size.z);
                float scale = maxDim > 1e-4f ? (0.28f / maxDim) : 1f;
                child.transform.localScale = Vector3.one * scale;
                child.transform.localPosition = -b.center * scale;
                child.transform.localRotation = Quaternion.identity;

                _hairRenderers = new Renderer[] { mr };
                WardrobeTelemetry.DumpLoadAttempt("HAIR:SMR", hitPath ?? resourcePath, src, _hairRoot, _hairRenderers, b, true, scale);
                return;
            }

            _hairRoot = new GameObject("AetherWardrobe_RealHair")
            {
                hideFlags = HideFlags.DontSave,
                layer = layer
            };
            MountNormalizedClone(src, _hairRoot.transform, targetMaxExtent: 0.31f, layer: layer, localEuler: Vector3.zero, out Bounds hrb, out bool hhb, out float hsc);
            _hairRenderers = _hairRoot.GetComponentsInChildren<Renderer>(true);
            WardrobeTelemetry.DumpLoadAttempt("HAIR:GO", hitPath ?? resourcePath, src, _hairRoot, _hairRenderers, hrb, hhb, hsc);
        }

        private static GameObject LoadFirstPrefab(out string matchedPath, params string[] paths)
        {
            matchedPath = null;
            if (paths == null) return null;
            for (int i = 0; i < paths.Length; i++)
            {
                if (string.IsNullOrEmpty(paths[i])) continue;
                try
                {
                    GameObject go = Resources.Load<GameObject>(paths[i]);
                    if (go != null) { matchedPath = paths[i]; return go; }
                }
                catch { }
            }
            return null;
        }

        private static GameObject MountNormalizedClone(GameObject prefab, Transform parent, float targetMaxExtent, int layer, Vector3 localEuler,
            out Bounds rawBounds, out bool hasBounds, out float outScale)
        {
            GameObject clone = UObject.Instantiate(prefab);
            clone.name = prefab.name + "_WardrobeClone";
            clone.hideFlags = HideFlags.DontSave;
            StripUnsafeComponents(clone);
            SetLayerRecursive(clone, layer);

            clone.transform.SetParent(null, false);
            clone.transform.position = Vector3.zero;
            clone.transform.rotation = Quaternion.identity;
            clone.transform.localScale = Vector3.one;

            rawBounds = ComputeVisualBounds(clone, out hasBounds);
            float scale = 1f;
            Vector3 centerOffset = Vector3.zero;
            if (hasBounds)
            {
                float maxDim = Mathf.Max(rawBounds.size.x, rawBounds.size.y, rawBounds.size.z);
                if (maxDim > 1e-4f)
                    scale = targetMaxExtent / maxDim;
                centerOffset = -rawBounds.center * scale;
            }
            outScale = scale;

            var holder = new GameObject("NormalizedHolder") { hideFlags = HideFlags.DontSave, layer = layer };
            holder.transform.SetParent(parent, false);
            holder.transform.localPosition = Vector3.zero;
            holder.transform.localEulerAngles = localEuler;
            holder.transform.localScale = Vector3.one;

            clone.transform.SetParent(holder.transform, false);
            clone.transform.localScale = Vector3.one * scale;
            clone.transform.localPosition = centerOffset;
            clone.transform.localRotation = Quaternion.identity;
            return holder;
        }

        private static void StripUnsafeComponents(GameObject root)
        {
            foreach (var rb in root.GetComponentsInChildren<Rigidbody>(true)) UObject.Destroy(rb);
            foreach (var col in root.GetComponentsInChildren<Collider>(true)) UObject.Destroy(col);
            foreach (var c in root.GetComponentsInChildren<Component>(true))
            {
                if (c == null) continue;
                string tn = c.GetType().Name;
                if (tn == "AudioSource" || tn == "Light")
                    UObject.Destroy(c);
            }
            foreach (var mb in root.GetComponentsInChildren<MonoBehaviour>(true))
            {
                if (mb == null) continue;
                string tn = mb.GetType().Name;
                if (tn.IndexOf("Glow", StringComparison.OrdinalIgnoreCase) >= 0
                    || tn.IndexOf("Scroll", StringComparison.OrdinalIgnoreCase) >= 0)
                    continue;
                UObject.Destroy(mb);
            }
            // Hide any sub-renderer with Unity's broken InternalErrorShader (e.g. goblin wings_base)
            foreach (var r in root.GetComponentsInChildren<Renderer>(true))
            {
                if (r != null && r.sharedMaterial != null && r.sharedMaterial.shader != null
                    && r.sharedMaterial.shader.name.IndexOf("InternalErrorShader", StringComparison.OrdinalIgnoreCase) >= 0)
                {
                    r.enabled = false;
                }
            }
        }

        private static Bounds ComputeVisualBounds(GameObject root, out bool valid)
        {
            valid = false;
            Bounds combined = new Bounds(Vector3.zero, Vector3.zero);
            Renderer[] rends = root.GetComponentsInChildren<Renderer>(true);
            for (int i = 0; i < rends.Length; i++)
            {
                Renderer r = rends[i];
                if (r == null || r is ParticleSystemRenderer || r is TrailRenderer) continue;
                if (!valid) { combined = r.bounds; valid = true; }
                else combined.Encapsulate(r.bounds);
            }
            return combined;
        }

        private static void SetLayerRecursive(GameObject go, int layer)
        {
            go.layer = layer;
            Transform t = go.transform;
            for (int i = 0; i < t.childCount; i++)
                SetLayerRecursive(t.GetChild(i).gameObject, layer);
        }

        private void ApplyLightToRenderers(Renderer[] rends, Color voxelLight)
        {
            if (rends == null || _mpb == null) return;
            float boost = WardrobeConfig.VoxelGiEnabled.Value
                ? Mathf.Clamp(0.65f + WardrobeConfig.VoxelGiFill.Value * 0.6f, 0.5f, 1.15f)
                : 1f;
            Color c = new Color(
                Mathf.Clamp01(voxelLight.r * boost),
                Mathf.Clamp01(voxelLight.g * boost),
                Mathf.Clamp01(voxelLight.b * boost),
                1f);
            _mpb.SetColor("_Color", c);
            _mpb.SetColor("_BaseColor", c);
            for (int i = 0; i < rends.Length; i++)
            {
                if (rends[i] != null && !(rends[i] is ParticleSystemRenderer))
                    rends[i].SetPropertyBlock(_mpb);
            }
        }

        private void DestroyBack()
        {
            _backRenderers = null;
            _activeBack = BackGearId.None;
            if (_backRoot != null) { try { UObject.Destroy(_backRoot); } catch { } _backRoot = null; }
        }

        private void DestroyHead()
        {
            _headRenderers = null;
            _activeHead = HeadGearId.None;
            if (_headRoot != null) { try { UObject.Destroy(_headRoot); } catch { } _headRoot = null; }
        }

        private void DestroyHair()
        {
            _hairRenderers = null;
            _activeHairKey = string.Empty;
            if (_hairRoot != null) { try { UObject.Destroy(_hairRoot); } catch { } _hairRoot = null; }
        }
    }
}
