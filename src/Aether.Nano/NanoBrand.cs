using System;
using System.Collections.Generic;
using System.IO;
using BepInEx;
using UnityEngine;

namespace Aether.Nano
{
    /// <summary>
    /// Unified semantic visual tokens for Aether's UI across two explicit density tiers:
    /// peripheral in-game HUD (light, translucent, breathable over biomes) and panels/modals
    /// (higher opacity for comfortable reading and editing). Zero per-frame allocations.
    /// </summary>
    public readonly struct NanoPaletteTokens
    {
        public readonly string Id;
        public readonly string NameEn;
        public readonly string NameEs;
        public readonly bool IsLight;
        public readonly bool IsNativeWood;

        // Tier 1 — Peripheral HUD (Lens, Pulse chips, Wayfinder minimap)
        public readonly Color HudBgTop;
        public readonly Color HudBgBottom;
        public readonly Color HudBorder;
        public readonly Color HudSpecular;
        public readonly Color HudSlotBg;
        public readonly Color HudSlotBorder;
        public readonly float HudRadius;

        // Tier 2 — Panels & Modals (F10, F7, Blueprint, Wayfinder, Canvas)
        public readonly Color PanelBgTop;
        public readonly Color PanelBgBottom;
        public readonly Color PanelBorder;
        public readonly Color PanelSpecular;
        public readonly Color PanelSlotBg;
        public readonly Color PanelSlotBorder;
        public readonly float PanelRadius;

        // Accents, Typography & Semantic Status
        public readonly Color Accent;
        public readonly Color AccentSoft;
        public readonly Color AccentDeep;
        public readonly Color OnAccent;
        public readonly Color TextPrimary;
        public readonly Color TextMuted;
        public readonly Color Ok;
        public readonly Color Warn;
        public readonly Color Bad;

        public NanoPaletteTokens(
            string id, string nameEn, string nameEs, bool isLight, bool isNativeWood,
            Color hudBgTop, Color hudBgBottom, Color hudBorder, Color hudSpecular,
            Color hudSlotBg, Color hudSlotBorder, float hudRadius,
            Color panelBgTop, Color panelBgBottom, Color panelBorder, Color panelSpecular,
            Color panelSlotBg, Color panelSlotBorder, float panelRadius,
            Color accent, Color accentSoft, Color accentDeep, Color onAccent,
            Color textPrimary, Color textMuted, Color ok, Color warn, Color bad)
        {
            Id = id;
            NameEn = nameEn;
            NameEs = nameEs;
            IsLight = isLight;
            IsNativeWood = isNativeWood;
            HudBgTop = hudBgTop;
            HudBgBottom = hudBgBottom;
            HudBorder = hudBorder;
            HudSpecular = hudSpecular;
            HudSlotBg = hudSlotBg;
            HudSlotBorder = hudSlotBorder;
            HudRadius = hudRadius;
            PanelBgTop = panelBgTop;
            PanelBgBottom = panelBgBottom;
            PanelBorder = panelBorder;
            PanelSpecular = panelSpecular;
            PanelSlotBg = panelSlotBg;
            PanelSlotBorder = panelSlotBorder;
            PanelRadius = panelRadius;
            Accent = accent;
            AccentSoft = accentSoft;
            AccentDeep = accentDeep;
            OnAccent = onAccent;
            TextPrimary = textPrimary;
            TextMuted = textMuted;
            Ok = ok;
            Warn = warn;
            Bad = bad;
        }
    }

    /// <summary>
    /// Aether's own look inside the game, the same as its website: ember on warm ink, paper text, Gloock for names,
    /// Schibsted Grotesk for text and JetBrains Mono for versions and keys, plus the open cube. The game's wood panels stay
    /// the game's; this is for what is Aether's (its badge, notices, headers). Fonts load on first use, so a mod that never
    /// asks for one pays nothing. Every font can be null (the file could not be written or read): styles then keep Unity's.
    /// </summary>
    public static class NanoBrand
    {
        // ---- Legacy / Core Brand Tokens (kept for full ABI compatibility) -------------------------------------------------
        public static readonly Color Ember = Hex(0xFF8A3D);      // accent: names, active states
        public static readonly Color EmberSoft = Hex(0xFFB985);  // warm hover / light accent
        public static readonly Color EmberDeep = Hex(0xC2500A);  // the brand colour on light ground, chip fills
        public static readonly Color Ink = Hex(0x120E0B, 0.96f); // card ground
        public static readonly Color InkElevated = Hex(0x1F1813);// top of warm ink vertical gradient
        public static readonly Color InkSoft = Hex(0x271F18);    // chips, hover
        public static readonly Color Line = Hex(0x4A3B2E);       // crisp hairlines (visible on warm ink)
        public static readonly Color Paper = Hex(0xF3EBDD);      // primary text on ink
        public static readonly Color PaperLight = Hex(0xFBFAF8); // brightest text / ground for paper chips
        public static readonly Color Mute = Hex(0xC9BCA6);       // readable secondary text
        public static readonly Color Ok = Hex(0x7AE0A4);
        public static readonly Color Warn = Hex(0xF0B84A);
        public static readonly Color Bad = Hex(0xF57A7A);

