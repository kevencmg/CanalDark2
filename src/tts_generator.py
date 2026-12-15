"""Geração de narração neural gratuita (Edge-TTS) por cena + legendas dinâmicas .ASS estilo TikTok."""

from __future__ import annotations

import asyncio
import base64
import difflib
import inspect
import json
import re
import subprocess
import unicodedata
from dataclasses import dataclass, asdict
from pathlib import Path
from typing import Any
import edge_tts
import requests

from src.config import (
    ELEVENLABS_API_KEY,
    ELEVENLABS_MODEL_ID,
    ELEVENLABS_VOICE_ID,
    LONG_CHUNK_MAX_WORDS,
    LONG_CHUNK_MIN_WORDS,
    LONG_VIDEO_HEIGHT,
    LONG_VIDEO_WIDTH,
    TTS_PITCH,
    TTS_PROVIDER,
    TTS_RATE,
    TTS_VOICE,
    VIDEO_HEIGHT,
    VIDEO_WIDTH,
)
from src.project_manifest import AudioChunkMeta
from src.story_adapter import AdaptedScript


@dataclass
class WordTiming:
    word: str
    start_sec: float
    end_sec: float


@dataclass
class NarrationResult:
    audio_path: Path
    ass_path: Path
    total_duration: float
    hook_duration: float
    scene_durations: list[float]  # duração exata de cada cena (cenas 1..N), já somando o hook na cena 1

    def to_dict(self) -> dict:
        d = asdict(self)
        d["audio_path"] = str(self.audio_path)
        d["ass_path"] = str(self.ass_path)
        return d


_TTS_FORUM_STRIP_PATTERNS: tuple[tuple[re.Pattern[str], str], ...] = (
    (
        re.compile(
            r"(?:^|\n|\s)\[?\s*(?:edite\s+para\s+adicionar\s*:?|edit\s+to\s+add\s*:?|"
            r"edite\s*:|edit\s*:|eta\s*:|update\s*:|atualiza[çc][ãa]o\s*:|edi[çc][ãa]o\s*:|"
            r"tl\s*;?\s*dr\s*:?|disclaimer\s*:|nota\s+do\s+autor\s*:)\s*\]?",
            re.IGNORECASE,
        ),
        " ",
    ),
    (
        re.compile(
            r"(?:^|(?<=\s)|(?<=[.!?]\s))(?:postagem\s+cruzada\s+de|cross[\s-]?post(?:ed|ado|agem)?\s+(?:de|from))\s+"
            r"(?:https?://\S+|r/\w+)[\s.,;:—–-]*",
            re.IGNORECASE,
        ),
        " ",
    ),
    (re.compile(r"\b(?:r|u)/[A-Za-z0-9_-]+\b", re.IGNORECASE), ""),
    (re.compile(r"\[[^\]]*\]"), ""),
    (re.compile(r"<[^>]{1,60}>"), " "),
)

_TTS_PHONETIC_GLOSSARY: tuple[tuple[re.Pattern[str], str], ...] = (
    (re.compile(r"\bARG\b", re.IGNORECASE), "mistério na internet"),
    (re.compile(r"(\b(?:assistindo|vendo|sobre|era|tipo|de)\s+)(?:um|uma)\s+argentina\b", re.IGNORECASE), r"\1um mistério na internet"),
    (re.compile(r"\bskin\s*walkers\b", re.IGNORECASE), "skin-uólkers"),
    (re.compile(r"\bskin\s*walker\b", re.IGNORECASE), "skin-uólker"),
    (re.compile(r"\bcreepypastas\b", re.IGNORECASE), "relatos de terror"),
    (re.compile(r"\bcreepypasta\b", re.IGNORECASE), "relato de terror"),
    (re.compile(r"\bPOV\b", re.IGNORECASE), "ponto de vista"),
    (re.compile(r"\bNPCs?\b", re.IGNORECASE), "personagem"),
    (re.compile(r"\bmimics?\b", re.IGNORECASE), "criatura imitadora"),
    (re.compile(r"\bcrawlers?\b", re.IGNORECASE), "criatura pálida"),
    (re.compile(r"\bwendigos?\b", re.IGNORECASE), "uêndigo"),
    (re.compile(r"\bbackrooms\b", re.IGNORECASE), "corredores infinitos"),
    (re.compile(r"\bnight\s+shift\b", re.IGNORECASE), "turno da noite"),
    (re.compile(r"\bpoltergeists?\b", re.IGNORECASE), "pôltergaist"),
    (re.compile(r"\bfleshgait\b", re.IGNORECASE), "criatura imitadora"),
)


def clean_text_for_tts(text: str) -> str:
    """Sanitiza ruído do Reddit/markdown/tags residuais e aplica glossário fonético antes do ElevenLabs ou Edge-TTS.

    Preserva a grafia original em reddit_card.py e metadados do YouTube; altera apenas o texto enviado ao TTS.
    """
    out = unicodedata.normalize("NFC", str(text or ""))
    out = re.sub(r"[\x00-\x08\x0b\x0c\x0e-\x1f\x7f-\x9f\u00ad\u200b-\u200f\u202a-\u202e\u2060\ufeff\ufffd]+", "", out)
    out = re.sub(r"[\u00a0\u2000-\u200a\u202f\u205f\u3000]+", " ", out)
    out = re.sub(r"[\u0370-\u1dff\u2190-\u2bff\u3001-\u9fff\uac00-\ud7af\uf900-\ufaff\uff00-\uffef]+", " ", out)
    for pat, repl in _TTS_FORUM_STRIP_PATTERNS:
        out = pat.sub(repl, out)
    out = re.sub(r"https?://\S+", "", out)
    out = re.sub(r"[*_`~|{}]+", "", out)
    out = re.sub(r"\\[nrt]", " ", out).replace("\\", " ")
    out = re.sub(r"([A-Za-zÀ-ÿ0-9]+)\s*/\s*([A-Za-zÀ-ÿ0-9]+)", r"\1 ou \2", out)
    out = out.replace("/", " ")
    out = re.sub(r"\[\s*|\s*\]", " ", out)
    out = re.sub(r"\(\s*\)", " ", out)
    for pat, repl in _TTS_PHONETIC_GLOSSARY:
        out = pat.sub(repl, out)
    out = re.sub(r"([,;])\1+", r"\1", out)
    out = re.sub(r"[ \t\r\n]+", " ", out)
    out = re.sub(r"\s+([,.!?;:])", r"\1", out)
    out = re.sub(r"^[.,;:—–\-\s]+", "", out)
    out = re.sub(r"\.{2,}", "...", out)
    return out.strip()


