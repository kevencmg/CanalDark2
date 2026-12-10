"""Compositor de Trilhas Musicais Contínuas (100% Livres de Copyright / Zero Content ID) para os 4 Canais.

Sem efeitos sonoros bruscos ou ruídos nas transições — apenas música instrumental contínua, limpa e envolvente:
- terror: Caixinha de música / piano sombrio em Ré menor + violoncelo grave + cordas tensas sutis no clímax.
- lendas: Dedilhado acústico misterioso noturno (viola/harpa sombria em Lá menor harmônico) + violoncelo quente.
- apocalipse: Cordas graves pós-apocalípticas melancólicas + pulso cinematográfico estilo The Last of Us.
- relatos: Piano elétrico suave estilo Lo-Fi Storytelling (acordes quentes Am9 -> Fmaj7 -> Cmaj9 -> G6).
"""

from __future__ import annotations

import math
import wave
from pathlib import Path
import numpy as np


SR = 44100


def _stereo_reverb(left: np.ndarray, right: np.ndarray, decay: float = 0.42) -> tuple[np.ndarray, np.ndarray]:
    out_l = left.copy()
    out_r = right.copy()
    taps = [
        (int(0.113 * SR), 0.32),
        (int(0.237 * SR), 0.24),
        (int(0.389 * SR), 0.17),
        (int(0.571 * SR), 0.11),
    ]
    for delay, gain in taps:
        g = gain * decay / 0.42
        if delay < len(out_l):
            out_l[delay:] += right[:-delay] * g
            out_r[delay:] += left[:-delay] * (g * 0.94)
    return out_l, out_r


def _save_normalized_stereo(out_wav: Path, left: np.ndarray, right: np.ndarray, target_peak: float = 0.65) -> Path:
    n_samples = len(left)
    fade_in = min(n_samples, int(0.45 * SR))
    fade_out = min(n_samples, int(0.95 * SR))
    if fade_in > 0:
        fi = np.linspace(0.0, 1.0, fade_in, dtype=np.float32)
        left[:fade_in] *= fi
        right[:fade_in] *= fi
    if fade_out > 0:
        fo = np.linspace(1.0, 0.0, fade_out, dtype=np.float32)
        left[-fade_out:] *= fo
        right[-fade_out:] *= fo

    peak = max(float(np.max(np.abs(left))), float(np.max(np.abs(right))), 1e-4)
    left = np.clip(left * (target_peak / peak), -0.98, 0.98)
    right = np.clip(right * (target_peak / peak), -0.98, 0.98)

    stereo = np.empty(n_samples * 2, dtype=np.int16)
    stereo[0::2] = (left * 32767.0).astype(np.int16)
    stereo[1::2] = (right * 32767.0).astype(np.int16)

    out_wav.parent.mkdir(parents=True, exist_ok=True)
    with wave.open(str(out_wav), "wb") as wf:
        wf.setnchannels(2)
        wf.setsampwidth(2)
        wf.setframerate(SR)
        wf.writeframes(stereo.tobytes())
    return out_wav


