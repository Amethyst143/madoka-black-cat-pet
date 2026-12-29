using System;
using System.IO;
using System.Media;
using System.Threading.Tasks;

namespace MadokaBlackCat
{
    /// <summary>
    /// Route A procedural 3-formant kitten voice synthesizer (0 KB audio assets!).
    /// Tuned specifically to a sweet, adorable young kitten ("萌萌幼猫") vocal pitch.
    /// </summary>
    public sealed class KittenVoice
    {
        private const int SampleRate = 22050;
        private const double KittenBasePitch = 1.20; // Cute higher young-kitten register
        private readonly Random _rng = new Random();
        private readonly object _playLock = new object();
        private SoundPlayer _player;

        public bool Enabled { get; set; }
        public int Stage { get; set; }

        public KittenVoice()
        {
            Enabled = true;
            Stage = 0;
        }

        private sealed class Biquad
        {
            private double _x1, _x2, _y1, _y2;
            private double _b0 = 1.0, _b1, _b2, _a1, _a2;

            public void SetBandpass(double freq, double q)
            {
                freq = Math.Max(40.0, Math.Min(SampleRate * 0.45, freq));
                double w0 = 2.0 * Math.PI * freq / SampleRate;
                double alpha = Math.Sin(w0) / (2.0 * Math.Max(0.3, q));
                double cw = Math.Cos(w0);
                double a0 = 1.0 + alpha;
                _b0 = alpha / a0;
                _b1 = 0.0;
                _b2 = -alpha / a0;
                _a1 = (-2.0 * cw) / a0;
                _a2 = (1.0 - alpha) / a0;
            }

            public void SetLowpass(double freq, double q = 0.707)
            {
                freq = Math.Max(40.0, Math.Min(SampleRate * 0.45, freq));
                double w0 = 2.0 * Math.PI * freq / SampleRate;
                double alpha = Math.Sin(w0) / (2.0 * Math.Max(0.3, q));
                double cw = Math.Cos(w0);
                double a0 = 1.0 + alpha;
                _b0 = ((1.0 - cw) * 0.5) / a0;
                _b1 = (1.0 - cw) / a0;
                _b2 = ((1.0 - cw) * 0.5) / a0;
                _a1 = (-2.0 * cw) / a0;
                _a2 = (1.0 - alpha) / a0;
            }

            public double Process(double x)
            {
                double y = _b0 * x + _b1 * _x1 + _b2 * _x2 - _a1 * _y1 - _a2 * _y2;
                _x2 = _x1;
                _x1 = x;
                _y2 = _y1;
                _y1 = y;
                return y;
            }
        }

        private double StageBasePitch()
        {
            if (Stage == 2) return 0.68; // Adorable fierce black tiger-cub register
            if (Stage == 1) return 0.94; // Gentle grown-up big black cat register
            return KittenBasePitch;      // 1.20 sweet young kitten register
        }

        private double StageFormantScale()
        {
            if (Stage == 2) return 0.76;
            if (Stage == 1) return 0.90;
            return 1.0;
        }

        private double JitterPitch()
        {
            // Subtle +/- 4.5% organic pitch variation so every meow/roar feels alive
            return StageBasePitch() * (0.955 + _rng.NextDouble() * 0.09);
        }

        public void PlayPet()
        {
            if (!Enabled) return;
            double p = JitterPitch();
            double fs = StageFormantScale();
            int st = Stage;
            PlayAsync(() =>
            {
                if (st == 3)
                    return SynthMoo(1.15, 0.96 + _rng.NextDouble() * 0.08);
                if (st == 2)
                    return SynthMeow(0.52, 460 * p, 720 * p, 420 * p, 0.34, trillHz: 26.0, trillDepth: 22.0, formantScale: fs);
                return SynthMeow(0.46, 540 * p, 830 * p, 565 * p, 0.36, formantScale: fs);
            });
        }

        public void PlayPurr()
        {
            if (!Enabled) return;
            int st = Stage;
            PlayAsync(() =>
            {
                if (st == 3) return SynthMoo(1.35, 0.88);
                return SynthPurr(1.15, st);
            });
        }