def _get_audio_duration(ffprobe_bin: str, media_path: Path) -> float:
    cmd = [
        ffprobe_bin,
        "-v",
        "error",
        "-show_entries",
        "format=duration",
        "-of",
        "default=noprint_wrappers=1:nokey=1",
        str(media_path),
    ]
    res = subprocess.run(cmd, capture_output=True, text=True, check=True)
    return max(0.2, float(res.stdout.strip()))


async def _synthesize_segment(
    text: str,
    out_mp3: Path,
    voice: str,
    rate: str,
    pitch: str,
) -> list[WordTiming]:
    """Gera o MP3 de um trecho e captura os timestamps das palavras (ou frases como fallback)."""
    tts_text = clean_text_for_tts(text) or text
    sig = inspect.signature(edge_tts.Communicate.__init__)
    kwargs: dict = {"text": tts_text, "voice": voice, "rate": rate, "pitch": pitch}
    if "boundary" in sig.parameters:
        kwargs["boundary"] = "WordBoundary"

    communicate = edge_tts.Communicate(**kwargs)
    word_timings: list[WordTiming] = []
    sentence_timings: list[tuple[str, float, float]] = []

    with open(out_mp3, "wb") as audio_file:
        async for chunk in communicate.stream():
            ctype = chunk.get("type")
            if ctype == "audio":
                audio_file.write(chunk["data"])
            elif ctype == "WordBoundary":
                offset_sec = chunk["offset"] / 10_000_000.0
                dur_sec = max(0.08, chunk["duration"] / 10_000_000.0)
                w_text = str(chunk.get("text", "")).strip()
                if w_text:
                    word_timings.append(WordTiming(w_text, offset_sec, offset_sec + dur_sec))
            elif ctype == "SentenceBoundary":
                offset_sec = chunk["offset"] / 10_000_000.0
                dur_sec = max(0.25, chunk["duration"] / 10_000_000.0)
                s_text = str(chunk.get("text", "")).strip()
                if s_text:
                    sentence_timings.append((s_text, offset_sec, offset_sec + dur_sec))

    # Caso a versão/voz retorne SentenceBoundary em vez de WordBoundary, distribui proporcionalmente
    if not word_timings and sentence_timings:
        for sent_text, s_start, s_end in sentence_timings:
            words = [w for w in sent_text.split() if w]
            if not words:
                continue
            total_chars = sum(len(w) for w in words) or 1
            span = max(0.2, s_end - s_start)
            cursor = s_start
            for w in words:
                w_dur = span * (len(w) / total_chars)
                word_timings.append(WordTiming(w, cursor, cursor + w_dur))
                cursor += w_dur

    return word_timings


_DISPLAY_PHONETIC_MAP: dict[str, str] = {
    "skin-uólkers": "skinwalkers",
    "skin-uolkers": "skinwalkers",
    "skin-uólker": "skinwalker",
    "skin-uolker": "skinwalker",
    "uêndigos": "wendigos",
    "uendigos": "wendigos",
    "uêndigo": "wendigo",
    "uendigo": "wendigo",
    "pôltergaists": "poltergeists",
    "poltergaists": "poltergeists",
    "pôltergaist": "poltergeist",
    "poltergaist": "poltergeist",
}
_EDGE_PUNCT_RE = re.compile(r"^([^\wÀ-ÿ]*)(.*?)([^\wÀ-ÿ]*)$", re.UNICODE)
_TRAILING_PUNCT_RE = re.compile(r"(?:\.\.\.|…|[.,!?;:]+)$")


def _apply_case_like(src: str, target: str) -> str:
    if src.isupper() and len(src) > 1:
        return target.upper()
    if src[:1].isupper():
        return target[:1].upper() + target[1:]
    return target


def _normalize_display_token(word: str) -> str:
    """Reverte termos fonéticos isolados (ex: 'skin-uólker', 'uêndigo', 'pôltergaist') preservando pontuação e caixa."""
    m = _EDGE_PUNCT_RE.match(str(word or "").strip())
    if not m:
        return word
    lead, core, trail = m.groups()
    if not core:
        return word
    repl = _DISPLAY_PHONETIC_MAP.get(core.lower())
    if not repl:
        return word
    return f"{lead}{_apply_case_like(core, repl)}{trail}"


