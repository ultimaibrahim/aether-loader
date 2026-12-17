using Aether.Nano;
using UnityEngine;
using NanoCore = Aether.Nano.Nano;

namespace Aether.Mods.Wardrobe
{
    /// <summary>
    /// Clean, end-user focused bilingual (EN/ES) settings page for Aether Wardrobe in F10,
    /// with a clearly separated Dev Telemetry section during development.
    /// </summary>
    internal sealed class WardrobeSettingsPage
    {
        private static readonly NanoSegmentOption<string>[] BaseOutfitOptsEn =
        {
            new NanoSegmentOption<string>("Ranger", "Ranger (Vanilla)"),
            new NanoSegmentOption<string>("Peasant", "Peasant (CC0)"),
            new NanoSegmentOption<string>("FullBody", "Base Body (CC0)")
        };

        private static readonly NanoSegmentOption<string>[] BaseOutfitOptsEs =
        {
            new NanoSegmentOption<string>("Ranger", "Ranger (Vanilla)"),
            new NanoSegmentOption<string>("Peasant", "Peasant (CC0)"),
            new NanoSegmentOption<string>("FullBody", "Base Limpio (CC0)")
        };

        private static readonly NanoSegmentOption<string>[] HairOptsEn =
        {
            new NanoSegmentOption<string>("Auto", "Auto"),
            new NanoSegmentOption<string>("None", "None"),
            new NanoSegmentOption<string>("Long", "Long"),
            new NanoSegmentOption<string>("Buns", "Buns"),
            new NanoSegmentOption<string>("Parted", "Parted"),
            new NanoSegmentOption<string>("Buzzed", "Buzzed")
        };

        private static readonly NanoSegmentOption<string>[] HairOptsEs =
        {
            new NanoSegmentOption<string>("Auto", "Auto"),
            new NanoSegmentOption<string>("None", "Ninguno"),
            new NanoSegmentOption<string>("Long", "Largo"),
            new NanoSegmentOption<string>("Buns", "Moños"),
            new NanoSegmentOption<string>("Parted", "Corto"),
            new NanoSegmentOption<string>("Buzzed", "Rapado")
        };

        private static readonly NanoSegmentOption<string>[] HairColOptsEn =
        {
            new NanoSegmentOption<string>("Natural", "Natural"),
            new NanoSegmentOption<string>("Black", "Black"),
            new NanoSegmentOption<string>("Brown", "Brown"),
            new NanoSegmentOption<string>("Blonde", "Blonde"),
            new NanoSegmentOption<string>("Ginger", "Ginger"),
            new NanoSegmentOption<string>("Silver", "Silver"),
            new NanoSegmentOption<string>("Blue", "Blue"),
            new NanoSegmentOption<string>("Crimson", "Red")
        };

        private static readonly NanoSegmentOption<string>[] HairColOptsEs =
        {
            new NanoSegmentOption<string>("Natural", "Natural"),
            new NanoSegmentOption<string>("Black", "Negro"),
            new NanoSegmentOption<string>("Brown", "Castaño"),
            new NanoSegmentOption<string>("Blonde", "Rubio"),
            new NanoSegmentOption<string>("Ginger", "Cobrizo"),
            new NanoSegmentOption<string>("Silver", "Plata"),
            new NanoSegmentOption<string>("Blue", "Azul"),
            new NanoSegmentOption<string>("Crimson", "Rojo")
        };

        private static readonly NanoSegmentOption<string>[] BackOptsEn =
        {
            new NanoSegmentOption<string>("Auto", "Auto"),
            new NanoSegmentOption<string>("None", "None"),
            new NanoSegmentOption<string>("AngelWings", "Angel Wings"),
            new NanoSegmentOption<string>("JetPack", "JetPack"),
            new NanoSegmentOption<string>("KnightCape", "Cape 3D"),
            new NanoSegmentOption<string>("BronzeShield", "Shield"),
            new NanoSegmentOption<string>("MagicShield", "Magic Sh.")
        };

        private static readonly NanoSegmentOption<string>[] BackOptsEs =
        {
            new NanoSegmentOption<string>("Auto", "Auto"),
            new NanoSegmentOption<string>("None", "Ninguno"),
            new NanoSegmentOption<string>("AngelWings", "Alas Ángel"),
            new NanoSegmentOption<string>("JetPack", "JetPack"),
            new NanoSegmentOption<string>("KnightCape", "Capa 3D"),
            new NanoSegmentOption<string>("BronzeShield", "Escudo"),
            new NanoSegmentOption<string>("MagicShield", "Esc. Mágico")
        };

