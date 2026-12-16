"""Compositor de vídeo vertical 9:16 em FFmpeg (movimento Ken Burns suave, Card Reddit, Legendas .ASS e Áudio)."""

from __future__ import annotations

import json
import math
import os
import random
import re
import shutil
import struct
import subprocess
import unicodedata
import wave
from pathlib import Path

import numpy as np
from PIL import Image

from src.config import (
    LONG_CROSSFADE_SEC,
    LONG_VIDEO_FPS,
    LONG_VIDEO_HEIGHT,
    LONG_VIDEO_WIDTH,
    MUSIC_DIR,
    VIDEO_FPS,
    VIDEO_HEIGHT,
    VIDEO_WIDTH,
)
from src.project_manifest import ProjectManifest
from src.sound_designer import SR, SoundDesignResult, _synth_sfx, _write_stereo_wav
from src.story_adapter import AdaptedScript
from src.tts_generator import LongNarrationResult, NarrationResult


_ASS_VALID_TAG_RE = re.compile(
    r"\{(?:\\[a-zA-Z0-9]+(?:\([^)]*\)|&H[0-9A-Fa-f]{6,8}&?|[0-9.-]*))+\}"
)


def _normalize_ass_tag_block(block: str) -> str:
    """Padroniza tags ASS (ex: `{\\\\c&H00BBGGRR&}` -> `{\\1c&HBBGGRR&}`) para nunca vazar texto na tela."""
    fixed = block.replace("\\\\", "\\")
    fixed = re.sub(
        r"\\1?c&H([0-9A-Fa-f]{6,8})&?",
        lambda m: f"\\1c&H{m.group(1)[-6:].upper()}&",
        fixed,
    )
    return fixed


_ASS_CTRL_NOISE_RE = re.compile(
    r"[\x00-\x08\x0b\x0c\x0e-\x1f\x7f-\x9f\u00ad\u200b-\u200f\u202a-\u202e\u2060\ufeff\ufffd]+"
)
_ASS_NON_PT_SCRIPT_RE = re.compile(
    r"[\u0370-\u1dff\u2190-\u2bff\u3001-\u9fff\uac00-\ud7af\uf900-\ufaff\uff00-\uffef]+"
)


def sanitize_ass_file(ass_path: Path) -> Path:
    """Garante que o arquivo .ASS tenha estilos válidos e nenhuma tag/barra/ruído exibido como texto."""
    if not ass_path.exists():
        return ass_path

    raw_lines = ass_path.read_text(encoding="utf-8-sig", errors="replace").splitlines()
    out_lines: list[str] = []
    for line in raw_lines:
        if line.startswith("Style:"):
            # Corrige cores estilo `&H00382BFF&` -> `&H00382BFF` no cabeçalho V4+ Styles
            out_lines.append(re.sub(r"&H([0-9A-Fa-f]{6,8})&", r"&H\1", line))
            continue

        if line.startswith("Dialogue:"):
            parts = line.split(",", 9)
            if len(parts) == 10:
                payload = parts[9]
                # Normaliza blocos válidos em dupla barra antes de separar tokens
                payload = payload.replace("{\\\\", "{\\")
                chunks: list[str] = []
                last = 0
                for m in _ASS_VALID_TAG_RE.finditer(payload):
                    plain = unicodedata.normalize("NFC", payload[last:m.start()])
                    plain = _ASS_CTRL_NOISE_RE.sub("", plain)
                    plain = _ASS_NON_PT_SCRIPT_RE.sub("", plain)
                    plain = re.sub(r"\{[^}]*\}", "", plain)
                    plain = re.sub(r"[\\/{}*|]+", "", plain)
                    plain = re.sub(r"-{2,}", "", plain)
                    plain = plain.replace("_", " ")
                    chunks.append(plain)
                    chunks.append(_normalize_ass_tag_block(m.group(0)))
                    last = m.end()
                tail = unicodedata.normalize("NFC", payload[last:])
                tail = _ASS_CTRL_NOISE_RE.sub("", tail)
                tail = _ASS_NON_PT_SCRIPT_RE.sub("", tail)
                tail = re.sub(r"\{[^}]*\}", "", tail)
                tail = re.sub(r"[\\/{}*|]+", "", tail)
                tail = re.sub(r"-{2,}", "", tail)
                tail = tail.replace("_", " ")
                chunks.append(tail)
                parts[9] = re.sub(r"\s{2,}", " ", "".join(chunks)).strip()
                out_lines.append(",".join(parts))
                continue

        out_lines.append(line)

    ass_path.write_text("\n".join(out_lines) + "\n", encoding="utf-8-sig")
    return ass_path


def find_ffmpeg_binaries() -> tuple[str, str]:
    """Localiza ffmpeg e ffprobe mesmo se o terminal atual ainda não recarregou o PATH do Windows."""
    ffmpeg = shutil.which("ffmpeg")
    ffprobe = shutil.which("ffprobe")
    if ffmpeg and ffprobe:
        return ffmpeg, ffprobe

    local_app = Path(os.environ.get("LOCALAPPDATA", ""))
    search_roots = [
        local_app / "Microsoft" / "WinGet" / "Links",
        local_app / "Microsoft" / "WinGet" / "Packages",
    ]
    for root in search_roots:
        if not root.exists():
            continue
        found_ff = list(root.rglob("ffmpeg.exe"))
        found_fp = list(root.rglob("ffprobe.exe"))
        if found_ff and found_fp:
            return str(found_ff[0]), str(found_fp[0])

    raise FileNotFoundError(
        "FFmpeg não encontrado! Instale com: winget install -e --id Gyan.FFmpeg"
    )


