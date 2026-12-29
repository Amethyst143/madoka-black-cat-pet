"""Cross-platform Route A procedural 3-formant young-kitten voice synthesizer (macOS & Windows)."""

from __future__ import annotations

import math
import os
import random
import struct
import subprocess
import sys
import tempfile
import threading
import wave

SAMPLE_RATE = 22050
KITTEN_BASE_PITCH = 1.20


class _Biquad:
    def __init__(self) -> None:
        self.x1 = self.x2 = self.y1 = self.y2 = 0.0
        self.b0 = 1.0
        self.b1 = self.b2 = self.a1 = self.a2 = 0.0

    def set_bandpass(self, freq: float, q: float) -> None:
        freq = max(40.0, min(SAMPLE_RATE * 0.45, freq))
        w0 = 2.0 * math.pi * freq / SAMPLE_RATE
        alpha = math.sin(w0) / (2.0 * max(0.3, q))
        cw = math.cos(w0)
        a0 = 1.0 + alpha
        self.b0 = alpha / a0
        self.b1 = 0.0
        self.b2 = -alpha / a0
        self.a1 = (-2.0 * cw) / a0
        self.a2 = (1.0 - alpha) / a0

    def set_lowpass(self, freq: float, q: float = 0.707) -> None:
        freq = max(40.0, min(SAMPLE_RATE * 0.45, freq))
        w0 = 2.0 * math.pi * freq / SAMPLE_RATE
        alpha = math.sin(w0) / (2.0 * max(0.3, q))
        cw = math.cos(w0)
        a0 = 1.0 + alpha
        self.b0 = ((1.0 - cw) * 0.5) / a0
        self.b1 = (1.0 - cw) / a0
        self.b2 = ((1.0 - cw) * 0.5) / a0
        self.a1 = (-2.0 * cw) / a0
        self.a2 = (1.0 - alpha) / a0

    def process(self, x: float) -> float:
        y = self.b0 * x + self.b1 * self.x1 + self.b2 * self.x2 - self.a1 * self.y1 - self.a2 * self.y2
        self.x2, self.x1 = self.x1, x
        self.y2, self.y1 = self.y1, y
        return y


def _lerp(a: float, b: float, t: float) -> float:
    t = max(0.0, min(1.0, t))
    return a + (b - a) * t


def _curve(t: float, p0: float, p1: float, p2: float, peak_at: float) -> float:
    if t <= peak_at:
        u = math.sin((t / max(1e-6, peak_at)) * math.pi * 0.5)
        return _lerp(p0, p1, u)
    d = 0.5 - 0.5 * math.cos(((t - peak_at) / max(1e-6, 1.0 - peak_at)) * math.pi)
    return _lerp(p1, p2, d)


def _normalize(samples: list[float], peak: float = 0.75) -> list[float]:
    m = max((abs(s) for s in samples), default=1.0)
    if m < 1e-6:
        return samples
    s = peak / m
    return [max(-0.98, min(0.98, v * s)) for v in samples]


def _silence(dur: float) -> list[float]:
    return [0.0] * int(SAMPLE_RATE * dur)


def _synth_chime(dur: float, freq: float) -> list[float]:
    n = int(SAMPLE_RATE * dur)
    out = [0.0] * n
    for i in range(n):
        sec = i / SAMPLE_RATE
        t = i / n
        env = min(1.0, t / 0.08) * math.exp(-t * 3.8)
        sig = 0.72 * math.sin(2.0 * math.pi * freq * sec) + 0.28 * math.sin(4.0 * math.pi * freq * sec)
        out[i] = sig * env * 0.45
    return out