        private static readonly NanoSegmentOption<string>[] Armor3dOptsEn =
        {
            new NanoSegmentOption<string>("Auto", "Auto (Inv)"),
            new NanoSegmentOption<string>("None", "None"),
            new NanoSegmentOption<string>("Goblin", "Goblin"),
            new NanoSegmentOption<string>("Warrior", "Warrior"),
            new NanoSegmentOption<string>("Amber", "Amber"),
            new NanoSegmentOption<string>("Dragon", "Dragon")
        };

        private static readonly NanoSegmentOption<string>[] Armor3dOptsEs =
        {
            new NanoSegmentOption<string>("Auto", "Auto (Inv)"),
            new NanoSegmentOption<string>("None", "Ninguna"),
            new NanoSegmentOption<string>("Goblin", "Goblin"),
            new NanoSegmentOption<string>("Warrior", "Guerrero"),
            new NanoSegmentOption<string>("Amber", "Ámbar"),
            new NanoSegmentOption<string>("Dragon", "Dragón")
        };

        private static readonly NanoSegmentOption<string>[] NeckOptsEn =
        {
            new NanoSegmentOption<string>("Auto", "Auto"),
            new NanoSegmentOption<string>("None", "None"),
            new NanoSegmentOption<string>("Life", "Life Neck."),
            new NanoSegmentOption<string>("Spirit", "Spirit Neck.")
        };

        private static readonly NanoSegmentOption<string>[] NeckOptsEs =
        {
            new NanoSegmentOption<string>("Auto", "Auto"),
            new NanoSegmentOption<string>("None", "Ninguno"),
            new NanoSegmentOption<string>("Life", "Collar Vida"),
            new NanoSegmentOption<string>("Spirit", "Collar Esp.")
        };

        private static readonly NanoSegmentOption<string>[] RingOptsEn =
        {
            new NanoSegmentOption<string>("Auto", "Auto"),
            new NanoSegmentOption<string>("None", "None"),
            new NanoSegmentOption<string>("Basic", "Ring"),
            new NanoSegmentOption<string>("Air", "Air"),
            new NanoSegmentOption<string>("Mistic", "Mistic"),
            new NanoSegmentOption<string>("Dragon", "Dragon")
        };

        private static readonly NanoSegmentOption<string>[] RingOptsEs =
        {
            new NanoSegmentOption<string>("Auto", "Auto"),
            new NanoSegmentOption<string>("None", "Ninguno"),
            new NanoSegmentOption<string>("Basic", "Anillo"),
            new NanoSegmentOption<string>("Air", "Aire"),
            new NanoSegmentOption<string>("Mistic", "Místico"),
            new NanoSegmentOption<string>("Dragon", "Dragón")
        };

        private static readonly NanoSegmentOption<string>[] HeadOptsEn =
        {
            new NanoSegmentOption<string>("Auto", "Auto"),
            new NanoSegmentOption<string>("None", "None"),
            new NanoSegmentOption<string>("VikingHelmet", "Viking"),
            new NanoSegmentOption<string>("MageHat", "Mage Hat")
        };

        private static readonly NanoSegmentOption<string>[] HeadOptsEs =
        {
            new NanoSegmentOption<string>("Auto", "Auto"),
            new NanoSegmentOption<string>("None", "Ninguno"),
            new NanoSegmentOption<string>("VikingHelmet", "Vikingo"),
            new NanoSegmentOption<string>("MageHat", "Sombrero Mago")
        };

        private readonly EquipmentTracker _tracker;
        private readonly PlayerRigBinder _rig;
        private readonly KinesisBridgeClient _bridge;

        private static GUIStyle _statusTitleStyle;
        private static GUIStyle _statusBodyStyle;

        public WardrobeSettingsPage(EquipmentTracker tracker, PlayerRigBinder rig, KinesisBridgeClient bridge)
        {
            _tracker = tracker;
            _rig = rig;
            _bridge = bridge;
        }

        public float ContentHeight => 845f;

