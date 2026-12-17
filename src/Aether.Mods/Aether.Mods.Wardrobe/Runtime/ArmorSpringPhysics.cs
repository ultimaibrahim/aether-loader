using System;
using UnityEngine;

namespace Aether.Mods.Wardrobe
{
    /// <summary>
    /// Reusable Genshin-inspired secondary SpringBone / vertex-cloth physics engine for Aether Wardrobe 3D armor sets.
    /// Reads per-vertex (SpringChannel, SpringWeight) painted in Blender (AWP2 format) in Block Story's Z-up 1/100 space:
    ///   - Channel 1 (Rope / Cord): braided chest cords, hip cords, dorsal spine cords (anchored ends, swaying belly)
    ///   - Channel 2 (Collar / Mantle): velvet collar outer/back rim (firm on ground, swept back + aerodynamic flutter in high-speed flight)
    ///   - Channel 3 (Hem / Tassel): hanging scale/cloth tips
    /// Supports 3 physical regimes automatically:
    ///   1. Ground / Air: crisp spring-damper inertia + angular turn whip + landing bounce + gentle breeze
    ///   2. High-Speed Flight: reduced gravity, strong backward airflow drag + multi-frequency wind flutter
    ///   3. Underwater / Swimming: upward buoyancy, 3x fluid damping (slow silky arcs), and gentle water current drift
    /// Zero per-frame GC allocations.
    /// </summary>
    internal sealed class ArmorSpringPhysics
    {
        public const byte ChannelNone = 0;
        public const byte ChannelRope = 1;
        public const byte ChannelCollar = 2;
        public const byte ChannelHem = 3;

        // Raw AWP2 vertices are in Z-up 1/100th meter space (0.01 raw units = 1.0 meter)
        private const float RawPerMeter = 0.01f;

        private struct ChannelState
        {
            public Vector3 OffsetMeters; // in modelRoot-local meters (+X right, +Y up, +Z forward)
            public Vector3 VelMeters;
        }

        private Mesh _mesh;
        private Vector3[] _baseVerts;
        private Vector3[] _workVerts;
        private int[] _activeIndices;
        private byte[] _activeChannels;
        private float[] _activeWeights;
        private float[] _activePhase; // spatial phase per vertex for organic wave/flutter

        private ChannelState _rope;
        private ChannelState _collar;
        private ChannelState _hem;

        private Vector3 _prevRootPos;
        private float _prevRootYaw;
        private bool _hasPrevTransform;
        private bool _isDirty;

        public bool HasActiveVertices => _activeIndices != null && _activeIndices.Length > 0;

        public void Bind(Mesh workingMesh, Vector3[] baseVerts, byte[] springChannels, byte[] springWeights)
        {
            ResetState();
            _mesh = workingMesh;
            if (workingMesh == null || baseVerts == null || springChannels == null || springWeights == null)
            {
                _activeIndices = null;
                return;
            }

            int n = Math.Min(baseVerts.Length, Math.Min(springChannels.Length, springWeights.Length));
            int count = 0;
            for (int i = 0; i < n; i++)
            {
                if (springChannels[i] != ChannelNone && springWeights[i] > 1)
                    count++;
            }

            if (count == 0)
            {
                _activeIndices = null;
                return;
            }

            _baseVerts = baseVerts;
            _workVerts = new Vector3[baseVerts.Length];
            Array.Copy(baseVerts, _workVerts, baseVerts.Length);

            _activeIndices = new int[count];
            _activeChannels = new byte[count];
            _activeWeights = new float[count];
            _activePhase = new float[count];

            int k = 0;
            for (int i = 0; i < n; i++)
            {
                byte ch = springChannels[i];
                byte wb = springWeights[i];
                if (ch == ChannelNone || wb <= 1) continue;

                _activeIndices[k] = i;
                _activeChannels[k] = ch;
                _activeWeights[k] = wb * (1f / 255f);
                // Deterministic spatial phase from raw vertex coordinates (meters = raw * 100)
                Vector3 v = baseVerts[i];
                _activePhase[k] = (v.x * 1400f) + (v.y * 950f) + (v.z * 1100f);
                k++;
            }

            workingMesh.MarkDynamic();
        }

