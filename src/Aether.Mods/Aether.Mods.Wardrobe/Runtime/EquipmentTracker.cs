using System;
using UnityEngine;

namespace Aether.Mods.Wardrobe
{
    /// <summary>
    /// Real player-equippable armor tiers in Block Story (excludes PetEquipment like Blue/Red/Emerald Dragon Armor).
    /// </summary>
    public enum ArmorStyleId
    {
        Vanilla = 0,
        Goblin = 1,
        Warrior = 2,
        Amber = 3,
        Dragon = 4,
        Cosmic = 5
    }

    /// <summary>
    /// Real 3D back gear from Block Story's own assets (excludes non-equippable crafting drops like Phoenix/Raven Wing).
    /// </summary>
    public enum BackGearId
    {
        None = 0,
        AngelWings = 1,
        JetPack = 2,
        KnightCape = 3,
        BronzeShield = 4,
        MagicShield = 5
    }

    public enum NecklaceId
    {
        None = 0,
        Life = 1,
        Spirit = 2
    }

    public enum RingId
    {
        None = 0,
        Basic = 1,
        Air = 2,
        Mistic = 3,
        Dragon = 4
    }

    /// <summary>
    /// Snapshot of currently equipped player armor &amp; special wearables from Block Story's InvEquipment.
    /// </summary>
    public struct WardrobeLoadout : IEquatable<WardrobeLoadout>
    {
        public string HatName;
        public string ShirtName;
        public string PantsName;
        public string BootsName;
        public string NeckName;
        public string RingName;

        public ArmorStyleId HatStyle;
        public ArmorStyleId ShirtStyle;
        public ArmorStyleId PantsStyle;
        public ArmorStyleId BootsStyle;
        public ArmorStyleId DominantStyle;

        public BackGearId EquippedBackGear;
        public NecklaceId EquippedNecklace;
        public RingId EquippedRing;
        public bool HasMinerHelmet;
        public bool HasSkeletonHelmet;

        public bool Equals(WardrobeLoadout other)
        {
            return HatName == other.HatName
                && ShirtName == other.ShirtName
                && PantsName == other.PantsName
                && BootsName == other.BootsName
                && NeckName == other.NeckName
                && RingName == other.RingName
                && DominantStyle == other.DominantStyle
                && EquippedBackGear == other.EquippedBackGear
                && EquippedNecklace == other.EquippedNecklace
                && EquippedRing == other.EquippedRing
                && HasMinerHelmet == other.HasMinerHelmet
                && HasSkeletonHelmet == other.HasSkeletonHelmet;
        }
    }

    /// <summary>
    /// Reads Block Story's InvEquipment player slots (Hat, Shirt, Pants, Boots, Neck, Ring) with zero per-frame allocations.
    /// </summary>
    internal sealed class EquipmentTracker
    {
        private InvEquipment _equipment;
        private float _nextLookupTime;
        private float _nextPollTime;
        private WardrobeLoadout _current;
        private bool _hasSnapshot;

        public WardrobeLoadout Current => _current;

        public void Reset()
        {
            _equipment = null;
            _nextLookupTime = 0f;
            _nextPollTime = 0f;
            _hasSnapshot = false;
            _current = default;
        }

        public bool Poll(PlayerMotor motor)
        {
            if (motor == null) return false;

            if (_equipment == null && Time.unscaledTime >= _nextLookupTime)
            {
                _nextLookupTime = Time.unscaledTime + 0.75f;
                try
                {
                    GameObject invObj = GameObject.Find("Inventory");
                    if (invObj != null) _equipment = invObj.GetComponent<InvEquipment>();
                    if (_equipment == null) _equipment = UnityEngine.Object.FindAnyObjectByType<InvEquipment>();
                }
                catch { }
            }

            if (_equipment == null) return false;
            if (_hasSnapshot && Time.unscaledTime < _nextPollTime) return false;
            _nextPollTime = Time.unscaledTime + 0.25f;

            WardrobeLoadout next = ReadLoadout(_equipment);
            if (!_hasSnapshot || !next.Equals(_current))
            {
                _current = next;
                _hasSnapshot = true;
                return true;
            }
            return false;
        }

