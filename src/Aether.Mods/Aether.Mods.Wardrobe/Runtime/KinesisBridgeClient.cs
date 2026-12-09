using System;
using System.Reflection;
using UnityEngine;

namespace Aether.Mods.Wardrobe
{
    /// <summary>
    /// Lightweight reflection client for Aether.Mods.Kinesis.KinesisRigBridge
    /// (see KINESIS_WARDROBE_CONTRACT.md). Zero compile-time dependency on Kinesis;
    /// falls back cleanly to PlayerRigBinder when Kinesis is absent or older.
    /// </summary>
    internal sealed class KinesisBridgeClient
    {
        private Type _bridgeType;
        private PropertyInfo _propCurrentModelRoot;
        private PropertyInfo _propIsThirdPersonVisible;
        private PropertyInfo _propIsFemale;
        private PropertyInfo _propExternalCapeOverride;
        private PropertyInfo _propExternalLightingOverride;
        private MethodInfo _methodNotifyVisualsChanged;

        private EventInfo _evBound;
        private EventInfo _evVisChanged;
        private EventInfo _evDestroyed;

        private Action<GameObject, bool> _boundDelegate;
        private Action<bool> _visDelegate;
        private Action _destroyedDelegate;

        private bool _initialized;
        private bool _lastCapeOverride;
        private bool _lastLightingOverride;

        public bool IsAvailable { get; private set; }
        public bool HasPendingBound { get; private set; }
        public GameObject PendingBoundRoot { get; private set; }
        public bool PendingBoundIsFemale { get; private set; }
        public bool HasPendingDestroyed { get; private set; }

        private float _nextRetryTime;

        public bool TryInitialize()
        {
            if (IsAvailable) return true;
            if (_initialized && Time.unscaledTime < _nextRetryTime) return false;
            _initialized = true;
            _nextRetryTime = Time.unscaledTime + 1.0f;

            try
            {
                _bridgeType = Type.GetType("Aether.Mods.Kinesis.KinesisRigBridge, Aether.Mods.Kinesis", false);
                if (_bridgeType == null)
                {
                    // Fallback scan across loaded assemblies
                    var asms = AppDomain.CurrentDomain.GetAssemblies();
                    for (int i = 0; i < asms.Length; i++)
                    {
                        var t = asms[i].GetType("Aether.Mods.Kinesis.KinesisRigBridge", false);
                        if (t != null) { _bridgeType = t; break; }
                    }
                }
                if (_bridgeType == null) return false;

                const BindingFlags PubStatic = BindingFlags.Public | BindingFlags.Static;
                _propCurrentModelRoot = _bridgeType.GetProperty("CurrentModelRoot", PubStatic);
                _propIsThirdPersonVisible = _bridgeType.GetProperty("IsThirdPersonVisible", PubStatic);
                _propIsFemale = _bridgeType.GetProperty("IsFemale", PubStatic);
                _propExternalCapeOverride = _bridgeType.GetProperty("ExternalCapeOverride", PubStatic);
                _propExternalLightingOverride = _bridgeType.GetProperty("ExternalLightingOverride", PubStatic);
                _methodNotifyVisualsChanged = _bridgeType.GetMethod("NotifyExternalVisualsChanged", PubStatic);

                _evBound = _bridgeType.GetEvent("OnPlayerModelBound", PubStatic);
                _evVisChanged = _bridgeType.GetEvent("OnThirdPersonVisibilityChanged", PubStatic);
                _evDestroyed = _bridgeType.GetEvent("OnPlayerModelDestroyed", PubStatic);

                _boundDelegate = OnBridgeModelBound;
                _visDelegate = OnBridgeVisibilityChanged;
                _destroyedDelegate = OnBridgeModelDestroyed;

                if (_evBound != null) _evBound.AddEventHandler(null, _boundDelegate);
                if (_evVisChanged != null) _evVisChanged.AddEventHandler(null, _visDelegate);
                if (_evDestroyed != null) _evDestroyed.AddEventHandler(null, _destroyedDelegate);

                IsAvailable = true;

                // Pick up an already-bound rig if Kinesis initialized before Wardrobe
                GameObject existing = GetCurrentModelRoot();
                if (existing != null)
                {
                    PendingBoundRoot = existing;
                    PendingBoundIsFemale = GetIsFemale();
                    HasPendingBound = true;
                }
            }
            catch
            {
                IsAvailable = false;
            }
            return IsAvailable;
        }

        public void Dispose()
        {
            if (!IsAvailable) return;
            try
            {
                SetExternalCapeOverride(false);
                SetExternalLightingOverride(false);
                if (_evBound != null && _boundDelegate != null) _evBound.RemoveEventHandler(null, _boundDelegate);
                if (_evVisChanged != null && _visDelegate != null) _evVisChanged.RemoveEventHandler(null, _visDelegate);
                if (_evDestroyed != null && _destroyedDelegate != null) _evDestroyed.RemoveEventHandler(null, _destroyedDelegate);
            }
            catch { }
            IsAvailable = false;
        }

        public GameObject GetCurrentModelRoot()
        {
            if (!IsAvailable || _propCurrentModelRoot == null) return null;
            try { return _propCurrentModelRoot.GetValue(null) as GameObject; } catch { return null; }
        }

        public bool GetIsThirdPersonVisible(bool fallback)
        {
            if (!IsAvailable || _propIsThirdPersonVisible == null) return fallback;
            try { return (bool)_propIsThirdPersonVisible.GetValue(null); } catch { return fallback; }
        }

        public bool GetIsFemale()
        {
            if (!IsAvailable || _propIsFemale == null) return false;
            try { return (bool)_propIsFemale.GetValue(null); } catch { return false; }
        }

        public void SetExternalCapeOverride(bool value)
        {
            if (!IsAvailable || _propExternalCapeOverride == null || _lastCapeOverride == value) return;
            _lastCapeOverride = value;
            try { _propExternalCapeOverride.SetValue(null, value); } catch { }
        }

        public void SetExternalLightingOverride(bool value)
        {
            if (!IsAvailable || _propExternalLightingOverride == null || _lastLightingOverride == value) return;
            _lastLightingOverride = value;
            try { _propExternalLightingOverride.SetValue(null, value); } catch { }
        }

        public void NotifyExternalVisualsChanged()
        {
            if (!IsAvailable || _methodNotifyVisualsChanged == null) return;
            try { _methodNotifyVisualsChanged.Invoke(null, null); } catch { }
        }

        public bool ConsumePendingBound(out GameObject root, out bool isFemale)
        {
            if (HasPendingBound)
            {
                root = PendingBoundRoot;
                isFemale = PendingBoundIsFemale;
                HasPendingBound = false;
                PendingBoundRoot = null;
                return root != null;
            }
            root = null;
            isFemale = false;
            return false;
        }

        public bool ConsumePendingDestroyed()
        {
            if (HasPendingDestroyed)
            {
                HasPendingDestroyed = false;
                return true;
            }
            return false;
        }

        private void OnBridgeModelBound(GameObject modelRoot, bool isFemale)
        {
            PendingBoundRoot = modelRoot;
            PendingBoundIsFemale = isFemale;
            HasPendingBound = modelRoot != null;
            HasPendingDestroyed = false;
        }

        private void OnBridgeVisibilityChanged(bool visibleIn3P)
        {
            // Visibility is queried live via GetIsThirdPersonVisible() in OnLateTick
        }

        private void OnBridgeModelDestroyed()
        {
            HasPendingDestroyed = true;
            HasPendingBound = false;
            PendingBoundRoot = null;
        }
    }
}