def _normalize_display_words(timings: list[WordTiming]) -> list[WordTiming]:
    """Normaliza tokens vindos de WordBoundary (incluindo 'skin' + 'uólker(s)' separados) para grafia de legenda."""
    if not timings:
        return []
    out: list[WordTiming] = []
    i = 0
    while i < len(timings):
        cur = timings[i]
        m_cur = _EDGE_PUNCT_RE.match(cur.word.strip())
        cur_lead, cur_core, cur_trail = m_cur.groups() if m_cur else ("", cur.word, "")
        if i + 1 < len(timings) and cur_core.lower() == "skin" and cur_trail in ("", "-"):
            nxt = timings[i + 1]
            m_nxt = _EDGE_PUNCT_RE.match(nxt.word.strip())
            _, nxt_core, nxt_trail = m_nxt.groups() if m_nxt else ("", nxt.word, "")
            nxt_low = nxt_core.lower()
            if nxt_low in ("uólker", "uolker", "uólkers", "uolkers"):
                repl = "skinwalkers" if nxt_low.endswith("s") else "skinwalker"
                merged_word = f"{cur_lead}{_apply_case_like(cur_core, repl)}{nxt_trail}"
                out.append(
                    WordTiming(
                        word=merged_word,
                        start_sec=cur.start_sec,
                        end_sec=max(cur.end_sec, nxt.end_sec),
                    )
                )
                i += 2
                continue
        out.append(
            WordTiming(
                word=_normalize_display_token(cur.word),
                start_sec=cur.start_sec,
                end_sec=cur.end_sec,
            )
        )
        i += 1
    return out


def _norm_align_key(token: str) -> str:
    stripped = re.sub(r"[^\w]", "", token or "", flags=re.UNICODE).lower()
    decomposed = unicodedata.normalize("NFKD", stripped)
    return "".join(ch for ch in decomposed if not unicodedata.combining(ch))


def _copy_trailing_punct(src_token: str, dst_word: str) -> str:
    m = _TRAILING_PUNCT_RE.search(src_token or "")
    if not m:
        return dst_word
    punct = m.group(0)
    if _TRAILING_PUNCT_RE.search(dst_word or ""):
        return dst_word
    return f"{dst_word}{punct}"


def _attach_punctuation_to_words(original_text: str, timings: list[WordTiming]) -> list[WordTiming]:
    """Normaliza grafia de exibição e restaura pontuação colada nas palavras usando alinhamento seguro."""
    if not timings:
        return timings
    norm_timings = _normalize_display_words(timings)
    tokens = [t for t in original_text.split() if t]
    if not tokens:
        return norm_timings
    if len(tokens) == len(norm_timings):
        return [
            WordTiming(
                word=_normalize_display_token(tok),
                start_sec=wt.start_sec,
                end_sec=wt.end_sec,
            )
            for tok, wt in zip(tokens, norm_timings)
        ]

    tok_keys = [_norm_align_key(_normalize_display_token(t)) for t in tokens]
    wt_keys = [_norm_align_key(wt.word) for wt in norm_timings]
    matcher = difflib.SequenceMatcher(None, tok_keys, wt_keys, autojunk=False)

    aligned: list[WordTiming] = list(norm_timings)
    for tag, i1, i2, j1, j2 in matcher.get_opcodes():
        if tag == "equal":
            for oi, tj in zip(range(i1, i2), range(j1, j2)):
                wt = aligned[tj]
                aligned[tj] = WordTiming(
                    word=_normalize_display_token(tokens[oi]),
                    start_sec=wt.start_sec,
                    end_sec=wt.end_sec,
                )
        elif tag == "replace":
            if (i2 - i1) == (j2 - j1):
                for oi, tj in zip(range(i1, i2), range(j1, j2)):
                    wt = aligned[tj]
                    aligned[tj] = WordTiming(
                        word=_copy_trailing_punct(tokens[oi], wt.word),
                        start_sec=wt.start_sec,
                        end_sec=wt.end_sec,
                    )
            elif j2 > j1 and i2 > i1:
                wt_last = aligned[j2 - 1]
                aligned[j2 - 1] = WordTiming(
                    word=_copy_trailing_punct(tokens[i2 - 1], wt_last.word),
                    start_sec=wt_last.start_sec,
                    end_sec=wt_last.end_sec,
                )
    return aligned