def _synth_meow(
    dur: float,
    f_start: float,
    f_peak: float,
    f_end: float,
    peak_at: float = 0.36,
    trill_hz: float = 0.0,
    trill_depth: float = 0.0,
    f1: tuple[float, float, float] = (520.0, 1120.0, 580.0),
    f2: tuple[float, float, float] = (2500.0, 1880.0, 1220.0),
    formant_scale: float = 1.0,
) -> list[float]:
    n = int(SAMPLE_RATE * dur)
    out = [0.0] * n
    bp1, bp2, bp3, lp = _Biquad(), _Biquad(), _Biquad(), _Biquad()
    lp.set_lowpass(3600.0 * max(0.75, formant_scale), 0.8)
    f3 = (3350.0, 2950.0, 2600.0)
    phase = 0.0
    rng = random.Random(1337)

    for i in range(n):
        t = i / n
        f0 = _curve(t, f_start, f_peak, f_end, peak_at)
        f0 += math.sin(2.0 * math.pi * 6.5 * (i / SAMPLE_RATE)) * 5.5
        if trill_hz > 0.0:
            te = max(0.0, 1.0 - t * 1.35)
            f0 += math.sin(2.0 * math.pi * trill_hz * (i / SAMPLE_RATE)) * trill_depth * te

        phase += f0 / SAMPLE_RATE
        if phase >= 1.0:
            phase -= 1.0
        p2 = 2.0 * math.pi * phase
        glottal = (
            0.58 * math.sin(p2)
            + 0.32 * math.sin(2.0 * p2)
            + 0.18 * math.sin(3.0 * p2)
            + 0.09 * math.sin(4.0 * p2)
            + 0.04 * math.sin(5.0 * p2)
        )
        src = glottal + (rng.uniform(-1.0, 1.0) * 0.05)

        if (i & 15) == 0:
            bp1.set_bandpass(_curve(t, *f1, 0.40) * formant_scale, 4.4)
            bp2.set_bandpass(_curve(t, *f2, 0.42) * formant_scale, 5.4)
            bp3.set_bandpass(_curve(t, *f3, 0.42) * formant_scale, 6.0)

        y = lp.process(1.65 * bp1.process(src) + 1.15 * bp2.process(src) + 0.45 * bp3.process(src))
        if t < 0.13:
            env = math.sin((t / 0.13) * math.pi * 0.5)
        elif t < 0.72:
            env = 1.0 - 0.22 * ((t - 0.13) / 0.59)
        else:
            env = 0.78 * math.cos(((t - 0.72) / 0.28) * math.pi * 0.5)
        out[i] = y * env
    return _normalize(out, 0.74)


def _synth_purr(dur: float = 1.15, stage: int = 0) -> list[float]:
    n = int(SAMPLE_RATE * dur)
    out = [0.0] * n
    bp, lp = _Biquad(), _Biquad()
    base_freq = 34.0 if stage == 2 else (44.0 if stage == 1 else 54.0)
    flutter_hz = 21.0 if stage == 2 else (24.0 if stage == 1 else 26.5)
    bp.set_bandpass(120.0 if stage == 2 else 160.0, 2.0)
    lp.set_lowpass(360.0 if stage == 2 else 440.0, 0.7)
    rng = random.Random(42)
    for i in range(n):
        sec = i / SAMPLE_RATE
        t = i / n
        flutter = 0.52 + 0.48 * math.sin(2.0 * math.pi * flutter_hz * sec)
        breath = 0.72 + 0.28 * math.sin(2.0 * math.pi * 1.25 * sec)
        rumble = (
            0.45 * math.sin(2.0 * math.pi * base_freq * sec)
            + 0.25 * math.sin(2.0 * math.pi * (base_freq * 1.5) * sec)
            + 0.85 * bp.process(rng.uniform(-1.0, 1.0))
        )
        env = min(1.0, t / 0.15) * min(1.0, (1.0 - t) / 0.20)
        out[i] = lp.process(rumble * flutter * breath) * env
    return _normalize(out, 0.58)


