"""Motor de Sound Design em 3 Trilhas Independentes para Vídeos Longos de Terror (16:9).

Trilha 1: Narração normalizada a -14 LUFS (FFmpeg loudnorm 2-pass).
Trilha 2: Dark Ambient / Drone contínuo a -26 dB, alternando timbre/faixa a cada mudança de capítulo.
Trilha 3: SFX pontuais mapeados com `offset_sec` relativo ao início da cena (0.5s antes da ação).
"""

from __future__ import annotations

import json
import math
import re
import subprocess
import wave
from dataclasses import dataclass
from pathlib import Path

import numpy as np

from src.config import LONG_AMBIENT_DB, LONG_VOICE_TARGET_LUFS, MUSIC_DIR, SFX_DIR
from src.project_manifest import ProjectManifest

SR = 44100


@dataclass
class SoundDesignResult:
    voice_track: Path
    ambient_track: Path
    sfx_track: Path
    master_audio: Path


def _write_stereo_wav(out_wav: Path, left: np.ndarray, right: np.ndarray) -> Path:
    n = min(len(left), len(right))
    stereo = np.empty(n * 2, dtype=np.int16)
    stereo[0::2] = (np.clip(left[:n], -0.99, 0.99) * 32767.0).astype(np.int16)
    stereo[1::2] = (np.clip(right[:n], -0.99, 0.99) * 32767.0).astype(np.int16)
    out_wav.parent.mkdir(parents=True, exist_ok=True)
    with wave.open(str(out_wav), "wb") as wf:
        wf.setnchannels(2)
        wf.setsampwidth(2)
        wf.setframerate(SR)
        wf.writeframes(stereo.tobytes())
    return out_wav


def _read_audio_as_stereo_float(ffmpeg_bin: str, media_path: Path, target_samples: int | None = None) -> tuple[np.ndarray, np.ndarray]:
    """Decodifica qualquer MP3/WAV em array float32 estéreo 44.1kHz usando FFmpeg."""
    cmd = [
        ffmpeg_bin,
        "-v",
        "error",
        "-i",
        str(media_path),
        "-f",
        "s16le",
        "-acodec",
        "pcm_s16le",
        "-ar",
        str(SR),
        "-ac",
        "2",
        "pipe:1",
    ]
    res = subprocess.run(cmd, capture_output=True, check=True)
    pcm = np.frombuffer(res.stdout, dtype=np.int16).astype(np.float32) / 32768.0
    if len(pcm) < 2:
        n = target_samples or SR
        return np.zeros(n, dtype=np.float32), np.zeros(n, dtype=np.float32)
    left = pcm[0::2]
    right = pcm[1::2]
    if target_samples is not None:
        if len(left) < target_samples:
            reps = int(math.ceil(target_samples / max(1, len(left))))
            left = np.tile(left, reps)[:target_samples]
            right = np.tile(right, reps)[:target_samples]
        else:
            left = left[:target_samples]
            right = right[:target_samples]
    return left, right


def normalize_voice_lufs(
    ffmpeg_bin: str,
    src_audio: Path,
    out_wav: Path,
    target_lufs: float = LONG_VOICE_TARGET_LUFS,
) -> Path:
    """Normaliza a faixa principal de narração para -14 LUFS (2-pass loudnorm com fallback 1-pass)."""
    out_wav.parent.mkdir(parents=True, exist_ok=True)
    p1_cmd = [
        ffmpeg_bin,
        "-y",
        "-i",
        str(src_audio),
        "-af",
        f"loudnorm=I={target_lufs:.1f}:TP=-1.5:LRA=11:print_format=json",
        "-f",
        "null",
        "-",
    ]
    p1 = subprocess.run(p1_cmd, capture_output=True, text=True)
    af_filter = f"loudnorm=I={target_lufs:.1f}:TP=-1.5:LRA=11"

    m = re.search(r"\{[^{}]*\"input_i\"[^{}]*\}", p1.stderr, re.DOTALL)
    if m:
        try:
            stats = json.loads(m.group(0))
            in_i = float(stats["input_i"])
            if math.isfinite(in_i) and in_i > -60.0:
                af_filter = (
                    f"loudnorm=I={target_lufs:.1f}:TP=-1.5:LRA=11:"
                    f"measured_I={stats['input_i']}:measured_LRA={stats['input_lra']}:"
                    f"measured_TP={stats['input_tp']}:measured_thresh={stats['input_thresh']}:"
                    f"offset={stats['target_offset']}:linear=true"
                )
        except Exception:
            pass

    p2_cmd = [
        ffmpeg_bin,
        "-y",
        "-i",
        str(src_audio),
        "-af",
        af_filter,
        "-ar",
        str(SR),
        "-ac",
        "2",
        "-c:a",
        "pcm_s16le",
        str(out_wav),
    ]
    subprocess.run(p2_cmd, capture_output=True, check=True)
    return out_wav