        public void PlayEat()
        {
            if (!Enabled) return;
            double p = JitterPitch();
            double fs = StageFormantScale();
            int st = Stage;
            PlayAsync(() =>
            {
                if (st == 3)
                {
                    return Concat(
                        SynthMoo(0.75, 0.92),
                        Silence(0.14),
                        SynthGrassChew(0.16, 19),
                        Silence(0.18),
                        SynthGrassChew(0.16, 37)
                    );
                }
                return Concat(
                    SynthMeow(0.24, 620 * p, 900 * p, 720 * p, 0.45, formantScale: fs),
                    Silence(0.05),
                    SynthCrunch(0.075, 19),
                    Silence(0.065),
                    SynthCrunch(0.075, 31),
                    Silence(0.065),
                    SynthCrunch(0.075, 47)
                );
            });
        }

        public void PlayTrill()
        {
            if (!Enabled) return;
            double p = JitterPitch();
            double fs = StageFormantScale();
            int st = Stage;
            PlayAsync(() =>
            {
                if (st == 3) return SynthMoo(1.05, 1.04);
                return SynthMeow(0.44, 550 * p, 950 * p, 840 * p, 0.58, trillHz: 30.0, trillDepth: 28.0, formantScale: fs);
            });
        }

        public void PlaySleepy()
        {
            if (!Enabled) return;
            double p = JitterPitch() * 0.94;
            double fs = StageFormantScale();
            int st = Stage;
            PlayAsync(() =>
            {
                if (st == 3) return SynthMoo(1.30, 0.84);
                return SynthMeow(0.58, 480 * p, 590 * p, 395 * p, 0.28,
                    f1: new[] { 460.0, 860.0, 500.0 },
                    f2: new[] { 2150.0, 1580.0, 1080.0 },
                    formantScale: fs);
            });
        }

        public void PlayPlayful()
        {
            if (!Enabled) return;
            double p = JitterPitch();
            double fs = StageFormantScale();
            int st = Stage;
            PlayAsync(() =>
            {
                if (st == 3)
                    return SynthMoo(0.95, 1.06);
                if (st == 2)
                {
                    return Concat(
                        SynthMeow(0.22, 520 * p, 780 * p, 520 * p, 0.45, trillHz: 28.0, trillDepth: 26.0, formantScale: fs),
                        Silence(0.04),
                        SynthMeow(0.32, 620 * p, 840 * p, 380 * p, 0.32, trillHz: 24.0, trillDepth: 24.0, formantScale: fs)
                    );
                }
                return Concat(
                    SynthMeow(0.18, 660 * p, 920 * p, 780 * p, 0.50, formantScale: fs),
                    Silence(0.035),
                    SynthMeow(0.25, 780 * p, 980 * p, 540 * p, 0.34, formantScale: fs)
                );
            });
        }

        public void PlayEvolveFanfare()
        {
            if (!Enabled) return;
            double p = StageBasePitch();
            double fs = StageFormantScale();
            int st = Stage;
            PlayAsync(() => Concat(
                SynthChime(0.11, 523.25),
                SynthChime(0.11, 659.25),
                SynthChime(0.11, 783.99),
                SynthChime(0.22, 1046.50),
                Silence(0.08),
                st == 3
                    ? SynthMoo(1.35, 0.96)
                    : (st == 2
                        ? SynthMeow(0.58, 440 * p, 780 * p, 390 * p, 0.38, trillHz: 26.0, trillDepth: 28.0, formantScale: fs)
                        : SynthMeow(0.50, 560 * p, 920 * p, 640 * p, 0.46, trillHz: 28.0, trillDepth: 22.0, formantScale: fs))
            ));
        }

        private void PlayAsync(Func<float[]> generator)
        {
            Task.Run(() =>
            {
                try
                {
                    float[] samples = generator();
                    byte[] wavBytes = EncodeWav(samples);
                    lock (_playLock)
                    {
                        var ms = new MemoryStream(wavBytes);
                        if (_player != null)
                        {
                            try { _player.Stop(); _player.Dispose(); } catch { }
                        }
                        _player = new SoundPlayer(ms);
                        _player.Play();
                    }
                }
                catch { }
            });
        }

