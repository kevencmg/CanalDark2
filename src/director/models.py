"""Modelos de dados, presets de entidade, paletas e utilitários base do Diretor 2.5D."""

from __future__ import annotations

import hashlib
import re
from dataclasses import dataclass, field
from typing import Any

# ==============================================================================
# 1. ELENCO CONSISTENTE POR HISTÓRIA (CADA VÍDEO TEM PERSONAGENS ÚNICOS!)
# ==============================================================================

@dataclass
class CharacterLook:
    coat_rgb: tuple[float, float, float]
    pants_rgb: tuple[float, float, float]
    hair_rgb: tuple[float, float, float]
    skin_rgb: tuple[float, float, float]
    hair_style: str
    outfit_style: str = "jacket"
    glasses: bool = False
    is_female: bool = False
    is_child: bool = False
    is_ghost: bool = False
    default_emotion: str = ""
    accessory: str = ""


@dataclass
class StoryCast:
    protagonist: CharacterLook
    secondary: CharacterLook
    antagonist: CharacterLook
    palette_tint: tuple[float, float, float]  # sutil assinatura cromática única por vídeo
    spouse: CharacterLook | None = None
    children: list[CharacterLook] = field(default_factory=list)
    victim: CharacterLook | None = None
    doctor: CharacterLook | None = None
    mother: CharacterLook | None = None
    sister: CharacterLook | None = None
    driver: CharacterLook | None = None
    bystander_female: CharacterLook | None = None
    ally_helper: CharacterLook | None = None
    has_visible_threat: bool = False
    has_human_stalker: bool = False
    has_car: bool = False
    is_delivery: bool = False
    has_under_bed_threat: bool = False
    has_baby_crib: bool = False
    is_child_bed_story: bool = False
    has_companion: bool = False


@dataclass
class SceneDirective:
    scene_index: int
    total_scenes: int
    env_id: str
    action_beat: str
    camera_mode: str  # "wide_pan", "medium_two", "push_in", "over_shoulder", "handheld_tense"
    clock_text: str
    prop_main: str
    overlay_cue: str  # "", "dating_cards", "invoice_call", "chat_bubbles", "sound_knock", "heartbeat"
    door_state: str   # "closed", "creaking", "open_dark", "pounding"
    weather: str      # "clear_night", "rain", "fog"
    is_horror: bool
    extras: tuple = ()  # elenco extra presente na cena: "spouse", "children", "entity"
    entity_appearance: str = "shadow"  # "shadow", "white_glow", "ghost_pale", "silhouette_red_eyes"
    scene_text: str = ""


_VALID_ENTITY_APPEARANCES: frozenset[str] = frozenset(
    {"shadow", "white_glow", "ghost_pale", "silhouette_red_eyes"}
)

ENTITY_APPEARANCE_PRESETS: dict[str, dict[str, Any]] = {
    "shadow": {
        "coat_rgb": (0.04, 0.05, 0.08),
        "pants_rgb": (0.03, 0.04, 0.07),
        "skin_rgb": (0.06, 0.07, 0.11),
        "hair_rgb": (0.02, 0.03, 0.05),
        "emotion": "shadow_eyes",
        "alpha": 1.0,
    },
    "white_glow": {
        "coat_rgb": (0.90, 0.94, 0.98),
        "pants_rgb": (0.82, 0.88, 0.95),
        "skin_rgb": (0.96, 0.98, 1.0),
        "hair_rgb": (0.92, 0.95, 1.0),
        "emotion": "hollow_dark_eyes",
        "alpha": 0.94,
    },
    "ghost_pale": {
        "coat_rgb": (0.76, 0.84, 0.92),
        "pants_rgb": (0.66, 0.76, 0.86),
        "skin_rgb": (0.88, 0.93, 0.98),
        "hair_rgb": (0.72, 0.80, 0.90),
        "emotion": "hollow_dark_eyes",
        "alpha": 0.58,
    },
    "silhouette_red_eyes": {
        "coat_rgb": (0.04, 0.05, 0.08),
        "pants_rgb": (0.03, 0.04, 0.07),
        "skin_rgb": (0.06, 0.07, 0.11),
        "hair_rgb": (0.02, 0.03, 0.05),
        "emotion": "hollow_red_eyes",
        "alpha": 1.0,
    },
}

