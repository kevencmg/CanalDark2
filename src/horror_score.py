"""Compositor de Trilha Sonora de Terror Cinematográfica (100% Livre de Copyright / Zero Content ID) + SFX de Transição.

Gera uma trilha estéreo 44.1kHz encorpada e audível até em alto-falantes de celular:
1. Caixinha de Música / Piano Sombrio Desafinado (Ré menor / Frígio com reverb estéreo longo).
2. Cordas Graves (Violoncelo sombrio filtrado com harmônicos audíveis entre 110Hz–600Hz).
3. Violino Agudo Dissonante (tensão psicológica crescendo a partir da metade do vídeo).
4. Risers de Suspense + Impactos Graves + Tique-Taque de Relógio sincronizados no milissegundo exato de cada troca de cena/tempo!
"""

from __future__ import annotations

import math
import wave
from pathlib import Path
import numpy as np


SR = 44100


def _stereo_reverb(left: np.ndarray, right: np.ndarray, decay: float = 0.42) -> tuple[np.ndarray, np.ndarray]:
    """Aplica eco/reverb espacial estéreo estilo corredor escuro para dar profundidade de cinema."""
    out_l = left.copy()
    out_r = right.copy()
    taps = [
        (int(0.113 * SR), 0.34),
        (int(0.237 * SR), 0.26),
        (int(0.389 * SR), 0.19),
        (int(0.571 * SR), 0.13),
    ]
    for delay, gain in taps:
        g = gain * decay / 0.42
        if delay < len(out_l):
            out_l[delay:] += right[:-delay] * g
            out_r[delay:] += left[:-delay] * (g * 0.94)
    return out_l, out_r


