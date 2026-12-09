using BepInEx.Configuration;

namespace Aether.Mods.Wardrobe
{
    /// <summary>
    /// Clean, end-user focused BepInEx configuration for Aether Wardrobe.
    /// </summary>
    public static class WardrobeConfig
    {
        // General
        public static ConfigEntry<bool> Enabled;
        public static ConfigEntry<bool> AutoSyncEquipment;

        // Voxel-Responsive GI Lighting (fixes dark Standard PBR skin in Block Story)
        public static ConfigEntry<bool> VoxelGiEnabled;
        public static ConfigEntry<float> VoxelGiFill;

        // Base Outfit & Modular Part Visibility
        public static ConfigEntry<string> BaseOutfitMode;
        public static ConfigEntry<bool> HideHood;
        public static ConfigEntry<bool> HidePauldrons;
        public static ConfigEntry<bool> HideBelts;
        public static ConfigEntry<bool> HideBracers;
        public static ConfigEntry<string> HairStyle;
        public static ConfigEntry<string> HairColorPreset;
        public static ConfigEntry<bool> BeardEnabled;

        // Real 3D Armor & Jewelry (Lote 1: Warrior, Dragon, MinerHelmet, Necklaces, Rings)
        public static ConfigEntry<bool> Show3dArmor;
        public static ConfigEntry<bool> ArmorSpringPhysics;
        public static ConfigEntry<string> ArmorSet3dOverride;
        public static ConfigEntry<string> NecklaceOverride;
        public static ConfigEntry<string> RingOverride;

        // Transmog (Real player-equippable items & real 3D Block Story props only)
        public static ConfigEntry<string> ArmorStyleOverride;
        public static ConfigEntry<string> BackGearOverride;
        public static ConfigEntry<string> HeadGearOverride;
        public static ConfigEntry<bool> MinerHelmetLight;

        // Dev Telemetry (remove before final Lattice release)
        public static ConfigEntry<bool> DevTelemetry;

        public static void Bind(ConfigFile cfg)
        {
            Enabled = cfg.Bind("General", "Enabled", true,
                "Master switch for Aether Wardrobe.");
            AutoSyncEquipment = cfg.Bind("General", "AutoSyncEquipment", true,
                "Automatically reflect equipped player armor and gear from InvEquipment.");

            VoxelGiEnabled = cfg.Bind("Lighting", "VoxelGiEnabled", true,
                "Enhance dark Standard PBR player skin, armor and props with responsive voxel BlockLight/Sun GI fill.");
            VoxelGiFill = cfg.Bind("Lighting", "VoxelGiFill", 0.48f,
                new ConfigDescription("Strength of voxel Global Illumination fill on the player model (0 = vanilla dark, 0.48 = clear & responsive).", new AcceptableValueRange<float>(0.0f, 0.85f)));

            BaseOutfitMode = cfg.Bind("Outfit", "BaseOutfitMode", "Ranger",
                "Base character outfit: Ranger (vanilla), Peasant (CC0 casual), or FullBody (CC0 Universal Base Character).");
            HideHood = cfg.Bind("Outfit", "HideHood", false,
                "Hide the vanilla Ranger hood.");
            HidePauldrons = cfg.Bind("Outfit", "HidePauldrons", false,
                "Hide the vanilla shoulder pauldrons.");
            HideBelts = cfg.Bind("Outfit", "HideBelts", false,
                "Hide the vanilla waist belts.");
            HideBracers = cfg.Bind("Outfit", "HideBracers", false,
                "Hide the vanilla forearm bracers.");
            HairStyle = cfg.Bind("Outfit", "HairStyle", "Auto",
                "Quaternius CC0 hairstyle when hood/helmet is off: Auto, None, Long, Buns, Parted, Buzzed.");
            HairColorPreset = cfg.Bind("Outfit", "HairColorPreset", "Natural",
                "Hair & beard color tint: Natural, Black, Brown, Blonde, Ginger, Silver, Blue, Crimson.");
            BeardEnabled = cfg.Bind("Outfit", "BeardEnabled", false,
                "Enable Quaternius CC0 3D beard rigged to Head.");

            Show3dArmor = cfg.Bind("Armor3D", "Show3dArmor", true,
                "Render real 3D native armors (Goblin, Dragon, etc.) and 3D jewelry.");
            ArmorSpringPhysics = cfg.Bind("Armor3D", "ArmorSpringPhysics", true,
                "Enable Genshin-style secondary spring physics on 3D armor cords, collars and hems (ground, high-speed flight & underwater buoyancy).");
            ArmorSet3dOverride = cfg.Bind("Armor3D", "ArmorSetOverride", "Auto",
                "3D Armor Set override: Auto (per-slot from InvEquipment), None, Goblin, Warrior, Dragon.");
            NecklaceOverride = cfg.Bind("Armor3D", "NecklaceOverride", "Auto",
                "3D Necklace override: Auto, None, Life, Spirit.");
            RingOverride = cfg.Bind("Armor3D", "RingOverride", "Auto",
                "3D Ring override (mounted on ring_01_r): Auto, None, Basic, Air, Mistic, Dragon.");

            ArmorStyleOverride = cfg.Bind("Transmog", "ArmorStyleOverride", "Vanilla",
                "Optional legacy tint test: Vanilla (recommended, keeps original skin/textures), Goblin, Warrior, Amber, Dragon, Cosmic.");
            BackGearOverride = cfg.Bind("Transmog", "BackGearOverride", "Auto",
                "Real 3D back gear: Auto, None, AngelWings, JetPack, KnightCape, BronzeShield, MagicShield.");
            HeadGearOverride = cfg.Bind("Transmog", "HeadGearOverride", "Auto",
                "Real 3D headgear from Block Story assets: Auto, None, VikingHelmet, MageHat.");
            MinerHelmetLight = cfg.Bind("Transmog", "MinerHelmetLight", true,
                "Attach a soft headlamp light when Miner Helmet is equipped.");

            DevTelemetry = cfg.Bind("Dev", "Telemetry", true,
                "Write precision diagnostics to BepInEx/wardrobe_telemetry.log during development.");
        }
    }
}