def _generate_default_bgm_wav(
    out_wav: Path,
    duration_sec: float,
    bgm_style: str = "lofi_light",
) -> Path:
    """Gera trilha atmosférica específica para cada um dos 4 canais (livre de direitos autorais)."""
    sample_rate = 44100
    total_samples = int((duration_sec + 0.5) * sample_rate)
    buf = bytearray(total_samples * 2)
    two_pi = 2.0 * math.pi

    if bgm_style == "horror_drone":
        # Drone sombrio em Ré menor com batimento dissonante lento + pulso cardíaco + impacto grave inicial
        for i in range(total_samples):
            t = i / sample_rate
            lfo = 0.65 + 0.35 * math.sin(two_pi * 0.14 * t)
            drone = (
                math.sin(two_pi * 73.42 * t) * 0.42
                + math.sin(two_pi * 77.78 * t) * 0.24
                + math.sin(two_pi * 146.83 * t) * 0.18
                + math.sin(two_pi * 220.00 * t + math.sin(two_pi * 0.25 * t)) * 0.10
            ) * lfo * 0.24

            # Batida cardíaca sutil a cada 1.25s
            hb_phase = t % 1.25
            hb = 0.0
            if hb_phase < 0.12:
                hb = math.sin(two_pi * 52.0 * hb_phase) * math.sin(math.pi * (hb_phase / 0.12)) * 0.28
            elif 0.22 <= hb_phase < 0.34:
                p2 = hb_phase - 0.22
                hb = math.sin(two_pi * 46.0 * p2) * math.sin(math.pi * (p2 / 0.12)) * 0.18

            # Impacto cinematográfico grave nos primeiros 0.45s
            boom = 0.0
            if t < 0.45:
                boom = math.sin(two_pi * (85.0 - 45.0 * (t / 0.45)) * t) * (1.0 - t / 0.45) * 0.55

            val = drone + hb + boom
            if duration_sec - t < 0.9:
                val *= max(0.0, (duration_sec - t) / 0.9)
            struct.pack_into("<h", buf, i * 2, max(-32767, min(32767, int(val * 32767))))

    elif bgm_style == "folklore_mystery":
        # Clima noturno misterioso (Lá menor harmônico) + percussão grave inicial
        chords = [
            (110.00, 164.81, 220.00, 261.63),
            (103.83, 164.81, 207.65, 246.94),
            (87.31, 130.81, 174.61, 220.00),
            (110.00, 146.83, 220.00, 261.63),
        ]
        bar_sec = 5.0
        for i in range(total_samples):
            t = i / sample_rate
            freqs = chords[int(t / bar_sec) % len(chords)]
            local_t = t % bar_sec
            env = min(1.0, local_t / 0.6) * min(1.0, (bar_sec - local_t) / 0.6)
            val = sum(math.sin(two_pi * f * t) for f in freqs) * 0.25 * env * 0.20
            if t < 0.30:
                val += math.sin(two_pi * 92.0 * t) * (1.0 - t / 0.30) * 0.50
            if duration_sec - t < 0.9:
                val *= max(0.0, (duration_sec - t) / 0.9)
            struct.pack_into("<h", buf, i * 2, max(-32767, min(32767, int(val * 32767))))

    elif bgm_style == "apocalypse_tension":
        # Pulso pós-apocalíptico tenso + bip duplo de transmissão de rádio no início
        for i in range(total_samples):
            t = i / sample_rate
            pulse = 0.55 + 0.45 * abs(math.sin(math.pi * 1.0 * t))
            pad = (
                math.sin(two_pi * 82.41 * t) * 0.40
                + math.sin(two_pi * 123.47 * t) * 0.28
                + math.sin(two_pi * 164.81 * t) * 0.18
                + math.sin(two_pi * 174.61 * t) * 0.14
            ) * pulse * 0.22

            beep = 0.0
            if 0.02 <= t < 0.11 or 0.16 <= t < 0.25:
                beep = math.sin(two_pi * 1040.0 * t) * 0.28

            val = pad + beep
            if duration_sec - t < 0.9:
                val *= max(0.0, (duration_sec - t) / 0.9)
            struct.pack_into("<h", buf, i * 2, max(-32767, min(32767, int(val * 32767))))

    else:
        # lofi_light (Canal de Relatos)
        chords = [
            (220.00, 261.63, 329.63, 392.00),
            (174.61, 220.00, 261.63, 329.63),
            (130.81, 196.00, 246.94, 329.63),
            (196.00, 246.94, 293.66, 329.63),
        ]
        bar_sec = 4.0
        for i in range(total_samples):
            t = i / sample_rate
            freqs = chords[int(t / bar_sec) % len(chords)]
            local_t = t % bar_sec
            env = min(1.0, local_t / 0.35) * min(1.0, (bar_sec - local_t) / 0.35)
            val = sum(math.sin(two_pi * f * t) * 0.25 for f in freqs) * env * 0.16
            if t < 0.11:
                pop_freq = 360.0 + (t / 0.11) * 420.0
                val += math.sin(two_pi * pop_freq * t) * math.sin(math.pi * (t / 0.11)) * 0.55
            if duration_sec - t < 0.8:
                val *= max(0.0, (duration_sec - t) / 0.8)
            struct.pack_into("<h", buf, i * 2, max(-32767, min(32767, int(val * 32767))))

    with wave.open(str(out_wav), "wb") as wf:
        wf.setnchannels(1)
        wf.setsampwidth(2)
        wf.setframerate(sample_rate)
        wf.writeframes(buf)

    return out_wav


def render_scene_clip(
    ffmpeg_bin: str,
    image_path: Path,
    duration_sec: float,
    scene_idx: int,
    out_clip: Path,
) -> Path:
    """Renderiza uma cena individual com efeito Ken Burns suave (upscale 2x antes do zoompan evita tremor)."""
    frames = max(15, int(round(duration_sec * VIDEO_FPS)) + 2)
    if scene_idx % 2 == 1:
        # Zoom-in cinematográfico suave
        z_expr = "min(zoom+0.00085,1.16)"
    else:
        # Zoom-out cinematográfico suave
        z_expr = "if(eq(on,1),1.16,max(1.00,zoom-0.00085))"

    vf = (
        f"scale={VIDEO_WIDTH * 2}:{VIDEO_HEIGHT * 2},"
        f"zoompan=z='{z_expr}':"
        f"x='iw/2-(iw/zoom/2)':y='ih/2-(ih/zoom/2)':"
        f"d={frames}:s={VIDEO_WIDTH}x{VIDEO_HEIGHT}:fps={VIDEO_FPS},"
        "eq=saturation=1.06:contrast=1.03,"
        "format=yuv420p"
    )

    cmd = [
        ffmpeg_bin,
        "-y",
        "-loop",
        "1",
        "-i",
        str(image_path),
        "-vf",
        vf,
        "-t",
        f"{duration_sec:.3f}",
        "-r",
        str(VIDEO_FPS),
        "-c:v",
        "libx264",
        "-preset",
        "veryfast",
        "-crf",
        "18",
        "-an",
        str(out_clip),
    ]
    subprocess.run(cmd, capture_output=True, check=True)
    return out_clip


