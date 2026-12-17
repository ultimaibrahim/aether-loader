using Aether.Nano;
using BepInEx;
using UnityEngine;

namespace Aether.Mods.Wardrobe
{
    /// <summary>
    /// Aether Wardrobe — Voxel-GI character lighting, unarmored CC0 Peasant base outfit,
    /// real 3D hair when hood is hidden, and real Block Story 3D gear (Angel Wings, JetPack,
    /// Knight Cape, Shields, Helmets) on Aether Nano.
    /// Consumes Aether.Mods.Kinesis.KinesisRigBridge via lightweight reflection (see KINESIS_WARDROBE_CONTRACT.md)
    /// and falls back cleanly to PlayerRigBinder if Kinesis is absent.
    /// </summary>
    [BepInPlugin(Guid, "Aether Wardrobe", "0.9.5")]
    [BepInDependency(Aether.Nano.Nano.Guid)]
    public sealed class WardrobePlugin : NanoMod
    {
        public const string Guid = "dev.ultimaibrahim.aether.wardrobe";

        private readonly KinesisBridgeClient _bridge = new KinesisBridgeClient();
        private readonly EquipmentTracker _equipment = new EquipmentTracker();
        private readonly PlayerRigBinder _rig = new PlayerRigBinder();
        private readonly OutfitMeshSwapper _meshSwapper = new OutfitMeshSwapper();
        private readonly UbcCharacterController _ubc = new UbcCharacterController();
        private readonly ArmorStyleApplier _armorStyle = new ArmorStyleApplier();
        private readonly ArmorOverlayController _armor3d = new ArmorOverlayController();
        private readonly NativeGoblinArmorController _goblinArmor = new NativeGoblinArmorController();
        private readonly DragonArmorController _dragonArmor = new DragonArmorController();
        private readonly WarriorArmorController _warriorArmor = new WarriorArmorController();
        private readonly AmberArmorController _amberArmor = new AmberArmorController();
        private readonly VoxelGiLighting _voxelGi = new VoxelGiLighting();
        private readonly WardrobeReflectionProbe _reflectionProbe = new WardrobeReflectionProbe();
        private readonly VanillaAssetGear _vanillaGear = new VanillaAssetGear();
        private WardrobeSettingsPage _settingsPage;

        private PlayerMotor _cachedMotor;
        private float _nextMotorLookup;
        private bool _loggedBridgeLateConnect;

        protected override void OnReady()
        {
            WardrobeConfig.Bind(Config);
            WardrobeTelemetry.ResetSession();
            bool bridgeOk = _bridge.TryInitialize();
            WardrobeTelemetry.Log("INIT", $"Wardrobe {Info.Metadata.Version} ready. KinesisRigBridge={(bridgeOk ? "connected" : "pending_retry")}");
            _settingsPage = new WardrobeSettingsPage(_equipment, _rig, _bridge);

            NanoPages.Register(new NanoPage
            {
                Id = Guid,
                Name = "Aether Wardrobe",
                Author = "Ibrahim García",
                Version = Info.Metadata.Version.ToString(),
                Description = Aether.Nano.Nano.Tr(
                    "Voxel-GI character lighting, unarmored base outfit, 3D hair, and real Block Story gear.",
                    "Iluminación Voxel-GI del personaje, outfit base sin armadura, pelo 3D y equipo real de Block Story."),
                Draw = (rect, y) => _settingsPage.Draw(rect, y),
                Config = Config,
                ContentHeight = _settingsPage.ContentHeight
            });

            Logger.LogInfo($"Aether Wardrobe {Info.Metadata.Version} ready on Aether Nano (KinesisRigBridge={(bridgeOk ? "connected" : "fallback")}).");
        }

        protected override void OnSceneChanged(string sceneName)
        {
            _cachedMotor = null;
            _nextMotorLookup = 0f;
            _equipment.Reset();
            _voxelGi.ResetForNewRig();
            _armorStyle.ResetForNewRig();
            _armor3d.ResetForNewRig();
            _goblinArmor.ResetForNewRig();
            _dragonArmor.ResetForNewRig();
            _warriorArmor.ResetForNewRig();
            _amberArmor.ResetForNewRig();
            _reflectionProbe.ResetForNewRig();
            _ubc.ResetForNewRig();
            _meshSwapper.ResetForNewRig();
            _vanillaGear.Dispose(_bridge);
            _bridge.SetExternalLightingOverride(false);
            _rig.Reset();
        }