        // ---- Unified Multi-Tier Palettes (HUD vs Panel/Modal) -------------------------------------------------------------

        /// <summary>Default Aether Ink: Weathered Basalt &amp; Ochre (neutral mineral warmth, blends across all biomes).</summary>
        public static readonly NanoPaletteTokens PaletteInkBasalt = new NanoPaletteTokens(
            "Aether", "Aether Ink (Basalt)", "Tinta Aether (Basalto)", false, false,
            Hex(0x22211E, 0.78f), Hex(0x171614, 0.82f), Hex(0x756B5B, 0.50f), Hex(0xFAF6EC, 0.14f),
            Hex(0x12110F, 0.54f), Hex(0x5E5649, 0.42f), 10f,
            Hex(0x1F1E1B, 0.91f), Hex(0x141412, 0.93f), Hex(0x544E43, 0.85f), Hex(0xFAF6EC, 0.12f),
            Hex(0x11100E, 0.88f), Hex(0x443F36, 0.85f), 10f,
            Hex(0xDCA34A), Hex(0xF0CB85), Hex(0xA66E1E), Hex(0x140E05),
            Hex(0xF4F1EA), Hex(0xB8B2A4), Hex(0x78D498), Hex(0xE8BC4F), Hex(0xE67570));

        /// <summary>Aether Ink variant: Warm Slate &amp; Bronze (smoked slate with refined bronze-ember accent).</summary>
        public static readonly NanoPaletteTokens PaletteInkSlate = new NanoPaletteTokens(
            "AetherSlate", "Ink Slate", "Tinta Pizarra", false, false,
            Hex(0x231E1A, 0.78f), Hex(0x171411, 0.82f), Hex(0x6E5C49, 0.52f), Hex(0xFFF5E6, 0.14f),
            Hex(0x14110E, 0.58f), Hex(0x5C4C3D, 0.44f), 10f,
            Hex(0x211C18, 0.91f), Hex(0x15120F, 0.93f), Hex(0x57483A, 0.85f), Hex(0xFFF5E6, 0.12f),
            Hex(0x120F0C, 0.88f), Hex(0x473B2F, 0.85f), 10f,
            Hex(0xE8924A), Hex(0xF4BE8B), Hex(0xB5581A), Hex(0x140C06),
            Hex(0xF5EFE4), Hex(0xBFB3A1), Hex(0x7CD99E), Hex(0xEBB852), Hex(0xEB7874));

        /// <summary>Aether Ink variant: Smoked Walnut &amp; Amber (warm torchlit craftsmanship).</summary>
        public static readonly NanoPaletteTokens PaletteInkWalnut = new NanoPaletteTokens(
            "AetherWalnut", "Ink Walnut", "Tinta Nogal", false, false,
            Hex(0x282019, 0.78f), Hex(0x1B1510, 0.83f), Hex(0x7D6147, 0.54f), Hex(0xFFF2DC, 0.14f),
            Hex(0x16110C, 0.58f), Hex(0x664E38, 0.44f), 10f,
            Hex(0x251D17, 0.91f), Hex(0x18120E, 0.94f), Hex(0x614B37, 0.88f), Hex(0xFFF2DC, 0.12f),
            Hex(0x140F0B, 0.90f), Hex(0x4E3C2B, 0.85f), 10f,
            Hex(0xEE9842), Hex(0xF8C48A), Hex(0xB85A14), Hex(0x140B04),
            Hex(0xF7EFE2), Hex(0xC9B8A3), Hex(0x82DC9F), Hex(0xF0BE50), Hex(0xEE7B75));