        public void ResetState()
        {
            _rope = default;
            _collar = default;
            _hem = default;
            _hasPrevTransform = false;
            if (_isDirty && _mesh != null && _baseVerts != null && _workVerts != null)
            {
                Array.Copy(_baseVerts, _workVerts, _baseVerts.Length);
                _mesh.vertices = _workVerts;
                _isDirty = false;
            }
        }

        public void Tick(Transform modelRoot, Vector3 worldVelocity, bool flying, bool swimming, float dt,
            float thighFlexDegL = 0f, float thighFlexDegR = 0f)
        {
            if (_mesh == null || !HasActiveVertices || modelRoot == null || dt <= 1e-5f)
                return;

            float cdt = Mathf.Min(dt, 0.04f);

            // Compute robust root velocity + yaw angular velocity (for Genshin-style turn whip!)
            Vector3 rootPos = modelRoot.position;
            float rootYaw = modelRoot.eulerAngles.y;
            float yawRateRad = 0f;
            Vector3 vel = worldVelocity;
            if (_hasPrevTransform)
            {
                if (vel.sqrMagnitude < 0.01f)
                    vel = (rootPos - _prevRootPos) / cdt;
                float dYaw = Mathf.DeltaAngle(_prevRootYaw, rootYaw);
                yawRateRad = Mathf.Clamp(dYaw * Mathf.Deg2Rad / cdt, -12f, 12f);
            }
            _prevRootPos = rootPos;
            _prevRootYaw = rootYaw;
            _hasPrevTransform = true;

            // Local velocity in modelRoot meters (+X right, +Y up, +Z forward)
            Vector3 localVel = modelRoot.InverseTransformDirection(vel);
            float speed = localVel.magnitude;
            float horizSpd = Mathf.Sqrt(localVel.x * localVel.x + localVel.z * localVel.z);

            // Regime factors
            float flightFactor = flying
                ? Mathf.Clamp01((speed - 3.0f) / 13.0f)
                : Mathf.Clamp01((speed - 9.0f) / 14.0f) * 0.65f;
            float t = Time.time;

            // Ambient wind / water current
            float windFreq = swimming ? 0.55f : (1.35f + flightFactor * 4.5f);
            float breezeX = (Mathf.PerlinNoise(t * windFreq, 0.37f) - 0.5f) * 2f;
            float breezeZ = (Mathf.PerlinNoise(0.73f, t * windFreq * 0.85f) - 0.5f) * 2f;

            // --- Channel 1: Ropes / Cords ---
            Vector3 targetRope;
            float ropeHalfLife;
            float ropeMaxM;
            if (swimming)
            {
                // Underwater: upward buoyancy + slow water current + heavy fluid drag
                float driftX = Mathf.Sin(t * 1.15f) * 0.016f + breezeX * 0.008f;
                float driftZ = Mathf.Cos(t * 0.90f) * 0.012f - localVel.z * 0.010f;
                float buoyY = 0.020f + Mathf.Sin(t * 1.45f) * 0.006f - localVel.y * 0.008f;
                targetRope = new Vector3(driftX - localVel.x * 0.010f - yawRateRad * 0.004f, buoyY, driftZ);
                ropeHalfLife = 0.25f;
                ropeMaxM = 0.046f;
            }
            else
            {
                // Ground / High-Speed Flight
                float dragScale = 0.0085f + flightFactor * 0.0045f;
                float turnWhipX = -yawRateRad * 0.0065f;
                float backPushZ = -localVel.z * dragScale - flightFactor * 0.022f;
                float sidePushX = -localVel.x * dragScale + turnWhipX + breezeX * (0.006f + flightFactor * 0.014f);
                // Vertical inertia + aerodynamic lift during fast flight
                float liftY = Mathf.Clamp(-localVel.y * 0.0085f + horizSpd * 0.0022f + flightFactor * 0.014f, -0.026f, 0.036f);
                targetRope = new Vector3(sidePushX, liftY, backPushZ + breezeZ * (0.005f + flightFactor * 0.010f));
                ropeHalfLife = Mathf.Lerp(0.085f, 0.055f, flightFactor);
                ropeMaxM = Mathf.Lerp(0.045f, 0.058f, flightFactor);
            }
            StepSpring(ref _rope, targetRope, ropeHalfLife, ropeMaxM, cdt);

            // --- Channel 2: Velvet Collar (firm on ground, swept back + flutter at high flight speeds!) ---
            Vector3 targetCollar;
            float collarHalfLife;
            float collarMaxM;
            if (swimming)
            {
                // Gentle underwater float on outer velvet collar rim
                targetCollar = new Vector3(
                    Mathf.Sin(t * 1.05f) * 0.006f - localVel.x * 0.004f,
                    0.011f + Mathf.Sin(t * 1.35f) * 0.004f - localVel.y * 0.004f,
                    -localVel.z * 0.005f + Mathf.Cos(t * 0.85f) * 0.005f);
                collarHalfLife = 0.28f;
                collarMaxM = 0.022f;
            }
            else
            {
                // Subtle vertical bounce on ground; sweeps back & lifts cleanly during high-speed flight!
                float f2 = flightFactor * flightFactor;
                float backZ = -localVel.z * (0.0018f + 0.0038f * flightFactor) - f2 * 0.020f;
                float sideX = -localVel.x * (0.0015f + 0.0025f * flightFactor) - yawRateRad * 0.0018f + breezeX * f2 * 0.008f;
                float vertY = Mathf.Clamp(-localVel.y * (0.0025f + 0.0035f * flightFactor) + f2 * 0.011f, -0.012f, 0.024f);
                targetCollar = new Vector3(sideX, vertY, backZ);
                collarHalfLife = Mathf.Lerp(0.095f, 0.060f, flightFactor);
                collarMaxM = Mathf.Lerp(0.014f, 0.036f, flightFactor);
            }
            StepSpring(ref _collar, targetCollar, collarHalfLife, collarMaxM, cdt);

            // --- Channel 3: Hem / Hanging Scale Tips ---
            Vector3 targetHem;
            float hemHalfLife;
            float hemMaxM;
            if (swimming)
            {
                targetHem = new Vector3(
                    Mathf.Sin(t * 1.2f) * 0.009f - localVel.x * 0.006f,
                    0.015f - localVel.y * 0.006f,
                    -localVel.z * 0.008f + Mathf.Cos(t * 0.95f) * 0.007f);
                hemHalfLife = 0.24f;
                hemMaxM = 0.028f;
            }
            else
            {
                targetHem = new Vector3(
                    -localVel.x * 0.0110f - yawRateRad * 0.0085f + breezeX * (0.005f + flightFactor * 0.012f),
                    Mathf.Clamp(-localVel.y * 0.0115f + horizSpd * 0.0038f, -0.022f, 0.036f),
                    -localVel.z * (0.0115f + flightFactor * 0.0055f) - flightFactor * 0.020f);
                hemHalfLife = Mathf.Lerp(0.080f, 0.052f, flightFactor);
                hemMaxM = Mathf.Lerp(0.044f, 0.058f, flightFactor);
            }
            StepSpring(ref _hem, targetHem, hemHalfLife, hemMaxM, cdt);

            // High-speed aerodynamic flutter & underwater gentle wave amplitudes (in meters)
            float ropeFlutterAmp = swimming ? 0.0055f : (0.0012f + flightFactor * 0.0110f);
            float collarFlutterAmp = swimming ? 0.0030f : (flightFactor * flightFactor * 0.0075f);
            float hemFlutterAmp = swimming ? 0.0050f : (0.0018f + flightFactor * 0.0085f);
            float flutterRate = swimming ? 2.1f : (6.5f + flightFactor * 14.5f);

            // Automatic thigh-flexion flare for hanging tassets (opens side panels organically when running/jumping!)
            float flareL = Mathf.SmoothStep(0f, 1f, Mathf.InverseLerp(8f, 82f, thighFlexDegL));
            float flareR = Mathf.SmoothStep(0f, 1f, Mathf.InverseLerp(8f, 82f, thighFlexDegR));
            bool hasFlare = (flareL > 0.005f || flareR > 0.005f);

            // Convert Unity modelRoot-local meters (+X right, +Y up, +Z forward) -> Block Story raw Z-up 1/100 (+X right, -Y forward, +Z up)
            Vector3 ropeRaw = ToRawOffset(_rope.OffsetMeters);
            Vector3 collarRaw = ToRawOffset(_collar.OffsetMeters);
            Vector3 hemRaw = ToRawOffset(_hem.OffsetMeters);

            int[] idxs = _activeIndices;
            byte[] chs = _activeChannels;
            float[] ws = _activeWeights;
            float[] phs = _activePhase;
            Vector3[] baseV = _baseVerts;
            Vector3[] workV = _workVerts;

            for (int i = 0; i < idxs.Length; i++)
            {
                int vi = idxs[i];
                float w = ws[i];
                byte ch = chs[i];
                Vector3 bv = baseV[vi];

                Vector3 off;
                float flAmp;
                if (ch == ChannelRope) { off = ropeRaw; flAmp = ropeFlutterAmp; }
                else if (ch == ChannelCollar) { off = collarRaw; flAmp = collarFlutterAmp; }
                else { off = hemRaw; flAmp = hemFlutterAmp; }

                float phase = phs[i] + t * flutterRate;
                float flRaw = flAmp * RawPerMeter * w;
                float fx = Mathf.Sin(phase) * flRaw;
                float fy = Mathf.Cos(phase * 1.27f) * flRaw * 0.75f;
                float fz = Mathf.Sin(phase * 0.83f + 1.1f) * flRaw * 0.65f;

                float tx = bv.x + off.x * w + fx;
                float ty = bv.y + off.y * w + fy;
                float tz = bv.z + off.z * w + fz;

                if (hasFlare && ch == ChannelHem)
                {
                    // Raw Z-up 1/100: -X = left thigh_l, +X = right thigh_r, -Y = forward, +Z = up
                    float flSide = bv.x < -0.00025f ? flareL : (bv.x > 0.00025f ? flareR : 0.5f * (flareL + flareR));
                    if (flSide > 0.005f)
                    {
                        float sgnX = bv.x < 0f ? -1f : 1f;
                        float wf = flSide * w * RawPerMeter;
                        tx += sgnX * 0.042f * wf; // swing tasset outward away from raised thigh
                        ty -= 0.028f * wf;        // follow thigh forward (-Y)
                        tz += 0.018f * wf;        // natural pendulum arc lift (+Z)
                    }
                }

                workV[vi] = new Vector3(tx, ty, tz);
            }

            _mesh.vertices = workV;
            _isDirty = true;
        }

        private static Vector3 ToRawOffset(Vector3 unityLocalMeters)
        {
            // Unity local: +X right, +Y up, +Z forward
            // Raw AWP2 Z-up 1/100: +X right, -Y forward (+Y back), +Z up
            return new Vector3(
                unityLocalMeters.x * RawPerMeter,
                -unityLocalMeters.z * RawPerMeter,
                unityLocalMeters.y * RawPerMeter);
        }

        private static void StepSpring(ref ChannelState st, Vector3 target, float halfLife, float maxMeters, float dt)
        {
            // Critically-damped exact spring-damper (zero overshoot explosion even on FPS drops)
            float y = (4f * 0.6931472f) / Mathf.Max(0.01f, halfLife) * 0.5f;
            float eydt = Mathf.Exp(-y * dt);
            Vector3 j0 = st.OffsetMeters - target;
            Vector3 j1 = st.VelMeters + j0 * y;
            st.OffsetMeters = eydt * (j0 + j1 * dt) + target;
            st.VelMeters = eydt * (st.VelMeters - j1 * y * dt);
            st.OffsetMeters = Vector3.ClampMagnitude(st.OffsetMeters, maxMeters);
        }
    }
}
