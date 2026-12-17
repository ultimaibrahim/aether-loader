using System;
using System.Collections.Generic;
using UnityEngine;
using UObject = UnityEngine.Object;

namespace Aether.Mods.Wardrobe
{
    /// <summary>
    /// Applies armor tier visual styles (textures + materials compatible with Kinesis voxel lighting)
    /// and modular part visibility toggles (hood, pauldrons, belts, bracers) to the bound 3P rig.
    /// Restores vanilla materials cleanly when disabled or when Kinesis QA Clipping Colors are active.
    /// </summary>
    internal sealed class ArmorStyleApplier
    {
        public struct ArmorPalette
        {
            public Color Primary;
            public Color Secondary;
            public Color Trim;
            public int PatternKind; // 0=leather/stitch, 1=brushed steel, 2=amber crystal, 3=dragon scales, 4=cosmic nebula
        }

        private readonly Dictionary<SkinnedMeshRenderer, Material[]> _originalMaterials = new Dictionary<SkinnedMeshRenderer, Material[]>();
        private readonly Dictionary<SkinnedMeshRenderer, Mesh> _originalTorsoMeshes = new Dictionary<SkinnedMeshRenderer, Mesh>();
        private readonly Dictionary<Mesh, Mesh> _trimmedTorsoMeshes = new Dictionary<Mesh, Mesh>();
        private readonly Dictionary<ArmorStyleId, Material> _styleMaterials = new Dictionary<ArmorStyleId, Material>();
        private readonly Dictionary<ArmorStyleId, Texture2D> _styleTextures = new Dictionary<ArmorStyleId, Texture2D>();

        private GameObject _minerLightObj;
        private Light _minerLight;
        private bool _appliedAny;

        public void ResetForNewRig()
        {
            RestoreOriginals();
            RestoreTrimmedMeshes();
            _originalMaterials.Clear();
            _originalTorsoMeshes.Clear();
            DestroyMinerLight();
            _appliedAny = false;
        }

        public void Dispose()
        {
            RestoreOriginals();
            RestoreTrimmedMeshes();
            _originalMaterials.Clear();
            _originalTorsoMeshes.Clear();
            DestroyMinerLight();

            foreach (var kv in _trimmedTorsoMeshes)
                if (kv.Value != null) try { UObject.Destroy(kv.Value); } catch { }
            _trimmedTorsoMeshes.Clear();

            foreach (var kv in _styleMaterials)
                if (kv.Value != null) try { UObject.Destroy(kv.Value); } catch { }
            _styleMaterials.Clear();

            foreach (var kv in _styleTextures)
                if (kv.Value != null) try { UObject.Destroy(kv.Value); } catch { }
            _styleTextures.Clear();
        }