        private static double Lerp(double a, double b, double t)
        {
            if (t < 0.0) t = 0.0;
            else if (t > 1.0) t = 1.0;
            return a + (b - a) * t;
        }

        private static double SmoothCurve(double t, double p0, double p1, double p2, double peakAt)
        {
            if (t <= peakAt)
            {
                double u = Math.Sin((t / Math.Max(1e-6, peakAt)) * Math.PI * 0.5);
                return Lerp(p0, p1, u);
            }
            double d = 0.5 - 0.5 * Math.Cos(((t - peakAt) / Math.Max(1e-6, 1.0 - peakAt)) * Math.PI);
            return Lerp(p1, p2, d);
        }

        private static float[] Normalize(float[] data, float peak)
        {
            float m = 0f;
            for (int i = 0; i < data.Length; i++)
            {
                float a = Math.Abs(data[i]);
                if (a > m) m = a;
            }
            if (m < 1e-6f) return data;
            float s = peak / m;
            for (int i = 0; i < data.Length; i++)
                data[i] = Math.Max(-0.98f, Math.Min(0.98f, data[i] * s));
            return data;
        }

        private static float[] Silence(double dur)
        {
            return new float[(int)(SampleRate * dur)];
        }

        private static float[] Concat(params float[][] parts)
        {
            int total = 0;
            foreach (var p in parts) total += p.Length;
            var res = new float[total];
            int offset = 0;
            foreach (var p in parts)
            {
                Array.Copy(p, 0, res, offset, p.Length);
                offset += p.Length;
            }
            return res;
        }

        private static float[] SynthChime(double dur, double freq)
        {
            int n = (int)(SampleRate * dur);
            var outBuf = new float[n];
            for (int i = 0; i < n; i++)
            {
                double sec = (double)i / SampleRate;
                double t = (double)i / n;
                double env = Math.Min(1.0, t / 0.08) * Math.Exp(-t * 3.8);
                double sig = 0.72 * Math.Sin(2.0 * Math.PI * freq * sec)
                           + 0.28 * Math.Sin(2.0 * Math.PI * freq * 2.0 * sec);
                outBuf[i] = (float)(sig * env * 0.45);
            }
            return outBuf;
        }

        private static float[] SynthMeow(
            double dur,
            double fStart,
            double fPeak,
            double fEnd,
            double peakAt,
            double trillHz = 0.0,
            double trillDepth = 0.0,
            double[] f1 = null,
            double[] f2 = null,
            double formantScale = 1.0)
        {
            int n = (int)(SampleRate * dur);
            var outBuf = new float[n];
            var bp1 = new Biquad();
            var bp2 = new Biquad();
            var bp3 = new Biquad();
            var lp = new Biquad();
            lp.SetLowpass(3600.0 * Math.Max(0.75, formantScale), 0.8);

            // Vocal tract formants scaled smoothly from young kitten -> adult cat -> black tiger
            f1 = f1 ?? new[] { 520.0, 1120.0, 580.0 };
            f2 = f2 ?? new[] { 2500.0, 1880.0, 1220.0 };
            double[] f3 = { 3350.0, 2950.0, 2600.0 };

            double phase = 0.0;
            var rng = new Random(1337);

            for (int i = 0; i < n; i++)
            {
                double t = (double)i / n;
                double f0 = SmoothCurve(t, fStart, fPeak, fEnd, peakAt);
                f0 += Math.Sin(2.0 * Math.PI * 6.5 * ((double)i / SampleRate)) * 5.5;
                if (trillHz > 0.0)
                {
                    double te = Math.Max(0.0, 1.0 - t * 1.35);
                    f0 += Math.Sin(2.0 * Math.PI * trillHz * ((double)i / SampleRate)) * trillDepth * te;
                }

                phase += f0 / SampleRate;
                if (phase >= 1.0) phase -= 1.0;

                double p2 = 2.0 * Math.PI * phase;
                double glottal =
                    0.58 * Math.Sin(p2) +
                    0.32 * Math.Sin(2.0 * p2) +
                    0.18 * Math.Sin(3.0 * p2) +
                    0.09 * Math.Sin(4.0 * p2) +
                    0.04 * Math.Sin(5.0 * p2);
                double src = glottal + (rng.NextDouble() * 2.0 - 1.0) * 0.05;

                if ((i & 15) == 0)
                {
                    bp1.SetBandpass(SmoothCurve(t, f1[0], f1[1], f1[2], 0.40) * formantScale, 4.4);
                    bp2.SetBandpass(SmoothCurve(t, f2[0], f2[1], f2[2], 0.42) * formantScale, 5.4);
                    bp3.SetBandpass(SmoothCurve(t, f3[0], f3[1], f3[2], 0.42) * formantScale, 6.0);
                }

                double y = 1.65 * bp1.Process(src) + 1.15 * bp2.Process(src) + 0.45 * bp3.Process(src);
                y = lp.Process(y);

                double env;
                if (t < 0.13) env = Math.Sin((t / 0.13) * Math.PI * 0.5);
                else if (t < 0.72) env = 1.0 - 0.22 * ((t - 0.13) / 0.59);
                else env = 0.78 * Math.Cos(((t - 0.72) / 0.28) * Math.PI * 0.5);

                outBuf[i] = (float)(y * env);
            }
            return Normalize(outBuf, 0.74f);
        }