_SHORT_FOOTSTEPS_BEATS: frozenset[str] = frozenset(
    {
        "investigate_darkness", "flee_escape", "walk_patrol", "descend_flashlight",
        "search_look", "approach_abandoned_house", "approach_ring_bell",
        "street_stalker_following", "handover_and_flee_house",
    }
)
_SHORT_ENTITY_REVEAL_BEATS: frozenset[str] = frozenset(
    {
        "monster_or_stalker_reveal", "intruder_on_couch_reveal", "bed_intruder_reveal",
        "ring_bell_door_opens_reveal", "captive_reveal", "mirror_scare",
        "under_bed_claw_reach", "under_bed_ominous_ending", "bus_driver_turns_climax",
    }
)
_SHORT_OUTDOOR_WIND_ENVS: frozenset[str] = frozenset(
    {"woods_basement", "roadside_car_night", "house_exterior", "street_night_bus"}
)
_SHORT_FOOTSTEPS_RE = re.compile(
    r"\b(?:passos|caminh\w*|andando|corri|correndo|fugi\w*|desci|escada)\b",
    re.IGNORECASE,
)
_SHORT_DOOR_CREAK_RE = re.compile(
    r"\b(?:rang\w*|porta\s+(?:abriu|se\s+abriu|fechou|bateu)|entreaberta)\b",
    re.IGNORECASE,
)
_SHORT_WIND_RE = re.compile(
    r"\b(?:vento|ventania|neblina|floresta|mata|tempestade|frio|escuro)\b",
    re.IGNORECASE,
)
_SHORT_WHISPER_RE = re.compile(r"\b(?:sussurr\w*|sibilou)\b", re.IGNORECASE)
_SHORT_GLASS_RE = re.compile(
    r"\b(?:vidro\s+quebr\w*|estilha[çc]\w*|quebrou\s+a\s+janela)\b",
    re.IGNORECASE,
)
_SHORT_STATIC_RE = re.compile(
    r"\b(?:est[áa]tica|chiado|televis[ãa]o|tv\s+pisc\w*)\b",
    re.IGNORECASE,
)


def _mix_short_sfx_event(
    left: np.ndarray,
    right: np.ndarray,
    total_samples: int,
    sfx_type: str,
    abs_time_sec: float,
    gain: float,
    seed: int,
) -> bool:
    s0 = int(round(max(0.0, abs_time_sec) * SR))
    if s0 >= total_samples:
        return False
    sfx_l, sfx_r = _synth_sfx(sfx_type, seed=seed)
    pk = max(float(np.max(np.abs(sfx_l))), float(np.max(np.abs(sfx_r))), 1e-4)
    scale = gain / pk
    end = min(total_samples, s0 + len(sfx_l))
    span = end - s0
    if span <= 0:
        return False
    left[s0:end] += sfx_l[:span] * scale
    right[s0:end] += sfx_r[:span] * scale
    return True


def build_short_sfx_track(
    script: AdaptedScript,
    scene_durations: list[float],
    total_duration: float,
    out_wav: Path,
    directives: list[dict] | None = None,
    channel_key: str = "relatos",
    hook_duration: float = 0.0,
) -> Path | None:
    """Sintetiza faixa estéreo de SFX pontuais para Shorts sincronizada com `overlay_cue` e eventos da cena."""
    total_dur = max(0.5, float(total_duration))
    total_samples = int(round(total_dur * SR))
    left = np.zeros(total_samples, dtype=np.float32)
    right = np.zeros(total_samples, dtype=np.float32)

    is_horror = channel_key in ("terror", "lendas", "apocalipse")
    gain_mult = 1.0 if is_horror else 0.75
    dir_list = directives or []
    triggered = 0
    last_drone_t = -10.0
    last_wind_t = -10.0
    cursor = 0.0

    for idx, sc in enumerate(script.scenes):
        dur = float(scene_durations[idx]) if idx < len(scene_durations) else 4.0
        scene_start = cursor
        if idx == 0 and hook_duration > 0.0 and dur > hook_duration + 0.6:
            action_base = scene_start + min(hook_duration * 0.5, 0.8)
        else:
            action_base = scene_start

        d_item = dir_list[idx] if idx < len(dir_list) and isinstance(dir_list[idx], dict) else {}
        cfg = sc.shot_config if isinstance(sc.shot_config, dict) else {}
        env_id = str(d_item.get("env_id") or cfg.get("env_id") or "")
        beat = str(d_item.get("action_beat") or cfg.get("action_beat") or "")
        overlay_cue = str(d_item.get("overlay_cue") or cfg.get("overlay_cue") or "")
        door_state = str(d_item.get("door_state") or cfg.get("door_state") or "")
        weather = str(d_item.get("weather") or cfg.get("weather") or "")
        extras = set(d_item.get("extras") or cfg.get("extras") or ())
        narr = str(getattr(sc, "narration", "") or "")

        seed_base = (idx + 1) * 97
        scene_events: list[tuple[str, float, float]] = []

        if overlay_cue == "heartbeat":
            scene_events.append(("heartbeat", action_base + 0.10, 0.26 * gain_mult))
        has_knock = overlay_cue == "sound_knock" or door_state == "pounding"
        if has_knock:
            scene_events.append(("knock", action_base + 0.15, 0.30 * gain_mult))

        has_entity_appearance = (
            is_horror
            and (
                beat in _SHORT_ENTITY_REVEAL_BEATS
                or "entity" in extras
                or "threat_present" in extras
            )
        )
        if has_entity_appearance:
            scene_events.append(("stinger", action_base + 0.05, 0.26 * gain_mult))

        if beat in _SHORT_FOOTSTEPS_BEATS or _SHORT_FOOTSTEPS_RE.search(narr):
            scene_events.append(("footsteps", action_base + 0.25, 0.22 * gain_mult))

        if not has_knock and (door_state in ("creaking", "open_dark") or _SHORT_DOOR_CREAK_RE.search(narr)):
            scene_events.append(("door_creak", action_base + 0.20, 0.20 * gain_mult))

        if _SHORT_WHISPER_RE.search(narr) and is_horror:
            scene_events.append(("whisper", action_base + 0.22, 0.18))
        if _SHORT_GLASS_RE.search(narr):
            scene_events.append(("glass_break", action_base + 0.18, 0.24 * gain_mult))
        if _SHORT_STATIC_RE.search(narr):
            scene_events.append(("static", action_base + 0.12, 0.18 * gain_mult))

        has_wind_ctx = (
            env_id in _SHORT_OUTDOOR_WIND_ENVS
            or weather in ("fog", "rain")
            or bool(_SHORT_WIND_RE.search(narr))
        )
        if has_wind_ctx and (scene_start - last_wind_t) >= 3.5:
            scene_events.append(("wind", scene_start, 0.15 * gain_mult))
            last_wind_t = scene_start
        if is_horror and (has_wind_ctx or has_entity_appearance) and (scene_start - last_drone_t) >= 4.0:
            scene_events.append(("low_drone", scene_start + 0.15, 0.16))
            last_drone_t = scene_start

        for ev_i, (sfx_t, t_sec, g_val) in enumerate(scene_events):
            if _mix_short_sfx_event(left, right, total_samples, sfx_t, t_sec, g_val, seed=seed_base + ev_i):
                triggered += 1

        cursor += dur

    if triggered == 0:
        return None
    left = np.clip(left, -0.95, 0.95)
    right = np.clip(right, -0.95, 0.95)
    return _write_stereo_wav(out_wav, left, right)