        /// <summary>
        /// Applies part visibility and armor style materials. Returns true if any renderer visibility changed.
        /// </summary>
        public bool Apply(PlayerRigBinder rig, WardrobeLoadout loadout, bool bodyVisible, OutfitMeshSwapper meshSwapper,
            bool has3dHeadGear, bool has3dTorso = false, bool has3dLegs = false, bool has3dBoots = false, bool isFullBodyActive = false, bool has3dArms = false)
        {
            if (rig == null || !rig.IsBound) return false;

            bool enabled = WardrobeConfig.Enabled.Value;
            if (!enabled)
            {
                bool restored = false;
                if (_appliedAny)
                {
                    RestoreOriginals();
                    RestoreTrimmedMeshes();
                    RestoreVisibility(rig);
                    _appliedAny = false;
                    restored = true;
                }
                UpdateMinerLight(rig, false);
                return restored;
            }

            // Capture original materials once per SkinnedMeshRenderer
            for (int i = 0; i < rig.Parts.Count; i++)
            {
                var smr = rig.Parts[i].Renderer;
                if (smr == null) continue;
                if (!_originalMaterials.ContainsKey(smr) && !IsKinesisQaMaterial(smr.sharedMaterial))
                {
                    _originalMaterials[smr] = smr.sharedMaterials;
                }
            }

            // Check if Kinesis QA Clipping Colors mode is currently active on the rig; if so, yield gracefully
            bool qaActive = false;
            for (int i = 0; i < rig.Parts.Count; i++)
            {
                var smr = rig.Parts[i].Renderer;
                if (smr != null && IsKinesisQaMaterial(smr.sharedMaterial))
                {
                    qaActive = true;
                    break;
                }
            }

            bool peasantActive = meshSwapper != null && meshSwapper.IsPeasantActive;
            bool hideHood = WardrobeConfig.HideHood.Value || peasantActive || has3dHeadGear;
            bool hidePauldrons = WardrobeConfig.HidePauldrons.Value || peasantActive || has3dTorso;
            bool hideBelts = WardrobeConfig.HideBelts.Value || peasantActive || has3dTorso || has3dLegs;
            bool hideBracers = WardrobeConfig.HideBracers.Value || peasantActive || has3dArms;
            bool hideVanillaTorso = has3dTorso;
            bool hideVanillaArms = has3dArms;
            bool hideVanillaLegs = has3dLegs;
            bool hideVanillaBoots = has3dBoots;
            bool trimVanillaSkirt = (has3dTorso || has3dLegs) && !peasantActive && !isFullBodyActive;

            string overrideStr = WardrobeConfig.ArmorStyleOverride.Value;
            bool isAuto = string.IsNullOrEmpty(overrideStr) || overrideStr.Equals("Auto", StringComparison.OrdinalIgnoreCase);
            ArmorStyleId forcedStyle = EquipmentTracker.ParseArmorOverride(overrideStr, loadout.DominantStyle);

            bool visChanged = false;
            for (int i = 0; i < rig.Parts.Count; i++)
            {
                var (smr, role) = rig.Parts[i];
                if (smr == null) continue;

                // 1. Modular part visibility (set both activeSelf and enabled so external passes cannot revive hidden pieces)
                bool shouldHide = isFullBodyActive
                    || (role == BodyPartRole.Hood && hideHood)
                    || (role == BodyPartRole.Pauldrons && hidePauldrons)
                    || (role == BodyPartRole.Belt && hideBelts)
                    || (role == BodyPartRole.Bracers && hideBracers)
                    || (role == BodyPartRole.Torso && hideVanillaTorso)
                    || (role == BodyPartRole.Arms && hideVanillaArms)
                    || (role == BodyPartRole.Legs && hideVanillaLegs)
                    || (role == BodyPartRole.Boots && hideVanillaBoots);

                if (smr.gameObject.activeSelf == shouldHide)
                {
                    smr.gameObject.SetActive(!shouldHide);
                    visChanged = true;
                }
                if (shouldHide && smr.enabled)
                {
                    smr.enabled = false;
                    visChanged = true;
                }
                else if (!shouldHide && !smr.enabled)
                {
                    smr.enabled = true;
                    visChanged = true;
                }

                // 1b. Non-destructive runtime trim of vanilla Ranger Body's baggy tunic skirt (z < 1.045m)
                // so 3D belts & pants are NEVER swallowed by the flared vanilla tunic skirt while keeping neck/shoulders intact!
                if (role == BodyPartRole.Torso && !shouldHide)
                {
                    visChanged |= ApplyOrRestoreSkirtTrim(smr, trimVanillaSkirt);
                }

                if (qaActive) continue;

                // 2. Keep original textures (or Peasant CC0 albedo when Peasant is active); no flat test recoloring
                if (role == BodyPartRole.BodyBase) continue;

                if (peasantActive && meshSwapper.PeasantMaterial != null
                    && (role == BodyPartRole.Torso || role == BodyPartRole.Arms || role == BodyPartRole.Legs || role == BodyPartRole.Boots))
                {
                    if (!IsGiVariantOf(smr.sharedMaterial, meshSwapper.PeasantMaterial))
                        smr.sharedMaterial = meshSwapper.PeasantMaterial;
                }
                else if (_originalMaterials.TryGetValue(smr, out Material[] orig) && orig != null && orig.Length > 0)
                {
                    if (!IsGiVariantOf(smr.sharedMaterial, orig[0]))
                        smr.sharedMaterials = orig;
                }
            }

            _appliedAny = true;

            bool wantMinerLight = bodyVisible
                && WardrobeConfig.MinerHelmetLight.Value
                && loadout.HasMinerHelmet;
            UpdateMinerLight(rig, wantMinerLight);
            return visChanged;
        }

        private static ArmorStyleId ResolveSlotStyle(BodyPartRole role, WardrobeLoadout lo)
        {
            switch (role)
            {
                case BodyPartRole.Hood:
                    return lo.HatStyle;
                case BodyPartRole.Torso:
                case BodyPartRole.Pauldrons:
                case BodyPartRole.Arms:
                case BodyPartRole.Bracers:
                    return lo.ShirtStyle;
                case BodyPartRole.Belt:
                case BodyPartRole.Legs:
                    return lo.PantsStyle != ArmorStyleId.Vanilla ? lo.PantsStyle : lo.ShirtStyle;
                case BodyPartRole.Boots:
                    return lo.BootsStyle;
                default:
                    return ArmorStyleId.Vanilla;
            }
        }