def generate_synced_horror_score(
    out_wav: Path,
    total_duration: float,
    scene_durations: list[float],
    time_jump_scenes: set[int] | None = None,
) -> Path:
    """Cria trilha de terror completa sincronizada com as viradas de cena e saltos de tempo."""
    n_samples = int((total_duration + 0.6) * SR)
    t = np.arange(n_samples, dtype=np.float32) / SR

    left = np.zeros(n_samples, dtype=np.float32)
    right = np.zeros(n_samples, dtype=np.float32)

    # Curva global de tensão: começa misteriosa (0.72) e cresce até o clímax (1.18)
    tension_curve = 0.72 + 0.46 * np.clip(t / max(1.0, total_duration * 0.82), 0.0, 1.0)

    # =========================================================================
    # 1) PAD DE VIOLONCELO / CORDAS SOMBRIAS (Rico em harmônicos p/ tocar forte no celular!)
    # Progressão sombria de 4 compassos: Dm -> Bb(add#11) -> Gm6 -> A7(b9)
    # =========================================================================
    chord_progression = [
        (73.42, 146.83, 220.00, 349.23),   # D2, D3, A3, F4
        (58.27, 116.54, 233.08, 329.63),   # Bb1, Bb2, Bb3, E4 (trítono tenso!)
        (98.00, 196.00, 293.66, 311.13),   # G2, G3, D4, Eb4
        (55.00, 110.00, 220.00, 277.18),   # A1, A2, A3, C#4
    ]
    bar_dur = 5.5
    n_bars = int(math.ceil((total_duration + 1.0) / bar_dur))

    pad_l = np.zeros(n_samples, dtype=np.float32)
    pad_r = np.zeros(n_samples, dtype=np.float32)
    for b in range(n_bars):
        s0 = int(b * bar_dur * SR)
        s1 = min(n_samples, int((b + 1.12) * bar_dur * SR))
        if s0 >= n_samples or s1 <= s0:
            continue
        seg_t = np.arange(s1 - s0, dtype=np.float32) / SR
        seg_len = seg_t[-1] if len(seg_t) > 1 else 1.0
        # Envelope suave de arco de violoncelo (crossfade entre acordes)
        env = np.minimum(1.0, seg_t / 0.85) * np.minimum(1.0, (seg_len - seg_t) / 0.85)

        freqs = chord_progression[b % len(chord_progression)]
        chord_sig_l = np.zeros_like(seg_t)
        chord_sig_r = np.zeros_like(seg_t)
        for f_idx, f in enumerate(freqs):
            # Som tipo corda friccionada (fundamental + 2º e 3º harmônicos suaves + leve detune estéreo)
            detune = 1.0035 if f_idx % 2 == 0 else 0.9968
            vib = 1.0 + 0.0025 * np.sin(math.tau * 4.2 * seg_t + f_idx)
            w_l = (
                0.58 * np.sin(math.tau * f * vib * seg_t)
                + 0.28 * np.sin(math.tau * (f * 2.0) * seg_t)
                + 0.14 * np.sin(math.tau * (f * 3.0) * seg_t)
            )
            w_r = (
                0.58 * np.sin(math.tau * (f * detune) * vib * seg_t + 0.4)
                + 0.28 * np.sin(math.tau * (f * 2.0 * detune) * seg_t + 0.2)
                + 0.14 * np.sin(math.tau * (f * 3.0) * seg_t)
            )
            weight = 0.32 if f_idx < 2 else 0.20
            chord_sig_l += w_l * weight
            chord_sig_r += w_r * weight

        pad_l[s0:s1] += chord_sig_l * env * 0.34
        pad_r[s0:s1] += chord_sig_r * env * 0.34

    left += pad_l * tension_curve
    right += pad_r * tension_curve

    # =========================================================================
    # 2) CAIXINHA DE MÚSICA / PIANO DE TERROR DESAFINADO (Arpejo Hipnótico!)
    # Notas assustadoras em Ré Frígio/Menor: D5, A4, Bb4, F4, E4, Bb4, A4, Eb4
    # =========================================================================
    melody_hz = [587.33, 440.00, 466.16, 349.23, 329.63, 466.16, 440.00, 311.13]
    note_step = 0.68  # 1 nota a cada 0.68s (ritmo hipnótico estilo tema de filme de terror!)
    mbox_l = np.zeros(n_samples, dtype=np.float32)
    mbox_r = np.zeros(n_samples, dtype=np.float32)

    n_notes = int((total_duration - 0.5) / note_step)
    note_dur = 1.45
    note_samples = int(note_dur * SR)
    nt = np.arange(note_samples, dtype=np.float32) / SR
    # Envelope percussivo suave de caixinha de música / piano sombrio
    n_env = np.minimum(1.0, nt / 0.012) * np.exp(-3.1 * nt)

    for ni in range(n_notes):
        # Pequena pausa dramática a cada 16 notas para respirar
        if ni % 16 in (14, 15):
            continue
        start_idx = int((0.35 + ni * note_step) * SR)
        end_idx = min(n_samples, start_idx + note_samples)
        cur_len = end_idx - start_idx
        if cur_len <= 100:
            break

        f = melody_hz[ni % len(melody_hz)]
        # Desafinação "assombrada" sutil na segunda batida (efeito Honky-Tonk / Music Box antiga!)
        tone = (
            0.65 * np.sin(math.tau * f * nt[:cur_len])
            + 0.25 * np.sin(math.tau * (f * 1.0055) * nt[:cur_len] + 0.3)
            + 0.12 * np.sin(math.tau * (f * 2.0) * nt[:cur_len]) * np.exp(-6.0 * nt[:cur_len])
            + 0.06 * np.sin(math.tau * (f * 3.0) * nt[:cur_len]) * np.exp(-10.0 * nt[:cur_len])
        ) * n_env[:cur_len]

        pan = 0.62 if (ni % 2 == 0) else 0.38
        mbox_l[start_idx:end_idx] += tone * pan * 0.30
        mbox_r[start_idx:end_idx] += tone * (1.0 - pan) * 0.30

    mbox_l, mbox_r = _stereo_reverb(mbox_l, mbox_r, decay=0.52)
    left += mbox_l * tension_curve
    right += mbox_r * tension_curve

    # =========================================================================
    # 3) CORDAS AGUDAS DE SUSPENSE ("SHRIEK PAD") + BATIMENTO CARDÍACO NA METADE FINAL!
    # =========================================================================
    climax_start = total_duration * 0.44
    climax_mask = np.clip((t - climax_start) / max(1.0, total_duration * 0.25), 0.0, 1.0)
    # Segunda menor dissonante aguda (E5 + F5 tremolo sutil)
    tremolo = 0.65 + 0.35 * np.sin(math.tau * 6.5 * t)
    high_tension = (
        np.sin(math.tau * 659.25 * t) * 0.52
        + np.sin(math.tau * 698.46 * t) * 0.48
    ) * tremolo * climax_mask * 0.085
    left += high_tension
    right += high_tension * 0.92

    # Pulso cardíaco grave mais forte nos momentos de tensão
    hb_period = 0.92
    hb_phase = np.mod(t, hb_period)
    hb = np.zeros(n_samples, dtype=np.float32)
    m1 = hb_phase < 0.11
    hb[m1] = np.sin(math.tau * 58.0 * hb_phase[m1]) * np.sin(math.pi * (hb_phase[m1] / 0.11)) * 0.34
    m2 = (hb_phase >= 0.20) & (hb_phase < 0.31)
    p2 = hb_phase[m2] - 0.20
    hb[m2] = np.sin(math.tau * 50.0 * p2) * np.sin(math.pi * (p2 / 0.11)) * 0.24
    hb_weight = 0.35 + 0.65 * climax_mask
    left += hb * hb_weight
    right += hb * hb_weight

    # =========================================================================
    # 4) SFX SINCRONIZADOS NAS TRANSIÇÕES DE CENA E TRANSIÇÕES DE TEMPO!
    # =========================================================================
    rng = np.random.default_rng(1337)
    cut_times: list[float] = [0.0]
    acc = 0.0
    for d in scene_durations[:-1]:
        acc += d
        cut_times.append(acc)

    time_jumps = time_jump_scenes or set()

    for scene_idx_0, cut_t in enumerate(cut_times):
        scene_num = scene_idx_0 + 1  # Cena que está começando (1..N)

        # 4a) Riser reverso de 0.95s ANTES de cada corte (exceto t=0)
        if cut_t > 1.2:
            r_dur = 0.95
            rs0 = max(0, int((cut_t - r_dur) * SR))
            rs1 = min(n_samples, int(cut_t * SR))
            if rs1 > rs0:
                rt = np.linspace(0.0, 1.0, rs1 - rs0, dtype=np.float32)
                # Sweep de frequência ascendente + sopro filtrado ("whoosh" sombrio!)
                sweep_f = 140.0 + 480.0 * (rt ** 2.2)
                noise = rng.normal(0.0, 0.22, rs1 - rs0).astype(np.float32)
                # Suaviza ruído branco em sopro grave/médio
                noise = np.convolve(noise, np.ones(18, dtype=np.float32) / 18.0, mode="same")
                riser = (np.sin(math.tau * sweep_f * rt) * 0.45 + noise * 0.85) * (rt ** 2.4) * 0.42
                left[rs0:rs1] += riser
                right[rs0:rs1] += riser

        # 4b) Impacto Cinematográfico ("Braaam / Sub-Hit") no frame exato da virada!
        h_dur = 0.65
        hs0 = int(cut_t * SR)
        hs1 = min(n_samples, int((cut_t + h_dur) * SR))
        if hs1 > hs0:
            ht = np.arange(hs1 - hs0, dtype=np.float32) / SR
            hit_f = 95.0 * np.exp(-3.2 * ht) + 38.0
            hit = np.sin(math.tau * hit_f * ht) * np.exp(-5.0 * ht) * 0.52
            left[hs0:hs1] += hit
            right[hs0:hs1] += hit

        # 4c) Se esta cena tem Transição de Tempo (ex: "DUAS SEMANAS DEPOIS"), toca Tique-Taque de Relógio Antigo!
        if scene_num in time_jumps:
            for tick_i in range(5):
                tk_time = cut_t + 0.08 + tick_i * 0.24
                ts0 = int(tk_time * SR)
                ts1 = min(n_samples, ts0 + int(0.045 * SR))
                if ts1 > ts0:
                    tt = np.arange(ts1 - ts0, dtype=np.float32) / SR
                    tk_freq = 1180.0 if tick_i % 2 == 0 else 890.0
                    tick_sig = np.sin(math.tau * tk_freq * tt) * np.exp(-85.0 * tt) * 0.34
                    left[ts0:ts1] += tick_sig * (0.7 if tick_i % 2 == 0 else 0.35)
                    right[ts0:ts1] += tick_sig * (0.35 if tick_i % 2 == 0 else 0.7)

    # Fade-out suave apenas nos últimos 0.8s
    fade_samples = int(0.85 * SR)
    if fade_samples < n_samples:
        fade = np.linspace(1.0, 0.0, fade_samples, dtype=np.float32)
        left[-fade_samples:] *= fade
        right[-fade_samples:] *= fade

    # Normalização limpa a -3.5 dBFS (para entrar forte e cristalina no mixer do FFmpeg!)
    peak = max(float(np.max(np.abs(left))), float(np.max(np.abs(right))), 1e-4)
    target_peak = 0.68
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
