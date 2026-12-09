using System;
using System.Collections.Generic;
using UnityEngine;

namespace Aether.Mods.Wardrobe
{
    public enum BodyPartRole
    {
        BodyBase,
        Hood,
        Pauldrons,
        Torso,
        Belt,
        Arms,
        Bracers,
        Legs,
        Boots
    }

    /// <summary>
    /// Discovers and binds at runtime to the 3rd-person player rig (ManPlayer / GirlPlayer)
    /// spawned under PlayerMotor.transform by Aether Kinesis or any other 3P provider,
    /// with zero compile-time coupling.
    /// </summary>
    internal sealed class PlayerRigBinder
    {
        public Transform ModelRoot { get; private set; }
        public bool IsFemale { get; private set; }
        public bool IsBound => ModelRoot != null && Pelvis != null && Spine03 != null;

        // Key bones of Block Story's 52-bone UE4/Quaternius rig
        public Transform Pelvis { get; private set; }
        public Transform Spine01 { get; private set; }
        public Transform Spine02 { get; private set; }
        public Transform Spine03 { get; private set; }
        public Transform Neck01 { get; private set; }
        public Transform Head { get; private set; }
        public Transform ClavicleL { get; private set; }
        public Transform ClavicleR { get; private set; }
        public Transform UpperArmL { get; private set; }
        public Transform UpperArmR { get; private set; }
        public Transform HandR { get; private set; }
        public Transform Ring01R { get; private set; }
        public Transform ThighL { get; private set; }
        public Transform ThighR { get; private set; }

        public SkinnedMeshRenderer ReferenceBodySmr { get; private set; }
        public SkinnedMeshRenderer ReferenceLegsSmr { get; private set; }
        public SkinnedMeshRenderer ReferenceBootsSmr { get; private set; }

        public readonly List<(SkinnedMeshRenderer Renderer, BodyPartRole Role)> Parts = new List<(SkinnedMeshRenderer, BodyPartRole)>(12);

        private SkinnedMeshRenderer _visibilityProbe;
        private float _nextScanTime;

        public void Reset()
        {
            ModelRoot = null;
            Pelvis = Spine01 = Spine02 = Spine03 = Neck01 = Head = null;
            ClavicleL = ClavicleR = UpperArmL = UpperArmR = HandR = Ring01R = ThighL = ThighR = null;
            ReferenceBodySmr = ReferenceLegsSmr = ReferenceBootsSmr = null;
            _visibilityProbe = null;
            Parts.Clear();
            _nextScanTime = 0f;
        }

        /// <summary>
        /// Directly binds to a modelRoot supplied by KinesisRigBridge.OnPlayerModelBound.
        /// </summary>
        public bool BindExternal(GameObject modelRoot, bool isFemaleHint)
        {
            if (modelRoot == null) return false;
            if (ModelRoot == modelRoot.transform && IsBound) return false;
            BindTo(modelRoot.transform);
            IsFemale = isFemaleHint;
            return IsBound;
        }

        /// <summary>
        /// Ensures we are bound to the active 3P player model under motor.transform (fallback when KinesisRigBridge is absent).
        /// Returns true on the frame a new rig is bound.
        /// </summary>
        public bool EnsureBound(PlayerMotor motor)
        {
            if (motor == null)
            {
                if (ModelRoot != null) Reset();
                return false;
            }

            if (ModelRoot != null && ModelRoot.gameObject != null)
            {
                return false;
            }

            if (Time.unscaledTime < _nextScanTime) return false;
            _nextScanTime = Time.unscaledTime + 0.5f;

            Transform candidate = FindPlayerRigUnder(motor.transform);
            if (candidate == null) return false;

            BindTo(candidate);
            return IsBound;
        }

        /// <summary>
        /// True when the 3rd-person body is currently visible on screen (automatically false in 1st-person).
        /// </summary>
        public bool IsBodyVisible()
        {
            if (!IsBound) return false;
            if (!ModelRoot.gameObject.activeInHierarchy) return false;
            if (_visibilityProbe != null)
                return _visibilityProbe.enabled && _visibilityProbe.gameObject.activeInHierarchy;
            return true;
        }