def _format_ass_time(seconds: float) -> str:
    seconds = max(0.0, seconds)
    h = int(seconds // 3600)
    m = int((seconds % 3600) // 60)
    s = seconds % 60
    return f"{h}:{m:02d}:{s:05.2f}"


def _normalize_ass_colors(highlight_bgr: str) -> tuple[str, str]:
    """Retorna `(style_color, tag_color)` válidos para cabeçalho `[V4+ Styles]` e tags inline `{\\1c...}`."""
    s = str(highlight_bgr or "").strip()
    m8 = re.search(r"([0-9A-Fa-f]{2})([0-9A-Fa-f]{6})", s)
    if m8:
        hex6 = m8.group(2).upper()
    else:
        m6 = re.search(r"([0-9A-Fa-f]{6})", s)
        hex6 = m6.group(1).upper() if m6 else "00EAFF"
    return f"&H00{hex6}", f"&H{hex6}&"


def _clean_ass_word(word: str) -> str:
    """Remove chaves, barras, backslashes e caracteres markdown que poderiam aparecer visíveis nas legendas."""
    s = str(word or "")
    s = s.replace("/", " ")
    s = re.sub(r"[\\{}*_`~|]+", "", s)
    s = re.sub(r"-{2,}", "", s)
    return re.sub(r"\s{2,}", " ", s).strip()


def _build_ass_subtitles(
    words: list[WordTiming],
    ass_path: Path,
    highlight_bgr: str = "&H0000EAFF&",
) -> None:
    """Cria arquivo .ASS com pop-in estilo TikTok (2 a 3 palavras por vez + cor de destaque do canal)."""
    style_hl, tag_hl = _normalize_ass_colors(highlight_bgr)
    header = f"""[Script Info]
ScriptType: v4.00+
PlayResX: {VIDEO_WIDTH}
PlayResY: {VIDEO_HEIGHT}
WrapStyle: 0
ScaledBorderAndShadow: yes

[V4+ Styles]
Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding
Style: TikTokLego,Arial Black,74,&H00FFFFFF,{style_hl},&H00000000,&H80000000,-1,0,0,0,100,100,1,0,1,6.5,3,2,70,70,450,1

[Events]
Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text
"""

    # Agrupa de 2 a 3 palavras (quebrando antes se houver pontuação forte ou palavra longa)
    groups: list[list[WordTiming]] = []
    cur: list[WordTiming] = []
    cur_chars = 0

    for wt in words:
        # Se houver uma pausa maior (> 0.25s, ex: troca de cena/frase), fecha o bloco anterior
        if cur and (wt.start_sec - cur[-1].end_sec) > 0.25:
            groups.append(cur)
            cur = []
            cur_chars = 0
        cur.append(wt)
        cur_chars += len(wt.word)
        ends_punct = wt.word.endswith((".", "!", "?", ",", ";", ":"))
        if len(cur) >= 3 or cur_chars >= 17 or ends_punct:
            groups.append(cur)
            cur = []
            cur_chars = 0
    if cur:
        groups.append(cur)

    lines = [header]
    for g_idx, grp in enumerate(groups):
        start_t = grp[0].start_sec
        end_t = grp[-1].end_sec
        if g_idx + 1 < len(groups):
            next_start = groups[g_idx + 1][0].start_sec
            end_t = min(max(end_t, start_t + 0.22), next_start)
        else:
            end_t = max(end_t + 0.20, start_t + 0.35)

        # Destaca a última palavra do bloco na cor temática do canal
        styled_words = []
        for i, w in enumerate(grp):
            clean_w = _clean_ass_word(w.word.upper())
            if not clean_w:
                continue
            if i == len(grp) - 1 and len(grp) >= 2:
                styled_words.append(r"{\1c" + tag_hl + r"}" + clean_w + r"{\1c&HFFFFFF&}")
            else:
                styled_words.append(clean_w)
        if not styled_words:
            continue

        pop_fx = r"{\fscx114\fscy114\t(0,85,\fscx100\fscy100)}"
        text_payload = pop_fx + " ".join(styled_words)
        lines.append(
            f"Dialogue: 0,{_format_ass_time(start_t)},{_format_ass_time(end_t)},TikTokLego,,0,0,0,,{text_payload}"
        )

    ass_path.write_text("\n".join(lines) + "\n", encoding="utf-8-sig")


def generate_narration_and_subtitles(
    script: AdaptedScript,
    work_dir: Path,
    ffmpeg_bin: str = "ffmpeg",
    ffprobe_bin: str = "ffprobe",
    voice: str = TTS_VOICE,
    rate: str = TTS_RATE,
    pitch: str = TTS_PITCH,
    highlight_bgr: str = "&H0000EAFF&",
) -> NarrationResult:
    """Sintetiza o hook + cada cena separadamente, concatena com pausas naturais e gera captions.ass."""
    work_dir.mkdir(parents=True, exist_ok=True)
    seg_dir = work_dir / "audio_segments"
    seg_dir.mkdir(parents=True, exist_ok=True)

    segments_text = [script.hook_title_pt] + [s.narration for s in script.scenes]
    seg_files: list[Path] = []
    seg_durations: list[float] = []
    all_words: list[WordTiming] = []

    pause_sec = 0.16
    silence_mp3 = seg_dir / "silence.mp3"
    subprocess.run(
        [
            ffmpeg_bin,
            "-y",
            "-f",
            "lavfi",
            "-i",
            "anullsrc=r=24000:cl=mono",
            "-t",
            str(pause_sec),
            "-c:a",
            "libmp3lame",
            "-q:a",
            "4",
            str(silence_mp3),
        ],
        capture_output=True,
        check=True,
    )
    actual_pause = _get_audio_duration(ffprobe_bin, silence_mp3)

    timeline_cursor = 0.0
    for idx, text in enumerate(segments_text):
        seg_mp3 = seg_dir / f"seg_{idx:02d}.mp3"
        raw_words = asyncio.run(_synthesize_segment(text, seg_mp3, voice, rate, pitch))
        dur = _get_audio_duration(ffprobe_bin, seg_mp3)

        # Fallback caso nenhum evento de boundary retorne
        if not raw_words:
            tokens = [w for w in text.split() if w]
            total_c = sum(len(w) for w in tokens) or 1
            cur_t = 0.0
            for w in tokens:
                wd = (dur * 0.94) * (len(w) / total_c)
                raw_words.append(WordTiming(w, cur_t, cur_t + wd))
                cur_t += wd
        else:
            raw_words = _attach_punctuation_to_words(text, raw_words)

        for wt in raw_words:
            all_words.append(
                WordTiming(
                    word=wt.word,
                    start_sec=timeline_cursor + wt.start_sec,
                    end_sec=timeline_cursor + wt.end_sec,
                )
            )

        seg_files.append(seg_mp3)
        seg_durations.append(dur)
        timeline_cursor += dur
        if idx < len(segments_text) - 1:
            timeline_cursor += actual_pause

    # Concatena todos os trechos de áudio + pausas em narration.mp3 limpo (44.1kHz)
    concat_txt = seg_dir / "concat_list.txt"
    concat_entries: list[str] = []
    for i, fpath in enumerate(seg_files):
        safe_p = str(fpath.resolve()).replace("\\", "/")
        concat_entries.append(f"file '{safe_p}'")
        if i < len(seg_files) - 1:
            safe_s = str(silence_mp3.resolve()).replace("\\", "/")
            concat_entries.append(f"file '{safe_s}'")
    concat_txt.write_text("\n".join(concat_entries) + "\n", encoding="utf-8")

    final_mp3 = work_dir / "narration.mp3"
    subprocess.run(
        [
            ffmpeg_bin,
            "-y",
            "-f",
            "concat",
            "-safe",
            "0",
            "-i",
            str(concat_txt),
            "-ar",
            "44100",
            "-ac",
            "2",
            "-c:a",
            "libmp3lame",
            "-b:a",
            "192k",
            str(final_mp3),
        ],
        capture_output=True,
        check=True,
    )

    total_audio_dur = _get_audio_duration(ffprobe_bin, final_mp3)
    hook_dur = seg_durations[0] + actual_pause

    # A Cena 1 cobre o Hook + Cena 1 (com o Card do Reddit sobreposto durante o Hook!)
    scene_durs: list[float] = []
    for s_idx, d in enumerate(seg_durations[1:]):
        extra = actual_pause if s_idx < len(seg_durations[1:]) - 1 else 0.25
        if s_idx == 0:
            scene_durs.append(hook_dur + d + extra)
        else:
            scene_durs.append(d + extra)

    # Ajusta última cena para bater exatamente com a duração real do áudio + respiro final (0.3s)
    target_total = total_audio_dur + 0.30
    diff = target_total - sum(scene_durs)
    scene_durs[-1] = max(1.5, scene_durs[-1] + diff)

    ass_path = work_dir / "captions.ass"
    _build_ass_subtitles(all_words, ass_path, highlight_bgr=highlight_bgr)

    meta_path = work_dir / "timing_meta.json"
    res = NarrationResult(
        audio_path=final_mp3,
        ass_path=ass_path,
        total_duration=target_total,
        hook_duration=hook_dur,
        scene_durations=scene_durs,
    )
    meta_path.write_text(json.dumps(res.to_dict(), ensure_ascii=False, indent=2), encoding="utf-8")
    return res


# =============================================================================
# MODO LONGO (16:9) — CHUNKING DE ÁUDIO POR CAPÍTULO + ELEVENLABS / EDGE-TTS
# =============================================================================


@dataclass
class ChapterTimingMeta:
    chapter_index: int
    chapter_id: str
    title: str
    role: str
    ambient_profile: str
    audio_path: Path
    start_sec: float
    end_sec: float
    duration_sec: float
    word_count: int
    chunks: list[AudioChunkMeta]
    words: list[WordTiming]


@dataclass
class LongNarrationResult:
    audio_path: Path
    ass_path: Path
    srt_path: Path
    total_duration: float
    chapters_meta: list[ChapterTimingMeta]
    all_words: list[WordTiming]
    provider_used: str
    voice_used: str


def split_chapter_into_tts_chunks(
    text: str,
    min_words: int = LONG_CHUNK_MIN_WORDS,
    max_words: int = LONG_CHUNK_MAX_WORDS,
) -> list[str]:
    """Divide o texto do capítulo em blocos de 250–350 palavras preservando '...' e quebras de parágrafo."""
    cleaned = re.sub(r"\r\n?", "\n", text).strip()
    if not cleaned:
        return []

    total_words = len(cleaned.split())
    if total_words <= max_words:
        return [cleaned]

    # Separa em parágrafos preservando blocos dramáticos
    paragraphs = [p.strip() for p in re.split(r"\n{2,}", cleaned) if p.strip()]
    units: list[tuple[str, bool]] = []  # (texto, inicia_novo_paragrafo)
    for p_idx, para in enumerate(paragraphs):
        para_words = len(para.split())
        if para_words <= max_words:
            units.append((para, p_idx > 0))
        else:
            sents = [s.strip() for s in re.split(r"(?<=[.!?…])\s+|\n+", para) if s.strip()]
            for s_idx, sent in enumerate(sents):
                units.append((sent, p_idx > 0 and s_idx == 0))

    chunks: list[str] = []
    cur_parts: list[tuple[str, bool]] = []
    cur_words = 0

    def _join_parts(parts: list[tuple[str, bool]]) -> str:
        out = ""
        for idx, (seg, new_para) in enumerate(parts):
            if idx == 0:
                out = seg
            elif new_para:
                out += "\n\n" + seg
            else:
                out += " " + seg
        return out.strip()

    for unit_text, is_new_para in units:
        uw = len(unit_text.split())
        if cur_parts and cur_words + uw > max_words and cur_words >= min_words:
            chunks.append(_join_parts(cur_parts))
            cur_parts = [(unit_text, False)]
            cur_words = uw
        elif cur_parts and cur_words + uw > max_words:
            # Já ultrapassaria max_words mesmo abaixo de min_words: fecha se já estiver razoável
            if cur_words >= max(160, min_words - 70):
                chunks.append(_join_parts(cur_parts))
                cur_parts = [(unit_text, False)]
                cur_words = uw
            else:
                cur_parts.append((unit_text, is_new_para))
                cur_words += uw
        else:
            cur_parts.append((unit_text, is_new_para))
            cur_words += uw

    if cur_parts:
        chunks.append(_join_parts(cur_parts))

    # Rebalanceia os dois últimos chunks caso o último tenha ficado curto demais e o total comporte 2 blocos de 250-350w
    if len(chunks) >= 2:
        last_w = len(chunks[-1].split())
        prev_w = len(chunks[-2].split())
        combined_w = last_w + prev_w
        if last_w < min_words and combined_w >= min_words * 2 and combined_w <= max_words * 2:
            merged = f"{chunks[-2]}\n\n{chunks[-1]}"
            merged_paras = [p.strip() for p in re.split(r"(?<=[.!?…])\s+|\n{2,}", merged) if p.strip()]
            target_half = combined_w // 2
            left_list: list[str] = []
            right_list: list[str] = []
            acc = 0
            for item in merged_paras:
                iw = len(item.split())
                if not right_list and (acc + iw <= target_half + 35 or acc < min_words):
                    left_list.append(item)
                    acc += iw
                else:
                    right_list.append(item)
            if left_list and right_list:
                l_w = sum(len(x.split()) for x in left_list)
                r_w = sum(len(x.split()) for x in right_list)
                if min_words <= l_w <= max_words and min_words <= r_w <= max_words:
                    chunks[-2] = " ".join(left_list)
                    chunks[-1] = " ".join(right_list)

    return chunks


def _alignment_chars_to_words(text: str, alignment: dict[str, Any]) -> list[WordTiming]:
    """Converte alinhamento caractere-a-caractere da API ElevenLabs em WordTiming."""
    chars = alignment.get("characters") or []
    starts = alignment.get("character_start_times_seconds") or []
    ends = alignment.get("character_end_times_seconds") or []
    if not chars or len(chars) != len(starts) or len(chars) != len(ends):
        return []

    words: list[WordTiming] = []
    cur_chars: list[str] = []
    w_start: float | None = None
    w_end: float = 0.0

    for ch, st, en in zip(chars, starts, ends):
        if str(ch).isspace():
            if cur_chars and w_start is not None:
                words.append(WordTiming("".join(cur_chars), float(w_start), max(float(w_start) + 0.06, float(w_end))))
                cur_chars = []
                w_start = None
        else:
            if w_start is None:
                w_start = float(st)
            w_end = float(en)
            cur_chars.append(str(ch))

    if cur_chars and w_start is not None:
        words.append(WordTiming("".join(cur_chars), float(w_start), max(float(w_start) + 0.06, float(w_end))))

    return _attach_punctuation_to_words(text, words)


def _synthesize_elevenlabs_chunk(
    text: str,
    out_mp3: Path,
    api_key: str,
    voice_id: str,
    model_id: str = ELEVENLABS_MODEL_ID,
) -> list[WordTiming]:
    """Sintetiza um chunk via ElevenLabs REST API (/with-timestamps com fallback para endpoint padrão)."""
    tts_text = clean_text_for_tts(text) or text
    headers = {
        "xi-api-key": api_key,
        "Content-Type": "application/json",
    }
    payload = {
        "text": tts_text,
        "model_id": model_id,
        "voice_settings": {
            "stability": 0.45,
            "similarity_boost": 0.80,
            "style": 0.25,
            "use_speaker_boost": True,
        },
    }

    ts_url = f"https://api.elevenlabs.io/v1/text-to-speech/{voice_id}/with-timestamps"
    resp = requests.post(ts_url, headers=headers, json=payload, timeout=90)
    if resp.status_code == 200:
        data = resp.json()
        audio_b64 = data.get("audio_base64", "")
        if audio_b64:
            out_mp3.write_bytes(base64.b64decode(audio_b64))
            alignment = data.get("alignment") or data.get("normalized_alignment") or {}
            return _alignment_chars_to_words(tts_text, alignment)

    # Fallback para endpoint padrão sem timestamps
    std_url = f"https://api.elevenlabs.io/v1/text-to-speech/{voice_id}"
    headers_mp3 = dict(headers)
    headers_mp3["Accept"] = "audio/mpeg"
    resp2 = requests.post(std_url, headers=headers_mp3, json=payload, timeout=90)
    if resp2.status_code != 200:
        raise RuntimeError(f"ElevenLabs HTTP {resp2.status_code}: {resp2.text[:300]}")
    out_mp3.write_bytes(resp2.content)
    return []


def _synthesize_chunk_proportional_fallback(text: str, duration_sec: float) -> list[WordTiming]:
    tokens = [w for w in text.split() if w]
    total_c = sum(len(w) for w in tokens) or 1
    cur_t = 0.0
    out: list[WordTiming] = []
    span = max(0.2, duration_sec * 0.95)
    for w in tokens:
        wd = span * (len(w) / total_c)
        out.append(WordTiming(w, cur_t, cur_t + wd))
        cur_t += wd
    return out


def _format_srt_time(seconds: float) -> str:
    seconds = max(0.0, seconds)
    ms_total = int(round(seconds * 1000))
    h = ms_total // 3_600_000
    m = (ms_total % 3_600_000) // 60_000
    s = (ms_total % 60_000) // 1000
    ms = ms_total % 1000
    return f"{h:02d}:{m:02d}:{s:02d},{ms:03d}"


def _group_long_subtitle_words(words: list[WordTiming]) -> list[list[WordTiming]]:
    """Agrupa palavras em linhas limpas de 4–7 palavras (<=46 chars) ideais para 16:9 widescreen."""
    groups: list[list[WordTiming]] = []
    cur: list[WordTiming] = []
    cur_chars = 0

    for wt in words:
        if cur and (wt.start_sec - cur[-1].end_sec) > 0.45:
            groups.append(cur)
            cur = []
            cur_chars = 0
        cur.append(wt)
        cur_chars += len(wt.word) + 1
        ends_strong = wt.word.endswith((".", "!", "?", "…"))
        if len(cur) >= 7 or cur_chars >= 46 or (ends_strong and len(cur) >= 2):
            groups.append(cur)
            cur = []
            cur_chars = 0
    if cur:
        groups.append(cur)
    return groups


def _build_long_ass_subtitles(
    words: list[WordTiming],
    ass_path: Path,
    highlight_bgr: str = "&H00382BFF&",
) -> None:
    """Cria arquivo .ASS calibrado para 1920x1080 (legendas cinematográficas discretas na base)."""
    style_hl, _ = _normalize_ass_colors(highlight_bgr)
    header = f"""[Script Info]
ScriptType: v4.00+
PlayResX: {LONG_VIDEO_WIDTH}
PlayResY: {LONG_VIDEO_HEIGHT}
WrapStyle: 0
ScaledBorderAndShadow: yes

[V4+ Styles]
Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding
Style: HorrorLong,Arial,54,&H00F2F2F2,{style_hl},&H00080A0E,&H96000000,-1,0,0,0,100,100,0.6,0,1,3.5,2,2,120,120,64,1

[Events]
Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text
"""
    groups = _group_long_subtitle_words(words)
    lines = [header]
    for idx, grp in enumerate(groups):
        start_t = grp[0].start_sec
        end_t = grp[-1].end_sec
        if idx + 1 < len(groups):
            next_start = groups[idx + 1][0].start_sec
            end_t = min(max(end_t + 0.08, start_t + 0.35), next_start)
        else:
            end_t = max(end_t + 0.25, start_t + 0.45)

        clean_tokens = [c for c in (_clean_ass_word(w.word) for w in grp) if c]
        if not clean_tokens:
            continue
        payload = " ".join(clean_tokens)
        lines.append(
            f"Dialogue: 0,{_format_ass_time(start_t)},{_format_ass_time(end_t)},HorrorLong,,0,0,0,,{payload}"
        )

    ass_path.write_text("\n".join(lines) + "\n", encoding="utf-8-sig")


def _build_srt_subtitles(words: list[WordTiming], srt_path: Path) -> None:
    """Gera arquivo .SRT padrão para upload no YouTube ou players externos."""
    groups = _group_long_subtitle_words(words)
    blocks: list[str] = []
    for idx, grp in enumerate(groups, start=1):
        start_t = grp[0].start_sec
        end_t = grp[-1].end_sec
        if idx < len(groups):
            next_start = groups[idx][0].start_sec
            end_t = min(max(end_t + 0.08, start_t + 0.35), next_start)
        else:
            end_t = max(end_t + 0.25, start_t + 0.45)
        text_line = " ".join(w.word for w in grp)
        blocks.append(f"{idx}\n{_format_srt_time(start_t)} --> {_format_srt_time(end_t)}\n{text_line}\n")

    srt_path.write_text("\n".join(blocks), encoding="utf-8")


def _make_silence_mp3(ffmpeg_bin: str, ffprobe_bin: str, out_mp3: Path, duration_sec: float) -> float:
    subprocess.run(
        [
            ffmpeg_bin,
            "-y",
            "-f",
            "lavfi",
            "-i",
            "anullsrc=r=44100:cl=stereo",
            "-t",
            f"{duration_sec:.3f}",
            "-c:a",
            "libmp3lame",
            "-b:a",
            "192k",
            str(out_mp3),
        ],
        capture_output=True,
        check=True,
    )
    return _get_audio_duration(ffprobe_bin, out_mp3)


def generate_long_narration_chunks(
    draft: Any,
    work_dir: Path,
    ffmpeg_bin: str = "ffmpeg",
    ffprobe_bin: str = "ffprobe",
    provider: str = TTS_PROVIDER,
    voice: str = TTS_VOICE,
    rate: str = "-2%",
    pitch: str = "-8Hz",
    elevenlabs_voice_id: str = "",
    highlight_bgr: str = "&H00382BFF&",
) -> LongNarrationResult:
    """Sintetiza cada capítulo em chunks de 250–350 palavras, grava durações exatas e gera legendas 16:9."""
    work_dir.mkdir(parents=True, exist_ok=True)
    chunks_dir = work_dir / "audio_chunks"
    chapters_audio_dir = work_dir / "audio_chapters"
    chunks_dir.mkdir(parents=True, exist_ok=True)
    chapters_audio_dir.mkdir(parents=True, exist_ok=True)

    prov_req = (provider or "auto").strip().lower()
    use_eleven = prov_req == "elevenlabs" or (prov_req == "auto" and bool(ELEVENLABS_API_KEY))
    el_voice = elevenlabs_voice_id.strip() or ELEVENLABS_VOICE_ID

    if prov_req == "elevenlabs" and not ELEVENLABS_API_KEY:
        raise RuntimeError(
            "TTS_PROVIDER='elevenlabs' selecionado, mas ELEVENLABS_API_KEY não está definida no .env."
        )

    chunk_pause_mp3 = chunks_dir / "_pause_chunk.mp3"
    chapter_pause_mp3 = chunks_dir / "_pause_chapter.mp3"
    chunk_pause_dur = _make_silence_mp3(ffmpeg_bin, ffprobe_bin, chunk_pause_mp3, 0.24)
    chapter_pause_dur = _make_silence_mp3(ffmpeg_bin, ffprobe_bin, chapter_pause_mp3, 0.72)

    all_words: list[WordTiming] = []
    chapters_meta: list[ChapterTimingMeta] = []
    full_concat_entries: list[str] = []
    timeline_cursor = 0.0
    provider_used = "elevenlabs" if use_eleven else "edge"
    voice_used = el_voice if use_eleven else voice

    for ch_idx, ch in enumerate(draft.chapters):
        text_chunks = split_chapter_into_tts_chunks(ch.narration_text)
        ch_start = timeline_cursor
        ch_chunk_files: list[Path] = []
        ch_chunks_meta: list[AudioChunkMeta] = []
        ch_words: list[WordTiming] = []

        for ck_idx, ck_text in enumerate(text_chunks, start=1):
            ck_mp3 = chunks_dir / f"ch{ch.chapter_index:02d}_chunk{ck_idx:02d}.mp3"
            raw_words: list[WordTiming] = []

            if use_eleven:
                try:
                    raw_words = _synthesize_elevenlabs_chunk(
                        ck_text,
                        ck_mp3,
                        api_key=ELEVENLABS_API_KEY,
                        voice_id=el_voice,
                    )
                except Exception as exc:
                    if prov_req == "elevenlabs":
                        raise
                    print(f"[Aviso] ElevenLabs falhou no Cap.{ch.chapter_index} bloco {ck_idx} ({exc}); usando Edge-TTS.")
                    use_eleven = False
                    provider_used = "edge"
                    voice_used = voice
                    raw_words = asyncio.run(_synthesize_segment(ck_text, ck_mp3, voice, rate, pitch))
            else:
                raw_words = asyncio.run(_synthesize_segment(ck_text, ck_mp3, voice, rate, pitch))

            ck_dur = _get_audio_duration(ffprobe_bin, ck_mp3)
            if not raw_words:
                raw_words = _synthesize_chunk_proportional_fallback(ck_text, ck_dur)
            else:
                raw_words = _attach_punctuation_to_words(ck_text, raw_words)

            ck_start = timeline_cursor
            ck_end = ck_start + ck_dur
            for wt in raw_words:
                shifted = WordTiming(
                    word=wt.word,
                    start_sec=round(ck_start + wt.start_sec, 4),
                    end_sec=round(ck_start + wt.end_sec, 4),
                )
                ch_words.append(shifted)
                all_words.append(shifted)

            rel_audio = ck_mp3.relative_to(work_dir).as_posix()
            ch_chunks_meta.append(
                AudioChunkMeta(
                    chunk_index=ck_idx,
                    chapter_index=ch.chapter_index,
                    audio_path=rel_audio,
                    text=ck_text,
                    word_count=len(ck_text.split()),
                    start_sec=round(ck_start, 3),
                    end_sec=round(ck_end, 3),
                    duration_sec=round(ck_dur, 3),
                )
            )
            ch_chunk_files.append(ck_mp3)
            full_concat_entries.append(f"file '{ck_mp3.resolve().as_posix()}'")

            timeline_cursor = ck_end
            if ck_idx < len(text_chunks):
                full_concat_entries.append(f"file '{chunk_pause_mp3.resolve().as_posix()}'")
                timeline_cursor += chunk_pause_dur

        # Concatena o áudio isolado deste capítulo
        ch_mp3 = chapters_audio_dir / f"chapter_{ch.chapter_index:02d}.mp3"
        ch_list_txt = chunks_dir / f"ch{ch.chapter_index:02d}_concat.txt"
        ch_entries: list[str] = []
        for idx_f, fpath in enumerate(ch_chunk_files):
            ch_entries.append(f"file '{fpath.resolve().as_posix()}'")
            if idx_f < len(ch_chunk_files) - 1:
                ch_entries.append(f"file '{chunk_pause_mp3.resolve().as_posix()}'")
        ch_list_txt.write_text("\n".join(ch_entries) + "\n", encoding="utf-8")
        subprocess.run(
            [
                ffmpeg_bin,
                "-y",
                "-f",
                "concat",
                "-safe",
                "0",
                "-i",
                str(ch_list_txt),
                "-ar",
                "44100",
                "-ac",
                "2",
                "-c:a",
                "libmp3lame",
                "-b:a",
                "192k",
                str(ch_mp3),
            ],
            capture_output=True,
            check=True,
        )

        # Pausa dramática entre capítulos (exceto após o último)
        if ch_idx < len(draft.chapters) - 1:
            full_concat_entries.append(f"file '{chapter_pause_mp3.resolve().as_posix()}'")
            timeline_cursor += chapter_pause_dur

        ch_end = timeline_cursor
        chapters_meta.append(
            ChapterTimingMeta(
                chapter_index=ch.chapter_index,
                chapter_id=ch.chapter_id,
                title=ch.title,
                role=ch.role,
                ambient_profile=ch.ambient_profile,
                audio_path=ch_mp3,
                start_sec=round(ch_start, 3),
                end_sec=round(ch_end, 3),
                duration_sec=round(ch_end - ch_start, 3),
                word_count=len(ch.narration_text.split()),
                chunks=ch_chunks_meta,
                words=ch_words,
            )
        )

    concat_txt = chunks_dir / "full_concat_list.txt"
    concat_txt.write_text("\n".join(full_concat_entries) + "\n", encoding="utf-8")
    raw_narration_mp3 = work_dir / "narration_raw.mp3"
    subprocess.run(
        [
            ffmpeg_bin,
            "-y",
            "-f",
            "concat",
            "-safe",
            "0",
            "-i",
            str(concat_txt),
            "-ar",
            "44100",
            "-ac",
            "2",
            "-c:a",
            "libmp3lame",
            "-b:a",
            "192k",
            str(raw_narration_mp3),
        ],
        capture_output=True,
        check=True,
    )

    total_audio_dur = _get_audio_duration(ffprobe_bin, raw_narration_mp3) + 0.40
    # Ajusta último capítulo para fechar exatamente na duração final
    if chapters_meta:
        last_ch = chapters_meta[-1]
        last_ch.end_sec = round(total_audio_dur, 3)
        last_ch.duration_sec = round(max(1.0, last_ch.end_sec - last_ch.start_sec), 3)

    ass_path = work_dir / "captions_long.ass"
    srt_path = work_dir / "captions_long.srt"
    _build_long_ass_subtitles(all_words, ass_path, highlight_bgr=highlight_bgr)
    _build_srt_subtitles(all_words, srt_path)

    return LongNarrationResult(
        audio_path=raw_narration_mp3,
        ass_path=ass_path,
        srt_path=srt_path,
        total_duration=round(total_audio_dur, 3),
        chapters_meta=chapters_meta,
        all_words=all_words,
        provider_used=provider_used,
        voice_used=voice_used,
    )