        private static WardrobeLoadout ReadLoadout(InvEquipment eq)
        {
            var lo = new WardrobeLoadout
            {
                HatName = GetSlotName(eq, InvBaseItem.Slot.Hat),
                ShirtName = GetSlotName(eq, InvBaseItem.Slot.Shirt),
                PantsName = GetSlotName(eq, InvBaseItem.Slot.Pants),
                BootsName = GetSlotName(eq, InvBaseItem.Slot.Boots),
                NeckName = GetSlotName(eq, InvBaseItem.Slot.Neck),
                RingName = GetSlotName(eq, InvBaseItem.Slot.Ring)
            };

            lo.HatStyle = ClassifyArmor(lo.HatName);
            lo.ShirtStyle = ClassifyArmor(lo.ShirtName);
            lo.PantsStyle = ClassifyArmor(lo.PantsName);
            lo.BootsStyle = ClassifyArmor(lo.BootsName);

            if (lo.ShirtStyle != ArmorStyleId.Vanilla) lo.DominantStyle = lo.ShirtStyle;
            else if (lo.PantsStyle != ArmorStyleId.Vanilla) lo.DominantStyle = lo.PantsStyle;
            else if (lo.BootsStyle != ArmorStyleId.Vanilla) lo.DominantStyle = lo.BootsStyle;
            else lo.DominantStyle = lo.HatStyle;

            lo.HasMinerHelmet = ContainsCI(lo.HatName, "miner");
            lo.HasSkeletonHelmet = ContainsCI(lo.HatName, "skelet");
            lo.EquippedBackGear = DetectBackGear(lo.ShirtName, lo.NeckName, lo.HatName, lo.BootsName);
            lo.EquippedNecklace = ClassifyNecklace(lo.NeckName);
            lo.EquippedRing = ClassifyRing(lo.RingName);
            return lo;
        }

        private static NecklaceId ClassifyNecklace(string name)
        {
            if (string.IsNullOrEmpty(name)) return NecklaceId.None;
            if (ContainsCI(name, "spirit")) return NecklaceId.Spirit;
            if (ContainsCI(name, "life") || ContainsCI(name, "neck")) return NecklaceId.Life;
            return NecklaceId.None;
        }

        private static RingId ClassifyRing(string name)
        {
            if (string.IsNullOrEmpty(name)) return RingId.None;
            if (ContainsCI(name, "dragon")) return RingId.Dragon;
            if (ContainsCI(name, "mistic") || ContainsCI(name, "mystic")) return RingId.Mistic;
            if (ContainsCI(name, "air")) return RingId.Air;
            if (ContainsCI(name, "ring")) return RingId.Basic;
            return RingId.None;
        }

        private static string GetSlotName(InvEquipment eq, InvBaseItem.Slot slot)
        {
            try
            {
                ItemSlot s = eq[slot];
                if (s == null || s.item == null || s.item.baseItem == null) return string.Empty;
                return s.item.baseItem.name ?? string.Empty;
            }
            catch
            {
                return string.Empty;
            }
        }

        public static ArmorStyleId ClassifyArmor(string itemName)
        {
            if (string.IsNullOrEmpty(itemName)) return ArmorStyleId.Vanilla;
            if (ContainsCI(itemName, "cosmic")) return ArmorStyleId.Cosmic;
            if (ContainsCI(itemName, "dragon")) return ArmorStyleId.Dragon;
            if (ContainsCI(itemName, "amber")) return ArmorStyleId.Amber;
            if (ContainsCI(itemName, "warrior") || ContainsCI(itemName, "skelet")) return ArmorStyleId.Warrior;
            if (ContainsCI(itemName, "goblin")) return ArmorStyleId.Goblin;
            return ArmorStyleId.Vanilla;
        }

        private static BackGearId DetectBackGear(string a, string b, string c, string d)
        {
            if (AnyContains(a, b, c, d, "jetpack")) return BackGearId.JetPack;
            if (AnyContains(a, b, c, d, "angel")) return BackGearId.AngelWings;
            return BackGearId.None;
        }

        private static bool AnyContains(string a, string b, string c, string d, string token)
        {
            return ContainsCI(a, token) || ContainsCI(b, token) || ContainsCI(c, token) || ContainsCI(d, token);
        }

        private static bool ContainsCI(string source, string token)
        {
            return !string.IsNullOrEmpty(source)
                && source.IndexOf(token, StringComparison.OrdinalIgnoreCase) >= 0;
        }

        public static ArmorStyleId ParseArmorOverride(string value, ArmorStyleId autoStyle)
        {
            if (string.IsNullOrEmpty(value) || value.Equals("Auto", StringComparison.OrdinalIgnoreCase))
                return WardrobeConfig.AutoSyncEquipment.Value ? autoStyle : ArmorStyleId.Vanilla;

            if (Enum.TryParse(value, true, out ArmorStyleId parsed))
                return parsed;
            return ArmorStyleId.Vanilla;
        }

        public static BackGearId ParseBackGearOverride(string value, BackGearId autoGear)
        {
            if (string.IsNullOrEmpty(value) || value.Equals("Auto", StringComparison.OrdinalIgnoreCase))
                return WardrobeConfig.AutoSyncEquipment.Value ? autoGear : BackGearId.None;

            if (Enum.TryParse(value, true, out BackGearId parsed))
                return parsed;
            return BackGearId.None;
        }
    }
}