        private static float[] SynthPurr(double dur, int stage)
        {
            int n = (int)(SampleRate * dur);
            var outBuf = new float[n];
            var bp = new Biquad();
            var lp = new Biquad();
            double baseFreq = (stage == 2) ? 34.0 : (stage == 1 ? 44.0 : 54.0);
            double flutterHz = (stage == 2) ? 21.0 : (stage == 1 ? 24.0 : 26.5);
            bp.SetBandpass((stage == 2) ? 120.0 : 160.0, 2.0);
            lp.SetLowpass((stage == 2) ? 360.0 : 440.0, 0.7);
            var rng = new Random(42);

            for (int i = 0; i < n; i++)
            {
                double sec = (double)i / SampleRate;
                double t = (double)i / n;
                double flutter = 0.52 + 0.48 * Math.Sin(2.0 * Math.PI * flutterHz * sec);
                double breath = 0.72 + 0.28 * Math.Sin(2.0 * Math.PI * 1.25 * sec);
                double rumble =
                    0.45 * Math.Sin(2.0 * Math.PI * baseFreq * sec) +
                    0.25 * Math.Sin(2.0 * Math.PI * (baseFreq * 1.5) * sec) +
                    0.85 * bp.Process(rng.NextDouble() * 2.0 - 1.0);
                double env = Math.Min(1.0, t / 0.15) * Math.Min(1.0, (1.0 - t) / 0.20);
                outBuf[i] = (float)(lp.Process(rumble * flutter * breath) * env);
            }
            return Normalize(outBuf, 0.58f);
        }