        /// <summary>Vanilla+: crisp 9-slice Block Story WoodPanel &amp; InvSlot framing with native typography.</summary>
        public static readonly NanoPaletteTokens PaletteVanillaPlus = new NanoPaletteTokens(
            "NativeWood", "Vanilla+", "Vanilla+", false, true,
            Hex(0x704A2A, 0.88f), Hex(0x4E311B, 0.90f), Hex(0x3C2413, 0.95f), Hex(0xEBC691, 0.36f),
            Hex(0x26180D, 0.82f), Hex(0x5A3D22, 0.76f), 7f,
            Hex(0x6E4828, 0.96f), Hex(0x4D3019, 0.97f), Hex(0x2E1A0D, 0.98f), Hex(0xEECA96, 0.30f),
            Hex(0x24160C, 0.92f), Hex(0x54381E, 0.85f), 7f,
            Hex(0xE8B84B), Hex(0xF8D97E), Hex(0xB58220), Hex(0x1A1006),
            Hex(0xFFF8EB), Hex(0xDEC9AA), Hex(0x8EE04F), Hex(0xF5C445), Hex(0xF77972));

        /// <summary>Official Aether Paper light theme (matches aether.ultimaibrahim.dev &amp; Aether Installer).</summary>
        public static readonly NanoPaletteTokens PalettePaper = new NanoPaletteTokens(
            "AetherPaper", "Aether Paper", "Papel Aether", true, false,
            Hex(0xFBFAF8, 0.86f), Hex(0xF1EBE2, 0.89f), Hex(0xB6A896, 0.78f), Hex(0xFFFFFF, 0.72f),
            Hex(0xE8E0D4, 0.78f), Hex(0xBAAD9C, 0.72f), 10f,
            Hex(0xFBFAF8, 0.95f), Hex(0xF2EDE6, 0.96f), Hex(0xD6CCBE, 0.95f), Hex(0xFFFFFF, 0.80f),
            Hex(0xEAE3D8, 0.92f), Hex(0xC8BCB0, 0.90f), 10f,
            Hex(0xC2500A), Hex(0xA34106), Hex(0x943A04), Hex(0xFFFFFF),
            Hex(0x1A1410), Hex(0x6B6157), Hex(0x2E7D4F), Hex(0xB57F10), Hex(0xBE3C3C));

        /// <summary>Crystal Glass: ultra-translucent cool slate glass inspired by Block Story's crystals and ice.</summary>
        public static readonly NanoPaletteTokens PaletteCrystalGlass = new NanoPaletteTokens(
            "MinimalistGlass", "Crystal Glass", "Cristal", false, false,
            Hex(0x18222C, 0.72f), Hex(0x0E151D, 0.76f), Hex(0x80A8C2, 0.44f), Hex(0xDCF4FF, 0.22f),
            Hex(0x0C131A, 0.52f), Hex(0x7098B2, 0.38f), 11f,
            Hex(0x161F28, 0.89f), Hex(0x0D131A, 0.91f), Hex(0x62869E, 0.65f), Hex(0xDCF4FF, 0.16f),
            Hex(0x0B1118, 0.84f), Hex(0x4E6E82, 0.65f), 11f,
            Hex(0x5EC8E5), Hex(0x9FE0F2), Hex(0x2C8EAD), Hex(0x071820),
            Hex(0xEFF6FA), Hex(0xA5BCCB), Hex(0x73E0B0), Hex(0xF0C75E), Hex(0xF27C84));

        /// <summary>Dark Obsidian: deep amethyst-tinted stone.</summary>
        public static readonly NanoPaletteTokens PaletteObsidian = new NanoPaletteTokens(
            "DarkObsidian", "Obsidian", "Obsidiana", false, false,
            Hex(0x1A1524, 0.80f), Hex(0x100D18, 0.84f), Hex(0x5B4A78, 0.52f), Hex(0xDDD4F5, 0.14f),
            Hex(0x0D0A14, 0.60f), Hex(0x4B3D64, 0.46f), 10f,
            Hex(0x181322, 0.92f), Hex(0x0E0B16, 0.94f), Hex(0x47395E, 0.85f), Hex(0xDDD4F5, 0.12f),
            Hex(0x0C0912, 0.88f), Hex(0x3D3152, 0.82f), 10f,
            Hex(0x9E82C4), Hex(0xC4B0E0), Hex(0x6C5294), Hex(0x120B1C),
            Hex(0xEFEBF5), Hex(0xABA2BA), Hex(0x7CD9A8), Hex(0xECC05E), Hex(0xEC7884));