# =============================================================================
# TRILHA 2 — DARK AMBIENT / DRONE (-26 dB) ALTERNANDO POR CAPÍTULO
# =============================================================================

_CHAPTER_DRONE_PROFILES: dict[str, dict[str, object]] = {
    "cold_open_dread": {
        "freqs": (55.00, 82.41, 116.54, 220.00),  # A1 + E2 + Bb2 (trítono tenso)
        "lfo_hz": 0.19,
        "noise_gain": 0.08,
        "pulse_hz": 1.15,
    },
    "act1_unease": {
        "freqs": (65.41, 98.00, 155.56, 261.63),  # C2 + G2 + Eb3 (menor sombrio)
        "lfo_hz": 0.11,
        "noise_gain": 0.05,
        "pulse_hz": 0.0,
    },
    "act2_abyss": {
        "freqs": (48.99, 73.42, 110.00, 146.83),  # G1 + D2 + A2 + D3 (abismo grave)
        "lfo_hz": 0.08,
        "noise_gain": 0.11,
        "pulse_hz": 0.65,
    },
    "act3_climax": {
        "freqs": (58.27, 87.31, 123.47, 246.94),  # Bb1 + F2 + B2 (dissonância aguda)
        "lfo_hz": 0.24,
        "noise_gain": 0.12,
        "pulse_hz": 1.35,
    },
    "outro_hollow": {
        "freqs": (55.00, 110.00, 164.81, 220.00),  # Am vazio e suspenso
        "lfo_hz": 0.07,
        "noise_gain": 0.04,
        "pulse_hz": 0.0,
    },
}


def _synth_chapter_ambient_segment(
    n_samples: int,
    profile_name: str,
    seed: int,
) -> tuple[np.ndarray, np.ndarray]:
    cfg = _CHAPTER_DRONE_PROFILES.get(profile_name, _CHAPTER_DRONE_PROFILES["act1_unease"])
    freqs = cfg["freqs"]  # type: ignore[assignment]
    lfo_hz = float(cfg["lfo_hz"])  # type: ignore[arg-type]
    noise_gain = float(cfg["noise_gain"])  # type: ignore[arg-type]
    pulse_hz = float(cfg["pulse_hz"])  # type: ignore[arg-type]

    t = np.arange(n_samples, dtype=np.float32) / SR
    lfo = 0.68 + 0.32 * np.sin(math.tau * lfo_hz * t)

    sig_l = np.zeros(n_samples, dtype=np.float32)
    sig_r = np.zeros(n_samples, dtype=np.float32)
    for idx, f in enumerate(freqs):  # type: ignore[arg-type]
        det = 1.004 if idx % 2 == 0 else 0.996
        w = 0.34 if idx < 2 else 0.16
        drift = 1.0 + 0.0022 * np.sin(math.tau * (0.09 + 0.03 * idx) * t)
        sig_l += np.sin(math.tau * f * drift * t + idx * 0.4) * w
        sig_r += np.sin(math.tau * (f * det) * drift * t + idx * 0.9) * w

    # Textura de vento/sala filtrada
    rng = np.random.default_rng(seed)
    air = rng.normal(0.0, 1.0, n_samples).astype(np.float32)
    kernel = np.ones(48, dtype=np.float32) / 48.0
    air_l = np.convolve(air, kernel, mode="same") * noise_gain
    air_r = np.roll(air_l, int(0.017 * SR))

    if pulse_hz > 0.0:
        pulse = (0.72 + 0.28 * np.sin(math.tau * pulse_hz * t))
    else:
        pulse = 1.0

    out_l = (sig_l * lfo * pulse) + air_l
    out_r = (sig_r * lfo * pulse) + air_r
    return out_l, out_r


