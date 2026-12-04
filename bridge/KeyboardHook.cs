using System;
using System.Runtime.InteropServices;
using System.Threading;

namespace WhaleGirl
{
    internal enum KeyAction { None, Left, Right, Space, Enter }

    internal struct KeyboardActivity
    {
        internal int Left;
        internal int Right;
        internal int Space;
        internal int Enter;
        internal int QuietLeft;
        internal int QuietRight;
        internal bool LeftHeld;
        internal bool RightHeld;
        internal int Count;
        internal bool Any { get { return Count != 0 || QuietLeft != 0 || QuietRight != 0; } }
    }

    internal sealed class KeyboardHook : IDisposable
    {
        private const int KeyCount = 256;
        private const int VkLShift = 0xA0, VkRShift = 0xA1;
        private const int VkLControl = 0xA2, VkRControl = 0xA3;
        private const int VkLMenu = 0xA4, VkRMenu = 0xA5;
        private const int VkLWin = 0x5B, VkRWin = 0x5C;
        private const int VkControl = 0x11, VkMenu = 0x12, VkShift = 0x10;

        // Only current key-down state is retained. No text or key sequence is stored.
        private readonly bool[] pressed = new bool[KeyCount];
        private readonly bool[] suppressed = new bool[KeyCount];
        private readonly byte[] feedbackKind = new byte[KeyCount]; // 1-3 normal; 4-6 restrained left, right, both
        private readonly NativeMethods.LowLevelKeyboardProc callback;
        private IntPtr hook;
        private int enabled = 1;
        private int left, right, space, enter, quietLeft, quietRight;
        private int leftHeld, rightHeld;
        private int count;
        private bool disposed;

        internal KeyboardHook() { callback = OnKeyboard; }
        internal bool Installed { get { return hook != IntPtr.Zero; } }
        internal bool Enabled
        {
            set
            {
                Interlocked.Exchange(ref enabled, value ? 1 : 0);
                if (!value) ResetState();
            }
        }

        internal bool Install(out int error)
        {
            error = 0;
            if (disposed) throw new ObjectDisposedException("KeyboardHook");
            if (Installed) return true;
            ResetState();
            hook = NativeMethods.SetWindowsHookEx(NativeMethods.WH_KEYBOARD_LL, callback,
                NativeMethods.GetModuleHandle(null), 0);
            if (hook != IntPtr.Zero) return true;
            error = Marshal.GetLastWin32Error();
            return false;
        }

        internal KeyboardActivity Consume()
        {
            KeyboardActivity activity = new KeyboardActivity();
            activity.Left = Interlocked.Exchange(ref left, 0);
            activity.Right = Interlocked.Exchange(ref right, 0);
            activity.Space = Interlocked.Exchange(ref space, 0);
            activity.Enter = Interlocked.Exchange(ref enter, 0);
            activity.QuietLeft = Interlocked.Exchange(ref quietLeft, 0);
            activity.QuietRight = Interlocked.Exchange(ref quietRight, 0);
            activity.LeftHeld = Thread.VolatileRead(ref leftHeld) != 0;
            activity.RightHeld = Thread.VolatileRead(ref rightHeld) != 0;
            activity.Count = Interlocked.Exchange(ref count, 0);
            return activity;
        }

        internal void ResetState()
        {
            lock (pressed)
            {
                Array.Clear(pressed, 0, pressed.Length);
                Array.Clear(suppressed, 0, suppressed.Length);
                Array.Clear(feedbackKind, 0, feedbackKind.Length);
                // Do not turn an auto-repeat from a key held across pause/reinstall into
                // a fresh press when feedback resumes. It becomes eligible after key-up.
                for (int key = 0; key < KeyCount; key++)
                    if (ClassifyVirtualKey(key) != KeyAction.None
                        && (NativeMethods.GetAsyncKeyState(key) & 0x8000) != 0)
                        suppressed[key] = true;
                Interlocked.Exchange(ref left, 0);
                Interlocked.Exchange(ref right, 0);
                Interlocked.Exchange(ref space, 0);
                Interlocked.Exchange(ref enter, 0);
                Interlocked.Exchange(ref quietLeft, 0);
                Interlocked.Exchange(ref quietRight, 0);
                Interlocked.Exchange(ref count, 0);
                Interlocked.Exchange(ref leftHeld, 0);
                Interlocked.Exchange(ref rightHeld, 0);
            }
        }

        // A low-level hook can miss a key-up if Windows removes a stalled hook.
        // Poll only the currently held keys; never infer or replay typing.
        internal void RecoverPressedKeys()
        {
            lock (pressed)
            {
                for (int key = 0; key < pressed.Length; key++)
                {
                    if (!pressed[key] && !suppressed[key]) continue;
                    bool down = (NativeMethods.GetAsyncKeyState(key) & 0x8000) != 0;
                    if (!down)
                    {
                        if (pressed[key]) Release(key);
                        suppressed[key] = false;
                    }
                }
            }
        }