        /// <summary>Royal Gold: warm antique brass and gold.</summary>
        public static readonly NanoPaletteTokens PaletteRoyalGold = new NanoPaletteTokens(
            "RoyalGold", "Antique Gold", "Oro Antiguo", false, false,
            Hex(0x241B0E, 0.80f), Hex(0x151008, 0.84f), Hex(0x8A6A30, 0.56f), Hex(0xFFE8B0, 0.18f),
            Hex(0x120D06, 0.60f), Hex(0x705626, 0.48f), 10f,
            Hex(0x21180C, 0.92f), Hex(0x130E07, 0.94f), Hex(0x735726, 0.85f), Hex(0xFFE8B0, 0.14f),
            Hex(0x100C05, 0.90f), Hex(0x5C461E, 0.82f), 10f,
            Hex(0xD9A13B), Hex(0xF0CA78), Hex(0x9C6E1C), Hex(0x170F03),
            Hex(0xF7F0E0), Hex(0xC2B190), Hex(0x7ED99A), Hex(0xF0BE4A), Hex(0xEC7872));

        private static string _activeThemeId = "Aether";

        /// <summary>Suite-wide active theme id used when mods do not override it.</summary>
        public static string ActiveThemeId
        {
            get => _activeThemeId;
            set
            {
                string next = string.IsNullOrEmpty(value) ? "Aether" : value;
                _activeThemeId = next;
                NanoThemes.Default = next;
            }
        }

        /// <summary>Resolves a theme id into its unified two-tier palette tokens (zero allocations).</summary>
        public static NanoPaletteTokens ResolvePalette(string themeId = null)
        {
            string id = string.IsNullOrEmpty(themeId) ? _activeThemeId : themeId;
            switch (id)
            {
                case "AetherSlate": return PaletteInkSlate;
                case "AetherWalnut": return PaletteInkWalnut;
                case "NativeWood": return PaletteVanillaPlus;
                case "AetherPaper": return PalettePaper;
                case "MinimalistGlass":
                case "AncientStone": return PaletteCrystalGlass;
                case "DarkObsidian":
                case "ArcaneGlass": return PaletteObsidian;
                case "RoyalGold":
                case "DwarvenGold": return PaletteRoyalGold;
                case "CompactBar": return PaletteInkBasalt;
                case "Aether":
                default: return PaletteInkBasalt;
            }
        }

        /// <summary>Currently active suite-wide palette.</summary>
        public static NanoPaletteTokens ActivePalette => ResolvePalette(_activeThemeId);

        // ---- Fonts --------------------------------------------------------------------------------------------------------
        private static readonly Dictionary<string, Font> Fonts = new Dictionary<string, Font>();
        private static readonly HashSet<string> Failed = new HashSet<string>();

        /// <summary>Gloock: mod names, titles, the "aether" wordmark.</summary>
        public static Font Display => Load("Gloock-Regular.ttf");
        /// <summary>Schibsted Grotesk Regular: body text.</summary>
        public static Font Body => Load("SchibstedGrotesk-Regular.ttf");
        /// <summary>Schibsted Grotesk SemiBold: labels, buttons, chips.</summary>
        public static Font BodySemi => Load("SchibstedGrotesk-SemiBold.ttf");
        /// <summary>JetBrains Mono: versions, keys, paths.</summary>
        public static Font Mono => Load("JetBrainsMono-Regular.ttf");

        private static Font Load(string file)
        {
            if (Fonts.TryGetValue(file, out Font cached) && cached != null) return cached;
            if (Failed.Contains(file)) return null;
            try
            {
                // Unity reads a dynamic font from a file path, so the embedded font is written once to BepInEx's cache.
                string path = Extract(file, Path.Combine(Paths.CachePath, "aether-nano", "fonts"));
                var font = new Font(path) { name = Path.GetFileNameWithoutExtension(file) };
                font.hideFlags = HideFlags.DontUnloadUnusedAsset;
                Fonts[file] = font;
                return font;
            }
            catch (Exception ex)
            {
                Failed.Add(file);
                Nano.Log.LogWarning($"Brand font {file} not available, using Unity's: {ex.Message}");
                return null;
            }
        }