def compose_final_video(
    script: AdaptedScript,
    scene_images: list[Path] | None,
    reddit_card_path: Path,
    narration: NarrationResult,
    work_dir: Path,
    ffmpeg_bin: str,
    use_bgm: bool = True,
    bgm_style: str = "lofi_light",
    channel_key: str = "relatos",
    visual_style: str = "lowpoly3d",
) -> Path:
    """Renderiza os visuais (3D Low-Poly PS1, Flat 2.5D ou Cenas Lego), sobrepõe Card + Legendas .ASS e mixa áudio."""
    raw_slideshow = work_dir / "slideshow_raw.mp4"

    if visual_style == "lowpoly3d":
        from src.lowpoly3d_animator import render_lowpoly3d_slideshow

        render_lowpoly3d_slideshow(
            script=script,
            scene_durations=narration.scene_durations,
            audio_path=narration.audio_path,
            out_slideshow_mp4=raw_slideshow,
            ffmpeg_bin=ffmpeg_bin,
            channel_key=channel_key,
        )
    elif visual_style == "flat25d":
        from src.flat25d_animator import render_flat25d_slideshow

        render_flat25d_slideshow(
            script=script,
            scene_durations=narration.scene_durations,
            audio_path=narration.audio_path,
            out_slideshow_mp4=raw_slideshow,
            ffmpeg_bin=ffmpeg_bin,
            channel_key=channel_key,
        )
    elif visual_style == "depth25d":
        if not scene_images:
            raise ValueError("scene_images é obrigatório quando visual_style='depth25d'.")
        from src.depth25d_animator import (
            choose_depth_camera_motion,
            estimate_depth_map,
            render_depth25d_clip,
        )

        clips_dir = work_dir / "scene_clips"
        depths_dir = work_dir / "depths"
        clips_dir.mkdir(parents=True, exist_ok=True)
        depths_dir.mkdir(parents=True, exist_ok=True)

        n_sc = len(scene_images)
        xfade_short = 0.25 if n_sc > 1 else 0.0
        is_horror = channel_key in ("terror", "lendas", "apocalipse")
        clip_paths = []
        display_durations: list[float] = []
        prev_motion = ""

        for idx, (img_path, dur) in enumerate(zip(scene_images, narration.scene_durations), start=1):
            depth_path = estimate_depth_map(img_path, depths_dir / f"depth_{idx:02d}.png")
            motion = choose_depth_camera_motion(scene_idx=idx, prev_motion=prev_motion)
            prev_motion = motion
            extra_tail = xfade_short if (n_sc > 1 and idx < n_sc) else 0.0
            render_dur = round(float(dur) + extra_tail, 3)

            clip_out = clips_dir / f"clip_depth_{idx:02d}.mp4"
            print(f"  -> Renderizando Depth 2.5D cena {idx}/{n_sc} ({dur:.1f}s | {motion})...")
            render_depth25d_clip(
                ffmpeg_bin=ffmpeg_bin,
                image_path=img_path,
                depth_path=depth_path,
                duration_sec=render_dur,
                camera_motion=motion,
                scene_idx=idx,
                out_clip=clip_out,
                width=VIDEO_WIDTH,
                height=VIDEO_HEIGHT,
                fps=VIDEO_FPS,
                is_horror=is_horror,
            )
            clip_paths.append(clip_out)
            display_durations.append(float(dur))

        if n_sc == 1:
            shutil.copy2(clip_paths[0], raw_slideshow)
        elif n_sc <= 12:
            _xfade_clip_batch(
                ffmpeg_bin=ffmpeg_bin,
                clip_paths=clip_paths,
                display_durations=display_durations,
                crossfade_sec=xfade_short,
                out_mp4=raw_slideshow,
                script_path=clips_dir / "xfade_short_depth.txt",
                fps=VIDEO_FPS,
            )
        else:
            batch_outputs: list[Path] = []
            batch_durations: list[float] = []
            for b_idx, start in enumerate(range(0, n_sc, 12), start=1):
                sub_clips = clip_paths[start : start + 12]
                sub_durs = display_durations[start : start + 12]
                b_out = clips_dir / f"short_depth_batch_{b_idx:02d}.mp4"
                _xfade_clip_batch(
                    ffmpeg_bin=ffmpeg_bin,
                    clip_paths=sub_clips,
                    display_durations=sub_durs,
                    crossfade_sec=xfade_short,
                    out_mp4=b_out,
                    script_path=clips_dir / f"xfade_short_batch_{b_idx:02d}.txt",
                    fps=VIDEO_FPS,
                )
                batch_outputs.append(b_out)
                batch_durations.append(round(sum(sub_durs), 3))
            _xfade_clip_batch(
                ffmpeg_bin=ffmpeg_bin,
                clip_paths=batch_outputs,
                display_durations=batch_durations,
                crossfade_sec=xfade_short,
                out_mp4=raw_slideshow,
                script_path=clips_dir / "xfade_short_master.txt",
                fps=VIDEO_FPS,
            )
    else:
        if not scene_images:
            raise ValueError("scene_images é obrigatório quando visual_style='lego'.")
        clips_dir = work_dir / "scene_clips"
        clips_dir.mkdir(parents=True, exist_ok=True)

        clip_paths: list[Path] = []
        for idx, (img_path, dur) in enumerate(zip(scene_images, narration.scene_durations), start=1):
            clip_out = clips_dir / f"clip_{idx:02d}.mp4"
            print(f"  -> Animando cena Lego {idx}/{len(scene_images)} ({dur:.1f}s)...")
            render_scene_clip(ffmpeg_bin, img_path, dur, idx, clip_out)
            clip_paths.append(clip_out)

        concat_list = clips_dir / "clips_concat.txt"
        concat_lines = [f"file '{p.resolve().as_posix()}'" for p in clip_paths]
        concat_list.write_text("\n".join(concat_lines) + "\n", encoding="utf-8")

        subprocess.run(
            [
                ffmpeg_bin,
                "-y",
                "-f",
                "concat",
                "-safe",
                "0",
                "-i",
                str(concat_list),
                "-c",
                "copy",
                str(raw_slideshow),
            ],
            capture_output=True,
            check=True,
        )

    # Verifica se há MP3/WAV customizado em assets/music/<canal>/ ou assets/music/
    bgm_file: Path | None = None
    if use_bgm:
        ch_music_dir = MUSIC_DIR / channel_key
        custom_tracks = []
        if ch_music_dir.exists():
            custom_tracks = list(ch_music_dir.glob("*.mp3")) + list(ch_music_dir.glob("*.wav"))
        if not custom_tracks:
            custom_tracks = list(MUSIC_DIR.glob("*.mp3")) + list(MUSIC_DIR.glob("*.wav"))
        if custom_tracks:
            bgm_file = random.choice(custom_tracks)
        else:
            from src.music_composer import generate_channel_score

            bgm_file = generate_channel_score(
                out_wav=work_dir / f"score_{channel_key}.wav",
                total_duration=narration.total_duration,
                channel_key=channel_key,
            )

    # Copia card para work_dir caso não esteja lá (permite caminhos relativos limpos no filtro FFmpeg!)
    local_card = work_dir / "reddit_card.png"
    if reddit_card_path.resolve() != local_card.resolve():
        shutil.copy2(reddit_card_path, local_card)

    card_end = max(2.6, narration.hook_duration + 0.25)
    final_mp4 = work_dir / "video_final.mp4"
    sanitize_ass_file(work_dir / "captions.ass")

    directives_data: list[dict] | None = None
    directives_json = work_dir / "directives_25d.json"
    if directives_json.exists():
        try:
            loaded = json.loads(directives_json.read_text(encoding="utf-8"))
            if isinstance(loaded, dict) and isinstance(loaded.get("directives"), list):
                directives_data = loaded["directives"]
        except Exception:
            directives_data = None

    sfx_file = build_short_sfx_track(
        script=script,
        scene_durations=narration.scene_durations,
        total_duration=narration.total_duration,
        out_wav=work_dir / "sfx_shorts.wav",
        directives=directives_data,
        channel_key=channel_key,
        hook_duration=narration.hook_duration,
    )

    # Rodamos o FFmpeg com cwd=work_dir para usar nomes relativos sem problemas com ':' ou espaços no Windows
    if visual_style == "lowpoly3d":
        v_filter = (
            f"[0:v]split=2[v_main][v_bg];"
            f"[v_bg]boxblur=10:2,eq=brightness=-0.16:contrast=0.92[v_blur];"
            f"[v_main][v_blur]overlay=enable='between(t,0,{card_end:.2f})'[v_dim];"
            f"[v_dim][1:v]overlay=x=(W-w)/2:y=220:enable='between(t,0,{card_end:.2f})'[v_card];"
            f"[v_card]ass=captions.ass[v_out]"
        )
    else:
        v_filter = (
            f"[0:v][1:v]overlay=x=(W-w)/2:y=220:enable='between(t,0,{card_end:.2f})'[v_card];"
            f"[v_card]ass=captions.ass[v_out]"
        )

    if bgm_file is not None:
        local_bgm = work_dir / f"bgm_source{bgm_file.suffix}"
        if bgm_file.resolve() != local_bgm.resolve():
            shutil.copy2(bgm_file, local_bgm)
        # Volume encorpado de tensão + Sidechain Ducking suave (música sobe nas pausas/transições e abraça a voz!)
        bgm_vol = 0.56 if channel_key in ("terror", "lendas", "apocalipse") else 0.34
        cmd = [
            ffmpeg_bin,
            "-y",
            "-i",
            "slideshow_raw.mp4",
            "-i",
            "reddit_card.png",
            "-i",
            "narration.mp3",
            "-i",
            local_bgm.name,
        ]
        if sfx_file is not None:
            cmd.extend(["-i", sfx_file.name])
            filter_complex = (
                f"{v_filter};"
                f"[2:a]volume=1.12,asplit=2[voice][sc];"
                f"[3:a]aloop=loop=-1:size=2e+09,atrim=0:{narration.total_duration:.2f},volume={bgm_vol}[bgm_raw];"
                f"[bgm_raw][sc]sidechaincompress=threshold=0.035:ratio=2.8:attack=25:release=360[bgm_duck];"
                f"[4:a]atrim=0:{narration.total_duration:.2f},volume=0.85[sfx_a];"
                f"[voice][bgm_duck][sfx_a]amix=inputs=3:duration=first:dropout_transition=0:normalize=0,alimiter=limit=0.95[a_out]"
            )
        else:
            filter_complex = (
                f"{v_filter};"
                f"[2:a]volume=1.12,asplit=2[voice][sc];"
                f"[3:a]aloop=loop=-1:size=2e+09,atrim=0:{narration.total_duration:.2f},volume={bgm_vol}[bgm_raw];"
                f"[bgm_raw][sc]sidechaincompress=threshold=0.035:ratio=2.8:attack=25:release=360[bgm_duck];"
                f"[voice][bgm_duck]amix=inputs=2:duration=first:normalize=0,alimiter=limit=0.95[a_out]"
            )
        cmd.extend([
            "-filter_complex",
            filter_complex,
            "-map",
            "[v_out]",
            "-map",
            "[a_out]",
            "-t",
            f"{narration.total_duration:.2f}",
            "-c:v",
            "libx264",
            "-preset",
            "medium",
            "-crf",
            "19",
            "-pix_fmt",
            "yuv420p",
            "-c:a",
            "aac",
            "-b:a",
            "192k",
            "-movflags",
            "+faststart",
            "video_final.mp4",
        ])
    elif sfx_file is not None:
        filter_complex = (
            f"{v_filter};"
            f"[2:a]volume=1.12[voice];"
            f"[3:a]atrim=0:{narration.total_duration:.2f},volume=0.85[sfx_a];"
            f"[voice][sfx_a]amix=inputs=2:duration=first:dropout_transition=0:normalize=0,alimiter=limit=0.95[a_out]"
        )
        cmd = [
            ffmpeg_bin,
            "-y",
            "-i",
            "slideshow_raw.mp4",
            "-i",
            "reddit_card.png",
            "-i",
            "narration.mp3",
            "-i",
            sfx_file.name,
            "-filter_complex",
            filter_complex,
            "-map",
            "[v_out]",
            "-map",
            "[a_out]",
            "-t",
            f"{narration.total_duration:.2f}",
            "-c:v",
            "libx264",
            "-preset",
            "medium",
            "-crf",
            "19",
            "-pix_fmt",
            "yuv420p",
            "-c:a",
            "aac",
            "-b:a",
            "192k",
            "-movflags",
            "+faststart",
            "video_final.mp4",
        ]
    else:
        cmd = [
            ffmpeg_bin,
            "-y",
            "-i",
            "slideshow_raw.mp4",
            "-i",
            "reddit_card.png",
            "-i",
            "narration.mp3",
            "-filter_complex",
            v_filter,
            "-map",
            "[v_out]",
            "-map",
            "2:a",
            "-t",
            f"{narration.total_duration:.2f}",
            "-c:v",
            "libx264",
            "-preset",
            "medium",
            "-crf",
            "19",
            "-pix_fmt",
            "yuv420p",
            "-c:a",
            "aac",
            "-b:a",
            "192k",
            "-movflags",
            "+faststart",
            "video_final.mp4",
        ]

    res = subprocess.run(cmd, cwd=str(work_dir), capture_output=True, text=True)
    if res.returncode != 0:
        raise RuntimeError(f"Erro na renderização final do FFmpeg:\n{res.stderr[-1500:]}")

    # Salva kit de postagem (copy pronta para YouTube Shorts, Instagram Reels e TikTok)
    copy_txt = work_dir / "post_copy.txt"
    tags_str = " ".join(script.hashtags)
    copy_content = (
        "=== YOUTUBE SHORTS ===\n"
        f"Título: {script.youtube_title} #shorts\n"
        f"Descrição:\n{script.caption_text}\n\n{tags_str}\n\n"
        "=== INSTAGRAM REELS & TIKTOK ===\n"
        f"{script.caption_text}\n\n{tags_str}\n"
    )
    copy_txt.write_text(copy_content, encoding="utf-8")

    return final_mp4


