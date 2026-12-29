using System;
using System.Globalization;
using System.IO;
using System.Text;
using System.Text.RegularExpressions;
using Microsoft.Win32;

namespace MadokaBlackCat
{
    public sealed class AppConfig
    {
        public const string AppName = "MadokaBlackCat";
        private const string RunRegPath = @"Software\Microsoft\Windows\CurrentVersion\Run";

        public double Scale { get; set; }
        public bool ShowRibbon { get; set; }
        public bool ShowBubbles { get; set; }
        public bool SoundEnabled { get; set; }
        public bool ChaseCursor { get; set; }
        public bool PerchWindows { get; set; }
        public bool AlwaysOnTop { get; set; }
        public int Affection { get; set; }
        public int SelectedStage { get; set; }
        public int MaxUnlockedStage { get; set; }
        public double? LastX { get; set; }
        public string LastFortuneDate { get; set; }

        public AppConfig()
        {
            Scale = 1.0;
            ShowRibbon = false;
            ShowBubbles = true;
            SoundEnabled = true;
            ChaseCursor = false;
            PerchWindows = true;
            AlwaysOnTop = true;
            Affection = 0;
            SelectedStage = 0;
            MaxUnlockedStage = 0;
            LastX = null;
            LastFortuneDate = "";
        }

        public static int StageForAffection(int affection)
        {
            if (affection >= 300) return 3;
            if (affection >= 200) return 2;
            if (affection >= 100) return 1;
            return 0;
        }

        public static int NextThresholdFor(int maxStage)
        {
            if (maxStage <= 0) return 100;
            if (maxStage == 1) return 200;
            return 300;
        }

        private static string ConfigPath
        {
            get
            {
                string appData = Environment.GetFolderPath(Environment.SpecialFolder.ApplicationData);
                string dir = Path.Combine(appData, AppName);
                Directory.CreateDirectory(dir);
                return Path.Combine(dir, "config.json");
            }
        }

        public static AppConfig Load()
        {
            var cfg = new AppConfig();
            try
            {
                string path = ConfigPath;
                if (!File.Exists(path)) return cfg;
                string json = File.ReadAllText(path, Encoding.UTF8);

                cfg.Scale = ReadDouble(json, "scale", 1.0);
                if (cfg.Scale != 0.75 && cfg.Scale != 1.0 && cfg.Scale != 1.5 && cfg.Scale != 2.0)
                    cfg.Scale = 1.0;
                cfg.ShowRibbon = ReadBool(json, "show_ribbon", false);
                cfg.ShowBubbles = ReadBool(json, "show_bubbles", true);
                cfg.SoundEnabled = ReadBool(json, "sound_enabled", true);
                cfg.ChaseCursor = ReadBool(json, "chase_cursor", false);
                cfg.PerchWindows = ReadBool(json, "perch_windows", true);
                cfg.AlwaysOnTop = ReadBool(json, "always_on_top", true);
                cfg.Affection = ReadInt(json, "affection", 0);
                int byAff = StageForAffection(cfg.Affection);
                cfg.MaxUnlockedStage = Math.Max(byAff, Math.Max(0, Math.Min(3, ReadInt(json, "max_unlocked_stage", byAff))));
                cfg.SelectedStage = Math.Max(0, Math.Min(cfg.MaxUnlockedStage, ReadInt(json, "selected_stage", cfg.MaxUnlockedStage)));
                cfg.LastX = ReadNullableDouble(json, "last_x");
                cfg.LastFortuneDate = ReadString(json, "last_fortune_date", "");
            }
            catch { }
            return cfg;
        }

