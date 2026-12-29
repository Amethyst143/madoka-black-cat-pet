using System;
using System.Collections.Generic;
using System.IO;
using System.Reflection;
using System.Windows;
using System.Windows.Media;
using System.Windows.Media.Imaging;

namespace MadokaBlackCat
{
    public sealed class CatAnimator
    {
        private static readonly string[] Animations =
        {
            "idle", "walk", "chase", "sleep", "drag", "happy", "eat", "groom", "perch", "stretch"
        };

        private static readonly Dictionary<string, int> FrameDurationsMs = new Dictionary<string, int>
        {
            { "idle", 320 },
            { "walk", 165 },
            { "chase", 135 },
            { "sleep", 520 },
            { "drag", 140 },
            { "happy", 190 },
            { "eat", 210 },
            { "groom", 250 },
            { "perch", 320 },
            { "stretch", 215 }
        };

        private readonly Dictionary<string, BitmapSource[]> _frames = new Dictionary<string, BitmapSource[]>();
        private string _currentAnim = "idle";
        private int _frameIndex = 0;
        private int _elapsedMs = 0;

        public bool ShowRibbon { get; set; }
        public double Scale { get; set; }
        public int Stage { get; set; }

        public CatAnimator(double scale, bool showRibbon, int stage)
        {
            Scale = scale;
            ShowRibbon = showRibbon;
            Stage = Math.Max(0, Math.Min(3, stage));
            LoadAll();
        }

        public static BitmapImage LoadEmbeddedPng(string resourceName)
        {
            var asm = Assembly.GetExecutingAssembly();
            using (Stream s = asm.GetManifestResourceStream(resourceName))
            {
                if (s == null) throw new FileNotFoundException("Embedded asset missing: " + resourceName);
                var bmp = new BitmapImage();
                bmp.BeginInit();
                bmp.CacheOption = BitmapCacheOption.OnLoad;
                bmp.StreamSource = s;
                bmp.EndInit();
                bmp.Freeze();
                return bmp;
            }
        }

        private void LoadAll()
        {
            var asm = Assembly.GetExecutingAssembly();
            foreach (string variant in new[] { "cat", "cat_ribbon", "bigcat", "bigcat_ribbon", "tiger", "tiger_ribbon", "buffalo", "buffalo_ribbon" })
            {
                foreach (string anim in Animations)
                {
                    string resName = variant + "_" + anim + ".png";
                    if (asm.GetManifestResourceInfo(resName) == null)
                    {
                        string fallback = (anim == "chase") ? "walk" : "happy";
                        _frames[variant + "/" + anim] = _frames[variant + "/" + fallback];
                        continue;
                    }
                    BitmapImage sheet = LoadEmbeddedPng(resName);

                    // perch.png is wide liquid-cat frames (184x128 each); others are square frames (160x160)
                    int frameW = (anim == "perch") ? 184 : sheet.PixelHeight;
                    int frameH = sheet.PixelHeight;
                    int count = Math.Max(1, sheet.PixelWidth / frameW);

                    var list = new BitmapSource[count];
                    for (int i = 0; i < count; i++)
                    {
                        var cropped = new CroppedBitmap(sheet, new Int32Rect(i * frameW, 0, frameW, frameH));
                        cropped.Freeze();
                        list[i] = cropped;
                    }
                    _frames[variant + "/" + anim] = list;
                }
            }
        }

        private static string VariantPrefix(int stage, bool ribbon)
        {
            string basePrefix = (stage == 3) ? "buffalo" : ((stage == 2) ? "tiger" : (stage == 1 ? "bigcat" : "cat"));
            return ribbon ? (basePrefix + "_ribbon") : basePrefix;
        }

        public BitmapSource GetIdlePreview(int stage, bool ribbon)
        {
            string key = VariantPrefix(stage, ribbon) + "/idle";
            return _frames[key][0];
        }

        public double StageScaleFactor
        {
            get
            {
                if (Stage == 3) return 1.30;
                if (Stage == 2) return 1.22;
                if (Stage == 1) return 1.14;
                return 1.0;
            }
        }

        public void SetAnimation(string anim)
        {
            if (!FrameDurationsMs.ContainsKey(anim)) anim = "idle";
            if (_currentAnim != anim)
            {
                _currentAnim = anim;
                _frameIndex = 0;
                _elapsedMs = 0;
            }
        }

        public void Advance(int dtMs)
        {
            int dur = FrameDurationsMs[_currentAnim];
            if (Stage == 3) dur = (int)(dur * 1.75); // Unhurried slow buffalo cadence!
            _elapsedMs += dtMs;
            if (_elapsedMs >= dur)
            {
                int steps = _elapsedMs / dur;
                _elapsedMs %= dur;
                var arr = CurrentArray();
                _frameIndex = (_frameIndex + steps) % arr.Length;
            }
        }

        public BitmapSource CurrentFrame()
        {
            var arr = CurrentArray();
            return arr[_frameIndex % arr.Length];
        }

        public double DisplayWidth
        {
            get
            {
                double baseW = (_currentAnim == "perch") ? 172.0 : 140.0;
                return Math.Round(baseW * Scale * StageScaleFactor);
            }
        }

        public double DisplayHeight
        {
            get
            {
                double baseH = (_currentAnim == "perch") ? 120.0 : 140.0;
                return Math.Round(baseH * Scale * StageScaleFactor);
            }
        }

        private BitmapSource[] CurrentArray()
        {
            string key = VariantPrefix(Stage, ShowRibbon) + "/" + _currentAnim;
            return _frames[key];
        }
    }
}