# =============================================================================
# MODO LONGO (16:9) — MOVIMENTO DE CÂMERA + CROSSFADE 0.4s + MIX 3 TRILHAS
# =============================================================================

def build_long_camera_zoompan_exprs(
    camera_motion: str,
    frames: int,
    scene_idx: int = 1,
) -> tuple[str, str, str]:
    """Gera expressões FFmpeg `zoompan` (z, x, y) com suavização smoothstep para os movimentos 16:9."""
    denom = max(1, int(frames) - 1)
    ease = f"(on/{denom})*(on/{denom})*(3-2*(on/{denom}))"
    motion = str(camera_motion or "slow_zoom_in").strip().lower()
    if motion == "pan_horizontal":
        motion = "pan_right" if scene_idx % 2 == 0 else "pan_left"

    if motion == "slow_zoom_out":
        z_expr = f"1.14-0.12*({ease})"
        x_expr = "iw/2-(iw/zoom/2)"
        y_expr = "ih/2-(ih/zoom/2)"
    elif motion == "pan_right":
        z_expr = f"1.10+0.03*({ease})"
        x_expr = f"(iw-iw/zoom)*(0.12+0.76*({ease}))"
        y_expr = "ih/2-(ih/zoom/2)"
    elif motion == "pan_left":
        z_expr = f"1.10+0.03*({ease})"
        x_expr = f"(iw-iw/zoom)*(0.88-0.76*({ease}))"
        y_expr = "ih/2-(ih/zoom/2)"
    elif motion == "drift_up_zoom":
        z_expr = f"1.06+0.10*({ease})"
        x_expr = "iw/2-(iw/zoom/2)"
        y_expr = f"(ih-ih/zoom)*(0.72-0.44*({ease}))"
    elif motion == "drift_down_zoom":
        z_expr = f"1.06+0.10*({ease})"
        x_expr = "iw/2-(iw/zoom/2)"
        y_expr = f"(ih-ih/zoom)*(0.28+0.44*({ease}))"
    else:
        # slow_zoom_in (padrão)
        z_expr = f"1.02+0.12*({ease})"
        x_expr = "iw/2-(iw/zoom/2)"
        y_expr = "ih/2-(ih/zoom/2)"

    return z_expr, x_expr, y_expr


