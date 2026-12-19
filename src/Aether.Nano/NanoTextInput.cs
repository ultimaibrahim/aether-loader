using System;
using UnityEngine;

namespace Aether.Nano
{
    /// <summary>
    /// Unity 6000.5 Linux/Wayland-safe IMGUI text input.
    /// <para>
    /// Standard <c>GUI.TextField</c> drops focus and keystrokes in Unity 6000.5 on Linux when multiple
    /// <c>OnGUI</c> MonoBehaviours, NGUI (<c>UICamera</c>) and the New Input System coexist, and
    /// <c>Input.inputString</c> can return empty. <see cref="NanoTextInput"/> polls <c>Input.inputString</c>
    /// with a direct <c>KeyCode</c> fallback once per frame in <see cref="Tick"/> and captures non-ASCII
    /// characters (<c>ñ</c>, accents) via <c>Event.current.character</c> without ever duplicating input.
    /// </para>
    /// </summary>
    public static class NanoTextInput
    {
        private static string _focusedId;
        private static int _lastDrawnFrame = -1;
        private static int _clickedFrame = -1;
        private static float _backspaceRepeatTime;

        // Per-frame edit queue produced in Update() and consumed once by the focused field in OnGUI()
        private static int _pendingFrame = -1;
        private static string _pendingAppend = string.Empty;
        private static int _pendingBackspaces;
        private static bool _pendingClearAll;
        private static bool _pendingBlur;

        private static GUIStyle _defaultTextStyle;
        private static GUIStyle _defaultPlaceholderStyle;
        private static readonly GUIContent Measure = new GUIContent();

        public static string FocusedId => _focusedId;
        public static bool AnyFocused => !string.IsNullOrEmpty(_focusedId);
        public static bool IsFocused(string id) => !string.IsNullOrEmpty(id) && string.Equals(_focusedId, id, StringComparison.Ordinal);

        public static void Focus(string id)
        {
            if (string.IsNullOrEmpty(id)) { Blur(); return; }
            _focusedId = id;
            _lastDrawnFrame = Time.frameCount;
            _clickedFrame = Time.frameCount;
            ClearPending();
        }

        public static void Blur(string id = null)
        {
            if (id != null && !IsFocused(id)) return;
            _focusedId = null;
            ClearPending();
        }

        internal static void ClearAll()
        {
            _focusedId = null;
            _lastDrawnFrame = -1;
            _clickedFrame = -1;
            ClearPending();
        }

        private static void ClearPending()
        {
            _pendingFrame = -1;
            _pendingAppend = string.Empty;
            _pendingBackspaces = 0;
            _pendingClearAll = false;
            _pendingBlur = false;
        }

        /// <summary>Called once per frame by <see cref="Nano.Tick"/> in Update().</summary>
        internal static void Tick()
        {
            if (!AnyFocused) return;

            // Auto-blur if the window owning the focused field stopped drawing (e.g. closed)
            if (_lastDrawnFrame >= 0 && Time.frameCount - _lastDrawnFrame > 2)
            {
                Blur();
                return;
            }

            // Blur on left-click outside any NanoTextInput (checked one frame after click if no field claimed it)
            if (Input.GetKeyDown(KeyCode.Escape) || Input.GetKeyDown(KeyCode.Return) || Input.GetKeyDown(KeyCode.KeypadEnter))
            {
                _pendingFrame = Time.frameCount;
                _pendingBlur = true;
                return;
            }

            bool ctrl = Input.GetKey(KeyCode.LeftControl) || Input.GetKey(KeyCode.RightControl)
                        || Input.GetKey(KeyCode.LeftCommand) || Input.GetKey(KeyCode.RightCommand);

            string append = string.Empty;
            int backspaces = 0;
            bool clearAll = false;
            bool blur = false;

            if (ctrl && Input.GetKeyDown(KeyCode.V))
            {
                string clip = GUIUtility.systemCopyBuffer;
                if (!string.IsNullOrEmpty(clip))
                {
                    for (int i = 0; i < clip.Length; i++)
                        if (!char.IsControl(clip[i])) append += clip[i];
                }
            }
            else if (ctrl && Input.GetKeyDown(KeyCode.Backspace))
            {
                clearAll = true;
            }
            else
            {
                bool handledBs = false;
                bool typedFromInputString = false;
                string typed = Input.inputString;
                if (!string.IsNullOrEmpty(typed))
                {
                    for (int i = 0; i < typed.Length; i++)
                    {
                        char c = typed[i];
                        if (c == '\b') { handledBs = true; backspaces++; }
                        else if (c == '\n' || c == '\r') { blur = true; break; }
                        else if (!char.IsControl(c)) { append += c; typedFromInputString = true; }
                    }
                }

                if (!typedFromInputString && !ctrl && TryReadPrintableKeyDown(out char kcChar))
                    append += kcChar;

                if (Input.GetKeyDown(KeyCode.Backspace))
                {
                    _backspaceRepeatTime = Time.unscaledTime + 0.38f;
                    if (!handledBs) backspaces++;
                }
                else if (Input.GetKey(KeyCode.Backspace) && Time.unscaledTime >= _backspaceRepeatTime)
                {
                    _backspaceRepeatTime = Time.unscaledTime + 0.045f;
                    if (!handledBs) backspaces++;
                }
            }

            if (append.Length > 0 || backspaces > 0 || clearAll || blur)
            {
                _pendingFrame = Time.frameCount;
                _pendingAppend = append;
                _pendingBackspaces = backspaces;
                _pendingClearAll = clearAll;
                _pendingBlur = blur;
            }
        }