def _synth_moo(dur: float = 1.15, pitch_scale: float = 1.0) -> list[float]:
    n = int(SAMPLE_RATE * dur)
    out = [0.0] * n
    bp1, bp2, bp3, lp = _Biquad(), _Biquad(), _Biquad(), _Biquad()
    lp.set_lowpass(1650.0, 0.75)
    phase = 0.0
    rng = random.Random(909)
    for i in range(n):
        t = i / n
        sec = i / SAMPLE_RATE
        f0 = _curve(t, 94.0 * pitch_scale, 124.0 * pitch_scale, 82.0 * pitch_scale, 0.38)
        f0 += math.sin(2.0 * math.pi * 4.2 * sec) * 2.4
        phase += f0 / SAMPLE_RATE
        if phase >= 1.0:
            phase -= 1.0
        p2 = 2.0 * math.pi * phase
        glottal = (
            0.46 * math.sin(p2)
            + 0.34 * math.sin(2.0 * p2)
            + 0.26 * math.sin(3.0 * p2)
            + 0.20 * math.sin(4.0 * p2)
            + 0.15 * math.sin(5.0 * p2)
            + 0.11 * math.sin(6.0 * p2)
            + 0.08 * math.sin(7.0 * p2)
            + 0.05 * math.sin(8.0 * p2)
        )
        src = glottal + rng.uniform(-1.0, 1.0) * 0.06
        if (i & 15) == 0:
            bp1.set_bandpass(_curve(t, 260.0, 450.0, 290.0, 0.42), 3.6)
            bp2.set_bandpass(_curve(t, 760.0, 1080.0, 720.0, 0.45), 4.5)
            bp3.set_bandpass(_curve(t, 1650.0, 1850.0, 1450.0, 0.45), 5.0)
        y = lp.process(1.9 * bp1.process(src) + 1.25 * bp2.process(src) + 0.35 * bp3.process(src))
        if t < 0.18:
            env = math.sin((t / 0.18) * math.pi * 0.5)
        elif t < 0.74:
            env = 1.0 - 0.15 * ((t - 0.18) / 0.56)
        else:
            env = 0.85 * math.cos(((t - 0.74) / 0.26) * math.pi * 0.5)
        out[i] = y * env
    return _normalize(out, 0.78)


def _synth_grass_chew(dur: float = 0.16, seed: int = 19) -> list[float]:
    n = int(SAMPLE_RATE * dur)
    bp = _Biquad()
    bp.set_bandpass(1450.0, 1.4)
    rng = random.Random(seed)
    return _normalize([bp.process(rng.uniform(-1.0, 1.0)) * math.sin((i / n) * math.pi) for i in range(n)], 0.38)


def _synth_crunch(dur: float = 0.075, seed: int = 19) -> list[float]:
    n = int(SAMPLE_RATE * dur)
    bp = _Biquad()
    bp.set_bandpass(2450.0, 1.8)
    rng = random.Random(seed)
    return _normalize([bp.process(rng.uniform(-1.0, 1.0)) * math.exp(-(i / n) * 8.5) for i in range(n)], 0.45)