def compute_long_camera_frame_box(
    camera_motion: str,
    prog: float,
    src_w: int,
    src_h: int,
    target_w: int,
    target_h: int,
    scene_idx: int = 1,
) -> tuple[float, float, float, float]:
    """Calcula a caixa de recorte subpixel (x0, y0, x1, y1) em ponto flutuante com smoothstep."""
    sw = max(1.0, float(src_w))
    sh = max(1.0, float(src_h))
    tw = max(1.0, float(target_w))
    th = max(1.0, float(target_h))
    target_ratio = tw / th
    src_ratio = sw / sh

    if src_ratio > target_ratio:
        base_h = sh
        base_w = base_h * target_ratio
        base_x = (sw - base_w) * 0.5
        base_y = 0.0
    else:
        base_w = sw
        base_h = base_w / target_ratio
        base_x = 0.0
        base_y = (sh - base_h) * 0.5

    p = max(0.0, min(1.0, float(prog)))
    ease = p * p * (3.0 - 2.0 * p)
    motion = str(camera_motion or "slow_zoom_in").strip().lower()
    if motion == "pan_horizontal":
        motion = "pan_right" if scene_idx % 2 == 0 else "pan_left"

    if motion == "slow_zoom_out":
        zoom = 1.14 - 0.12 * ease
        fx = 0.5
        fy = 0.5
    elif motion == "pan_right":
        zoom = 1.10 + 0.03 * ease
        fx = 0.12 + 0.76 * ease
        fy = 0.5
    elif motion == "pan_left":
        zoom = 1.10 + 0.03 * ease
        fx = 0.88 - 0.76 * ease
        fy = 0.5
    elif motion == "drift_up_zoom":
        zoom = 1.06 + 0.10 * ease
        fx = 0.5
        fy = 0.72 - 0.44 * ease
    elif motion == "drift_down_zoom":
        zoom = 1.06 + 0.10 * ease
        fx = 0.5
        fy = 0.28 + 0.44 * ease
    else:
        # slow_zoom_in (padrão)
        zoom = 1.02 + 0.12 * ease
        fx = 0.5
        fy = 0.5

    crop_w = base_w / zoom
    crop_h = base_h / zoom
    x0 = base_x + (base_w - crop_w) * fx
    y0 = base_y + (base_h - crop_h) * fy
    x0 = max(0.0, min(sw - crop_w, x0))
    y0 = max(0.0, min(sh - crop_h, y0))
    return (x0, y0, x0 + crop_w, y0 + crop_h)


def render_long_scene_clip(
    ffmpeg_bin: str,
    image_path: Path,
    duration_sec: float,
    camera_motion: str,
    scene_idx: int,
    out_clip: Path,
    width: int = LONG_VIDEO_WIDTH,
    height: int = LONG_VIDEO_HEIGHT,
    fps: int = LONG_VIDEO_FPS,
) -> Path:
    """Renderiza cena 16:9 com movimento subpixel real em float (AFFINE + BICUBIC) sem tremor do zoompan."""
    out_clip.parent.mkdir(parents=True, exist_ok=True)
    frames = max(15, int(round(duration_sec * fps)))
    denom = max(1, frames - 1)

    with Image.open(image_path) as im:
        src_img = im.convert("RGB")
        src_img.load()
    src_w, src_h = src_img.size

    cmd = [
        ffmpeg_bin,
        "-y",
        "-v",
        "error",
        "-f",
        "rawvideo",
        "-vcodec",
        "rawvideo",
        "-pix_fmt",
        "rgb24",
        "-s",
        f"{width}x{height}",
        "-r",
        str(fps),
        "-i",
        "pipe:0",
        "-vf",
        "eq=contrast=1.03:saturation=0.98,format=yuv420p",
        "-c:v",
        "libx264",
        "-preset",
        "veryfast",
        "-crf",
        "19",
        "-pix_fmt",
        "yuv420p",
        "-an",
        str(out_clip),
    ]
    proc = subprocess.Popen(
        cmd,
        stdin=subprocess.PIPE,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.PIPE,
    )
    assert proc.stdin is not None
    assert proc.stderr is not None

    try:
        for idx in range(frames):
            x0, y0, x1, y1 = compute_long_camera_frame_box(
                camera_motion=camera_motion,
                prog=idx / denom,
                src_w=src_w,
                src_h=src_h,
                target_w=width,
                target_h=height,
                scene_idx=scene_idx,
            )
            sx = (x1 - x0) / width
            sy = (y1 - y0) / height
            frame = src_img.transform(
                (width, height),
                Image.Transform.AFFINE,
                (sx, 0.0, x0, 0.0, sy, y0),
                resample=Image.Resampling.BICUBIC,
            )
            proc.stdin.write(frame.tobytes())
    except BrokenPipeError:
        pass
    finally:
        try:
            proc.stdin.close()
        except Exception:
            pass
        stderr_out = proc.stderr.read().decode("utf-8", errors="replace")
        ret = proc.wait()

    if ret != 0:
        raise RuntimeError(f"Erro ao animar cena longa {scene_idx}: {stderr_out[-1000:]}")
    return out_clip