        private static Transform FindPlayerRigUnder(Transform parent)
        {
            if (parent == null) return null;
            for (int i = 0; i < parent.childCount; i++)
            {
                Transform child = parent.GetChild(i);
                if (child == null) continue;
                string n = child.name;
                if (n.IndexOf("ManPlayer", StringComparison.OrdinalIgnoreCase) >= 0
                    || n.IndexOf("GirlPlayer", StringComparison.OrdinalIgnoreCase) >= 0)
                {
                    if (child.GetComponentInChildren<SkinnedMeshRenderer>(true) != null)
                        return child;
                }
            }

            // Fallback: any child hierarchy containing pelvis + spine_03 + SkinnedMeshRenderer
            SkinnedMeshRenderer[] smrs = parent.GetComponentsInChildren<SkinnedMeshRenderer>(true);
            for (int i = 0; i < smrs.Length; i++)
            {
                SkinnedMeshRenderer s = smrs[i];
                if (s == null || s.rootBone == null) continue;
                if (string.Equals(s.rootBone.name, "pelvis", StringComparison.OrdinalIgnoreCase)
                    || string.Equals(s.rootBone.name, "root", StringComparison.OrdinalIgnoreCase))
                {
                    Transform cur = s.transform;
                    while (cur != null && cur.parent != parent) cur = cur.parent;
                    if (cur != null) return cur;
                }
            }
            return null;
        }

        private void BindTo(Transform root)
        {
            Reset();
            ModelRoot = root;
            IsFemale = root.name.IndexOf("Girl", StringComparison.OrdinalIgnoreCase) >= 0
                || root.name.IndexOf("Female", StringComparison.OrdinalIgnoreCase) >= 0;

            Transform[] all = root.GetComponentsInChildren<Transform>(true);
            for (int i = 0; i < all.Length; i++)
            {
                Transform t = all[i];
                if (t == null) continue;
                switch (t.name.ToLowerInvariant())
                {
                    case "pelvis": Pelvis = t; break;
                    case "spine_01": Spine01 = t; break;
                    case "spine_02": Spine02 = t; break;
                    case "spine_03": Spine03 = t; break;
                    case "neck_01": Neck01 = t; break;
                    case "head": Head = t; break;
                    case "clavicle_l": ClavicleL = t; break;
                    case "clavicle_r": ClavicleR = t; break;
                    case "upperarm_l": UpperArmL = t; break;
                    case "upperarm_r": UpperArmR = t; break;
                    case "hand_r": HandR = t; break;
                    case "ring_01_r": Ring01R = t; break;
                    case "thigh_l": ThighL = t; break;
                    case "thigh_r": ThighR = t; break;
                }
            }

            SkinnedMeshRenderer[] smrs = root.GetComponentsInChildren<SkinnedMeshRenderer>(true);
            for (int i = 0; i < smrs.Length; i++)
            {
                SkinnedMeshRenderer smr = smrs[i];
                if (smr == null) continue;
                BodyPartRole role = ClassifyPart(smr.gameObject.name);
                Parts.Add((smr, role));
                if (role == BodyPartRole.BodyBase && _visibilityProbe == null)
                    _visibilityProbe = smr;
                if (role == BodyPartRole.Torso && ReferenceBodySmr == null)
                    ReferenceBodySmr = smr;
                if (role == BodyPartRole.Legs && ReferenceLegsSmr == null)
                    ReferenceLegsSmr = smr;
                if (role == BodyPartRole.Boots && ReferenceBootsSmr == null)
                    ReferenceBootsSmr = smr;
            }

            if (_visibilityProbe == null && Parts.Count > 0)
                _visibilityProbe = Parts[0].Renderer;
        }

        private static BodyPartRole ClassifyPart(string name)
        {
            if (string.IsNullOrEmpty(name)) return BodyPartRole.BodyBase;
            string lower = name.ToLowerInvariant();
            if (lower.Contains("hood") || lower.Contains("head")) return BodyPartRole.Hood;
            if (lower.Contains("pauldron")) return BodyPartRole.Pauldrons;
            if (lower.Contains("belt")) return BodyPartRole.Belt;
            if (lower.Contains("bracer")) return BodyPartRole.Bracers;
            if (lower.Contains("arms")) return BodyPartRole.Arms;
            if (lower.Contains("legs")) return BodyPartRole.Legs;
            if (lower.Contains("feet") || lower.Contains("boot")) return BodyPartRole.Boots;
            if (lower.Contains("body")) return BodyPartRole.Torso;
            return BodyPartRole.BodyBase;
        }
    }
}