        private static string Extract(string file, string dir)
        {
            using Stream s = typeof(NanoBrand).Assembly.GetManifestResourceStream("Aether.Nano.Brand." + file)
                             ?? throw new FileNotFoundException("embedded " + file);
            string path = Path.Combine(dir, Nano.Version + "-" + file); // versioned: a newer Nano never reads an older file
            if (File.Exists(path) && new FileInfo(path).Length == s.Length) return path;
            Directory.CreateDirectory(dir);
            using (FileStream f = File.Create(path)) s.CopyTo(f);
            return path;
        }

        // ---- Cube and solid textures --------------------------------------------------------------------------------------
        private static Texture2D _cube;
        private static bool _cubeFailed;

        /// <summary>Aether's open cube (dark-theme drawing, 57×64), or null if it could not be read.</summary>
        public static Texture2D Cube
        {
            get
            {
                if (_cube != null || _cubeFailed) return _cube;
                try
                {
                    using Stream s = typeof(NanoBrand).Assembly.GetManifestResourceStream("Aether.Nano.Brand.aether-cube.png");
                    var bytes = new byte[s.Length];
                    int read = 0;
                    while (read < bytes.Length) read += s.Read(bytes, read, bytes.Length - read);
                    var tex = new Texture2D(2, 2, TextureFormat.RGBA32, false) { filterMode = FilterMode.Bilinear, hideFlags = HideFlags.DontUnloadUnusedAsset };
                    if (!tex.LoadImage(bytes)) throw new InvalidDataException("png");
                    _cube = tex;
                }
                catch (Exception ex) { _cubeFailed = true; Nano.Log.LogWarning("Aether cube not available: " + ex.Message); }
                return _cube;
            }
        }

        private static readonly Dictionary<Color, Texture2D> Solids = new Dictionary<Color, Texture2D>();

        /// <summary>A 1×1 texture of this colour, cached.</summary>
        public static Texture2D Solid(Color c)
        {
            if (Solids.TryGetValue(c, out Texture2D t) && t != null) return t;
            t = new Texture2D(1, 1) { hideFlags = HideFlags.DontUnloadUnusedAsset };
            t.SetPixel(0, 0, c);
            t.Apply();
            Solids[c] = t;
            return t;
        }

        // ---- Drawing helpers ----------------------------------------------------------------------------------------------

        /// <summary>A label style in a brand font (Unity's font when it is null).</summary>
        public static GUIStyle Style(Font font, int size, Color color, TextAnchor anchor = TextAnchor.MiddleLeft, bool wrap = false)
        {
            var s = new GUIStyle(GUI.skin.label) { font = font, fontSize = size, alignment = anchor, wordWrap = wrap, richText = true, clipping = TextClipping.Clip };
            s.padding = new RectOffset(0, 0, 0, 0);
            s.normal.textColor = s.hover.textColor = color;
            return s;
        }

        /// <summary>
        /// Aether's card: warm ink squircle with a specular inner bevel and hairline frame (no decorative side or top stripes).
        /// When <paramref name="ruleAlpha"/> exceeds 0.85 (e.g. hover), the hairline subtly warms toward ember.
        /// </summary>
        public static void DrawCard(Rect r, float ruleAlpha = 1f)
        {
            float hoverMix = Mathf.Clamp01((ruleAlpha - 0.7f) / 0.3f);
            Color border = Color.Lerp(Line, new Color(Ember.r, Ember.g, Ember.b, 0.72f), hoverMix * 0.65f);
            NanoSurface.DrawCardSurface(
                r,
                new Color(0.125f, 0.104f, 0.088f, 0.96f),
                new Color(0.075f, 0.062f, 0.052f, 0.97f),
                border,
                Ember,
                new Color(1f, 0.96f, 0.89f, 0.14f),
                9f,
                1f,
                0f,
                0f);
        }