def _build_bowed_pad(
    n_samples: int,
    chords: list[tuple[float, ...]],
    bar_dur: float = 5.5,
    gain: float = 0.34,
) -> tuple[np.ndarray, np.ndarray]:
    pad_l = np.zeros(n_samples, dtype=np.float32)
    pad_r = np.zeros(n_samples, dtype=np.float32)
    total_dur = n_samples / SR
    n_bars = int(math.ceil((total_dur + 1.5) / bar_dur))

    for b in range(n_bars):
        s0 = int(b * bar_dur * SR)
        s1 = min(n_samples, int((b + 1.16) * bar_dur * SR))
        if s0 >= n_samples or s1 <= s0:
            continue
        seg_t = np.arange(s1 - s0, dtype=np.float32) / SR
        seg_len = seg_t[-1] if len(seg_t) > 1 else 1.0
        env = np.minimum(1.0, seg_t / 0.95) * np.minimum(1.0, (seg_len - seg_t) / 0.95)

        freqs = chords[b % len(chords)]
        sig_l = np.zeros_like(seg_t)
        sig_r = np.zeros_like(seg_t)
        for idx, f in enumerate(freqs):
            detune = 1.003 if idx % 2 == 0 else 0.997
            vib = 1.0 + 0.002 * np.sin(math.tau * 4.0 * seg_t + idx)
            wl = (
                0.62 * np.sin(math.tau * f * vib * seg_t)
                + 0.26 * np.sin(math.tau * (f * 2.0) * seg_t)
                + 0.12 * np.sin(math.tau * (f * 3.0) * seg_t)
            )
            wr = (
                0.62 * np.sin(math.tau * (f * detune) * vib * seg_t + 0.35)
                + 0.26 * np.sin(math.tau * (f * 2.0 * detune) * seg_t + 0.2)
                + 0.12 * np.sin(math.tau * (f * 3.0) * seg_t)
            )
            w = 0.32 if idx < 2 else 0.20
            sig_l += wl * w
            sig_r += wr * w

        pad_l[s0:s1] += sig_l * env * gain
        pad_r[s0:s1] += sig_r * env * gain
    return pad_l, pad_r


def _build_arpeggio_notes(
    n_samples: int,
    notes_hz: list[float],
    step_sec: float,
    decay_rate: float,
    detune_ratio: float,
    gain: float,
) -> tuple[np.ndarray, np.ndarray]:
    arp_l = np.zeros(n_samples, dtype=np.float32)
    arp_r = np.zeros(n_samples, dtype=np.float32)
    total_dur = n_samples / SR
    n_notes = int((total_dur - 0.4) / step_sec)
    note_samples = int(1.55 * SR)
    nt = np.arange(note_samples, dtype=np.float32) / SR
    env = np.minimum(1.0, nt / 0.014) * np.exp(-decay_rate * nt)

    for ni in range(n_notes):
        if ni % 16 in (14, 15):
            continue
        s0 = int((0.25 + ni * step_sec) * SR)
        s1 = min(n_samples, s0 + note_samples)
        clen = s1 - s0
        if clen <= 100:
            break
        f = notes_hz[ni % len(notes_hz)]
        tone = (
            0.66 * np.sin(math.tau * f * nt[:clen])
            + 0.22 * np.sin(math.tau * (f * detune_ratio) * nt[:clen] + 0.25)
            + 0.12 * np.sin(math.tau * (f * 2.0) * nt[:clen]) * np.exp(-5.5 * nt[:clen])
        ) * env[:clen]
        pan = 0.60 if (ni % 2 == 0) else 0.40
        arp_l[s0:s1] += tone * pan * gain
        arp_r[s0:s1] += tone * (1.0 - pan) * gain

    return _stereo_reverb(arp_l, arp_r, decay=0.48)