        private void RestoreOriginals()
        {
            foreach (var kv in _originalMaterials)
            {
                if (kv.Key != null && kv.Value != null && kv.Value.Length > 0 && !IsKinesisQaMaterial(kv.Key.sharedMaterial))
                {
                    try { kv.Key.sharedMaterials = kv.Value; } catch { }
                }
            }
        }

        private bool ApplyOrRestoreSkirtTrim(SkinnedMeshRenderer smr, bool wantTrim)
        {
            if (smr == null || smr.sharedMesh == null) return false;
            Mesh cur = smr.sharedMesh;

            if (!wantTrim)
            {
                if (_originalTorsoMeshes.TryGetValue(smr, out Mesh orig) && orig != null && cur != orig)
                {
                    smr.sharedMesh = orig;
                    return true;
                }
                return false;
            }

            if (!_originalTorsoMeshes.TryGetValue(smr, out Mesh baseMesh) || baseMesh == null)
            {
                if (!_trimmedTorsoMeshes.ContainsValue(cur))
                {
                    baseMesh = cur;
                    _originalTorsoMeshes[smr] = baseMesh;
                }
                else
                {
                    return false;
                }
            }

            if (!baseMesh.isReadable) return false;

            if (!_trimmedTorsoMeshes.TryGetValue(baseMesh, out Mesh trimmed) || trimmed == null)
            {
                trimmed = BuildSkirtTrimmedMesh(baseMesh, cutoffRawZ: 0.01045f);
                if (trimmed == null) return false;
                _trimmedTorsoMeshes[baseMesh] = trimmed;
            }

            if (smr.sharedMesh != trimmed)
            {
                smr.sharedMesh = trimmed;
                return true;
            }
            return false;
        }

        private void RestoreTrimmedMeshes()
        {
            foreach (var kv in _originalTorsoMeshes)
            {
                if (kv.Key != null && kv.Value != null)
                {
                    try { kv.Key.sharedMesh = kv.Value; } catch { }
                }
            }
        }

        private static Mesh BuildSkirtTrimmedMesh(Mesh src, float cutoffRawZ)
        {
            if (src == null || !src.isReadable) return null;
            Vector3[] verts = src.vertices;
            if (verts == null || verts.Length == 0) return null;

            Mesh copy = UObject.Instantiate(src);
            copy.name = src.name + "_WardrobeTrimmed";
            copy.hideFlags = HideFlags.HideAndDontSave;

            int subCount = src.subMeshCount;
            var kept = new List<int>(src.triangles.Length);
            for (int s = 0; s < subCount; s++)
            {
                int[] tris = src.GetTriangles(s);
                kept.Clear();
                for (int i = 0; i + 2 < tris.Length; i += 3)
                {
                    int a = tris[i], b = tris[i + 1], c = tris[i + 2];
                    float cz = (verts[a].z + verts[b].z + verts[c].z) * (1f / 3f);
                    if (cz >= cutoffRawZ)
                    {
                        kept.Add(a);
                        kept.Add(b);
                        kept.Add(c);
                    }
                }
                copy.SetTriangles(kept, s);
            }
            copy.RecalculateBounds();
            return copy;
        }

        private static void RestoreVisibility(PlayerRigBinder rig)
        {
            if (rig == null) return;
            for (int i = 0; i < rig.Parts.Count; i++)
            {
                var smr = rig.Parts[i].Renderer;
                if (smr != null)
                {
                    if (!smr.gameObject.activeSelf) smr.gameObject.SetActive(true);
                    if (!smr.enabled) smr.enabled = true;
                }
            }
        }

        private static bool IsGiVariantOf(Material current, Material baseMat)
        {
            if (current == baseMat) return true;
            if (current == null || baseMat == null) return false;
            return string.Equals(current.name, baseMat.name + "_WardrobeGI", StringComparison.Ordinal);
        }

        private static bool IsKinesisQaMaterial(Material mat)
        {
            if (mat == null || mat.shader == null) return false;
            string s = mat.shader.name;
            return s.IndexOf("Self-Illumin", StringComparison.OrdinalIgnoreCase) >= 0
                || string.Equals(s, "Unlit/Color", StringComparison.OrdinalIgnoreCase);
        }