def _xfade_clip_batch(
    ffmpeg_bin: str,
    clip_paths: list[Path],
    display_durations: list[float],
    crossfade_sec: float,
    out_mp4: Path,
    script_path: Path,
    fps: int = LONG_VIDEO_FPS,
) -> Path:
    """Mescla um lote de clipes aplicando xfade de 0.4s sem estourar limite de CLI nem causar drift."""
    if len(clip_paths) == 1:
        shutil.copy2(clip_paths[0], out_mp4)
        return out_mp4

    filter_lines: list[str] = []
    for idx in range(len(clip_paths)):
        filter_lines.append(f"[{idx}:v]fps={fps},settb=1/{fps},format=yuv420p[v{idx}];")

    prev_label = "v0"
    acc_offset = display_durations[0]
    for j in range(1, len(clip_paths)):
        out_label = "v_out" if j == len(clip_paths) - 1 else f"xf{j}"
        filter_lines.append(
            f"[{prev_label}][v{j}]xfade=transition=fade:duration={crossfade_sec:.3f}:offset={acc_offset:.3f}[{out_label}];"
        )
        prev_label = out_label
        acc_offset += display_durations[j]

    # Remove o último ';'
    filter_lines[-1] = filter_lines[-1].rstrip(";")
    filter_graph = "\n".join(filter_lines)
    script_path.write_text(filter_graph, encoding="utf-8")

    cmd = [ffmpeg_bin, "-y"]
    for cp in clip_paths:
        cmd.extend(["-i", str(cp)])
    cmd.extend([
        "-filter_complex",
        filter_graph,
        "-map",
        "[v_out]",
        "-r",
        str(fps),
        "-c:v",
        "libx264",
        "-preset",
        "veryfast",
        "-crf",
        "19",
        "-pix_fmt",
        "yuv420p",
        "-an",
        str(out_mp4),
    ])
    res = subprocess.run(cmd, capture_output=True, text=True)
    if res.returncode != 0:
        raise RuntimeError(f"Erro no xfade em lote ({out_mp4.name}):\n{res.stderr[-1500:]}")
    return out_mp4