class KittenVoice:
    """Plays procedurally synthesized stage-evolving cat/tiger voices natively on macOS and Windows."""

    def __init__(self, enabled: bool = True, stage: int = 0) -> None:
        self.enabled = enabled
        self.stage = max(0, min(3, stage))
        self._lock = threading.Lock()
        self._tmp_dir = tempfile.mkdtemp(prefix="madokacat_voice_")

    def _base_pitch(self) -> float:
        if self.stage == 2:
            return 0.68
        if self.stage == 1:
            return 0.94
        return KITTEN_BASE_PITCH

    def _formant_scale(self) -> float:
        if self.stage == 2:
            return 0.76
        if self.stage == 1:
            return 0.90
        return 1.0

    def _pitch(self) -> float:
        return self._base_pitch() * random.uniform(0.955, 1.045)

    def play_pet(self) -> None:
        if not self.enabled:
            return
        p, fs, st = self._pitch(), self._formant_scale(), self.stage
        if st == 3:
            self._play_async(lambda: _synth_moo(1.15, random.uniform(0.96, 1.04)))
        elif st == 2:
            self._play_async(lambda: _synth_meow(0.52, 460 * p, 720 * p, 420 * p, 0.34, 26.0, 22.0, formant_scale=fs))
        else:
            self._play_async(lambda: _synth_meow(0.46, 540 * p, 830 * p, 565 * p, 0.36, formant_scale=fs))

    def play_purr(self) -> None:
        if not self.enabled:
            return
        st = self.stage
        if st == 3:
            self._play_async(lambda: _synth_moo(1.35, 0.88))
        else:
            self._play_async(lambda: _synth_purr(1.15, st))

    def play_eat(self) -> None:
        if not self.enabled:
            return
        p, fs, st = self._pitch(), self._formant_scale(), self.stage
        if st == 3:
            self._play_async(
                lambda: _synth_moo(0.75, 0.92)
                + _silence(0.14)
                + _synth_grass_chew(0.16, 19)
                + _silence(0.18)
                + _synth_grass_chew(0.16, 37)
            )
            return
        self._play_async(
            lambda: _synth_meow(0.24, 620 * p, 900 * p, 720 * p, 0.45, formant_scale=fs)
            + _silence(0.05)
            + _synth_crunch(0.075, 19)
            + _silence(0.065)
            + _synth_crunch(0.075, 31)
            + _silence(0.065)
            + _synth_crunch(0.075, 47)
        )

    def play_trill(self) -> None:
        if not self.enabled:
            return
        p, fs, st = self._pitch(), self._formant_scale(), self.stage
        if st == 3:
            self._play_async(lambda: _synth_moo(1.05, 1.04))
        else:
            self._play_async(lambda: _synth_meow(0.44, 550 * p, 950 * p, 840 * p, 0.58, 30.0, 28.0, formant_scale=fs))

    def play_sleepy(self) -> None:
        if not self.enabled:
            return
        p, fs, st = self._pitch() * 0.94, self._formant_scale(), self.stage
        if st == 3:
            self._play_async(lambda: _synth_moo(1.30, 0.84))
            return
        self._play_async(
            lambda: _synth_meow(
                0.58, 480 * p, 590 * p, 395 * p, 0.28,
                f1=(460.0, 860.0, 500.0), f2=(2150.0, 1580.0, 1080.0),
                formant_scale=fs,
            )
        )

    def play_playful(self) -> None:
        if not self.enabled:
            return
        p, fs, st = self._pitch(), self._formant_scale(), self.stage
        if st == 3:
            self._play_async(lambda: _synth_moo(0.95, 1.06))
        elif st == 2:
            self._play_async(
                lambda: _synth_meow(0.22, 520 * p, 780 * p, 520 * p, 0.45, 28.0, 26.0, formant_scale=fs)
                + _silence(0.04)
                + _synth_meow(0.32, 620 * p, 840 * p, 380 * p, 0.32, 24.0, 24.0, formant_scale=fs)
            )
        else:
            self._play_async(
                lambda: _synth_meow(0.18, 660 * p, 920 * p, 780 * p, 0.50, formant_scale=fs)
                + _silence(0.035)
                + _synth_meow(0.25, 780 * p, 980 * p, 540 * p, 0.34, formant_scale=fs)
            )

    def play_evolve_fanfare(self) -> None:
        if not self.enabled:
            return
        p, fs, st = self._base_pitch(), self._formant_scale(), self.stage
        self._play_async(
            lambda: _synth_chime(0.11, 523.25)
            + _synth_chime(0.11, 659.25)
            + _synth_chime(0.11, 783.99)
            + _synth_chime(0.22, 1046.50)
            + _silence(0.08)
            + (
                _synth_moo(1.35, 0.96)
                if st == 3
                else (
                    _synth_meow(0.58, 440 * p, 780 * p, 390 * p, 0.38, 26.0, 28.0, formant_scale=fs)
                    if st == 2
                    else _synth_meow(0.50, 560 * p, 920 * p, 640 * p, 0.46, 28.0, 22.0, formant_scale=fs)
                )
            )
        )

    def _play_async(self, builder) -> None:
        def worker() -> None:
            try:
                samples = builder()
                wav_path = os.path.join(self._tmp_dir, "meow.wav")
                with self._lock:
                    with wave.open(wav_path, "wb") as wf:
                        wf.setnchannels(1)
                        wf.setsampwidth(2)
                        wf.setframerate(SAMPLE_RATE)
                        raw = b"".join(
                            struct.pack("<h", int(max(-1.0, min(1.0, s)) * 32767))
                            for s in samples
                        )
                        wf.writeframes(raw)
                    if sys.platform == "darwin":
                        subprocess.Popen(
                            ["/usr/bin/afplay", wav_path],
                            stdout=subprocess.DEVNULL,
                            stderr=subprocess.DEVNULL,
                        )
                    elif sys.platform == "win32":
                        import winsound
                        winsound.PlaySound(wav_path, winsound.SND_FILENAME | winsound.SND_ASYNC)
            except Exception:
                pass

        threading.Thread(target=worker, daemon=True).start()