        protected override void OnTick()
        {
            // Retry KinesisRigBridge if Kinesis loaded after Wardrobe
            if (!_bridge.IsAvailable && _bridge.TryInitialize() && !_loggedBridgeLateConnect)
            {
                _loggedBridgeLateConnect = true;
                Logger.LogInfo("Aether Wardrobe connected to KinesisRigBridge (late bind).");
                WardrobeTelemetry.Log("BRIDGE", "Connected to KinesisRigBridge on late retry.");
            }

            PlayerMotor motor = ResolvePlayerMotor();
            if (motor == null) return;

            if (_equipment.Poll(motor))
                WardrobeTelemetry.DumpEquipment(_equipment.Current);

            // Prefer KinesisRigBridge lifecycle events when Kinesis is installed
            if (_bridge.IsAvailable)
            {
                if (_bridge.ConsumePendingDestroyed())
                {
                    _voxelGi.ResetForNewRig();
                    _armorStyle.ResetForNewRig();
                    _armor3d.ResetForNewRig();
                    _goblinArmor.ResetForNewRig();
                    _dragonArmor.ResetForNewRig();
                    _warriorArmor.ResetForNewRig();
                    _amberArmor.ResetForNewRig();
                    _ubc.ResetForNewRig();
                    _meshSwapper.ResetForNewRig();
                    _vanillaGear.Dispose(_bridge);
                    _rig.Reset();
                }

                if (_bridge.ConsumePendingBound(out GameObject boundRoot, out bool isFemale))
                {
                    if (_rig.BindExternal(boundRoot, isFemale))
                    {
                        OnNewRigBound();
                    }
                }
                else if (!_rig.IsBound)
                {
                    GameObject cur = _bridge.GetCurrentModelRoot();
                    if (cur != null && _rig.BindExternal(cur, _bridge.GetIsFemale()))
                    {
                        OnNewRigBound();
                    }
                }
            }
            else if (_rig.EnsureBound(motor))
            {
                OnNewRigBound();
            }
        }

        private void OnNewRigBound()
        {
            _voxelGi.ResetForNewRig();
            _armorStyle.ResetForNewRig();
            _armor3d.ResetForNewRig();
            _goblinArmor.ResetForNewRig();
            _dragonArmor.ResetForNewRig();
            _warriorArmor.ResetForNewRig();
            _amberArmor.ResetForNewRig();
            _reflectionProbe.ResetForNewRig();
            _ubc.ResetForNewRig();
            _meshSwapper.ResetForNewRig();
            _vanillaGear.Dispose(_bridge);
            Logger.LogInfo($"Aether Wardrobe bound to {(_rig.IsFemale ? "GirlPlayer" : "ManPlayer")} ({_rig.Parts.Count} meshes, Head={(_rig.Head != null ? _rig.Head.name : "NULL")}, Ring01R={(_rig.Ring01R != null ? "OK" : "NULL")}).");
            WardrobeTelemetry.DumpRig(_rig, _bridge.IsAvailable);
            WardrobeTelemetry.DumpEquipment(_equipment.Current);
        }