        /// <summary>
        /// Draws a peripheral HUD surface (Tier 1: lighter, translucent over gameplay) using the given palette.
        /// For Vanilla+ (<c>IsNativeWood</c>), uses a crisp 9-slice <c>WoodPanel</c> from Block Story's UIAtlas
        /// with a subtle dark inner readability glaze and falls back to carved timber gradients if the atlas is unavailable.
        /// </summary>
        public static void DrawHudCard(Rect r, NanoPaletteTokens p, float opacity = 1f, float radiusOverride = -1f)
        {
            if (opacity <= 0.005f) return;
            float radius = radiusOverride >= 0f ? radiusOverride : p.HudRadius;

            if (p.IsNativeWood)
            {
                NanoSurface.DrawDropShadow(r, radius, opacity * 0.85f);
                Color woodTint = new Color(1.0f, 0.95f, 0.88f, Mathf.Clamp01(0.92f * opacity));
                if (NanoUi.DrawNineSliceSprite(r, "WoodPanel", woodTint, 0.55f))
                {
                    // Gentle dark warm glaze inside the carved frame so 3D icons and text stay crisp over bright wood grain
                    Rect inner = new Rect(r.x + 5f, r.y + 5f, Mathf.Max(0f, r.width - 10f), Mathf.Max(0f, r.height - 10f));
                    if (inner.width > 4f && inner.height > 4f)
                        NanoSurface.FillRounded(inner, new Color(0.07f, 0.04f, 0.02f, 0.34f * opacity), Mathf.Max(2f, radius - 3f));
                    return;
                }
            }

            NanoSurface.DrawCardSurface(
                r,
                p.HudBgTop,
                p.HudBgBottom,
                p.HudBorder,
                p.Accent,
                p.HudSpecular,
                radius,
                opacity,
                0f,
                0f);
        }

        /// <summary>
        /// Draws a recessed HUD slot (e.g. Lens tool capsule) matching the given palette.
        /// Uses a crisp 9-slice <c>InvSlot</c> in Vanilla+ mode and a debossed squircle otherwise.
        /// </summary>
        public static void DrawHudSlot(Rect r, NanoPaletteTokens p, float opacity = 1f, float radius = 8f)
        {
            if (opacity <= 0.005f) return;
            if (p.IsNativeWood)
            {
                Color slotTint = new Color(0.94f, 0.88f, 0.80f, Mathf.Clamp01(0.94f * opacity));
                if (NanoUi.DrawNineSliceSprite(r, "InvSlot", slotTint, 0.50f))
                    return;
            }
            NanoSurface.DrawDebossedSlot(r, p.HudSlotBg, p.HudSlotBorder, radius, opacity);
        }

        /// <summary>
        /// Draws a Panel/Modal surface (Tier 2: higher opacity for menus, editors, recipe viewers) using the given palette.
        /// </summary>
        public static void DrawPanelSurface(Rect r, NanoPaletteTokens p, float opacity = 1f, float radiusOverride = -1f)
        {
            if (opacity <= 0.005f) return;
            float radius = radiusOverride >= 0f ? radiusOverride : p.PanelRadius;

            if (p.IsNativeWood)
            {
                NanoSurface.DrawDropShadow(r, radius, opacity);
                Color woodTint = new Color(1.0f, 0.96f, 0.90f, Mathf.Clamp01(0.98f * opacity));
                if (NanoUi.DrawNineSliceSprite(r, "WoodPanel", woodTint, 0.72f))
                {
                    Rect inner = new Rect(r.x + 7f, r.y + 7f, Mathf.Max(0f, r.width - 14f), Mathf.Max(0f, r.height - 14f));
                    if (inner.width > 4f && inner.height > 4f)
                        NanoSurface.FillRounded(inner, new Color(0.06f, 0.035f, 0.018f, 0.42f * opacity), Mathf.Max(2f, radius - 3f));
                    return;
                }
            }

            NanoSurface.DrawCardSurface(
                r,
                p.PanelBgTop,
                p.PanelBgBottom,
                p.PanelBorder,
                p.Accent,
                p.PanelSpecular,
                radius,
                opacity,
                0f,
                0f);
        }

        /// <summary>The cube scaled to <paramref name="height"/>, its top-left at (x, y); returns its width.</summary>
        public static float DrawCube(float x, float y, float height)
        {
            Texture2D cube = Cube;
            if (cube == null) return 0f;
            float w = height * cube.width / cube.height;
            GUI.DrawTexture(new Rect(x, y, w, height), cube, ScaleMode.ScaleToFit, true);
            return w;
        }

        private static Color Hex(int rgb, float a = 1f) =>
            new Color(((rgb >> 16) & 0xFF) / 255f, ((rgb >> 8) & 0xFF) / 255f, (rgb & 0xFF) / 255f, a);
    }
}