def generate_channel_score(
    out_wav: Path,
    total_duration: float,
    channel_key: str = "terror",
) -> Path:
    """Gera trilha musical contínua (sem efeitos de transição) sob medida para cada um dos 4 canais."""
    n_samples = int((total_duration + 0.6) * SR)
    t = np.arange(n_samples, dtype=np.float32) / SR

    if channel_key == "terror":
        tension = 0.78 + 0.36 * np.clip(t / max(1.0, total_duration * 0.80), 0.0, 1.0)
        chords = [
            (73.42, 146.83, 220.00, 349.23),   # Dm
            (58.27, 116.54, 233.08, 329.63),   # Bb(#11)
            (98.00, 196.00, 293.66, 311.13),   # Gm6
            (55.00, 110.00, 220.00, 277.18),   # A7(b9)
        ]
        pad_l, pad_r = _build_bowed_pad(n_samples, chords, bar_dur=5.6, gain=0.35)
        melody = [587.33, 440.00, 466.16, 349.23, 329.63, 466.16, 440.00, 311.13]
        arp_l, arp_r = _build_arpeggio_notes(n_samples, melody, step_sec=0.70, decay_rate=3.0, detune_ratio=1.0045, gain=0.28)

        # Corda aguda contínua bem suave no clímax
        climax = np.clip((t - total_duration * 0.48) / max(1.0, total_duration * 0.28), 0.0, 1.0)
        shimmer = (np.sin(math.tau * 659.25 * t) * 0.5 + np.sin(math.tau * 698.46 * t) * 0.5) * climax * 0.055

        left = (pad_l + arp_l) * tension + shimmer
        right = (pad_r + arp_r) * tension + shimmer * 0.92
        return _save_normalized_stereo(out_wav, left, right, target_peak=0.66)

    elif channel_key == "lendas":
        # Viola / harpa noturna misteriosa em Lá menor harmônico + violoncelo quente
        tension = 0.82 + 0.25 * np.clip(t / max(1.0, total_duration * 0.85), 0.0, 1.0)
        chords = [
            (110.00, 164.81, 220.00, 261.63),  # Am
            (87.31, 130.81, 174.61, 261.63),   # Fmaj7
            (73.42, 146.83, 220.00, 293.66),   # Dm
            (82.41, 164.81, 207.65, 246.94),   # E7
        ]
        pad_l, pad_r = _build_bowed_pad(n_samples, chords, bar_dur=5.2, gain=0.33)
        melody = [440.00, 523.25, 659.25, 523.25, 493.88, 415.30, 440.00, 329.63]
        arp_l, arp_r = _build_arpeggio_notes(n_samples, melody, step_sec=0.62, decay_rate=3.6, detune_ratio=1.0018, gain=0.27)
        return _save_normalized_stereo(out_wav, (pad_l + arp_l) * tension, (pad_r + arp_r) * tension, target_peak=0.65)

    elif channel_key == "apocalipse":
        # Trilha pós-apocalíptica densa (Mi menor / Dó maior sombrio estilo The Last of Us + pulso grave contínuo)
        tension = 0.80 + 0.35 * np.clip(t / max(1.0, total_duration * 0.80), 0.0, 1.0)
        chords = [
            (82.41, 164.81, 246.94, 329.63),   # Em
            (65.41, 130.81, 196.00, 293.66),   # Cmaj9
            (98.00, 196.00, 246.94, 293.66),   # G
            (61.74, 123.47, 185.00, 246.94),   # Bm
        ]
        pad_l, pad_r = _build_bowed_pad(n_samples, chords, bar_dur=4.8, gain=0.35)
        melody = [329.63, 392.00, 493.88, 392.00, 369.99, 293.66, 329.63, 246.94]
        arp_l, arp_r = _build_arpeggio_notes(n_samples, melody, step_sec=0.58, decay_rate=3.8, detune_ratio=1.002, gain=0.26)
        # Pulso grave rítmico suave (sem bips agudos!)
        pulse = (0.5 + 0.5 * np.sin(math.tau * 1.72 * t)) * np.sin(math.tau * 82.41 * t) * 0.14
        return _save_normalized_stereo(out_wav, (pad_l + arp_l) * tension + pulse, (pad_r + arp_r) * tension + pulse, target_peak=0.66)

    else:
        # relatos: Piano elétrico Rhodes Lo-Fi suave e envolvente
        chords = [
            (110.00, 220.00, 261.63, 329.63, 392.00),  # Am7
            (87.31, 174.61, 220.00, 261.63, 329.63),   # Fmaj7
            (130.81, 196.00, 246.94, 329.63, 392.00),  # Cmaj7
            (98.00, 196.00, 246.94, 293.66, 329.63),   # G6
        ]
        pad_l, pad_r = _build_bowed_pad(n_samples, chords, bar_dur=4.4, gain=0.28)
        melody = [523.25, 659.25, 587.33, 493.88, 523.25, 392.00, 440.00, 329.63]
        arp_l, arp_r = _build_arpeggio_notes(n_samples, melody, step_sec=0.55, decay_rate=4.2, detune_ratio=1.001, gain=0.22)
        return _save_normalized_stereo(out_wav, pad_l + arp_l, pad_r + arp_r, target_peak=0.58)