        /// <summary>
        /// Draws and updates a single-line text input field. Safe inside any <c>OnGUI</c>, <c>GUI.BeginGroup</c>
        /// or scroll view (uses <c>Event.current.mousePosition</c> for click hit-testing inside local GUI space).
        /// </summary>
        public static string Draw(
            string id,
            Rect rect,
            string value,
            int maxLength = 64,
            GUIStyle textStyle = null,
            string placeholder = null,
            GUIStyle placeholderStyle = null,
            bool drawChrome = false,
            Color? bgColor = null,
            Color? borderIdle = null,
            Color? borderFocused = null,
            float radius = 7f,
            float paddingLeft = 10f)
        {
            string current = value ?? string.Empty;
            bool focused = IsFocused(id);
            Event ev = Event.current;

            if (focused) _lastDrawnFrame = Time.frameCount;

            if (ev.type == EventType.MouseDown && ev.button == 0)
            {
                if (rect.Contains(ev.mousePosition))
                {
                    Focus(id);
                    focused = true;
                    ev.Use();
                }
                else if (focused && _clickedFrame != Time.frameCount)
                {
                    Blur(id);
                    focused = false;
                }
            }

            if (focused)
            {
                // Apply Update()-captured edits at most once per frame
                if (_pendingFrame == Time.frameCount)
                {
                    if (_pendingBlur)
                    {
                        Blur(id);
                        focused = false;
                    }
                    else
                    {
                        if (_pendingClearAll) current = string.Empty;
                        if (_pendingBackspaces > 0 && current.Length > 0)
                        {
                            int rm = Mathf.Min(_pendingBackspaces, current.Length);
                            current = current.Substring(0, current.Length - rm);
                        }
                        if (!string.IsNullOrEmpty(_pendingAppend))
                        {
                            int room = Mathf.Max(0, maxLength - current.Length);
                            if (room > 0)
                                current += _pendingAppend.Length <= room ? _pendingAppend : _pendingAppend.Substring(0, room);
                        }
                    }
                    ClearPending();
                }

                // Capture non-ASCII characters (accents, ñ) via IMGUI KeyDown without duplicating ASCII
                if (focused && ev.type == EventType.KeyDown)
                {
                    char c = ev.character;
                    if (c > 127 && !char.IsControl(c) && current.Length < maxLength)
                        current += c;
                    ev.Use();
                }
            }

            if (ev.type == EventType.Repaint)
            {
                EnsureStyles();
                NanoPaletteTokens pal = NanoBrand.ActivePalette;
                GUIStyle ts = textStyle ?? _defaultTextStyle;
                GUIStyle ps = placeholderStyle ?? _defaultPlaceholderStyle;
                Color activeTextCol = textStyle != null ? ts.normal.textColor : pal.TextPrimary;
                Color activePlaceholderCol = placeholderStyle != null ? ps.normal.textColor : pal.TextMuted;

                if (drawChrome)
                {
                    bool hover = rect.Contains(ev.mousePosition);
                    Color bg = bgColor ?? pal.PanelSlotBg;
                    Color bdIdle = borderIdle ?? pal.PanelSlotBorder;
                    Color bdFocus = borderFocused ?? pal.Accent;
                    Color bd = focused ? bdFocus : (hover ? new Color(bdFocus.r, bdFocus.g, bdFocus.b, 0.55f) : bdIdle);
                    NanoSurface.DrawDebossedSlot(rect, bg, bd, radius);
                    if (focused)
                        NanoSurface.StrokeRounded(rect, bdFocus, 1.25f, radius);
                }

                Rect clip = new Rect(rect.x + paddingLeft, rect.y, Mathf.Max(8f, rect.width - paddingLeft - 6f), rect.height);
                bool showCaret = focused && ((int)(Time.unscaledTime * 2.2f) % 2 == 0);

                if (string.IsNullOrEmpty(current))
                {
                    if (!focused && !string.IsNullOrEmpty(placeholder))
                    {
                        NanoSurface.DrawCrispLabel(clip, placeholder, ps, activePlaceholderCol, 0f);
                    }
                    else if (showCaret)
                    {
                        NanoSurface.FillRounded(new Rect(clip.x, rect.y + 5f, 1.8f, Mathf.Max(10f, rect.height - 10f)), pal.Accent, 1f);
                    }
                }
                else
                {
                    Measure.text = current;
                    float textW = ts.CalcSize(Measure).x;
                    float offsetX = textW > clip.width - 4f ? -(textW - (clip.width - 4f)) : 0f;
                    GUI.BeginClip(clip);
                    try
                    {
                        NanoSurface.DrawCrispLabel(new Rect(offsetX, 0f, Mathf.Max(clip.width, textW + 8f), clip.height),
                            current, ts, activeTextCol, 0f);
                        if (showCaret)
                        {
                            float caretX = Mathf.Clamp(offsetX + textW + 2f, 0f, clip.width - 2f);
                            NanoSurface.FillRounded(new Rect(caretX, 5f, 1.8f, Mathf.Max(10f, clip.height - 10f)), pal.Accent, 1f);
                        }
                    }
                    finally { GUI.EndClip(); }
                }
            }

            return current;
        }

