"""Configurações centrais do pipeline CanalDark (Reddit + Animação Estilo Lego)."""

from __future__ import annotations

import os
from pathlib import Path
from dotenv import load_dotenv

BASE_DIR = Path(__file__).resolve().parent.parent
load_dotenv(BASE_DIR / ".env")

# Diretórios do projeto
ASSETS_DIR = BASE_DIR / "assets"
FONTS_DIR = ASSETS_DIR / "fonts"
MUSIC_DIR = ASSETS_DIR / "music"
SFX_DIR = ASSETS_DIR / "sfx"
DATA_DIR = BASE_DIR / "data"
STORIES_DIR = DATA_DIR / "stories"
SERIES_DIR = DATA_DIR / "series"
OUTPUT_DIR = BASE_DIR / "output"
SEEN_POSTS_FILE = DATA_DIR / "seen_posts.json"
SEEN_LEGENDS_FILE = DATA_DIR / "seen_legends.json"

for _folder in (FONTS_DIR, MUSIC_DIR, SFX_DIR, STORIES_DIR, SERIES_DIR, OUTPUT_DIR):
    _folder.mkdir(parents=True, exist_ok=True)

# Configurações de Vídeo (Vertical 9:16 para Shorts, Reels e TikTok)
VIDEO_WIDTH = 1080
VIDEO_HEIGHT = 1920
VIDEO_FPS = 30
SHORT_SCENE_MIN_SEC = 4.0
SHORT_SCENE_MAX_SEC = 6.0

# Configurações de Vídeo Longo (Widescreen 16:9 para YouTube Long-Form 8–12 min)
LONG_VIDEO_WIDTH = 1920
LONG_VIDEO_HEIGHT = 1080
LONG_VIDEO_FPS = 30
LONG_CROSSFADE_SEC = 0.4
LONG_SCENE_MIN_SEC = 8.0
LONG_SCENE_MAX_SEC = 12.0
LONG_MIN_WORDS = 1450
LONG_MAX_WORDS = 1650
LONG_CHUNK_MIN_WORDS = 250
LONG_CHUNK_MAX_WORDS = 350
LONG_VOICE_TARGET_LUFS = -14.0
LONG_AMBIENT_DB = -26.0
LONG_SFX_PRE_OFFSET_SEC = 0.5
LONG_HORROR_STYLE_PREFIX = (
    "Dark atmospheric horror digital painting, widescreen 16:9, cinematic moody lighting, "
    "deep shadows, rich environmental detail, eerie suspense, no text, no watermark."
)
SHORT_HORROR_DEPTH_STYLE_PREFIX = (
    "Dark atmospheric horror digital painting, vertical 9:16 composition, cinematic lighting, "
    "rich environmental detail, eerie suspense storytelling, no text, no watermark."
)

# Configurações de Voz (Edge-TTS gratuito e ElevenLabs opcional)
TTS_VOICE = os.getenv("TTS_VOICE", "pt-BR-AntonioNeural")
TTS_RATE = os.getenv("TTS_RATE", "+12%")
TTS_PITCH = os.getenv("TTS_PITCH", "+0Hz")
TTS_PROVIDER = os.getenv("TTS_PROVIDER", "auto").strip().lower()
ELEVENLABS_API_KEY = os.getenv("ELEVENLABS_API_KEY", "").strip()
ELEVENLABS_VOICE_ID = os.getenv("ELEVENLABS_VOICE_ID", "pNInz6obpgDQGcFmaJgB").strip()
ELEVENLABS_MODEL_ID = os.getenv("ELEVENLABS_MODEL_ID", "eleven_multilingual_v2").strip()

# Identidade do Canal
CHANNEL_HANDLE = os.getenv("CHANNEL_HANDLE", "@HistorinhasReddit")

# Chave opcional Gemini Free Tier para adaptação automática com IA
GEMINI_API_KEY = os.getenv("GEMINI_API_KEY", "").strip()
GEMINI_MODEL = os.getenv("GEMINI_MODEL", "gemini-3.5-flash")
GEMINI_FALLBACK_MODELS: list[str] = ["gemini-3.5-flash", "gemini-3.5-flash-lite"]

# Subreddits recomendados para histórias curtas e envolventes
DEFAULT_SUBREDDITS_BR = [
    "EuSouOBabaca",
    "relatosdoreddit",
    "desabafos",
]

DEFAULT_SUBREDDITS_EN = [
    "AmItheAsshole",
    "tifu",
    "TrueOffMyChest",
    "confession",
    "EntitledPeople",
]

DEFAULT_SUBREDDITS_HORROR_BR = [
    "relatossobrenaturais",
    "sobrenaturalbrasil",
]

SUBREDDITS_SKINWALKER = [
    "Skinwalkers",
    "CrawlerSightings",
    "Humanoidencounters",
    "BackwoodsCreepy",
    "TheTruthIsHere",
    "nosleep",
]

SUBREDDITS_ASSOMBRACAO = [
    "Paranormal",
    "Ghosts",
    "Haunted",
    "CreepyEncounters",
    "Ghoststories",
]

HORROR_SEARCH_QUERIES_SKINWALKER = [
    "skinwalker",
    "mimic",
    "imitating my voice",
    "in the woods",
    "whistling at night",
]

HORROR_SEARCH_QUERIES_ASSOMBRACAO = [
    "shadow figure",
    "haunted house",
    "night shift paranormal",
    "footsteps upstairs",
]

HORROR_SEARCH_QUERIES = HORROR_SEARCH_QUERIES_SKINWALKER + HORROR_SEARCH_QUERIES_ASSOMBRACAO

MIN_STORY_CHARS_SHORT = 600
MIN_STORY_CHARS_LONG = 2500

# Credenciais opcionais PRAW / Reddit API (fallback automático para JSON público + Arctic Shift)
REDDIT_CLIENT_ID = os.getenv("REDDIT_CLIENT_ID", "").strip()
REDDIT_CLIENT_SECRET = os.getenv("REDDIT_CLIENT_SECRET", "").strip()
REDDIT_USER_AGENT = os.getenv("REDDIT_USER_AGENT", "windows:canaldark.curadoria:v2.0").strip()

DEFAULT_SUBREDDITS_HORROR = list(
    dict.fromkeys(SUBREDDITS_SKINWALKER + SUBREDDITS_ASSOMBRACAO + DEFAULT_SUBREDDITS_HORROR_BR)
)

# Estilo base fixo para manter consistência visual estilo "The LEGO Movie"
LEGO_STYLE_PROMPT = (
    "3D miniature LEGO brickfilm style scene, expressive yellow LEGO minifigure characters, "
    "everything built from glossy ABS plastic LEGO bricks and studs, subtle surface micro-scratches "
    "and fingerprints, cinematic studio lighting, shallow depth of field macro tilt-shift photography, "
    "The LEGO Movie aesthetic, vibrant colors, vertical 9:16 composition, ultra detailed 8k render, "
    "no text, no watermark, no speech bubbles"
)