        private static float[] SynthMoo(double dur, double pitchScale)
        {
            // Deep, resonant, gentle low water-buffalo "Mooooo~" (88 - 122 Hz with warm bovine formants)
            int n = (int)(SampleRate * dur);
            var outBuf = new float[n];
            var bp1 = new Biquad();
            var bp2 = new Biquad();
            var bp3 = new Biquad();
            var lp = new Biquad();
            lp.SetLowpass(1650.0, 0.75);

            double phase = 0.0;
            var rng = new Random(909);

            for (int i = 0; i < n; i++)
            {
                double t = (double)i / n;
                double sec = (double)i / SampleRate;
                double f0 = SmoothCurve(t, 94.0 * pitchScale, 124.0 * pitchScale, 82.0 * pitchScale, 0.38);
                f0 += Math.Sin(2.0 * Math.PI * 4.2 * sec) * 2.4; // Slow natural bovine vibrato

                phase += f0 / SampleRate;
                if (phase >= 1.0) phase -= 1.0;

                // Rich buzzy bovine glottal wave (harmonics 1..9)
                double p2 = 2.0 * Math.PI * phase;
                double glottal =
                    0.46 * Math.Sin(p2) +
                    0.34 * Math.Sin(2.0 * p2) +
                    0.26 * Math.Sin(3.0 * p2) +
                    0.20 * Math.Sin(4.0 * p2) +
                    0.15 * Math.Sin(5.0 * p2) +
                    0.11 * Math.Sin(6.0 * p2) +
                    0.08 * Math.Sin(7.0 * p2) +
                    0.05 * Math.Sin(8.0 * p2);
                double src = glottal + (rng.NextDouble() * 2.0 - 1.0) * 0.06;

                if ((i & 15) == 0)
                {
                    // "Mmm" -> "ooo" -> "uuu" deep bovine vocal tract
                    bp1.SetBandpass(SmoothCurve(t, 260.0, 450.0, 290.0, 0.42), 3.6);
                    bp2.SetBandpass(SmoothCurve(t, 760.0, 1080.0, 720.0, 0.45), 4.5);
                    bp3.SetBandpass(SmoothCurve(t, 1650.0, 1850.0, 1450.0, 0.45), 5.0);
                }

                double y = 1.9 * bp1.Process(src) + 1.25 * bp2.Process(src) + 0.35 * bp3.Process(src);
                y = lp.Process(y);

                double env;
                if (t < 0.18) env = Math.Sin((t / 0.18) * Math.PI * 0.5);
                else if (t < 0.74) env = 1.0 - 0.15 * ((t - 0.18) / 0.56);
                else env = 0.85 * Math.Cos(((t - 0.74) / 0.26) * Math.PI * 0.5);

                outBuf[i] = (float)(y * env);
            }
            return Normalize(outBuf, 0.78f);
        }

        private static float[] SynthGrassChew(double dur, int seed)
        {
            // Soft slow rhythmic grass-munching crunch
            int n = (int)(SampleRate * dur);
            var outBuf = new float[n];
            var bp = new Biquad();
            bp.SetBandpass(1450.0, 1.4);
            var rng = new Random(seed);
            for (int i = 0; i < n; i++)
            {
                double t = (double)i / n;
                double env = Math.Sin(t * Math.PI);
                outBuf[i] = (float)(bp.Process(rng.NextDouble() * 2.0 - 1.0) * env);
            }
            return Normalize(outBuf, 0.38f);
        }

        private static float[] SynthCrunch(double dur, int seed)
        {
            int n = (int)(SampleRate * dur);
            var outBuf = new float[n];
            var bp = new Biquad();
            bp.SetBandpass(2450.0, 1.8);
            var rng = new Random(seed);
            for (int i = 0; i < n; i++)
            {
                double t = (double)i / n;
                outBuf[i] = (float)(bp.Process(rng.NextDouble() * 2.0 - 1.0) * Math.Exp(-t * 8.5));
            }
            return Normalize(outBuf, 0.45f);
        }

        private static byte[] EncodeWav(float[] samples)
        {
            int dataLen = samples.Length * 2;
            using (var ms = new MemoryStream(44 + dataLen))
            using (var bw = new BinaryWriter(ms))
            {
                bw.Write(System.Text.Encoding.ASCII.GetBytes("RIFF"));
                bw.Write(36 + dataLen);
                bw.Write(System.Text.Encoding.ASCII.GetBytes("WAVE"));
                bw.Write(System.Text.Encoding.ASCII.GetBytes("fmt "));
                bw.Write(16);
                bw.Write((short)1); // PCM
                bw.Write((short)1); // Mono
                bw.Write(SampleRate);
                bw.Write(SampleRate * 2);
                bw.Write((short)2);
                bw.Write((short)16);
                bw.Write(System.Text.Encoding.ASCII.GetBytes("data"));
                bw.Write(dataLen);
                for (int i = 0; i < samples.Length; i++)
                {
                    short pcm = (short)Math.Max(-32767, Math.Min(32767, (int)(samples[i] * 32767f)));
                    bw.Write(pcm);
                }
                return ms.ToArray();
            }
        }
    }
}