        private void UpdateMinerLight(PlayerRigBinder rig, bool active)
        {
            if (!active || rig == null || rig.Head == null)
            {
                if (_minerLightObj != null && _minerLightObj.activeSelf)
                    _minerLightObj.SetActive(false);
                return;
            }

            if (_minerLightObj == null)
            {
                _minerLightObj = new GameObject("AetherWardrobe_MinerHeadlamp")
                {
                    hideFlags = HideFlags.DontSave
                };
                _minerLight = _minerLightObj.AddComponent<Light>();
                _minerLight.type = LightType.Point;
                _minerLight.color = new Color(1.00f, 0.90f, 0.68f, 1f);
                _minerLight.range = 10.5f;
                _minerLight.intensity = 1.65f;
                _minerLight.shadows = LightShadows.None;
            }

            if (!_minerLightObj.activeSelf) _minerLightObj.SetActive(true);
            // Position slightly in front of the forehead (-ModelRoot.forward = character front)
            _minerLightObj.transform.position = rig.Head.position - rig.ModelRoot.forward * 0.28f + Vector3.up * 0.14f;
        }

        private void DestroyMinerLight()
        {
            if (_minerLightObj != null)
            {
                try { UObject.Destroy(_minerLightObj); } catch { }
                _minerLightObj = null;
                _minerLight = null;
            }
        }

        public static ArmorPalette GetPalette(ArmorStyleId style)
        {
            switch (style)
            {
                case ArmorStyleId.Goblin:
                    return new ArmorPalette
                    {
                        Primary = new Color(0.28f, 0.36f, 0.22f),
                        Secondary = new Color(0.40f, 0.28f, 0.17f),
                        Trim = new Color(0.68f, 0.56f, 0.32f),
                        PatternKind = 0
                    };
                case ArmorStyleId.Warrior:
                    return new ArmorPalette
                    {
                        Primary = new Color(0.56f, 0.60f, 0.66f),
                        Secondary = new Color(0.32f, 0.36f, 0.42f),
                        Trim = new Color(0.84f, 0.72f, 0.40f),
                        PatternKind = 1
                    };
                case ArmorStyleId.Amber:
                    return new ArmorPalette
                    {
                        Primary = new Color(0.84f, 0.52f, 0.14f),
                        Secondary = new Color(0.55f, 0.28f, 0.08f),
                        Trim = new Color(1.00f, 0.84f, 0.42f),
                        PatternKind = 2
                    };
                case ArmorStyleId.Dragon:
                    return new ArmorPalette
                    {
                        Primary = new Color(0.22f, 0.20f, 0.26f),
                        Secondary = new Color(0.12f, 0.11f, 0.15f),
                        Trim = new Color(0.92f, 0.66f, 0.24f),
                        PatternKind = 3
                    };
                case ArmorStyleId.Cosmic:
                    return new ArmorPalette
                    {
                        Primary = new Color(0.18f, 0.14f, 0.36f),
                        Secondary = new Color(0.09f, 0.07f, 0.22f),
                        Trim = new Color(0.46f, 0.88f, 1.00f),
                        PatternKind = 4
                    };
                default:
                    return new ArmorPalette
                    {
                        Primary = new Color(0.62f, 0.50f, 0.36f),
                        Secondary = new Color(0.38f, 0.28f, 0.20f),
                        Trim = new Color(0.88f, 0.72f, 0.40f),
                        PatternKind = 0
                    };
            }
        }

        private Material GetOrCreateStyleMaterial(ArmorStyleId style)
        {
            if (_styleMaterials.TryGetValue(style, out Material cached) && cached != null)
                return cached;

            Shader sh = Shader.Find("Legacy Shaders/Diffuse")
                ?? Shader.Find("Diffuse")
                ?? Shader.Find("Standard")
                ?? Shader.Find("Sprites/Default");
            if (sh == null) return null;

            Texture2D tex = BuildArmorTexture(style);
            var mat = new Material(sh)
            {
                name = $"AetherWardrobe_{style}",
                hideFlags = HideFlags.HideAndDontSave,
                color = Color.white,
                mainTexture = tex
            };

            _styleTextures[style] = tex;
            _styleMaterials[style] = mat;
            return mat;
        }

