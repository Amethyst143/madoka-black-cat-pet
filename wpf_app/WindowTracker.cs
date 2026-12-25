using System;
using System.Collections.Generic;
using System.Diagnostics;
using System.Runtime.InteropServices;
using System.Text;

namespace MadokaBlackCat
{
    public sealed class WindowBounds
    {
        public IntPtr Hwnd;
        public int Left;
        public int Top;
        public int Right;
        public int Bottom;
        public string Title;

        public int Width { get { return Right - Left; } }
        public int Height { get { return Bottom - Top; } }
    }

    /// <summary>
    /// Windows 10/11 Z-order visible window detector (filters cloaked UWP windows, maximized windows, and own process).
    /// </summary>
    public static class WindowTracker
    {
        private const int DWMWA_EXTENDED_FRAME_BOUNDS = 9;
        private const int DWMWA_CLOAKED = 14;
        private const int GWL_EXSTYLE = -20;
        private const int WS_EX_TOOLWINDOW = 0x00000080;

        private static readonly HashSet<string> IgnoredClasses = new HashSet<string>(StringComparer.OrdinalIgnoreCase)
        {
            "Progman", "WorkerW", "Shell_TrayWnd", "Shell_SecondaryTrayWnd",
            "NotifyIconOverflowWindow", "TopLevelWindowForOverflowXamlIsland",
            "Windows.UI.Core.CoreWindow", "MultitaskingViewFrame",
            "ForegroundStaging", "ApplicationManager_DesktopShellWindow",
            "IslandWindow", "Shell_InputSwitchTopLevelWindow"
        };

        private static readonly int OwnPid = Process.GetCurrentProcess().Id;

        [StructLayout(LayoutKind.Sequential)]
        private struct RECT
        {
            public int Left, Top, Right, Bottom;
        }

        private delegate bool EnumWindowsProc(IntPtr hWnd, IntPtr lParam);

        [DllImport("user32.dll")] private static extern bool EnumWindows(EnumWindowsProc lpEnumFunc, IntPtr lParam);
        [DllImport("user32.dll")] private static extern bool IsWindow(IntPtr hWnd);
        [DllImport("user32.dll")] private static extern bool IsWindowVisible(IntPtr hWnd);
        [DllImport("user32.dll")] private static extern bool IsIconic(IntPtr hWnd);
        [DllImport("user32.dll")] private static extern bool IsZoomed(IntPtr hWnd);
        [DllImport("user32.dll")] private static extern bool GetWindowRect(IntPtr hWnd, out RECT lpRect);
        [DllImport("user32.dll")] private static extern int GetWindowLong(IntPtr hWnd, int nIndex);
        [DllImport("user32.dll")] private static extern uint GetWindowThreadProcessId(IntPtr hWnd, out int lpdwProcessId);
        [DllImport("user32.dll", CharSet = CharSet.Unicode)] private static extern int GetWindowTextLength(IntPtr hWnd);
        [DllImport("user32.dll", CharSet = CharSet.Unicode)] private static extern int GetWindowText(IntPtr hWnd, StringBuilder lpString, int nMaxCount);
        [DllImport("user32.dll", CharSet = CharSet.Unicode)] private static extern int GetClassName(IntPtr hWnd, StringBuilder lpClassName, int nMaxCount);
        [DllImport("dwmapi.dll")] private static extern int DwmGetWindowAttribute(IntPtr hwnd, int dwAttribute, out RECT pvAttribute, int cbAttribute);
        [DllImport("dwmapi.dll")] private static extern int DwmGetWindowAttribute(IntPtr hwnd, int dwAttribute, out int pvAttribute, int cbAttribute);

        public static WindowBounds GetWindowBounds(IntPtr hwnd)
        {
            if (hwnd == IntPtr.Zero) return null;
            if (!IsWindow(hwnd) || !IsWindowVisible(hwnd) || IsIconic(hwnd) || IsZoomed(hwnd))
                return null;

            int pid;
            GetWindowThreadProcessId(hwnd, out pid);
            if (pid == OwnPid) return null;

            int cloaked;
            if (DwmGetWindowAttribute(hwnd, DWMWA_CLOAKED, out cloaked, Marshal.SizeOf(typeof(int))) == 0 && cloaked != 0)
                return null;

            int exStyle = GetWindowLong(hwnd, GWL_EXSTYLE);
            if ((exStyle & WS_EX_TOOLWINDOW) != 0) return null;

            var clsBuf = new StringBuilder(256);
            GetClassName(hwnd, clsBuf, 256);
            if (IgnoredClasses.Contains(clsBuf.ToString())) return null;

            int len = GetWindowTextLength(hwnd);
            if (len <= 0) return null;
            var titleBuf = new StringBuilder(len + 1);
            GetWindowText(hwnd, titleBuf, len + 1);
            string title = titleBuf.ToString();
            if (string.IsNullOrWhiteSpace(title) || title == AppConfig.AppName) return null;

            RECT rect;
            if (DwmGetWindowAttribute(hwnd, DWMWA_EXTENDED_FRAME_BOUNDS, out rect, Marshal.SizeOf(typeof(RECT))) != 0)
            {
                if (!GetWindowRect(hwnd, out rect)) return null;
            }
            if ((rect.Right - rect.Left) < 200 || (rect.Bottom - rect.Top) < 120) return null;

            return new WindowBounds
            {
                Hwnd = hwnd,
                Left = rect.Left,
                Top = rect.Top,
                Right = rect.Right,
                Bottom = rect.Bottom,
                Title = title
            };
        }

        public static WindowBounds GetTopmostPerchTarget()
        {
            WindowBounds found = null;
            EnumWindows((h, lp) =>
            {
                var b = GetWindowBounds(h);
                if (b != null)
                {
                    found = b;
                    return false;
                }
                return true;
            }, IntPtr.Zero);
            return found;
        }

        public static WindowBounds FindPerchWindowBelow(int centerXPhys, int feetYPhys, int tolerancePx = 95)
        {
            WindowBounds found = null;
            EnumWindows((h, lp) =>
            {
                var b = GetWindowBounds(h);
                if (b != null &&
                    centerXPhys >= b.Left + 16 && centerXPhys <= b.Right - 16 &&
                    Math.Abs(b.Top - feetYPhys) <= tolerancePx)
                {
                    found = b;
                    return false;
                }
                return true;
            }, IntPtr.Zero);
            return found;
        }
    }
}