_ENT_RED_EYES_RE = re.compile(
    r"\b(?:olhos\s+(?:vermelh\w*|em\s+brasa|de\s+fogo|escarlat\w*)|dem[ôo]ni[oa]\w*|diabo|chifres)\b",
    re.IGNORECASE,
)
_ENT_WHITE_GLOW_RE = re.compile(
    r"(?:\b(?:figura|vulto|silhueta|criatura|mulher|homem|pessoa|forma|entidade|ser)\s+(?:(?:tod[oa]|totalmente|completamente)\s+)?branc[oa]\b"
    r"|\b(?:vestido\s+branco|roupa\s+branca|luminos[oa]|brilhante|clar[ãa]o|incandescente|radiante)\b"
    r"|\b(?:emana\w*|irradia\w*|cercad[oa]\s+de|feito\s+de|brilhava\s+com)\s+luz\b"
    r"|\bluz\s+(?:branca|forte|intensa|cegante|estranha)\b)",
    re.IGNORECASE,
)
_ENT_GHOST_PALE_RE = re.compile(
    r"\b(?:fantasma|esp[íi]rito|p[áa]lid[oa]|transparente|transl[úu]cid[oa]|esbranqui[çc]ad[oa]|"
    r"apari[çc][ãa]o|alma\s+penada|espectral)\b",
    re.IGNORECASE,
)
_ENT_DEER_SKULL_RE = re.compile(r"\b(?:cervo|galhada|chifres?)\b", re.IGNORECASE)
_WOODS_CAMPFIRE_RE = re.compile(r"\b(?:fogueira|acampamento)\b", re.IGNORECASE)
_WOODS_TRACKS_RE = re.compile(r"\btrilhos?\b", re.IGNORECASE)
_WOODS_BRIDGE_RE = re.compile(r"\bponte\b", re.IGNORECASE)
_PERSISTENT_HAND_PROPS: frozenset[str] = frozenset(
    {
        "flashlight", "phone", "dual_phones", "crowbar", "mug",
        "wine_glass", "newspaper", "letter", "pizza_box", "bag", "basket",
    }
)
_DROP_PROP_RE = re.compile(
    r"\b(?:larguei|largou|soltei|soltou|guardei|guardou|deixei\s+cair|joguei\s+fora|"
    r"apaguei\s+a\s+lanterna|desliguei\s+a\s+lanterna|sem\s+lanterna|"
    r"bateria\s+(?:da\s+lanterna\s+)?acabou|fiquei\s+sem\s+(?:a\s+)?lanterna)\b",
    re.IGNORECASE,
)
_CONFRONT_REACTION_BEATS: frozenset[str] = frozenset(
    {
        "monster_or_stalker_reveal", "intruder_on_couch_reveal", "bed_intruder_reveal",
        "wake_spouse", "entity_retreat", "hear_strange_sound", "investigate_darkness",
        "search_look", "alone_disturbed_reflection", "lingering_horror_ending",
        "stranger_approaches", "stranger_confront_dialogue", "ring_bell_door_opens_reveal",
    }
)


def detect_entity_appearance(text: str, explicit: str = "") -> str:
    """Detecta deterministicamente o preset visual da entidade com base em campo explícito ou palavras-chave."""
    exp_clean = str(explicit or "").strip().lower()
    if exp_clean in _VALID_ENTITY_APPEARANCES:
        return exp_clean
    low = str(text or "").lower()
    if not low:
        return "shadow"
    if _ENT_RED_EYES_RE.search(low):
        return "silhouette_red_eyes"
    if _ENT_WHITE_GLOW_RE.search(low):
        return "white_glow"
    if _ENT_GHOST_PALE_RE.search(low):
        return "ghost_pale"
    return "shadow"


def _resolve_scene_entity_appearance(scene: Any, full_text: str = "") -> str:
    cfg = getattr(scene, "shot_config", None)
    cfg_dict = cfg if isinstance(cfg, dict) else {}
    explicit = str(getattr(scene, "entity_appearance", "") or cfg_dict.get("entity_appearance") or "").strip()
    detected = detect_entity_appearance(getattr(scene, "narration", ""), explicit=explicit)
    if detected == "shadow" and not explicit and full_text:
        return detect_entity_appearance(full_text)
    return detected


def compute_auto_facing(
    protagonist_x: float,
    entity_x: float | None,
    default_facing: int,
    action_beat: str = "",
    entity_visible: bool = False,
    has_flashlight: bool = False,
    companion_on_left: bool = False,
) -> int:
    """Calcula direção (facing) automática apontando protagonista e lanterna para a entidade em encontros/reações."""
    if entity_visible and entity_x is not None and action_beat in _CONFRONT_REACTION_BEATS:
        facing = 1 if entity_x >= protagonist_x else -1
    else:
        facing = default_facing
    if has_flashlight and companion_on_left and facing == -1:
        return 1
    return facing



_LIT_INDOOR_ENVS: frozenset[str] = frozenset(
    {"bedroom_night", "living_room_couch", "kitchen_dining", "bathroom_mirror"}
)
_KEEP_FLASHLIGHT_INDOOR_RE = re.compile(r"\b(?:lanterna|escuro)\b", re.IGNORECASE)