        public void Draw(Rect area, float sy)
        {
            bool es = NanoCore.IsSpanish();
            float pad = 12f;
            float w = Mathf.Max(280f, area.width - pad * 2f);
            float halfW = (w - 8f) * 0.5f;
            var col = new Rect(pad, sy, w, area.height);

            // Live status card
            sy = DrawStatusCard(pad, sy, w, es);
            sy += 12f;

            // Master toggles
            WardrobeConfig.Enabled.Value = NanoSurface.DrawToggleRow(
                new Rect(pad, sy, halfW, 32f),
                es ? "Activar Aether Wardrobe" : "Enable Aether Wardrobe",
                WardrobeConfig.Enabled.Value);
            WardrobeConfig.AutoSyncEquipment.Value = NanoSurface.DrawToggleRow(
                new Rect(pad + halfW + 8f, sy, halfW, 32f),
                es ? "Sincronizar equipo" : "Sync Equipped Gear",
                WardrobeConfig.AutoSyncEquipment.Value);
            sy += 42f;

            // Section 1: Character Lighting (Voxel-GI)
            sy = NanoSurface.DrawSectionHeader(col, sy,
                es ? "Iluminación del personaje (Voxel-GI)" : "Character Lighting (Voxel-GI)",
                es ? "Responsiva" : "Responsive");

            WardrobeConfig.VoxelGiEnabled.Value = NanoSurface.DrawToggleRow(
                new Rect(pad, sy, halfW, 32f),
                es ? "Mejorar iluminación skin" : "Voxel-GI Skin Lighting",
                WardrobeConfig.VoxelGiEnabled.Value);
            WardrobeConfig.MinerHelmetLight.Value = NanoSurface.DrawToggleRow(
                new Rect(pad + halfW + 8f, sy, halfW, 32f),
                es ? "Luz Casco Minero" : "Miner Helmet Light",
                WardrobeConfig.MinerHelmetLight.Value);
            sy += 36f;

            float giFill = NanoSurface.DrawSlider(
                new Rect(pad, sy, w, 24f),
                es ? "Claridad GI (día / cuevas / antorchas)" : "GI Clarity (day / caves / torches)",
                WardrobeConfig.VoxelGiFill.Value, 0.0f, 0.85f,
                $"{Mathf.RoundToInt(WardrobeConfig.VoxelGiFill.Value * 100f)}%", 0.02f);
            if (Mathf.Abs(giFill - WardrobeConfig.VoxelGiFill.Value) > 0.005f)
                WardrobeConfig.VoxelGiFill.Value = giFill;
            sy += 34f;

            // Section 2: Base Outfit & Hair
            sy = NanoSurface.DrawSectionHeader(col, sy,
                es ? "Apariencia base y peinado" : "Base Outfit & Hair",
                WardrobeConfig.BaseOutfitMode.Value);

            if (NanoSurface.DrawSegmented(new Rect(pad, sy, w, 28f),
                    es ? BaseOutfitOptsEs : BaseOutfitOptsEn, WardrobeConfig.BaseOutfitMode.Value, out string nextBase))
                WardrobeConfig.BaseOutfitMode.Value = nextBase;
            sy += 34f;

            WardrobeConfig.HideHood.Value = NanoSurface.DrawToggleRow(
                new Rect(pad, sy, halfW, 32f),
                es ? "Ocultar capucha" : "Hide Hood",
                WardrobeConfig.HideHood.Value);
            WardrobeConfig.HidePauldrons.Value = NanoSurface.DrawToggleRow(
                new Rect(pad + halfW + 8f, sy, halfW, 32f),
                es ? "Ocultar hombreras" : "Hide Pauldrons",
                WardrobeConfig.HidePauldrons.Value);
            sy += 36f;

            WardrobeConfig.HideBelts.Value = NanoSurface.DrawToggleRow(
                new Rect(pad, sy, halfW, 32f),
                es ? "Ocultar cinturones" : "Hide Belts",
                WardrobeConfig.HideBelts.Value);
            WardrobeConfig.HideBracers.Value = NanoSurface.DrawToggleRow(
                new Rect(pad + halfW + 8f, sy, halfW, 32f),
                es ? "Ocultar brazaletes" : "Hide Bracers",
                WardrobeConfig.HideBracers.Value);
            sy += 38f;

            if (NanoSurface.DrawSegmented(new Rect(pad, sy, w, 28f),
                    es ? HairOptsEs : HairOptsEn, WardrobeConfig.HairStyle.Value, out string nextHair))
                WardrobeConfig.HairStyle.Value = nextHair;
            sy += 34f;

            if (NanoSurface.DrawSegmented(new Rect(pad, sy, w, 28f),
                    es ? HairColOptsEs : HairColOptsEn, WardrobeConfig.HairColorPreset.Value, out string nextHCol))
                WardrobeConfig.HairColorPreset.Value = nextHCol;
            sy += 34f;

            WardrobeConfig.BeardEnabled.Value = NanoSurface.DrawToggleRow(
                new Rect(pad, sy, halfW, 32f),
                es ? "Barba 3D (Quaternius)" : "3D Beard (Quaternius)",
                WardrobeConfig.BeardEnabled.Value);
            sy += 40f;

            // Section 3: 3D Armors & Jewelry
            sy = NanoSurface.DrawSectionHeader(col, sy,
                es ? "Armaduras 3D nativas y joyería" : "Native 3D Armors & Jewelry",
                es ? "InvEquipment" : "InvEquipment");

            WardrobeConfig.Show3dArmor.Value = NanoSurface.DrawToggleRow(
                new Rect(pad, sy, halfW, 32f),
                es ? "Mostrar armadura y joyería 3D" : "Show 3D Armor & Jewelry",
                WardrobeConfig.Show3dArmor.Value);
            sy += 36f;

            if (NanoSurface.DrawSegmented(new Rect(pad, sy, w, 28f),
                    es ? Armor3dOptsEs : Armor3dOptsEn, WardrobeConfig.ArmorSet3dOverride.Value, out string nextArm3d))
                WardrobeConfig.ArmorSet3dOverride.Value = nextArm3d;
            sy += 34f;

            if (NanoSurface.DrawSegmented(new Rect(pad, sy, w, 28f),
                    es ? NeckOptsEs : NeckOptsEn, WardrobeConfig.NecklaceOverride.Value, out string nextNeck))
                WardrobeConfig.NecklaceOverride.Value = nextNeck;
            sy += 34f;

            if (NanoSurface.DrawSegmented(new Rect(pad, sy, w, 28f),
                    es ? RingOptsEs : RingOptsEn, WardrobeConfig.RingOverride.Value, out string nextRing))
                WardrobeConfig.RingOverride.Value = nextRing;
            sy += 38f;

            // Section 4: Real 3D Back Gear (Block Story Assets)
            sy = NanoSurface.DrawSectionHeader(col, sy,
                es ? "Equipo 3D real (espalda)" : "Real 3D Back Gear",
                es ? "Assets del juego" : "Game Assets");

            if (NanoSurface.DrawSegmented(new Rect(pad, sy, w, 28f),
                    es ? BackOptsEs : BackOptsEn, WardrobeConfig.BackGearOverride.Value, out string nextBack))
                WardrobeConfig.BackGearOverride.Value = nextBack;
            sy += 40f;

            // Section 4: Dev / QA Telemetry (clearly separated, removed before release)
            sy = NanoSurface.DrawSectionHeader(col, sy,
                es ? "Dev / Telemetría (solo desarrollo)" : "Dev / Telemetry (Dev Only)",
                "wardrobe_telemetry.log");

            WardrobeConfig.DevTelemetry.Value = NanoSurface.DrawToggleRow(
                new Rect(pad, sy, halfW, 32f),
                es ? "Telemetría precisa" : "Precision Telemetry",
                WardrobeConfig.DevTelemetry.Value);

            if (NanoSurface.DrawActionButton(
                new Rect(pad + halfW + 8f, sy, halfW, 32f),
                es ? "Volcar estado ahora" : "Dump State Now"))
            {
                WardrobeTelemetry.DumpRig(_rig, _bridge != null && _bridge.IsAvailable);
                WardrobeTelemetry.DumpEquipment(_tracker.Current);
            }
        }