        private static void EnsureStyles()
        {
            if (_defaultTextStyle != null) return;
            _defaultTextStyle = NanoBrand.Style(NanoBrand.Body, 13, NanoBrand.PaperLight, TextAnchor.MiddleLeft);
            _defaultPlaceholderStyle = NanoBrand.Style(NanoBrand.Body, 13, new Color(NanoBrand.Mute.r, NanoBrand.Mute.g, NanoBrand.Mute.b, 0.82f), TextAnchor.MiddleLeft);
        }

        private static bool TryReadPrintableKeyDown(out char ch)
        {
            bool shift = Input.GetKey(KeyCode.LeftShift) || Input.GetKey(KeyCode.RightShift);
            for (KeyCode k = KeyCode.A; k <= KeyCode.Z; k++)
            {
                if (Input.GetKeyDown(k))
                {
                    ch = (char)((shift ? 'A' : 'a') + (k - KeyCode.A));
                    return true;
                }
            }
            for (KeyCode k = KeyCode.Alpha0; k <= KeyCode.Alpha9; k++)
            {
                if (Input.GetKeyDown(k))
                {
                    ch = (char)('0' + (k - KeyCode.Alpha0));
                    return true;
                }
            }
            for (KeyCode k = KeyCode.Keypad0; k <= KeyCode.Keypad9; k++)
            {
                if (Input.GetKeyDown(k))
                {
                    ch = (char)('0' + (k - KeyCode.Keypad0));
                    return true;
                }
            }
            if (Input.GetKeyDown(KeyCode.Space)) { ch = ' '; return true; }
            if (Input.GetKeyDown(KeyCode.Minus) || Input.GetKeyDown(KeyCode.KeypadMinus)) { ch = shift ? '_' : '-'; return true; }
            if (Input.GetKeyDown(KeyCode.Period) || Input.GetKeyDown(KeyCode.KeypadPeriod)) { ch = '.'; return true; }
            if (Input.GetKeyDown(KeyCode.Slash) || Input.GetKeyDown(KeyCode.KeypadDivide)) { ch = '/'; return true; }
            if (Input.GetKeyDown(KeyCode.Comma)) { ch = ','; return true; }
            if (Input.GetKeyDown(KeyCode.Semicolon)) { ch = shift ? ':' : ';'; return true; }
            ch = '\0';
            return false;
        }
    }
}
