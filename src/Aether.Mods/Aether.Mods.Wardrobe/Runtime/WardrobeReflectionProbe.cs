using UnityEngine;
using UnityEngine.Rendering;
using UObject = UnityEngine.Object;

namespace Aether.Mods.Wardrobe
{
    /// <summary>
    /// Provides a lightweight procedural studio Cubemap ReflectionProbe attached to the player rig
    /// so Unity's Standard shader renders crisp real-time specular reflections on faceted amber
    /// crystals and forged metals even though Block Story's world has no Skybox IBL or probes.
    /// Intensity modulates smoothly with Voxel-GI light so caves stay atmospheric and daylight sparkles.
    /// </summary>
    internal sealed class WardrobeReflectionProbe
    {
        private static Cubemap _sharedCubemap;
        private GameObject _probeGo;
        private ReflectionProbe _probe;
        private Transform _boundRoot;

        public void Update(PlayerRigBinder rig, bool bodyVisible, Color voxelLight)
        {
            if (rig == null || !rig.IsBound || rig.ModelRoot == null)
            {
                SetActive(false);
                return;
            }

            if (_boundRoot != rig.ModelRoot)
            {
                ResetForNewRig();
                _boundRoot = rig.ModelRoot;
            }

            bool wantOn = WardrobeConfig.Enabled.Value && WardrobeConfig.Show3dArmor.Value && bodyVisible;
            if (!wantOn)
            {
                SetActive(false);
                return;
            }

            if (_probeGo == null)
            {
                EnsureCubemap();
                _probeGo = new GameObject("AetherWardrobe_ReflectionProbe")
                {
                    hideFlags = HideFlags.HideAndDontSave
                };
                _probeGo.transform.SetParent(rig.ModelRoot, false);
                _probeGo.transform.localPosition = new Vector3(0f, 1.05f, 0f);

                _probe = _probeGo.AddComponent<ReflectionProbe>();
                _probe.mode = ReflectionProbeMode.Custom;
                _probe.customBakedTexture = _sharedCubemap;
                _probe.size = new Vector3(3.6f, 3.6f, 3.6f);
                _probe.boxProjection = false;
                _probe.blendDistance = 0.6f;
                _probe.importance = 10;
                _probe.intensity = 1.0f;
            }

            if (!_probeGo.activeSelf)
                _probeGo.SetActive(true);

            if (_probe != null)
            {
                float lum = Mathf.Clamp01(voxelLight.r * 0.299f + voxelLight.g * 0.587f + voxelLight.b * 0.114f);
                // Keep subtle warm gleam in caves (0.42), vivid crystal/metal reflections in daylight (1.35)
                _probe.intensity = Mathf.Lerp(0.42f, 1.38f, lum);
            }
        }

        public void ResetForNewRig()
        {
            if (_probeGo != null)
            {
                try { UObject.Destroy(_probeGo); } catch { }
                _probeGo = null;
                _probe = null;
            }
            _boundRoot = null;
        }

        public void Dispose()
        {
            ResetForNewRig();
        }

        private void SetActive(bool active)
        {
            if (_probeGo != null && _probeGo.activeSelf != active)
                _probeGo.SetActive(active);
        }

        private static void EnsureCubemap()
        {
            if (_sharedCubemap != null) return;

            const int Size = 64;
            var cube = new Cubemap(Size, TextureFormat.RGBA32, true)
            {
                name = "AetherWardrobe_StudioIBL",
                hideFlags = HideFlags.HideAndDontSave,
                filterMode = FilterMode.Trilinear
            };

            Vector3 sunDir = new Vector3(0.55f, 0.72f, 0.42f).normalized;
            Vector3 rimDir = new Vector3(-0.62f, 0.48f, -0.62f).normalized;
            Vector3 fillDir = new Vector3(-0.35f, 0.25f, 0.90f).normalized;

            CubemapFace[] faces =
            {
                CubemapFace.PositiveX, CubemapFace.NegativeX,
                CubemapFace.PositiveY, CubemapFace.NegativeY,
                CubemapFace.PositiveZ, CubemapFace.NegativeZ
            };

            var pixels = new Color[Size * Size];
            for (int f = 0; f < faces.Length; f++)
            {
                CubemapFace face = faces[f];
                for (int y = 0; y < Size; y++)
                {
                    float v = ((y + 0.5f) / Size) * 2f - 1f;
                    for (int x = 0; x < Size; x++)
                    {
                        float u = ((x + 0.5f) / Size) * 2f - 1f;
                        Vector3 d = FaceUvToDir(face, u, v);

                        // Studio sky-horizon-ground gradient (warm gold horizon so faceted amber gleams!)
                        float up = d.y;
                        Color c;
                        if (up >= 0f)
                        {
                            Color horizon = new Color(0.88f, 0.76f, 0.58f, 1f);
                            Color zenith = new Color(0.52f, 0.66f, 0.86f, 1f);
                            c = Color.Lerp(horizon, zenith, Mathf.Pow(up, 0.65f));
                        }
                        else
                        {
                            Color horizon = new Color(0.62f, 0.48f, 0.34f, 1f);
                            Color ground = new Color(0.24f, 0.18f, 0.13f, 1f);
                            c = Color.Lerp(horizon, ground, Mathf.Pow(-up, 0.60f));
                        }

                        // Crisp studio specular hotspots (create vivid animated glints across flat crystal facets!)
                        float dSun = Mathf.Max(0f, Vector3.Dot(d, sunDir));
                        float sunHot = Mathf.Pow(dSun, 26f) * 1.45f + Mathf.Pow(dSun, 6f) * 0.42f;
                        float dRim = Mathf.Max(0f, Vector3.Dot(d, rimDir));
                        float rimHot = Mathf.Pow(dRim, 18f) * 1.05f + Mathf.Pow(dRim, 5f) * 0.28f;
                        float dFill = Mathf.Max(0f, Vector3.Dot(d, fillDir));
                        float fillHot = Mathf.Pow(dFill, 10f) * 0.35f;

                        c.r = Mathf.Clamp01(c.r + sunHot * 1.00f + rimHot * 0.96f + fillHot * 0.90f);
                        c.g = Mathf.Clamp01(c.g + sunHot * 0.88f + rimHot * 0.84f + fillHot * 0.92f);
                        c.b = Mathf.Clamp01(c.b + sunHot * 0.68f + rimHot * 0.65f + fillHot * 1.00f);
                        c.a = 1f;
                        pixels[y * Size + x] = c;
                    }
                }
                cube.SetPixels(pixels, face);
            }

            cube.Apply(true, true);
            _sharedCubemap = cube;
        }

        private static Vector3 FaceUvToDir(CubemapFace face, float u, float v)
        {
            switch (face)
            {
                case CubemapFace.PositiveX: return new Vector3( 1f, -v, -u).normalized;
                case CubemapFace.NegativeX: return new Vector3(-1f, -v,  u).normalized;
                case CubemapFace.PositiveY: return new Vector3( u,  1f,  v).normalized;
                case CubemapFace.NegativeY: return new Vector3( u, -1f, -v).normalized;
                case CubemapFace.PositiveZ: return new Vector3( u, -v,  1f).normalized;
                default:                    return new Vector3(-u, -v, -1f).normalized;
            }
        }
    }
}