        protected override void OnLateTick()
        {
            if (!_rig.IsBound) return;

            bool bodyVisible = _bridge.IsAvailable
                ? _bridge.GetIsThirdPersonVisible(_rig.IsBodyVisible())
                : _rig.IsBodyVisible();

            float dt = Time.deltaTime;
            bool flying = _cachedMotor != null && ((_cachedMotor.flying != null && _cachedMotor.flying.flying) || _cachedMotor.wingsOn);
            bool swimming = _cachedMotor != null && _cachedMotor.swimming != null && _cachedMotor.swimming.swimming;
            bool grounded = _cachedMotor == null || _cachedMotor.grounded;
            Vector3 worldVel = _cachedMotor != null ? _cachedMotor.movement.velocity : Vector3.zero;
            float verticalVel = worldVel.y;
            float speed = worldVel.magnitude;

            bool meshChanged = _meshSwapper.Apply(_rig);
            bool armor3dChanged = _armor3d.Update(_rig, _equipment.Current, bodyVisible, _voxelGi.CurrentVoxelLight);
            bool goblinChanged = _goblinArmor.Update(_rig, _equipment.Current, bodyVisible, _voxelGi.CurrentVoxelLight);
            bool dragonChanged = _dragonArmor.Update(_rig, _equipment.Current, bodyVisible, _voxelGi.CurrentVoxelLight,
                worldVel, flying, swimming, dt);
            bool warriorChanged = _warriorArmor.Update(_rig, _equipment.Current, bodyVisible, _voxelGi.CurrentVoxelLight,
                worldVel, flying, swimming, dt);
            bool amberChanged = _amberArmor.Update(_rig, _equipment.Current, bodyVisible, _voxelGi.CurrentVoxelLight,
                worldVel, flying, swimming, dt);
            bool any3dHat = _armor3d.Has3dHat || _goblinArmor.HasActiveHat || _dragonArmor.HasActiveHat || _warriorArmor.HasActiveHat || _amberArmor.HasActiveHat || _vanillaGear.HasActiveHeadGear;
            bool closedHat = _armor3d.Has3dHat || _dragonArmor.HasActiveHat || _warriorArmor.HasActiveHat || _amberArmor.HasActiveHat || _vanillaGear.HasActiveHeadGear;
            bool any3dTorso = _armor3d.Has3dTorso || _goblinArmor.HasActiveTorso || _dragonArmor.HasActiveTorso || _warriorArmor.HasActiveTorso || _amberArmor.HasActiveTorso;
            bool any3dArms = _amberArmor.HasActiveTorso;
            bool any3dLegs = _dragonArmor.HasActiveLegs || _warriorArmor.HasActiveLegs || _amberArmor.HasActiveLegs;
            bool any3dBoots = _armor3d.Has3dBoots || _dragonArmor.HasActiveBoots || _warriorArmor.HasActiveBoots || _amberArmor.HasActiveBoots;
            bool hoodHidden = WardrobeConfig.HideHood.Value || _meshSwapper.IsPeasantActive || any3dHat
                || string.Equals(WardrobeConfig.BaseOutfitMode.Value, "FullBody", System.StringComparison.OrdinalIgnoreCase);

            _vanillaGear.Update(_rig, _equipment.Current, bodyVisible, hoodHidden && !_armor3d.Has3dHat && !_goblinArmor.HasActiveHat && !_dragonArmor.HasActiveHat && !_warriorArmor.HasActiveHat && !_amberArmor.HasActiveHat, flying, grounded, verticalVel, speed,
                _voxelGi.CurrentVoxelLight, dt, _bridge);
            // Keep 3D hair visible under open helmets like Goblin Helmet (only hide hair under vanilla hood or closed helmets)
            bool ubcChanged = _ubc.Update(_rig, bodyVisible, !hoodHidden || closedHat, _voxelGi.CurrentVoxelLight);
            bool visChanged = _armorStyle.Apply(_rig, _equipment.Current, bodyVisible, _meshSwapper,
                any3dHat, any3dTorso, any3dLegs, any3dBoots, _ubc.IsFullBodyActive, any3dArms);

            // Notify Kinesis immediately after any mesh swap, UBC change, 3D armor/jewelry mount or visibility toggle
            if (meshChanged || ubcChanged || armor3dChanged || goblinChanged || dragonChanged || warriorChanged || amberChanged || visChanged)
                _bridge.NotifyExternalVisualsChanged();

            _voxelGi.UpdateLighting(_rig, dt);
            _reflectionProbe.Update(_rig, bodyVisible, _voxelGi.CurrentVoxelLight);
        }

        private void OnDestroy()
        {
            _voxelGi.Dispose();
            _reflectionProbe.Dispose();
            _armorStyle.Dispose();
            _armor3d.Dispose();
            _goblinArmor.Dispose();
            _dragonArmor.Dispose();
            _warriorArmor.Dispose();
            _amberArmor.Dispose();
            _ubc.Dispose();
            _meshSwapper.Dispose();
            _vanillaGear.Dispose(_bridge);
            _bridge.Dispose();
            _rig.Reset();
        }

        private PlayerMotor ResolvePlayerMotor()
        {
            if (!Aether.Nano.Nano.InGame)
            {
                _cachedMotor = null;
                return null;
            }
            if (_cachedMotor != null) return _cachedMotor;

            if (PlayerHealth.Instance != null && PlayerHealth.Instance.motor is PlayerMotor pm)
            {
                _cachedMotor = pm;
                return _cachedMotor;
            }

            if (Time.unscaledTime >= _nextMotorLookup)
            {
                _nextMotorLookup = Time.unscaledTime + 0.75f;
                try { _cachedMotor = Object.FindAnyObjectByType<PlayerMotor>(); } catch { }
            }
            return _cachedMotor;
        }
    }
}