        private float DrawStatusCard(float x, float y, float w, bool es)
        {
            float cardH = 66f;
            var card = new Rect(x, y, w, cardH);
            NanoBrand.DrawCard(card);

            if (_statusTitleStyle == null)
            {
                _statusTitleStyle = new GUIStyle(GUI.skin.label)
                {
                    fontSize = 12,
                    fontStyle = FontStyle.Bold,
                    alignment = TextAnchor.MiddleLeft
                };
                _statusTitleStyle.normal.textColor = NanoBrand.Paper;
            }
            if (_statusBodyStyle == null)
            {
                _statusBodyStyle = new GUIStyle(GUI.skin.label)
                {
                    fontSize = 11,
                    alignment = TextAnchor.MiddleLeft,
                    wordWrap = true
                };
                _statusBodyStyle.normal.textColor = NanoBrand.Mute;
            }

            string bridgeTag = (_bridge != null && _bridge.IsAvailable) ? "KinesisBridge" : "Fallback";
            string rigState = _rig.IsBound
                ? $"{(_rig.IsFemale ? "GirlPlayer" : "ManPlayer")} · Head={(_rig.Head != null ? "OK" : "NULL")} · {bridgeTag}"
                : (es ? "Esperando 3.ª persona (F5)..." : "Waiting for 3rd-person (F5)...");

            var lo = _tracker.Current;
            string hat = string.IsNullOrEmpty(lo.HatName) ? "—" : lo.HatName;
            string shirt = string.IsNullOrEmpty(lo.ShirtName) ? "—" : lo.ShirtName;
            string pants = string.IsNullOrEmpty(lo.PantsName) ? "—" : lo.PantsName;
            string boots = string.IsNullOrEmpty(lo.BootsName) ? "—" : lo.BootsName;

            GUI.Label(new Rect(x + 12f, y + 6f, w - 24f, 20f),
                (es ? "Rig: " : "Rig: ") + rigState, _statusTitleStyle);

            GUI.Label(new Rect(x + 12f, y + 26f, w - 24f, 34f),
                es ? $"Equipo: Casco [{hat}] · Peto [{shirt}] · Pantalón [{pants}] · Botas [{boots}]"
                   : $"Equipped: Hat [{hat}] · Shirt [{shirt}] · Pants [{pants}] · Boots [{boots}]",
                _statusBodyStyle);

            return y + cardH;
        }
    }
}
