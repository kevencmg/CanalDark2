"""Perfis dedicados para os 4 Canais Dark separados (voz, cores, card, trilha sonora e estilo Lego)."""

from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path
from src.config import LONG_HORROR_STYLE_PREFIX, OUTPUT_DIR


@dataclass(frozen=True)
class ChannelProfile:
    key: str
    display_name: str
    handle: str
    folder_name: str
    tts_voice: str
    tts_rate: str
    tts_pitch: str
    ass_highlight_bgr: str  # Formato ASS: &H00BBGGRR&
    card_theme: str  # "reddit_orange", "horror_red", "folklore_gold", "apocalypse_amber"
    bgm_style: str  # "lofi_light", "horror_drone", "folklore_mystery", "apocalypse_tension"
    lego_style_suffix: str
    default_hashtags: list[str]
    long_tts_rate: str = "-2%"
    long_tts_pitch: str = "-6Hz"
    long_style_prefix: str = LONG_HORROR_STYLE_PREFIX
    long_default_hashtags: list[str] = field(default_factory=list)
    elevenlabs_voice_id: str = ""

    @property
    def output_dir(self) -> Path:
        p = OUTPUT_DIR / self.folder_name
        p.mkdir(parents=True, exist_ok=True)
        return p


CHANNELS: dict[str, ChannelProfile] = {
    "relatos": ChannelProfile(
        key="relatos",
        display_name="Historinhas Reddit",
        handle="@HistorinhasReddit",
        folder_name="canal_1_relatos",
        tts_voice="pt-BR-AntonioNeural",
        tts_rate="+12%",
        tts_pitch="+0Hz",
        ass_highlight_bgr="&H0000EAFF&",  # Amarelo Lego (#FFEA00)
        card_theme="reddit_orange",
        bgm_style="lofi_light",
        lego_style_suffix=(
            "3D miniature LEGO brickfilm style scene, expressive yellow LEGO minifigure characters, "
            "everything built from glossy ABS plastic LEGO bricks and studs, subtle surface micro-scratches, "
            "cinematic studio lighting, shallow depth of field macro tilt-shift photography, "
            "The LEGO Movie aesthetic, vibrant colors, vertical 9:16 composition, no text, no watermark"
        ),
        default_hashtags=[
            "#historiasdoreddit",
            "#eusouobabaca",
            "#relatos",
            "#lego",
            "#shorts",
            "#tiktokbrasil",
        ],
        long_tts_rate="+2%",
        long_tts_pitch="+0Hz",
        long_default_hashtags=[
            "#historinhasreddit",
            "#historiasdoreddit",
            "#relatos",
            "#storytime",
        ],
    ),
    "terror": ChannelProfile(
        key="terror",
        display_name="Historinhas Assombradas",
        handle="@HistorinhasAssombradas",
        folder_name="canal_2_terror_reddit",
        tts_voice="pt-BR-AntonioNeural",
        tts_rate="+5%",
        tts_pitch="-8Hz",
        ass_highlight_bgr="&H00382BFF&",  # Vermelho Sangue (#FF2B38)
        card_theme="horror_red",
        bgm_style="horror_drone",
        lego_style_suffix=(
            "Dark eerie 3D miniature LEGO horror brickfilm scene, frightened expressive yellow LEGO minifigure, "
            "everything built from glossy ABS plastic LEGO bricks and studs, creepy cold moonlight and dramatic "
            "flashlight shadows, subtle low volumetric fog over LEGO studs, macro tilt-shift photography, "
            "cinematic suspense lighting, vertical 9:16 composition, no text, no watermark"
        ),
        default_hashtags=[
            "#terrordoreddit",
            "#historiasdeterror",
            "#medo",
            "#nosleepbrasil",
            "#lego",
            "#shorts",
            "#terror",
        ],
        long_tts_rate="-2%",
        long_tts_pitch="-8Hz",
        long_style_prefix=LONG_HORROR_STYLE_PREFIX,
        long_default_hashtags=[
            "#historinhasassombradas",
            "#historiasdeterror",
            "#terrorpsicologico",
            "#relatossobrenaturais",
            "#creepypastabrasil",
            "#terror",
        ],
    ),
    "lendas": ChannelProfile(
        key="lendas",
        display_name="Lendas em Blocos BR",
        handle="@LendasEmBlocos",
        folder_name="canal_3_lendas_br",
        tts_voice="pt-BR-AntonioNeural",
        tts_rate="+6%",
        tts_pitch="-5Hz",
        ass_highlight_bgr="&H0028C8FF&",  # Âmbar Dourado (#FFC828)
        card_theme="folklore_gold",
        bgm_style="folklore_mystery",
        lego_style_suffix=(
            "Atmospheric nocturnal Brazilian mystery 3D LEGO brickfilm scene, expressive yellow LEGO minifigures, "
            "Brazilian small-town and rural scenery built entirely from glossy ABS plastic LEGO bricks, warm flickering "
            "streetlamp vs deep eerie forest shadows, subtle mist, macro tilt-shift photography, The LEGO Movie quality, "
            "vertical 9:16 composition, no text, no watermark"
        ),
        default_hashtags=[
            "#lendasbrasileiras",
            "#lendasurbanas",
            "#folclorebrasileiro",
            "#misterio",
            "#terrorbr",
            "#lego",
            "#shorts",
        ],
        long_tts_rate="-2%",
        long_tts_pitch="-5Hz",
        long_style_prefix=LONG_HORROR_STYLE_PREFIX,
        long_default_hashtags=[
            "#lendasbrasileiras",
            "#lendasurbanas",
            "#folclorebrasileiro",
            "#misterio",
            "#terrorbr",
        ],
    ),
    "apocalipse": ChannelProfile(
        key="apocalipse",
        display_name="Sobrevivente em Blocos",
        handle="@SobreviventeEmBlocos",
        folder_name="canal_4_apocalipse",
        tts_voice="pt-BR-AntonioNeural",
        tts_rate="+7%",
        tts_pitch="-6Hz",
        ass_highlight_bgr="&H000088FF&",  # Laranja Alerta (#FF8800)
        card_theme="apocalypse_amber",
        bgm_style="apocalypse_tension",
        lego_style_suffix=(
            "Post-apocalyptic cinematic 3D LEGO brickfilm scene, weathered glossy ABS plastic LEGO bricks, "
            "abandoned ruined city and survival gear built entirely out of LEGO pieces, dramatic moody rim lighting "
            "and atmospheric dust particles, shallow depth of field macro tilt-shift photography, "
            "The LEGO Movie 3D render quality, vertical 9:16 composition, no text, no watermark"
        ),
        default_hashtags=[
            "#apocalipse",
            "#sobrevivencia",
            "#miniserie",
            "#apocalipsezumbi",
            "#lego",
            "#historia",
            "#shorts",
        ],
        long_tts_rate="-1%",
        long_tts_pitch="-6Hz",
        long_style_prefix=LONG_HORROR_STYLE_PREFIX,
        long_default_hashtags=[
            "#apocalipse",
            "#sobrevivencia",
            "#terror",
            "#apocalipsezumbi",
            "#ficcaocientifica",
        ],
    ),
}


def get_channel(channel_key: str) -> ChannelProfile:
    if channel_key not in CHANNELS:
        valid = ", ".join(CHANNELS.keys())
        raise ValueError(f"Canal '{channel_key}' inválido. Escolha entre: {valid}")
    return CHANNELS[channel_key]
