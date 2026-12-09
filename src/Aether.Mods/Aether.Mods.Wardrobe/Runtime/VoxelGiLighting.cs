using System;
using System.Collections.Generic;
using Aether.Nano;
using Blocksters.Terrain;
using Blocksters.Terrain.chunk;
using UnityEngine;
using UObject = UnityEngine.Object;

namespace Aether.Mods.Wardrobe
{
    /// <summary>
    /// Voxel-responsive Global Illumination fill for the 3rd-person character, armor and props.
    /// Block Story's GirlMat/BoyMat use Unity Standard PBR with _Color=0.8 and _EmissionColor=0
    /// in a scene with no PBR Skybox or Light Probes, making skins and backs look nearly black.
    /// This module samples the real voxel BlockLight + DayTimeManager.realSun + PlayerLight in O(1)
    /// and drives dynamic _EMISSION fill while preserving directional sunLight shading.
    /// </summary>
    internal sealed class VoxelGiLighting
    {
        private static readonly int PropColor = Shader.PropertyToID("_Color");
        private static readonly int PropEmissionColor = Shader.PropertyToID("_EmissionColor");
        private static readonly int PropEmissionMap = Shader.PropertyToID("_EmissionMap");

        private readonly Dictionary<Material, Material> _giClones = new Dictionary<Material, Material>();
        private readonly Dictionary<SkinnedMeshRenderer, Material> _boundOriginalMat = new Dictionary<SkinnedMeshRenderer, Material>();

        private DayTimeManager _dayTime;
        private PlayerLight _playerLight;
        private float _nextSampleTime;
        private Color _smoothedLight = new Color(0.85f, 0.85f, 0.85f, 1f);

        public Color CurrentVoxelLight => _smoothedLight;

        public void ResetForNewRig()
        {
            RestoreAll();
            _boundOriginalMat.Clear();
            _dayTime = null;
            _playerLight = null;
        }

        public void Dispose()
        {
            RestoreAll();
            _boundOriginalMat.Clear();
            foreach (var kv in _giClones)
            {
                if (kv.Value != null) try { UObject.Destroy(kv.Value); } catch { }
            }
            _giClones.Clear();
            _dayTime = null;
            _playerLight = null;
        }

        public void UpdateLighting(PlayerRigBinder rig, float dt)
        {
            if (rig == null || !rig.IsBound) return;

            // Sample voxel light at ~12 Hz and smooth softly so moving under trees/torches feels organic
            if (Time.unscaledTime >= _nextSampleTime)
            {
                _nextSampleTime = Time.unscaledTime + 0.08f;
                Color target = SampleWorldVoxelLight(rig.ModelRoot.position + new Vector3(0f, 1.05f, 0f));
                float t = 1f - Mathf.Exp(-Mathf.Max(dt, 0.016f) * 10f);
                _smoothedLight = Color.Lerp(_smoothedLight, target, Mathf.Clamp01(t));
            }

            bool active = WardrobeConfig.Enabled.Value && WardrobeConfig.VoxelGiEnabled.Value;
            if (!active)
            {
                if (_boundOriginalMat.Count > 0)
                    RestoreAll();
                return;
            }

            float fill = Mathf.Clamp(WardrobeConfig.VoxelGiFill.Value, 0f, 0.85f);
            Color emission = new Color(
                _smoothedLight.r * fill,
                _smoothedLight.g * fill,
                _smoothedLight.b * fill,
                1f);

            for (int i = 0; i < rig.Parts.Count; i++)
            {
                SkinnedMeshRenderer smr = rig.Parts[i].Renderer;
                if (smr == null) continue;
                Material cur = smr.sharedMaterial;
                if (cur == null || IsKinesisQaMaterial(cur)) continue;

                // Determine the non-GI source material
                Material sourceMat = cur;
                if (_boundOriginalMat.TryGetValue(smr, out Material savedOrig) && savedOrig != null)
                {
                    // If ArmorStyleApplier or OutfitMeshSwapper changed the material to a new non-GI mat, track the new one
                    if (!_giClones.ContainsValue(cur))
                    {
                        _boundOriginalMat[smr] = cur;
                        sourceMat = cur;
                    }
                    else
                    {
                        sourceMat = savedOrig;
                    }
                }
                else
                {
                    _boundOriginalMat[smr] = cur;
                    sourceMat = cur;
                }

                Material giMat = GetOrCreateGiClone(sourceMat);
                if (giMat == null) continue;

                // Keep live skin texture synced if the game updates mainTexture asynchronously
                if (giMat.mainTexture != sourceMat.mainTexture)
                {
                    giMat.mainTexture = sourceMat.mainTexture;
                    if (giMat.HasProperty(PropEmissionMap))
                        giMat.SetTexture(PropEmissionMap, sourceMat.mainTexture);
                }

                if (giMat.HasProperty(PropEmissionColor))
                    giMat.SetColor(PropEmissionColor, emission);

                if (smr.sharedMaterial != giMat)
                    smr.sharedMaterial = giMat;
            }
        }