        /// <summary>
        /// Generates a crisp 64x64 procedural armor pattern texture (scales, brushed plates, stitched leather,
        /// crystal amber or cosmic veins) so voxel lighting from MaterialPropertyBlock multiplies naturally on top.
        /// </summary>
        private static Texture2D BuildArmorTexture(ArmorStyleId style)
        {
            const int S = 64;
            var tex = new Texture2D(S, S, TextureFormat.RGBA32, true)
            {
                name = $"AetherWardrobe_Tex_{style}",
                hideFlags = HideFlags.HideAndDontSave,
                wrapMode = TextureWrapMode.Repeat,
                filterMode = FilterMode.Bilinear
            };

            ArmorPalette pal = GetPalette(style);
            var pixels = new Color[S * S];

            for (int y = 0; y < S; y++)
            {
                for (int x = 0; x < S; x++)
                {
                    float u = x / (float)S;
                    float v = y / (float)S;
                    Color c = pal.Primary;

                    switch (pal.PatternKind)
                    {
                        case 0: // Leather + diagonal cross-stitch
                        {
                            float grain = Mathf.Sin(u * 48f + v * 17f) * 0.05f + Mathf.Cos(v * 64f) * 0.03f;
                            bool seam = (x % 16 == 0) || (y % 16 == 0);
                            bool stitch = ((x % 16 == 2) && (y % 4 < 2)) || ((y % 16 == 2) && (x % 4 < 2));
                            c = Color.Lerp(pal.Secondary, pal.Primary, 0.65f + grain);
                            if (seam) c = Color.Lerp(c, pal.Secondary, 0.55f);
                            if (stitch) c = Color.Lerp(c, pal.Trim, 0.65f);
                            break;
                        }
                        case 1: // Brushed steel plates + gold trim band
                        {
                            float brush = Mathf.Sin(v * 90f) * 0.05f + Mathf.Sin(u * 12f) * 0.04f;
                            bool rivet = ((x % 16 == 3 || x % 16 == 13) && (y % 16 == 3 || y % 16 == 13));
                            bool plateEdge = (y % 16 == 0) || (x % 32 == 0);
                            c = Color.Lerp(pal.Secondary, pal.Primary, 0.72f + brush);
                            if (plateEdge) c = Color.Lerp(c, pal.Secondary, 0.65f);
                            if (rivet) c = pal.Trim;
                            if (y == 1 || y == S - 2) c = Color.Lerp(c, pal.Trim, 0.75f);
                            break;
                        }
                        case 2: // Faceted amber crystal
                        {
                            float facet = Mathf.Abs(Mathf.Sin((u + v) * Mathf.PI * 4f) * Mathf.Cos((u - v) * Mathf.PI * 4f));
                            c = Color.Lerp(pal.Secondary, pal.Primary, 0.45f + facet * 0.55f);
                            if (facet > 0.78f) c = Color.Lerp(c, pal.Trim, 0.60f);
                            break;
                        }
                        case 3: // Overlapping dragon scales
                        {
                            int row = y / 8;
                            int sx = (x + (row % 2) * 4) % 8;
                            int sy = y % 8;
                            float dx = (sx - 3.5f) / 4f;
                            float dy = (sy - 2.0f) / 6f;
                            float dist = Mathf.Sqrt(dx * dx + dy * dy);
                            float shade = Mathf.Clamp01(1.05f - dist * 0.85f);
                            c = Color.Lerp(pal.Secondary, pal.Primary, shade);
                            if (dist > 0.82f && dist < 0.98f)
                                c = Color.Lerp(c, pal.Trim, 0.42f);
                            break;
                        }
                        case 4: // Cosmic obsidian + luminous nebula veins
                        {
                            float wave1 = Mathf.Sin(u * Mathf.PI * 6f + Mathf.Sin(v * Mathf.PI * 4f) * 1.4f);
                            float wave2 = Mathf.Cos(v * Mathf.PI * 8f - u * Mathf.PI * 4f);
                            float nebula = Mathf.Clamp01((wave1 * wave2 + 1f) * 0.5f);
                            c = Color.Lerp(pal.Secondary, pal.Primary, nebula);
                            float vein = Mathf.Abs(Mathf.Sin((u * 3f + v * 2f) * Mathf.PI + wave1 * 0.6f));
                            if (vein < 0.08f)
                                c = Color.Lerp(c, pal.Trim, 0.82f);
                            break;
                        }
                    }

                    c.a = 1f;
                    pixels[y * S + x] = c;
                }
            }

            tex.SetPixels(pixels);
            tex.Apply(true, false);
            return tex;
        }
    }
}