def build_chapter_ambient_track(
    manifest: ProjectManifest,
    out_wav: Path,
    ffmpeg_bin: str,
    ambient_db: float = LONG_AMBIENT_DB,
) -> Path:
    """Gera trilha contínua de Dark Ambient / Drone a -26 dB alternando timbre a cada capítulo."""
    total_dur = max(1.0, manifest.video_config.total_duration_sec)
    total_samples = int(round(total_dur * SR))
    left = np.zeros(total_samples, dtype=np.float32)
    right = np.zeros(total_samples, dtype=np.float32)

    # Verifica se o usuário colocou faixas customizadas em assets/music/terror_long/
    custom_dir = MUSIC_DIR / "terror_long"
    custom_files: list[Path] = []
    if custom_dir.exists():
        custom_files = sorted(list(custom_dir.glob("*.mp3")) + list(custom_dir.glob("*.wav")))

    xfade_sec = 2.4
    xfade_samples = int(xfade_sec * SR)

    for ch in manifest.chapters:
        s0 = max(0, int(round(ch.start_sec * SR)))
        s1 = min(total_samples, int(round(ch.end_sec * SR)))
        if ch.chapter_index == len(manifest.chapters) - 1:
            s1 = total_samples
        if s1 <= s0:
            continue

        # Estende início/fim para crossfade suave entre timbres dos capítulos
        ext_start = max(0, s0 - (xfade_samples // 2 if ch.chapter_index > 0 else 0))
        ext_end = min(total_samples, s1 + (xfade_samples // 2 if ch.chapter_index < len(manifest.chapters) - 1 else 0))
        seg_len = ext_end - ext_start

        if custom_files:
            chosen = custom_files[ch.chapter_index % len(custom_files)]
            seg_l, seg_r = _read_audio_as_stereo_float(ffmpeg_bin, chosen, target_samples=seg_len)
        else:
            seg_l, seg_r = _synth_chapter_ambient_segment(
                n_samples=seg_len,
                profile_name=ch.ambient_profile,
                seed=404 + ch.chapter_index * 71,
            )

        # Normaliza o segmento antes de aplicar o crossfade e calibração global -26 dB
        seg_rms = float(np.sqrt(np.mean(0.5 * (seg_l ** 2 + seg_r ** 2))) + 1e-6)
        seg_l /= seg_rms
        seg_r /= seg_rms

        env = np.ones(seg_len, dtype=np.float32)
        if ch.chapter_index > 0 and xfade_samples > 0:
            fi = min(xfade_samples, seg_len // 2)
            env[:fi] = np.sin(np.linspace(0.0, math.pi * 0.5, fi, dtype=np.float32)) ** 2
        if ch.chapter_index < len(manifest.chapters) - 1 and xfade_samples > 0:
            fo = min(xfade_samples, seg_len // 2)
            env[-fo:] = np.cos(np.linspace(0.0, math.pi * 0.5, fo, dtype=np.float32)) ** 2

        left[ext_start:ext_end] += seg_l * env
        right[ext_start:ext_end] += seg_r * env

    # Calibra RMS global exatamente para -26 dB (10 ** (-26 / 20))
    target_rms = 10.0 ** (ambient_db / 20.0)
    cur_rms = float(np.sqrt(np.mean(0.5 * (left ** 2 + right ** 2))) + 1e-8)
    scale = target_rms / cur_rms
    left *= scale
    right *= scale

    # Fade-in/out suaves nas extremidades do vídeo
    fi = min(total_samples, int(0.8 * SR))
    fo = min(total_samples, int(1.5 * SR))
    if fi > 0:
        f_in = np.linspace(0.0, 1.0, fi, dtype=np.float32)
        left[:fi] *= f_in
        right[:fi] *= f_in
    if fo > 0:
        f_out = np.linspace(1.0, 0.0, fo, dtype=np.float32)
        left[-fo:] *= f_out
        right[-fo:] *= f_out

    return _write_stereo_wav(out_wav, left, right)


# =============================================================================
# TRILHA 3 — SFX PONTUAIS (DISPARANDO 0.5s ANTES DA AÇÃO NARRADA)
# =============================================================================

def _synth_sfx(sfx_type: str, seed: int) -> tuple[np.ndarray, np.ndarray]:
    rng = np.random.default_rng(seed)

    if sfx_type == "footsteps":
        dur = 1.65
        n = int(dur * SR)
        out = np.zeros(n, dtype=np.float32)
        for step_i, st in enumerate((0.04, 0.55, 1.08)):
            s0 = int(st * SR)
            slen = int(0.18 * SR)
            t = np.arange(slen, dtype=np.float32) / SR
            thump = np.sin(math.tau * (95.0 - 40.0 * t / 0.18) * t) * np.exp(-24.0 * t)
            grit = rng.normal(0.0, 0.35, slen).astype(np.float32) * np.exp(-32.0 * t)
            end = min(n, s0 + slen)
            out[s0:end] += (thump * 0.75 + grit * 0.45)[: end - s0] * (0.85 if step_i % 2 == 0 else 0.70)
        return out * 0.85, out * 0.78

    if sfx_type == "knock":
        dur = 1.35
        n = int(dur * SR)
        out = np.zeros(n, dtype=np.float32)
        for kt in (0.04, 0.42, 0.80):
            s0 = int(kt * SR)
            klen = int(0.16 * SR)
            t = np.arange(klen, dtype=np.float32) / SR
            wood = (
                np.sin(math.tau * 155.0 * t) * 0.65
                + np.sin(math.tau * 310.0 * t) * 0.25
                + rng.normal(0.0, 0.15, klen).astype(np.float32)
            ) * np.exp(-26.0 * t)
            end = min(n, s0 + klen)
            out[s0:end] += wood[: end - s0]
        return out, out * 0.92

    if sfx_type == "door_creak":
        dur = 1.4
        n = int(dur * SR)
        t = np.arange(n, dtype=np.float32) / SR
        freq = 280.0 + 130.0 * np.sin(math.tau * 2.2 * t) + 90.0 * t
        creak = (
            np.sin(math.tau * freq * t) * 0.45
            + np.sin(math.tau * freq * 2.03 * t) * 0.28
        ) * np.minimum(1.0, t / 0.12) * np.exp(-1.7 * t)
        return creak * 0.8, creak * 0.9

    if sfx_type == "static":
        dur = 1.1
        n = int(dur * SR)
        t = np.arange(n, dtype=np.float32) / SR
        noise = rng.normal(0.0, 0.55, n).astype(np.float32)
        burst = np.minimum(1.0, t / 0.04) * np.minimum(1.0, (dur - t) / 0.18)
        mod = 0.55 + 0.45 * np.sin(math.tau * 14.0 * t)
        sig = noise * burst * mod * 0.55
        return sig, np.roll(sig, int(0.008 * SR))

    if sfx_type == "heartbeat":
        dur = 1.5
        n = int(dur * SR)
        out = np.zeros(n, dtype=np.float32)
        for bt, freq in ((0.03, 56.0), (0.28, 48.0), (0.88, 56.0), (1.13, 48.0)):
            s0 = int(bt * SR)
            blen = int(0.16 * SR)
            t = np.arange(blen, dtype=np.float32) / SR
            beat = np.sin(math.tau * freq * t) * np.sin(math.pi * t / 0.16)
            end = min(n, s0 + blen)
            out[s0:end] += beat[: end - s0] * 0.85
        return out, out

    if sfx_type == "whisper":
        dur = 1.5
        n = int(dur * SR)
        t = np.arange(n, dtype=np.float32) / SR
        w = rng.normal(0.0, 1.0, n).astype(np.float32)
        bp = np.diff(np.convolve(w, np.ones(12, dtype=np.float32) / 12.0, mode="same"), prepend=0.0)
        env = np.sin(math.pi * np.clip(t / dur, 0.0, 1.0)) * (0.6 + 0.4 * np.sin(math.tau * 5.0 * t))
        sig = bp * env * 1.4
        return sig * 0.9, np.roll(sig, int(0.015 * SR)) * 0.65

    if sfx_type == "glass_break":
        dur = 0.85
        n = int(dur * SR)
        t = np.arange(n, dtype=np.float32) / SR
        burst = rng.normal(0.0, 0.8, n).astype(np.float32) * np.exp(-9.0 * t)
        pings = sum(
            np.sin(math.tau * f * t) * np.exp(-11.0 * t) * 0.25
            for f in (2180.0, 3140.0, 4420.0)
        )
        sig = (burst * 0.45 + pings) * 0.75
        return sig, np.roll(sig, int(0.005 * SR))

    if sfx_type == "wind":
        dur = 2.0
        n = int(dur * SR)
        t = np.arange(n, dtype=np.float32) / SR
        raw = rng.normal(0.0, 1.0, n).astype(np.float32)
        smooth = np.convolve(raw, np.ones(64, dtype=np.float32) / 64.0, mode="same")
        env = np.sin(math.pi * np.clip(t / dur, 0.0, 1.0))
        sig = smooth * env * 1.2
        return sig, np.roll(sig, int(0.02 * SR))

    if sfx_type == "low_drone":
        dur = 2.4
        n = int(dur * SR)
        t = np.arange(n, dtype=np.float32) / SR
        env = np.sin(math.pi * np.clip(t / dur, 0.0, 1.0)) ** 1.4
        sub = (
            np.sin(math.tau * 55.0 * t) * 0.55
            + np.sin(math.tau * 82.41 * t) * 0.30
            + np.sin(math.tau * 110.0 * t) * 0.15
        )
        raw = rng.normal(0.0, 1.0, n).astype(np.float32)
        air = np.convolve(raw, np.ones(80, dtype=np.float32) / 80.0, mode="same") * 0.35
        sig_l = (sub + air) * env * 0.85
        sig_r = (np.sin(math.tau * 55.2 * t) * 0.55 + np.sin(math.tau * 82.1 * t) * 0.30 + np.roll(air, int(0.018 * SR))) * env * 0.85
        return sig_l, sig_r

    # stinger (default): riser + sub-hit dramático
    dur = 1.45
    n = int(dur * SR)
    t = np.arange(n, dtype=np.float32) / SR
    hit_t = np.maximum(0.0, t - 0.35)
    riser = np.sin(math.tau * (140.0 + 380.0 * (t / 0.35) ** 2) * t) * (t < 0.35) * (t / 0.35) * 0.45
    hit = np.sin(math.tau * (88.0 * np.exp(-3.5 * hit_t) + 38.0) * hit_t) * (t >= 0.35) * np.exp(-4.2 * hit_t) * 0.85
    screech = np.sin(math.tau * 740.0 * hit_t) * (t >= 0.35) * np.exp(-3.0 * hit_t) * 0.16
    sig = riser + hit + screech
    return sig, sig * 0.94


def build_sfx_track(
    manifest: ProjectManifest,
    out_wav: Path,
    ffmpeg_bin: str,
    enable_sfx: bool = False,
) -> Path:
    """Posiciona SFX pontuais exatamente em `scene.start_sec + cue.offset_sec` (silencioso por padrão)."""
    total_dur = max(1.0, manifest.video_config.total_duration_sec)
    total_samples = int(round(total_dur * SR))
    left = np.zeros(total_samples, dtype=np.float32)
    right = np.zeros(total_samples, dtype=np.float32)

    if not enable_sfx:
        return _write_stereo_wav(out_wav, left, right)

    for sc in manifest.scenes:
        for idx, cue in enumerate(sc.sfx):
            abs_t = max(0.0, sc.start_sec + cue.offset_sec)
            s0 = int(round(abs_t * SR))
            if s0 >= total_samples:
                continue

            custom_wav = SFX_DIR / f"{cue.type}.wav"
            custom_mp3 = SFX_DIR / f"{cue.type}.mp3"
            if custom_wav.exists():
                sfx_l, sfx_r = _read_audio_as_stereo_float(ffmpeg_bin, custom_wav)
            elif custom_mp3.exists():
                sfx_l, sfx_r = _read_audio_as_stereo_float(ffmpeg_bin, custom_mp3)
            else:
                sfx_l, sfx_r = _synth_sfx(cue.type, seed=sc.scene_id * 31 + idx)

            # Normaliza cada SFX para um nível equilibrado (-11 dBFS de pico, sem abafar a voz)
            pk = max(float(np.max(np.abs(sfx_l))), float(np.max(np.abs(sfx_r))), 1e-4)
            sfx_gain = 0.28 / pk
            end = min(total_samples, s0 + len(sfx_l))
            span = end - s0
            if span > 0:
                left[s0:end] += sfx_l[:span] * sfx_gain
                right[s0:end] += sfx_r[:span] * sfx_gain

    return _write_stereo_wav(out_wav, left, right)


def mix_three_tracks(
    ffmpeg_bin: str,
    voice_track: Path,
    ambient_track: Path,
    sfx_track: Path,
    out_master_wav: Path,
    total_duration: float,
) -> Path:
    """Mixa as 3 trilhas independentes preservando os níveis calibrados (normalize=0 + alimiter)."""
    out_master_wav.parent.mkdir(parents=True, exist_ok=True)
    cmd = [
        ffmpeg_bin,
        "-y",
        "-i",
        str(voice_track),
        "-i",
        str(ambient_track),
        "-i",
        str(sfx_track),
        "-filter_complex",
        "[0:a][1:a][2:a]amix=inputs=3:duration=first:dropout_transition=0:normalize=0,alimiter=limit=0.95[a_master]",
        "-map",
        "[a_master]",
        "-t",
        f"{total_duration:.3f}",
        "-ar",
        str(SR),
        "-ac",
        "2",
        "-c:a",
        "pcm_s16le",
        str(out_master_wav),
    ]
    subprocess.run(cmd, capture_output=True, check=True)
    return out_master_wav


def build_long_sound_design(
    manifest: ProjectManifest,
    narration_raw_audio: Path,
    work_dir: Path,
    ffmpeg_bin: str,
    enable_sfx: bool = False,
) -> SoundDesignResult:
    """Executa o pipeline completo de Sound Design em 3 trilhas e retorna os caminhos gerados."""
    tracks_dir = work_dir / "audio_tracks"
    tracks_dir.mkdir(parents=True, exist_ok=True)

    voice_wav = tracks_dir / "track_1_narration_lufs14.wav"
    ambient_wav = tracks_dir / "track_2_ambient_m26db.wav"
    sfx_wav = tracks_dir / "track_3_sfx.wav"
    master_wav = tracks_dir / "audio_master.wav"

    normalize_voice_lufs(
        ffmpeg_bin=ffmpeg_bin,
        src_audio=narration_raw_audio,
        out_wav=voice_wav,
        target_lufs=manifest.video_config.target_lufs,
    )
    build_chapter_ambient_track(
        manifest=manifest,
        out_wav=ambient_wav,
        ffmpeg_bin=ffmpeg_bin,
        ambient_db=manifest.video_config.ambient_db,
    )
    build_sfx_track(
        manifest=manifest,
        out_wav=sfx_wav,
        ffmpeg_bin=ffmpeg_bin,
        enable_sfx=enable_sfx,
    )
    mix_three_tracks(
        ffmpeg_bin=ffmpeg_bin,
        voice_track=voice_wav,
        ambient_track=ambient_wav,
        sfx_track=sfx_wav,
        out_master_wav=master_wav,
        total_duration=manifest.video_config.total_duration_sec,
    )

    return SoundDesignResult(
        voice_track=voice_wav,
        ambient_track=ambient_wav,
        sfx_track=sfx_wav,
        master_audio=master_wav,
    )