def apply_prop_persistence(directives: list[SceneDirective], scenes: list[Any]) -> list[SceneDirective]:
    """Mantém active_prop (ex: flashlight) entre cenas consecutivas até largar ou trocar de objeto."""
    active_prop = ""
    for d, sc in zip(directives, scenes):
        cfg = getattr(sc, "shot_config", None)
        cfg_dict = cfg if isinstance(cfg, dict) else {}
        narr_low = str(getattr(sc, "narration", "") or "").lower()
        raw_cfg_prop = str(cfg_dict.get("prop") or cfg_dict.get("prop_main") or "").strip().lower()
        explicit_drop = bool(cfg_dict.get("drop_prop")) or raw_cfg_prop == "none" or bool(_DROP_PROP_RE.search(narr_low))

        if explicit_drop:
            active_prop = ""
            if bool(cfg_dict.get("drop_prop")) or raw_cfg_prop == "none":
                d.prop_main = ""
            continue

        if raw_cfg_prop and raw_cfg_prop in _PERSISTENT_HAND_PROPS and not d.prop_main:
            d.prop_main = raw_cfg_prop

        if d.prop_main:
            if d.prop_main in _PERSISTENT_HAND_PROPS:
                active_prop = d.prop_main
        elif active_prop:
            d.prop_main = active_prop

        if d.env_id in _LIT_INDOOR_ENVS and not _KEEP_FLASHLIGHT_INDOOR_RE.search(narr_low):
            if active_prop == "flashlight":
                active_prop = ""
            if d.prop_main == "flashlight":
                d.prop_main = ""
    return directives


def _sanitize_descend_flashlight(env_id: str, action_beat: str, prop_main: str) -> tuple[str, str]:
    """Converte descend_flashlight fora de basement_cellar para investigate_darkness (evita 'descer do céu')."""
    if action_beat == "descend_flashlight" and env_id != "basement_cellar":
        return "investigate_darkness", "flashlight"
    return action_beat, prop_main


_SKIN_PALETTES = [
    (0.95, 0.80, 0.70),
    (0.89, 0.71, 0.58),
    (0.76, 0.55, 0.42),
    (0.56, 0.38, 0.28),
    (0.92, 0.76, 0.66),
]

_HAIR_PALETTES = [
    (0.12, 0.09, 0.08),
    (0.24, 0.15, 0.10),
    (0.38, 0.22, 0.13),
    (0.16, 0.16, 0.20),
    (0.52, 0.34, 0.18),
]

_COAT_PALETTES_RELATOS = [
    (0.20, 0.46, 0.78),  # azul cobalto
    (0.18, 0.58, 0.46),  # verde esmeralda
    (0.76, 0.26, 0.30),  # vermelho carmim
    (0.54, 0.32, 0.72),  # roxo urbano
    (0.82, 0.48, 0.18),  # âmbar queimado
    (0.22, 0.54, 0.64),  # petróleo
]

_COAT_PALETTES_DARK = [
    (0.22, 0.34, 0.50),
    (0.18, 0.44, 0.40),
    (0.46, 0.22, 0.26),
    (0.28, 0.28, 0.40),
    (0.36, 0.30, 0.24),
    (0.20, 0.38, 0.46),
]

_TINT_SIGNATURES = [
    (1.00, 0.98, 0.96),
    (0.95, 0.99, 1.02),
    (1.02, 0.96, 1.00),
    (0.97, 1.01, 0.97),
    (1.03, 0.99, 0.94),
]


def _seed_int(key: str) -> int:
    return int(hashlib.sha256(key.encode("utf-8")).hexdigest()[:12], 16)


_KID_COATS = [
    (0.66, 0.30, 0.38),
    (0.28, 0.46, 0.68),
    (0.70, 0.56, 0.24),
    (0.36, 0.60, 0.42),
]

__all__ = [
    "CharacterLook",
    "StoryCast",
    "SceneDirective",
    "_VALID_ENTITY_APPEARANCES",
    "ENTITY_APPEARANCE_PRESETS",
    "_ENT_RED_EYES_RE",
    "_ENT_WHITE_GLOW_RE",
    "_ENT_GHOST_PALE_RE",
    "_ENT_DEER_SKULL_RE",
    "_WOODS_CAMPFIRE_RE",
    "_WOODS_TRACKS_RE",
    "_WOODS_BRIDGE_RE",
    "_PERSISTENT_HAND_PROPS",
    "_DROP_PROP_RE",
    "_CONFRONT_REACTION_BEATS",
    "_LIT_INDOOR_ENVS",
    "_KEEP_FLASHLIGHT_INDOOR_RE",
    "detect_entity_appearance",
    "_resolve_scene_entity_appearance",
    "compute_auto_facing",
    "apply_prop_persistence",
    "_sanitize_descend_flashlight",
    "_SKIN_PALETTES",
    "_HAIR_PALETTES",
    "_COAT_PALETTES_RELATOS",
    "_COAT_PALETTES_DARK",
    "_TINT_SIGNATURES",
    "_KID_COATS",
    "_seed_int",
]