        internal static KeyAction ClassifyVirtualKey(int virtualKey)
        {
            switch (virtualKey)
            {
                case 'Q': case 'W': case 'E': case 'R': case 'T':
                case 'A': case 'S': case 'D': case 'F': case 'G':
                case 'Z': case 'X': case 'C': case 'V': case 'B':
                case '1': case '2': case '3': case '4': case '5':
                case 0x09: case 0xC0: case 0xE2:
                    return KeyAction.Left;
                case 'Y': case 'U': case 'I': case 'O': case 'P':
                case 'H': case 'J': case 'K': case 'L': case 'N': case 'M':
                case '6': case '7': case '8': case '9': case '0':
                case 0x08:
                case 0x21: case 0x22: case 0x23: case 0x24:
                case 0x25: case 0x26: case 0x27: case 0x28:
                case 0x2D: case 0x2E:
                case 0x60: case 0x61: case 0x62: case 0x63: case 0x64:
                case 0x65: case 0x66: case 0x67: case 0x68: case 0x69:
                case 0x6A: case 0x6B: case 0x6C: case 0x6D: case 0x6E: case 0x6F:
                case 0xBA: case 0xBB: case 0xBC: case 0xBD: case 0xBE: case 0xBF:
                case 0xDB: case 0xDC: case 0xDD: case 0xDE:
                    return KeyAction.Right;
                case 0x20: return KeyAction.Space;
                case 0x0D: return KeyAction.Enter;
                default: return KeyAction.None;
            }
        }

        private static bool IsModifier(int key)
        {
            return key == VkLShift || key == VkRShift || key == VkLControl || key == VkRControl
                || key == VkLMenu || key == VkRMenu || key == VkLWin || key == VkRWin
                || key == VkControl || key == VkMenu || key == VkShift;
        }

        private bool IsDown(int leftKey, int rightKey, int genericKey)
        {
            return pressed[leftKey] || pressed[rightKey] || pressed[genericKey];
        }

        private bool IsAltGr()
        {
            return pressed[VkRMenu] && !pressed[VkLMenu] && pressed[VkLControl] && !pressed[VkRControl];
        }

        private bool HasQuietModifier()
        {
            bool control = IsDown(VkLControl, VkRControl, VkControl);
            bool alt = IsDown(VkLMenu, VkRMenu, VkMenu);
            bool win = pressed[VkLWin] || pressed[VkRWin];
            // AltGr is reported as RightAlt + synthetic LeftCtrl on Windows.
            if (IsAltGr()) { control = false; alt = false; }
            return control || alt || win;
        }

        private IntPtr OnKeyboard(int code, IntPtr wParam, IntPtr lParam)
        {
            try
            {
                int message = wParam.ToInt32();
                if (code >= 0 && Thread.VolatileRead(ref enabled) != 0)
                {
                    int key = Marshal.ReadInt32(lParam);
                    if (key >= 0 && key < KeyCount)
                    {
                        bool down = message == NativeMethods.WM_KEYDOWN || message == NativeMethods.WM_SYSKEYDOWN;
                        bool up = message == NativeMethods.WM_KEYUP || message == NativeMethods.WM_SYSKEYUP;
                        lock (pressed)
                        {
                            if (down) { if (!suppressed[key]) Press(key); }
                            else if (up) { suppressed[key] = false; Release(key); }
                        }
                    }
                }
            }
            catch (Exception) { /* Always pass the original key to the foreground application. */ }
            return NativeMethods.CallNextHookEx(hook, code, wParam, lParam);
        }

        private void Press(int key)
        {
            if (pressed[key]) return; // Ignore auto-repeat for counters, particles and sound.
            pressed[key] = true;
            if (IsModifier(key)) return;

            KeyAction action = ClassifyVirtualKey(key);
            bool ctrlAltHotkey = IsDown(VkLControl, VkRControl, VkControl)
                && IsDown(VkLMenu, VkRMenu, VkMenu) && !IsAltGr() && (key == 'W' || key == 'P');
            if (ctrlAltHotkey) return;

            bool quiet = HasQuietModifier();
            byte kind = 0;
            if (quiet)
            {
                if (action == KeyAction.Left) { kind = 4; Interlocked.Increment(ref quietLeft); }
                else if (action == KeyAction.Right) { kind = 5; Interlocked.Increment(ref quietRight); }
                else if (action == KeyAction.Space || action == KeyAction.Enter)
                {
                    kind = 6;
                    Interlocked.Increment(ref quietLeft);
                    Interlocked.Increment(ref quietRight);
                }
            }
            else
            {
                switch (action)
                {
                    case KeyAction.Left: kind = 1; Interlocked.Increment(ref left); Interlocked.Increment(ref count); break;
                    case KeyAction.Right: kind = 2; Interlocked.Increment(ref right); Interlocked.Increment(ref count); break;
                    case KeyAction.Space: kind = 3; Interlocked.Increment(ref space); Interlocked.Increment(ref count); break;
                    case KeyAction.Enter: kind = 3; Interlocked.Increment(ref enter); Interlocked.Increment(ref count); break;
                }
            }
            feedbackKind[key] = kind;
            RefreshHeld();
        }

        private void Release(int key)
        {
            if (!pressed[key]) return;
            pressed[key] = false;
            feedbackKind[key] = 0;
            RefreshHeld();
        }

        private void RefreshHeld()
        {
            bool leftDown = false, rightDown = false;
            for (int key = 0; key < pressed.Length; key++)
            {
                if (!pressed[key]) continue;
                byte kind = feedbackKind[key];
                if (kind == 1 || kind == 3 || kind == 4 || kind == 6) leftDown = true;
                if (kind == 2 || kind == 3 || kind == 5 || kind == 6) rightDown = true;
            }
            Interlocked.Exchange(ref leftHeld, leftDown ? 1 : 0);
            Interlocked.Exchange(ref rightHeld, rightDown ? 1 : 0);
        }

        public void Dispose()
        {
            if (disposed) return;
            disposed = true;
            Enabled = false;
            if (hook != IntPtr.Zero)
            {
                NativeMethods.UnhookWindowsHookEx(hook);
                hook = IntPtr.Zero;
            }
            ResetState();
            GC.KeepAlive(callback);
        }
    }
}