        private Material GetOrCreateGiClone(Material src)
        {
            if (src == null) return null;
            if (_giClones.TryGetValue(src, out Material cached) && cached != null)
                return cached;

            var clone = new Material(src)
            {
                name = src.name + "_WardrobeGI",
                hideFlags = HideFlags.HideAndDontSave
            };

            // Lift Block Story's dim 0.8 base color to 1.0 so skins aren't darkened by 20% before lighting
            if (clone.HasProperty(PropColor))
                clone.SetColor(PropColor, Color.white);

            // Standard shader supports _EMISSION with _EmissionMap = mainTexture so the skin texture itself
            // receives responsive voxel ambient fill while keeping directional sunLight shading intact.
            if (clone.HasProperty(PropEmissionColor))
            {
                clone.EnableKeyword("_EMISSION");
                if (clone.HasProperty(PropEmissionMap) && src.mainTexture != null)
                    clone.SetTexture(PropEmissionMap, src.mainTexture);
            }

            _giClones[src] = clone;
            return clone;
        }

        private void RestoreAll()
        {
            foreach (var kv in _boundOriginalMat)
            {
                if (kv.Key != null && kv.Value != null && !IsKinesisQaMaterial(kv.Key.sharedMaterial))
                {
                    try { kv.Key.sharedMaterial = kv.Value; } catch { }
                }
            }
            _boundOriginalMat.Clear();
        }

        private Color SampleWorldVoxelLight(Vector3 worldPos)
        {
            try
            {
                if (_dayTime == null) _dayTime = UObject.FindAnyObjectByType<DayTimeManager>();
                if (_playerLight == null) _playerLight = UObject.FindAnyObjectByType<PlayerLight>();

                IWorld world = NanoWorld.Active();
                if (world != null)
                {
                    int bx = Mathf.FloorToInt(worldPos.x);
                    int by = Mathf.FloorToInt(worldPos.y);
                    int bz = Mathf.FloorToInt(worldPos.z);
                    Block b = NanoWorld.GetBlockSafe(world, bx, by, bz);
                    BlockLight light = b.light;

                    Color sun = _dayTime != null ? _dayTime.realSun : Color.white;
                    float sky = Mathf.Clamp01(light.S / 15f);
                    float r = Mathf.Max(sun.r * sky, light.R / 15f);
                    float g = Mathf.Max(sun.g * sky, light.G / 15f);
                    float bl = Mathf.Max(sun.b * sky, light.B / 15f);

                    if (_playerLight != null && _playerLight.intensity > 0.01f)
                    {
                        float pMax = Mathf.Max(_playerLight.red, _playerLight.green, _playerLight.blue, 0.01f);
                        float pInt = Mathf.Clamp01(_playerLight.intensity);
                        r = Mathf.Max(r, (_playerLight.red / pMax) * pInt);
                        g = Mathf.Max(g, (_playerLight.green / pMax) * pInt);
                        bl = Mathf.Max(bl, (_playerLight.blue / pMax) * pInt);
                    }

                    // Keep caves genuinely dark (floor 0.10) while daylight reaches full 1.0
                    return new Color(
                        Mathf.Clamp(r, 0.10f, 1.0f),
                        Mathf.Clamp(g, 0.10f, 1.0f),
                        Mathf.Clamp(bl, 0.10f, 1.0f),
                        1f);
                }
            }
            catch { }
            return new Color(0.85f, 0.85f, 0.85f, 1f);
        }

        internal static bool IsKinesisQaMaterial(Material mat)
        {
            if (mat == null || mat.shader == null) return false;
            string s = mat.shader.name;
            return s.IndexOf("Self-Illumin", StringComparison.OrdinalIgnoreCase) >= 0
                || string.Equals(s, "Unlit/Color", StringComparison.OrdinalIgnoreCase);
        }
    }
}