def compose_long_video(
    manifest: ProjectManifest,
    narration: LongNarrationResult,
    sound_mix: SoundDesignResult,
    work_dir: Path,
    ffmpeg_bin: str,
    burn_subtitles: bool = True,
    force_clips: bool = False,
    visual_style: str | None = None,
    reddit_card_path: Path | None = None,
    card_duration_sec: float = 4.5,
) -> Path:
    """Renderiza vídeo longo 16:9 (1920x1080) em 3D Low-Poly PS1 ou imagens estáticas, crossfade 0.4s e 3 trilhas."""
    clips_dir = work_dir / "scene_clips"
    clips_dir.mkdir(parents=True, exist_ok=True)

    width = manifest.video_config.width or LONG_VIDEO_WIDTH
    height = manifest.video_config.height or LONG_VIDEO_HEIGHT
    fps = manifest.video_config.fps or LONG_VIDEO_FPS
    xfade_sec = manifest.video_config.crossfade_sec or LONG_CROSSFADE_SEC
    active_style = visual_style or getattr(manifest.video_config, "visual_style", None) or "lowpoly3d"

    n_scenes = len(manifest.scenes)
    if active_style == "lowpoly3d":
        from src.lowpoly3d_animator import render_lowpoly3d_long_clips

        clip_paths, display_durations = render_lowpoly3d_long_clips(
            manifest=manifest,
            clips_dir=clips_dir,
            ffmpeg_bin=ffmpeg_bin,
            force_clips=force_clips,
        )
    elif active_style == "depth25d":
        from src.depth25d_animator import (
            choose_depth_camera_motion,
            estimate_depth_map,
            render_depth25d_clip,
        )

        depths_dir = work_dir / "depths"
        depths_dir.mkdir(parents=True, exist_ok=True)
        is_horror = manifest.video_config.channel_key in ("terror", "lendas", "apocalipse")
        clip_paths = []
        display_durations = []
        prev_motion = ""

        for idx, sc in enumerate(manifest.scenes):
            img_rel = Path(sc.image_path) if sc.image_path else Path(f"scenes/scene_{sc.scene_id:03d}.png")
            img_path = img_rel if img_rel.is_absolute() else (work_dir / img_rel)
            if not img_path.exists():
                raise FileNotFoundError(f"Imagem da cena {sc.scene_id} não encontrada: {img_path}")

            extra_tail = xfade_sec if (n_scenes > 1 and idx < n_scenes - 1) else 0.0
            render_dur = round(sc.duration_sec + extra_tail, 3)

            depth_path = estimate_depth_map(
                img_path,
                depths_dir / f"depth_{sc.scene_id:03d}.png",
                force=force_clips,
            )
            motion = choose_depth_camera_motion(
                scene_idx=sc.scene_id,
                prev_motion=prev_motion,
                requested=sc.camera_motion,
            )
            prev_motion = motion

            clip_out = clips_dir / f"clip_{sc.scene_id:03d}.mp4"
            if not clip_out.exists() or force_clips:
                print(
                    f"  -> Animando Depth 2.5D cena {sc.scene_id}/{n_scenes} "
                    f"({sc.duration_sec:.1f}s | {motion})..."
                )
                render_depth25d_clip(
                    ffmpeg_bin=ffmpeg_bin,
                    image_path=img_path,
                    depth_path=depth_path,
                    duration_sec=render_dur,
                    camera_motion=motion,
                    scene_idx=sc.scene_id,
                    out_clip=clip_out,
                    width=width,
                    height=height,
                    fps=fps,
                    is_horror=is_horror,
                )
            clip_paths.append(clip_out)
            display_durations.append(sc.duration_sec)
    else:
        clip_paths = []
        display_durations = []
        for idx, sc in enumerate(manifest.scenes):
            img_rel = Path(sc.image_path) if sc.image_path else Path(f"scenes/scene_{sc.scene_id:03d}.png")
            img_path = img_rel if img_rel.is_absolute() else (work_dir / img_rel)
            if not img_path.exists():
                raise FileNotFoundError(f"Imagem da cena {sc.scene_id} não encontrada: {img_path}")

            # Toda cena exceto a última recebe +xfade_sec para compensar o overlap sem drift de áudio!
            extra_tail = xfade_sec if (n_scenes > 1 and idx < n_scenes - 1) else 0.0
            render_dur = round(sc.duration_sec + extra_tail, 3)

            clip_out = clips_dir / f"clip_{sc.scene_id:03d}.mp4"
            if not clip_out.exists() or force_clips:
                print(
                    f"  -> Animando cena {sc.scene_id}/{n_scenes} "
                    f"({sc.duration_sec:.1f}s | {sc.camera_motion})..."
                )
                render_long_scene_clip(
                    ffmpeg_bin=ffmpeg_bin,
                    image_path=img_path,
                    duration_sec=render_dur,
                    camera_motion=sc.camera_motion,
                    scene_idx=sc.scene_id,
                    out_clip=clip_out,
                    width=width,
                    height=height,
                    fps=fps,
                )
            clip_paths.append(clip_out)
            display_durations.append(sc.duration_sec)

    raw_slideshow = work_dir / "slideshow_long_raw.mp4"
    batch_size = 12

    if n_scenes == 1:
        shutil.copy2(clip_paths[0], raw_slideshow)
    elif n_scenes <= batch_size:
        _xfade_clip_batch(
            ffmpeg_bin=ffmpeg_bin,
            clip_paths=clip_paths,
            display_durations=display_durations,
            crossfade_sec=xfade_sec,
            out_mp4=raw_slideshow,
            script_path=clips_dir / "xfade_all.txt",
            fps=fps,
        )
    else:
        batch_outputs: list[Path] = []
        batch_durations: list[float] = []
        for b_idx, start in enumerate(range(0, n_scenes, batch_size), start=1):
            sub_clips = clip_paths[start : start + batch_size]
            sub_durs = display_durations[start : start + batch_size]
            b_out = clips_dir / f"batch_{b_idx:02d}.mp4"
            _xfade_clip_batch(
                ffmpeg_bin=ffmpeg_bin,
                clip_paths=sub_clips,
                display_durations=sub_durs,
                crossfade_sec=xfade_sec,
                out_mp4=b_out,
                script_path=clips_dir / f"xfade_batch_{b_idx:02d}.txt",
                fps=fps,
            )
            batch_outputs.append(b_out)
            batch_durations.append(round(sum(sub_durs), 3))

        _xfade_clip_batch(
            ffmpeg_bin=ffmpeg_bin,
            clip_paths=batch_outputs,
            display_durations=batch_durations,
            crossfade_sec=xfade_sec,
            out_mp4=raw_slideshow,
            script_path=clips_dir / "xfade_master.txt",
            fps=fps,
        )

    # Copia ou referencia áudio master e legendas em work_dir para rodar FFmpeg com cwd=work_dir
    local_master = work_dir / "audio_master_mux.wav"
    shutil.copy2(sound_mix.master_audio, local_master)

    local_ass = work_dir / "captions_long.ass"
    if narration.ass_path.resolve() != local_ass.resolve() and narration.ass_path.exists():
        shutil.copy2(narration.ass_path, local_ass)
    if local_ass.exists():
        sanitize_ass_file(local_ass)

    total_dur = manifest.video_config.total_duration_sec
    has_card = reddit_card_path is not None and reddit_card_path.exists()
    cmd = [
        ffmpeg_bin,
        "-y",
        "-i",
        raw_slideshow.name,
        "-i",
        local_master.name,
    ]
    if has_card:
        local_card = work_dir / "reddit_card.png"
        if reddit_card_path.resolve() != local_card.resolve():
            shutil.copy2(reddit_card_path, local_card)
        cmd.extend(["-i", local_card.name])
        card_filter = (
            f"[0:v]split=2[v_main][v_bg];"
            f"[v_bg]boxblur=10:2,eq=brightness=-0.16:contrast=0.92[v_blur];"
            f"[v_main][v_blur]overlay=enable='between(t,0,{card_duration_sec:.2f})'[v_dim];"
            f"[v_dim][2:v]overlay=x=(W-w)/2:y=(H-h)/2:enable='between(t,0,{card_duration_sec:.2f})'"
        )
        if burn_subtitles and local_ass.exists():
            card_filter += f"[v_card];[v_card]ass={local_ass.name}[v_out]"
        else:
            card_filter += "[v_out]"
        cmd.extend(["-filter_complex", card_filter, "-map", "[v_out]", "-map", "1:a:0"])
    else:
        if burn_subtitles and local_ass.exists():
            cmd.extend(["-vf", f"ass={local_ass.name}"])
        cmd.extend(["-map", "0:v:0", "-map", "1:a:0"])

    cmd.extend([
        "-t",
        f"{total_dur:.3f}",
        "-c:v",
        "libx264",
        "-preset",
        "medium",
        "-crf",
        "19",
        "-pix_fmt",
        "yuv420p",
        "-c:a",
        "aac",
        "-b:a",
        "192k",
        "-movflags",
        "+faststart",
        "video_final.mp4",
    ])

    res = subprocess.run(cmd, cwd=str(work_dir), capture_output=True, text=True)
    if res.returncode != 0:
        raise RuntimeError(f"Erro na renderização final do vídeo longo:\n{res.stderr[-1500:]}")

    # Gera copy de publicação para YouTube Long-Form com capítulos e ganchos para Shorts
    chapters_block = manifest.format_youtube_chapters()
    tags_str = " ".join(manifest.video_config.hashtags)
    hooks_lines = "\n".join(
        f"- Cena {h.scene_id:03d} (Cap.{h.chapter_index} | {h.start_sec:.1f}s–{h.end_sec:.1f}s | Score {h.tension_score}): {h.narration[:90]}..."
        for h in manifest.short_hooks
    )
    copy_content = (
        "=== YOUTUBE LONG-FORM (16:9) ===\n"
        f"Título: {manifest.video_config.youtube_title}\n\n"
        f"Descrição:\n{manifest.video_config.caption_text}\n\n"
        "Capítulos:\n"
        f"{chapters_block}\n\n"
        f"{tags_str}\n\n"
        "=== CORTES SUGERIDOS PARA SHORTS (is_short_hook: true) ===\n"
        f"{hooks_lines}\n"
    )
    (work_dir / "post_copy.txt").write_text(copy_content, encoding="utf-8")

    return work_dir / "video_final.mp4"