        public void Save()
        {
            try
            {
                var sb = new StringBuilder();
                sb.AppendLine("{");
                sb.AppendLine("  \"scale\": " + Scale.ToString("0.##", CultureInfo.InvariantCulture) + ",");
                sb.AppendLine("  \"show_ribbon\": " + (ShowRibbon ? "true" : "false") + ",");
                sb.AppendLine("  \"show_bubbles\": " + (ShowBubbles ? "true" : "false") + ",");
                sb.AppendLine("  \"sound_enabled\": " + (SoundEnabled ? "true" : "false") + ",");
                sb.AppendLine("  \"chase_cursor\": " + (ChaseCursor ? "true" : "false") + ",");
                sb.AppendLine("  \"perch_windows\": " + (PerchWindows ? "true" : "false") + ",");
                sb.AppendLine("  \"always_on_top\": " + (AlwaysOnTop ? "true" : "false") + ",");
                sb.AppendLine("  \"affection\": " + Affection.ToString(CultureInfo.InvariantCulture) + ",");
                sb.AppendLine("  \"selected_stage\": " + SelectedStage.ToString(CultureInfo.InvariantCulture) + ",");
                sb.AppendLine("  \"max_unlocked_stage\": " + MaxUnlockedStage.ToString(CultureInfo.InvariantCulture) + ",");
                sb.AppendLine("  \"last_x\": " + (LastX.HasValue ? LastX.Value.ToString("0", CultureInfo.InvariantCulture) : "null") + ",");
                sb.AppendLine("  \"last_fortune_date\": \"" + EscapeJson(LastFortuneDate ?? "") + "\"");
                sb.AppendLine("}");
                File.WriteAllText(ConfigPath, sb.ToString(), Encoding.UTF8);
            }
            catch { }
        }

        public static bool IsAutostartEnabled()
        {
            try
            {
                using (var key = Registry.CurrentUser.OpenSubKey(RunRegPath, false))
                {
                    return key != null && key.GetValue(AppName) != null;
                }
            }
            catch { return false; }
        }

        public static void SetAutostart(bool enabled)
        {
            try
            {
                using (var key = Registry.CurrentUser.OpenSubKey(RunRegPath, true))
                {
                    if (key == null) return;
                    if (enabled)
                    {
                        string exe = System.Reflection.Assembly.GetExecutingAssembly().Location;
                        key.SetValue(AppName, "\"" + exe + "\"", RegistryValueKind.String);
                    }
                    else
                    {
                        key.DeleteValue(AppName, false);
                    }
                }
            }
            catch { }
        }

        private static string EscapeJson(string s)
        {
            return s.Replace("\\", "\\\\").Replace("\"", "\\\"");
        }

        private static bool ReadBool(string json, string key, bool fallback)
        {
            var m = Regex.Match(json, "\"" + key + "\"\\s*:\\s*(true|false)", RegexOptions.IgnoreCase);
            return m.Success ? m.Groups[1].Value.Equals("true", StringComparison.OrdinalIgnoreCase) : fallback;
        }

        private static int ReadInt(string json, string key, int fallback)
        {
            var m = Regex.Match(json, "\"" + key + "\"\\s*:\\s*(-?\\d+)");
            int v;
            return m.Success && int.TryParse(m.Groups[1].Value, out v) ? v : fallback;
        }

        private static double ReadDouble(string json, string key, double fallback)
        {
            var m = Regex.Match(json, "\"" + key + "\"\\s*:\\s*(-?\\d+(?:\\.\\d+)?)");
            double v;
            return m.Success && double.TryParse(m.Groups[1].Value, NumberStyles.Float, CultureInfo.InvariantCulture, out v) ? v : fallback;
        }

        private static double? ReadNullableDouble(string json, string key)
        {
            var m = Regex.Match(json, "\"" + key + "\"\\s*:\\s*(-?\\d+(?:\\.\\d+)?)");
            double v;
            if (m.Success && double.TryParse(m.Groups[1].Value, NumberStyles.Float, CultureInfo.InvariantCulture, out v))
                return v;
            return null;
        }

        private static string ReadString(string json, string key, string fallback)
        {
            var m = Regex.Match(json, "\"" + key + "\"\\s*:\\s*\"([^\"]*)\"");
            return m.Success ? m.Groups[1].Value : fallback;
        }
    }
}
