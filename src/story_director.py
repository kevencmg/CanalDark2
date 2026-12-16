"""Diretor Cinematográfico Narrativo 2.5D — Analisa cada cena da história e encena a ação real em cenários ricos.

Em vez de repetir uma animação fixa como papel de parede para a locução:
1. Cria um Elenco Único por História (`StoryCast`) com aparência, roupas, cabelo e coadjuvantes consistentes.
2. Analisa semanticamente CADA cena (`SceneSpec`) em PT-BR para detectar:
   - Onde a cena acontece (10 cenários arquitetônicos 2.5D detalhados com iluminação, texturas, objetos e paralaxe).
   - O que está acontecendo na cena (rotina, barulho na porta, espelho do banheiro, estranho no sofá, ligação em celulares,
     jantar tenso, discussão, fuga, perseguição, desfecho sombrio ou pergunta ao público).
   - Quais elementos diegéticos visuais entram em cena (relógio marcando a hora citada, ondas sonoras de batida na porta,
     cartões visuais de app/ligação/fatura, feixe de lanterna, chuva/neblina, reflexo no espelho, câmera dramática).
3. Garante variedade de enquadramento (Plano Geral, Plano Médio, Close Dramático, Over-the-Shoulder 2.5D) para que
   nenhuma cena consecutiva pareça repetida.
"""

from __future__ import annotations

import hashlib
import math
import re
from dataclasses import dataclass, field
import cairo
import numpy as np

from src.flat25d_animator import (
    H,
    W,
    _draw_snow_or_dust,
    _draw_stylized_rig,
    _draw_vignette_and_grain,
    _rounded_rect,
)
from src.story_adapter import AdaptedScript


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
) -> int:
    """Calcula direção (facing) automática apontando protagonista e lanterna para a entidade em encontros/reações."""
    if entity_visible and entity_x is not None and action_beat in _CONFRONT_REACTION_BEATS:
        return 1 if entity_x >= protagonist_x else -1
    return default_facing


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


_FEMALE_NAMES = {
    "alyssa", "alice", "ana", "anna", "amanda", "beatriz", "bruna", "camila", "carla", "charlotte", "chloe",
    "claire", "clara", "elena", "emily", "emma", "fernanda", "gabriela", "hannah", "helena", "isabela",
    "jessica", "julia", "júlia", "juliana", "laura", "larissa", "lisa", "luiza", "maria", "mariana", "mia",
    "olivia", "paula", "rachel", "rebeca", "rebecca", "sarah", "sara", "sophia", "sofia", "susie",
    "valentina", "vanessa", "vitória", "aliya", "kate", "katie", "megan", "lily", "grace", "ellie",
}


def _detect_protagonist_female(full_text: str, explicit_gender: str = "") -> bool:
    """Detecta o gênero do(a) protagonista em relatos de 1ª pessoa E de 3ª pessoa (a mulher / ela / nomes)."""
    if explicit_gender == "female":
        return True
    if explicit_gender == "male":
        return False
    low = full_text.lower()
    fem_markers = (
        "sou mulher", "sou uma mulher", "meu noivo", "meu marido", "meu namorado", "meu ex-marido",
        "fiquei assustada", "fiquei apavorada", "estava sozinha", "fiquei grávida", "minha sogra me",
        "como mulher", "trêmula", "tremula", "assustada", "apavorada", "aterrorizada", "paralisada",
        "sozinha em casa", "cansada", "frustrada", "esgotada", "exausta", "incomodada", "chocada", "aliviada",
    )
    masc_markers = (
        "sou homem", "sou um homem", "minha esposa", "minha namorada", "minha ex-noiva", "minha ex noiva",
        "minha noiva", "fiquei assustado", "estou solteiro", "estava sozinho", "assustado", "apavorado",
        "aterrorizado", "paralisado",
    )
    f_score = sum(2 for m in fem_markers if m in low)
    m_score = sum(2 for m in masc_markers if m in low)
    f_score += 5 * len(re.findall(r"\b(?:sou|sendo|ser|como)\s+(?:uma?\s+)?(?:mulher|garota|menina|moça)\b", low))
    f_score += 5 * len(re.findall(r"\btoda\s+(?:garota|mulher|menina)\b|\bnós\s+mulheres\b|\bmeu\s+(?:marido|noivo|namorado|ex-marido)\b|\bnova\s+esposa\b", low))
    m_score += 5 * len(re.findall(r"\b(?:sou|sendo|ser|como)\s+(?:um\s+)?(?:homem|cara|rapaz|garoto)\b|\bminha\s+(?:esposa|noiva|namorada)\b", low))
    f_score += 2 * len(re.findall(r"\b(?:a mulher|a garota|a menina|a jovem|a moça|a senhora)\b", low))
    m_score += 2 * len(re.findall(r"\b(?:o homem|o garoto|o menino|o rapaz|o senhor)\b", low))
    first_person = len(re.findall(r"\b(?:eu|meu|minha|acordei|ouvi|desci|fiquei|estava)\b", low))
    if first_person < 4:
        # Relato em 3ª pessoa: conta os pronomes de quem conduz a história
        f_score += len(re.findall(r"\bela\b", low))
        m_score += len(re.findall(r"\bele\b", low))
    for name in re.findall(r"\b([A-ZÀ-Ý][a-zà-ÿ]{2,})\b", full_text):
        if name.lower() in _FEMALE_NAMES:
            f_score += 3
    return f_score > m_score


_COMPANION_EXPLICIT_RE = re.compile(
    r"\b(?:meu\s+amigo|minha\s+amiga|um\s+amigo|uma\s+amiga|o\s+amigo|a\s+amiga|"
    r"meu\s+colega|minha\s+colega|um\s+colega|uma\s+colega|o\s+colega|a\s+colega|"
    r"companheir[oa]|meu\s+primo|minha\s+prima|parceir[oa])\b",
    re.IGNORECASE,
)
_COMPANION_PLURAL_RE = re.compile(
    r"\b(?:n[óo]s|fomos|vimos|corremos|voltamos|olhamos|est[áa]vamos|caminh[áa]vamos|"
    r"and[áa]vamos|ouvimos|entramos|sa[íi]mos|ficamos|paramos|decidimos|seguimos|congelamos)\b",
    re.IGNORECASE,
)


def _story_facts(script: AdaptedScript) -> dict:
    """Extrai QUEM existe na história inteira (cônjuge, filhos, vítima, entidade, médico, família)."""
    full_text = script.full_narration()
    low = full_text.lower()
    is_fem = _detect_protagonist_female(full_text, getattr(script, "protagonist_gender", ""))

    low_no_self = low.replace("nova esposa", "")
    has_husband = bool(re.search(r"\b(?:marido|esposo|namorado|noivo)\b", low))
    has_wife = bool(re.search(r"\b(?:esposa|namorada|noiva)\b", low_no_self))
    has_spouse = (is_fem and has_husband) or ((not is_fem) and has_wife)

    n_kids = 0
    if re.search(r"\b(?:filh[oa]s?|crianças|criança|bebês?|garotinh[oa]s?)\b", low):
        n_kids = 2
        for word, n in (("dois", 2), ("duas", 2), ("três", 3), ("quatro", 4), ("2", 2), ("3", 3), ("4", 4)):
            if re.search(rf"\b{word}\b(?:\s+\w+){{0,2}}\s+(?:filh|crian)", low):
                n_kids = max(n_kids, n)
        if n_kids == 3 and re.search(r"\ba quarta\b", low):
            n_kids = 4
        if n_kids == 2 and not re.search(r"\b(?:filhos|filhas|crianças|bebês)\b", low):
            n_kids = 1

    has_victim = bool(
        re.search(
            r"(?:havia uma (?:mulher|garota|menina|pessoa)|(?:mulher|garota|menina) lá dentro"
            r"|pres[ao] (?:no|na|lá|ali)|algemad|acorrentad|amarrad|pulsos)",
            low,
        )
    )

    ghost = re.search(r"\b(?:fantasma|espírito|espirito|aparição|alma penada)", low)
    shadowy = re.search(r"\b(?:sombra|vulto|criatura|monstro|demônio|demonio|entidade|olhos brilh|skinwalker)", low)
    if ghost and re.search(r"\b(?:jeans|camiseta|homem|figura|alto|vestido)\b", low):
        entity_kind = "ghost"
    elif ghost or shadowy:
        entity_kind = "shadow"
    else:
        entity_kind = "human"

    has_human_stalker = bool(
        re.search(
            r"(?:um (?:cara|homem|sujeito|rapaz|velho|estranho|desconhecido)|aquele (?:homem|cara)"
            r"|sentado atrás de mim|mudou de assento|sentou(?:-se)? ao (?:meu )?lado|continuou olhando"
            r"|me encarando|vindo na mesma direção|me seguiu|me seguindo)",
            low,
        )
    )
    has_visible_threat = bool(
        re.search(
            r"\b(?:vi um|vi uma|parad[oa] (?:na|no|em|diante|ao|ali)|nos observando|me observando|observando|observava"
            r"|figura|vulto|sombra|intruso|invasor|estranho|criatura|monstro|fantasma|skinwalker|perseguind"
            r"|jovem parada|menina parada|vestido branco|curvad[oa]|p[áa]lid[oa]|apareceu|reapareceu"
            r"|atr[áa]s d[aeo]s? [áa]rvores?|olhos brilh)",
            low,
        )
    ) or has_human_stalker

    entity_fem = bool(
        re.search(
            r"(?:uma jovem parada|garotinha parada|menina parada|mulher parada|vestido branco"
            r"|longo vestido branco|cabelo comprido cobria)",
            low,
        )
    )
    entity_child = bool(re.search(r"(?:10 e 12 anos|10 a 12 anos|garotinha|menininha|criança parada)", low))
    entity_white_dress = bool(re.search(r"(?:vestido branco|longo vestido branco|camisola branca)", low))
    entity_hair_face = bool(re.search(r"(?:cabelo.{0,25}cobria.{0,20}rosto|cabelo no rosto)", low))

    has_driver = bool(re.search(r"\b(?:motorista|dirigindo|máquina de bilhetes|bilhetes|volante|táxi|taxista)\b", low))
    is_delivery = bool(re.search(r"\b(?:entregador de pizza|entreguei a pizza|entregas? noturnas?|entrega de pizza)\b", low))
    has_car = bool(
        re.search(
            r"\b(?:meu carro|no carro|dentro do carro|saindo do carro|saiu do carro|dirigindo|dirigia|dirig[íi]amos"
            r"|volante|abaixou a janela|meia-volta|posto de gasolina"
            r"|caminhonete|picape|pickup|4x4|jipe|suv|estradas?\s+de\s+terra|acelerei|acelerador|pisei\s+fundo"
            r"|velocidade|km/h|por\s+hora|para-brisa|parabrisa|farol|far[óo]is|cabine|carona|banco\s+do\s+passageiro)\b",
            low,
        )
        or is_delivery
    ) and not bool(re.search(r"\b(?:ônibus|onibus|máquina de bilhetes)\b", low))
    has_under_bed_threat = bool(re.search(r"\b(?:debaixo da cama|sob a cama|embaixo da cama)\b", low))
    has_baby_crib = bool(re.search(r"\b(?:berço|bebê chorando|novo irmãozinho|novo bebê)\b", low))
    is_child_bed_story = bool(has_under_bed_threat and re.search(r"\b(?:minha filha|a menina|mamãe e papai)\b", low))
    has_companion = bool(_COMPANION_EXPLICIT_RE.search(low)) or (len(_COMPANION_PLURAL_RE.findall(low)) >= 2)

    return {
        "is_fem": is_fem,
        "has_spouse": has_spouse,
        "n_kids": n_kids,
        "has_victim": has_victim,
        "entity_kind": entity_kind,
        "entity_fem": entity_fem,
        "entity_child": entity_child,
        "entity_white_dress": entity_white_dress,
        "entity_hair_face": entity_hair_face,
        "has_visible_threat": has_visible_threat,
        "has_human_stalker": has_human_stalker,
        "has_bystander_female": bool(re.search(r"\b(?:outra garota|uma garota sentada|outra mulher|outra passageira)\b", low)),
        "has_ally_helper": bool(re.search(r"\b(?:um parente|meu pai|meu irmão|meu tio|um amigo|um vizinho|policial|segurança)\b", low)),
        "has_doctor": bool(re.search(r"\b(?:médic[oa]|medic[oa]|enfermeir|paramédic)", low)),
        "has_mom": bool(re.search(r"\b(?:mãe|mae)\b", low)),
        "has_sister": bool(re.search(r"\birmã\b", low)),
        "mentions_tv": bool(re.search(r"\b(?:tv|televisão|televisor)\b", low)),
        "has_driver": has_driver,
        "has_car": has_car,
        "is_delivery": is_delivery,
        "has_under_bed_threat": has_under_bed_threat,
        "has_baby_crib": has_baby_crib,
        "is_child_bed_story": is_child_bed_story,
        "has_companion": has_companion,
    }


_KID_COATS = [
    (0.66, 0.30, 0.38),
    (0.28, 0.46, 0.68),
    (0.70, 0.56, 0.24),
    (0.36, 0.60, 0.42),
]


def build_story_cast(script: AdaptedScript, channel_key: str) -> StoryCast:
    """Cria elenco único e determinístico com TODOS os personagens citados na história."""
    facts = _story_facts(script)
    full_text = script.full_narration()
    h = _seed_int(f"{script.story_id}|{script.hook_title_pt}|{channel_key}")
    is_fem = facts["is_fem"]
    low = full_text.lower()

    coats = _COAT_PALETTES_DARK if channel_key in ("terror", "lendas", "apocalipse") else _COAT_PALETTES_RELATOS
    p_coat = coats[h % len(coats)]
    s_coat = coats[(h // 7 + 2) % len(coats)]

    fem_hairs = ["long", "ponytail", "bun", "long"]
    masc_hairs = ["short", "curly", "cap", "short"]
    p_hair_style = fem_hairs[(h // 3) % len(fem_hairs)] if is_fem else masc_hairs[(h // 3) % len(masc_hairs)]

    if any(k in low for k in ("escritório", "chefe", "salário", "emprego", "empresa", "sistema", "contas")):
        p_outfit = "formal" if (h % 2 == 0 and not is_fem) else ("cardigan" if is_fem else "jacket")
        p_glasses = (h % 3 == 0)
    else:
        if is_fem:
            p_outfit = "cardigan" if (h % 2 == 0) else "sweater"
        else:
            p_outfit = "hoodie" if (h % 2 == 0) else "jacket"
        p_glasses = (h % 5 == 0)

    protagonist = CharacterLook(
        coat_rgb=p_coat,
        pants_rgb=(0.12, 0.15, 0.22) if h % 2 == 0 else (0.16, 0.16, 0.19),
        hair_rgb=_HAIR_PALETTES[(h // 5) % len(_HAIR_PALETTES)],
        skin_rgb=_SKIN_PALETTES[(h // 11) % len(_SKIN_PALETTES)],
        hair_style=p_hair_style,
        outfit_style=p_outfit,
        glasses=p_glasses,
        is_female=is_fem,
    )

    # Coadjuvante genérico (mãe/idosa, chefe, amigo/amiga/colega) — mantém compatibilidade com Relatos
    has_named_fem_companion = any(
        re.search(rf"\b(?:amig[oa]|colega|prima|companheir[oa])\s+{re.escape(fn)}\b", low)
        or re.search(rf"\b{re.escape(fn)}\b", low)
        for fn in _FEMALE_NAMES
        if re.search(r"\b(?:amig[oa]|colega|prima|companheir[oa])\b", low)
    )
    has_colega_fem_ctx = bool(
        re.search(r"\b(?:minha|a|uma)\s+colega\b", low)
        or (re.search(r"\bcolega\b", low) and re.search(r"\b(?:ela|dela|amiga)\b", low))
    )
    sec_fem = (
        any(
            k in low
            for k in (
                "minha mãe", "sua mãe", "a mãe", "esposa", "namorada", "ex-noiva", "ex noiva", "senhora", "irmã",
                "minha amiga", "a amiga", "uma amiga", "amiga", "minha prima", "a prima", "companheira",
            )
        )
        or has_colega_fem_ctx
        or has_named_fem_companion
    )
    sec_older = any(k in low for k in ("mãe", "pai", "sogra", "senhora", "chefe", "mais velho"))
    sec_hair_rgb = (0.48, 0.50, 0.54) if sec_older else _HAIR_PALETTES[(h // 13 + 1) % len(_HAIR_PALETTES)]
    sec_hair_style = (
        ("bob" if sec_older else fem_hairs[(h // 17 + 1) % len(fem_hairs)])
        if sec_fem
        else ("bald_beard" if sec_older and h % 2 == 0 else "short")
    )
    secondary = CharacterLook(
        coat_rgb=s_coat,
        pants_rgb=(0.14, 0.15, 0.20),
        hair_rgb=sec_hair_rgb,
        skin_rgb=_SKIN_PALETTES[(h // 19 + 2) % len(_SKIN_PALETTES)],
        hair_style=sec_hair_style,
        outfit_style="formal" if "chefe" in low else ("sweater" if sec_fem else "jacket"),
        glasses=("chefe" in low and h % 2 == 1),
        is_female=sec_fem,
    )

    # Cônjuge (sexo oposto ao protagonista)
    spouse = None
    if facts["has_spouse"]:
        sp_female = not is_fem
        spouse = CharacterLook(
            coat_rgb=coats[(h // 5 + 3) % len(coats)],
            pants_rgb=(0.13, 0.14, 0.18),
            hair_rgb=_HAIR_PALETTES[(h // 23 + 2) % len(_HAIR_PALETTES)],
            skin_rgb=_SKIN_PALETTES[(h // 29 + 1) % len(_SKIN_PALETTES)],
            hair_style=("long" if h % 2 else "bob") if sp_female else ("bald_beard" if h % 3 == 0 else "short"),
            outfit_style="sweater" if sp_female else "jacket",
            is_female=sp_female,
        )

    # Filhos / crianças (a mais velha é sempre menina com rabo de cavalo)
    children: list[CharacterLook] = []
    for i in range(facts["n_kids"]):
        girl = (i % 2 == 0)
        children.append(
            CharacterLook(
                coat_rgb=_KID_COATS[(h + i) % len(_KID_COATS)],
                pants_rgb=(0.18, 0.20, 0.28),
                hair_rgb=_HAIR_PALETTES[(h // 7 + i) % len(_HAIR_PALETTES)],
                skin_rgb=protagonist.skin_rgb,
                hair_style="ponytail" if girl else "short",
                outfit_style="sweater" if girl else "hoodie",
                is_female=girl,
                is_child=True,
            )
        )

    victim = None
    if facts["has_victim"]:
        victim = CharacterLook(
            coat_rgb=(0.40, 0.40, 0.42),
            pants_rgb=(0.28, 0.28, 0.30),
            hair_rgb=(0.32, 0.30, 0.29),
            skin_rgb=(0.80, 0.76, 0.74),
            hair_style="long",
            outfit_style="sweater",
            is_female=True,
        )

    doctor = None
    if facts["has_doctor"]:
        doctor = CharacterLook(
            coat_rgb=(0.93, 0.94, 0.96),
            pants_rgb=(0.20, 0.24, 0.32),
            hair_rgb=(0.30, 0.28, 0.26),
            skin_rgb=_SKIN_PALETTES[(h // 31 + 3) % len(_SKIN_PALETTES)],
            hair_style="short",
            outfit_style="doctor_coat",
            glasses=True,
        )

    mother = None
    if facts["has_mom"]:
        mother = CharacterLook(
            coat_rgb=(0.42, 0.30, 0.40),
            pants_rgb=(0.16, 0.16, 0.20),
            hair_rgb=(0.62, 0.62, 0.66),
            skin_rgb=protagonist.skin_rgb,
            hair_style="bob",
            outfit_style="cardigan",
            is_female=True,
        )
    sister = None
    if facts["has_sister"]:
        sister = CharacterLook(
            coat_rgb=coats[(h // 3 + 4) % len(coats)],
            pants_rgb=(0.14, 0.16, 0.22),
            hair_rgb=protagonist.hair_rgb,
            skin_rgb=protagonist.skin_rgb,
            hair_style="ponytail",
            outfit_style="sweater",
            is_female=True,
        )

    driver = None
    if facts["has_driver"]:
        driver = CharacterLook(
            coat_rgb=(0.20, 0.24, 0.30),
            pants_rgb=(0.11, 0.12, 0.16),
            hair_rgb=(0.46, 0.48, 0.52),
            skin_rgb=_SKIN_PALETTES[(h // 29 + 2) % len(_SKIN_PALETTES)],
            hair_style="cap" if h % 2 == 0 else "bald_beard",
            outfit_style="jacket",
            is_female=False,
        )

    bystander_female = None
    if facts["has_bystander_female"]:
        bystander_female = CharacterLook(
            coat_rgb=coats[(h // 7 + 1) % len(coats)],
            pants_rgb=(0.14, 0.16, 0.22),
            hair_rgb=_HAIR_PALETTES[(h // 17 + 2) % len(_HAIR_PALETTES)],
            skin_rgb=_SKIN_PALETTES[(h // 23 + 1) % len(_SKIN_PALETTES)],
            hair_style="bob" if p_hair_style != "bob" else "long",
            outfit_style="sweater",
            is_female=True,
        )

    ally_helper = None
    if facts["has_ally_helper"]:
        ally_helper = CharacterLook(
            coat_rgb=(0.32, 0.42, 0.34),
            pants_rgb=(0.14, 0.16, 0.20),
            hair_rgb=(0.36, 0.34, 0.32),
            skin_rgb=protagonist.skin_rgb,
            hair_style="short",
            outfit_style="jacket",
            is_female=False,
        )

    # Antagonista / Entidade
    is_supernatural = facts["entity_kind"] == "shadow" or any(
        k in low
        for k in (
            "criatura", "monstro", "olhos brilh", "lenda", "infectad", "zumbi",
            "setealém", "corpo-seco", "pisadeira", "skinwalker", "pálida", "palida",
            "curvada", "vulto", "sombra",
        )
    )
    if facts["entity_kind"] == "ghost":
        # Fantasma humano translúcido (jeans + camiseta) sem rosto visível
        antagonist = CharacterLook(
            coat_rgb=(0.72, 0.80, 0.88),
            pants_rgb=(0.34, 0.44, 0.60),
            hair_rgb=(0.30, 0.34, 0.42),
            skin_rgb=(0.82, 0.88, 0.94),
            hair_style="short",
            outfit_style="jacket",
            is_ghost=True,
        )
    elif is_supernatural:
        antagonist = CharacterLook(
            coat_rgb=(0.04, 0.05, 0.08),
            pants_rgb=(0.03, 0.04, 0.06),
            hair_rgb=(0.02, 0.03, 0.05),
            skin_rgb=(0.06, 0.07, 0.10),
            hair_style="silhouette",
            outfit_style="jacket",
        )
    elif facts["entity_fem"]:
        antagonist = CharacterLook(
            coat_rgb=(0.91, 0.93, 0.97) if facts["entity_white_dress"] else (0.24, 0.24, 0.30),
            pants_rgb=(0.82, 0.84, 0.88) if facts["entity_white_dress"] else (0.14, 0.16, 0.20),
            hair_rgb=(0.08, 0.08, 0.10),
            skin_rgb=(0.88, 0.90, 0.94),
            hair_style="long",
            outfit_style="white_dress" if facts["entity_white_dress"] else "sweater",
            is_female=True,
            is_child=facts["entity_child"],
            default_emotion="hair_over_face" if facts["entity_hair_face"] else "creepy_smile",
        )
    else:
        antagonist = CharacterLook(
            coat_rgb=(0.16, 0.18, 0.22),
            pants_rgb=(0.09, 0.10, 0.13),
            hair_rgb=(0.28, 0.29, 0.32),
            skin_rgb=(0.82, 0.80, 0.78),
            hair_style="bald_beard" if h % 2 == 0 else "short",
            outfit_style="jacket",
        )

    return StoryCast(
        protagonist=protagonist,
        secondary=secondary,
        antagonist=antagonist,
        palette_tint=_TINT_SIGNATURES[h % len(_TINT_SIGNATURES)],
        spouse=spouse,
        children=children,
        victim=victim,
        doctor=doctor,
        mother=mother,
        sister=sister,
        driver=driver,
        bystander_female=bystander_female,
        ally_helper=ally_helper,
        has_visible_threat=facts["has_visible_threat"],
        has_human_stalker=facts["has_human_stalker"],
        has_car=facts["has_car"],
        is_delivery=facts["is_delivery"],
        has_under_bed_threat=facts["has_under_bed_threat"],
        has_baby_crib=facts["has_baby_crib"],
        is_child_bed_story=facts["is_child_bed_story"],
        has_companion=facts["has_companion"],
    )


# ==============================================================================
# 2. ANÁLISE SEMÂNTICA CENA A CENA (ROTEIRIZAÇÃO VISUAL AUTOMÁTICA)
# ==============================================================================

_ENV_RULES: list[tuple[str, tuple[str, ...]]] = [
    ("recreation_park", ("parque de trampolins", "centro de salto", "cama elástica", "fliperama", "boliche", "parque de diversões")),
    ("bathroom_mirror", ("banheiro", "escovar os dentes", "escovando os dentes", "pia", "espelho", "chuveiro", "vaso", "lavabo")),
    ("kitchen_dining", ("cozinha", "café", "jantar", "ação de graças", "mesa de jantar", "vinho", "taça", "prato", "alimento", "comida", "geladeira", "fogão", "almoço")),
    ("cafe_restaurant", ("restaurante", "bar ", "bares", "cafeteria", "lanchonete", "garçom", "tinder", "cardápio")),
    ("office_desk", ("escritório", "trabalho", "emprego", "salário", "chefe", "sistema", "computador", "monitor", "relatório", "fatura", "saldo", "pedágio", "multa", "conta ativa", "imobiliário", "assistente", "clientes")),
    ("street_night_bus", ("esperando o ônibus", "esperava o ônibus", "pegar o ônibus", "ponto de ônibus", "parada de ônibus", "rua", "calçada", "avenida", "bairro", "quarteir", "esquina", "poste", "lá fora", "saí de casa", "caminho de casa")),
    ("car_road_night", ("no ônibus", "dentro do ônibus", "entrei no ônibus", "dentro do carro", "no carro", "caminhão", "caminhonete", "picape", "pickup", "4x4", "jipe", "suv", "estrada de terra", "estradas de terra", "acelerei", "acelerador", "pisei fundo", "velocidade", "km/h", "por hora", "para-brisa", "parabrisa", "farol", "faróis", "farois", "cabine", "carona", "banco do passageiro", "dirigir", "dirigindo", "dirigia", "volante", "estrada", "rodovia", "pneu", "viatura")),
    ("woods_basement", ("floresta", "mata", "árvore", "arvore", "trilha", "cemitério", "terreno baldio", "escada de emergência", "duto", "garagem subterrânea")),
    ("dark_hallway_door", ("corredor", "batendo na porta", "bati na porta", "tranquei a porta", "fechadura", "maçaneta", "atrás daquela porta", "atrás da porta")),
    ("bedroom_night", ("voltei pra casa", "voltei para casa", "meu quarto", "quarto", "dormir", "acordei", "cama", "madrugada", "travesseiro", "sono", "telhas", "teto")),
    ("living_room_couch", ("sofá", "sofa", "sala", "área comum", "televisão", "tv ", "apartamento", "visita", "acomodar")),
]


_WEAK_TERRAIN_KWS: frozenset[str] = frozenset({"estrada", "rodovia", "trilha", "árvore", "arvore"})
_EXPLICIT_RELOC_RE = re.compile(
    r"\b(?:entrei\s+no\s+carro|dentro\s+do\s+carro|no\s+carro|dirigindo|dirigia|dirigir|volante|"
    r"caminhonete|picape|pickup|4x4|jipe|suv|estradas?\s+de\s+terra|cabine|para-brisa|parabrisa|"
    r"no\s+[ôo]nibus|dentro\s+do\s+[ôo]nibus|entrei\s+no\s+[ôo]nibus|peguei\s+a\s+estrada|"
    r"fui\s+para\s+a\s+floresta|entrei\s+na\s+mata|sa[íi]\s+para\s+a\s+floresta|"
    r"acampamento|barraca|fogueira|clareira)\b",
    re.IGNORECASE,
)


def _kw_hit(kw: str, text: str) -> bool:
    """Casa palavra/expressão inteira (evita 'pia' dentro de 'piano')."""
    kw = kw.strip()
    return re.search(r"(?<!\w)" + re.escape(kw) + r"(?!\w)", text) is not None


def _extract_clock_time(text: str, default_horror: str = "03:15", default_relatos: str = "20:40") -> str:
    low = text.lower()
    m = re.search(r"\b(\d{1,2})\s*(?:h|:)\s*(\d{2})\b", low)
    if m:
        hh = int(m.group(1)) % 24
        mm = int(m.group(2)) % 60
        return f"{hh:02d}:{mm:02d}"
    m_hr = re.search(r"\b(\d{1,2})\s*(?:h|horas)\b", low)
    if m_hr:
        hh = int(m_hr.group(1)) % 24
        return f"{hh:02d}:00"
    m2 = re.search(r"\b(\d{1,2})\s*(?:da manhã|horas da manhã|am)\b", low)
    if m2:
        hh = int(m2.group(1)) % 24
        return f"{hh:02d}:00"
    if "meia-noite" in low or "meia noite" in low:
        return "00:00"
    if "madrugada" in low:
        return "03:30"
    return default_horror if default_horror else default_relatos


_ALONE_EXPLICIT_RE = re.compile(
    r"\b(?:eu\s+estava\s+sozinh[oa]|fiquei\s+sozinh[oa]|voltei\s+sozinh[oa]|"
    r"sozinh[oa]\s+em\s+casa|sozinh[oa]\s+no\s+quarto|estava\s+sozinh[oa]\s+ali)\b",
    re.IGNORECASE,
)


def apply_companion_persistence(
    directives: list[SceneDirective],
    scenes: list[Any],
    has_companion: bool,
) -> list[SceneDirective]:
    """Mantém `'companion'` em `d.extras` quando a história tem amigo/amiga/plural, exceto quando explicitamente sozinho."""
    if not has_companion or not directives:
        return directives

    companion_active = False
    prev_env = ""
    for idx, d in enumerate(directives):
        sc = scenes[idx] if idx < len(scenes) else None
        narr_low = str(getattr(sc, "narration", "") or "").lower()
        explicit_alone = bool(_ALONE_EXPLICIT_RE.search(narr_low))
        mentions_comp = bool(_COMPANION_EXPLICIT_RE.search(narr_low)) or bool(_COMPANION_PLURAL_RE.search(narr_low))
        has_comp_already = "companion" in d.extras

        if explicit_alone and not mentions_comp:
            companion_active = False
            if has_comp_already:
                d.extras = tuple(e for e in d.extras if e != "companion")
            prev_env = d.env_id
            continue

        if mentions_comp or has_comp_already:
            companion_active = True
        elif idx == 0 and has_companion:
            companion_active = True
        elif companion_active and (
            d.env_id == prev_env
            or d.action_beat in (
                "flee_escape",
                "investigate_darkness",
                "hear_strange_sound",
                "search_look",
                "monster_or_stalker_reveal",
                "panic_lock_door",
            )
        ):
            companion_active = True

        if companion_active and not has_comp_already:
            d.extras = tuple(d.extras) + ("companion",)
        prev_env = d.env_id

    return directives


def _plan_legacy_directives(script: AdaptedScript, channel_key: str) -> list[SceneDirective]:
    """Transforma as N cenas do roteiro em um Storyboard Cinematográfico progressivo onde cada cena conta a história."""
    is_horror = channel_key in ("terror", "lendas", "apocalipse")
    full_low = script.full_narration().lower()
    total = len(script.scenes)
    h = _seed_int(script.story_id)

    has_rain = any(k in full_low for k in ("chuva", "tempestade", "frio", "inverno", "neblina"))
    weather = "rain" if "chuva" in full_low or "tempestade" in full_low else ("fog" if is_horror else "clear_night")

    # Ambiente base determinado prioritariamente pela Cena 1 (onde a história realmente começa!)
    first_scene_low = f"{script.hook_title_pt} {script.scenes[0].narration if script.scenes else ''}".lower()
    anchor_env = "bedroom_night" if is_horror else "living_room_couch"
    matched_first = False
    for env_id, kws in _ENV_RULES:
        if any(_kw_hit(kw, first_scene_low) for kw in kws):
            anchor_env = env_id
            matched_first = True
            break
    if not matched_first:
        for env_id, kws in _ENV_RULES:
            if env_id != "recreation_park" and any(_kw_hit(kw, full_low) for kw in kws):
                anchor_env = env_id
                break

    directives: list[SceneDirective] = []
    current_active_env = anchor_env
    prev_beat = ""
    prev_cam = ""

    for idx, scene in enumerate(script.scenes, start=1):
        narr_low = scene.narration.lower()
        cfg = scene.shot_config if isinstance(scene.shot_config, dict) else {}

        # 0) Se o roteiro já fornecer diretriz explícita de cena (shot_config), respeita 100% com fidelidade total!
        if cfg.get("env_id") and cfg.get("action_beat"):
            d_env = str(cfg["env_id"])
            d_beat, d_prop = _sanitize_descend_flashlight(d_env, str(cfg["action_beat"]), str(cfg.get("prop_main", "")))
            d_cam = str(cfg.get("camera_mode") or ("wide_pan" if idx == 1 else "medium_two"))
            d_clk = str(cfg.get("clock_text") or _extract_clock_time(scene.narration))
            directives.append(
                SceneDirective(
                    scene_index=idx,
                    total_scenes=total,
                    env_id=d_env,
                    action_beat=d_beat,
                    camera_mode=d_cam,
                    clock_text=d_clk,
                    prop_main=d_prop,
                    overlay_cue=str(cfg.get("overlay_cue", "")),
                    door_state=str(cfg.get("door_state", "closed")),
                    weather=str(cfg.get("weather", weather if has_rain or is_horror else "clear_night")),
                    is_horror=is_horror,
                )
            )
            if not cfg.get("flashback"):
                current_active_env = d_env
            prev_beat = d_beat
            prev_cam = d_cam
            continue

        # 1) Continuidade Espacial Real: SÓ muda de cenário se o texto desta cena indicar novo local ou flashback!
        # (Não teletransporta personagens para quartos/corredores aleatórios no meio de uma conversa!)
        is_video_check = any(k in narr_low for k in ("enviou um vídeo", "mandou um vídeo", "mostrou um vídeo", "dei play", "na gravação", "claramente presente"))
        is_past_memory = (
            not is_video_check
            and bool(_EXPLICIT_FLASHBACK_RE.search(narr_low))
        )

        explicit_env = ""
        best_hits = 0
        has_explicit_reloc = bool(_EXPLICIT_RELOC_RE.search(narr_low))
        for env_id, kws in _ENV_RULES:
            # Ignora menção de lugar passado se a frase for só citando durante diálogo ou vendo vídeo no celular
            if env_id == "recreation_park" and not is_past_memory:
                continue
            matched_kws = [kw for kw in kws if _kw_hit(kw, narr_low)]
            if not matched_kws:
                continue
            if (
                not is_past_memory
                and env_id in ("car_road_night", "woods_basement")
                and current_active_env
                and current_active_env != env_id
                and not has_explicit_reloc
                and all(mk in _WEAK_TERRAIN_KWS for mk in matched_kws)
            ):
                continue
            hits = 2 * len(matched_kws)
            if hits > best_hits or (hits == best_hits and env_id == current_active_env):
                best_hits = hits
                explicit_env = env_id

        if is_past_memory and explicit_env:
            best_env = explicit_env
        elif explicit_env:
            best_env = explicit_env
            current_active_env = explicit_env
        else:
            # Mantém exatamente o cenário atual da cena anterior para preservar a coerência espacial!
            best_env = current_active_env

        # 2) Detecção Coerente de QUEM está em cena e QUAL ação ocorre na narração!
        prop_main = ""
        overlay_cue = ""
        door_state = "closed"

        if is_video_check:
            # Vilão/amigo mostra ou envia o vídeo no celular provando que estava lá!
            action_beat = "phone_video_evidence_shock"
            prop_main = "phone"
            overlay_cue = "video_proof_pip"

        elif is_past_memory:
            # Flashback da memória original com o amigo (SEM o vilão presente!)
            action_beat = "memory_flashback_friends"

        elif any(k in narr_low for k in ("se aproximou", "aproximou-se", "veio até mim", "me cumprimentou", "cumprimentou pelo nome", "puxou assunto")):
            # Alguém se aproxima e cumprimenta o protagonista logo em cena!
            action_beat = "stranger_approaches"

        elif any(_kw_hit(k, narr_low) for k in ("escovar os dentes", "escovando", "pia", "espelho", "banheiro")):
            best_env = "bathroom_mirror"
            current_active_env = "bathroom_mirror"
            prop_main = "toothbrush"
            if is_horror and any(k in narr_low for k in ("porta", "barulho", "ouvi", "vulto", "atrás", "fechou")):
                action_beat = "mirror_scare"
                door_state = "creaking"
                overlay_cue = "sound_knock"
            else:
                action_beat = "alone_routine"

        elif any(k in narr_low for k in ("duas linhas", "dois celulares", "duas contas")):
            action_beat = "dual_phones_scheme"
            prop_main = "dual_phones"
            overlay_cue = "chat_bubbles"

        elif any(k in narr_low for k in ("tinder", "aplicativo", "solteiro", "iphone", "perfil")):
            action_beat = "phone_dilemma"
            prop_main = "phone"
            overlay_cue = "dating_cards"

        elif is_horror and any(k in narr_low for k in ("sentado no meu sofá", "sentado no sofá", "cara assustador", "quem é você", "olhos enormes", "olhos brilh")):
            if "sofá" in narr_low or "sala" in narr_low:
                best_env = "living_room_couch"
                current_active_env = "living_room_couch"
                action_beat = "intruder_on_couch_reveal"
            else:
                action_beat = "monster_or_stalker_reveal"
            overlay_cue = "heartbeat"
            door_state = "open_dark"

        elif is_horror and (
            any(
                k in narr_low
                for k in (
                    "tranquei", "trancar", "trancando", "trancamos", "me tranquei",
                    "batendo na porta", "corri para o meu quarto", "corri para o quarto",
                    "corri para dentro", "fechei a porta", "fechei a janela",
                    "fugi para dentro", "escorei a porta", "travei a porta", "passei a chave",
                )
            )
            or (
                best_env in ("woods_basement", "house_exterior", "street_night_bus")
                and any(
                    k in narr_low
                    for k in ("voltei para casa", "voltei pra casa", "entrei em casa", "voltei para dentro", "entramos em casa")
                )
                and "porta do carro" not in narr_low
                and "porta do ônibus" not in narr_low
            )
        ):
            best_env = "bedroom_night" if any(k in narr_low for k in ("quarto", "janela", "cama")) else "dark_hallway_door"
            current_active_env = best_env
            action_beat = "panic_lock_door"
            door_state = "pounding"
            overlay_cue = "sound_knock"

        elif any(k in narr_low for k in ("ele disse", "ela disse", "perguntei", "olhava irritado", "fechou a cara", "saia", "não é sua casa", "confront", "discut", "recusou", "pediu novamente", "me conhecia")):
            # Conversa direta ou discussão cara a cara (no terror, usa o próprio antagonista presente na cena!)
            action_beat = "stranger_confront_dialogue" if is_horror else ("heated_confrontation" if any(w in narr_low for w in ("irritado", "recusou", "pediu", "discut", "princípio")) else "tense_dialogue")

        elif any(k in narr_low for k in ("multa", "pedágio", "saldo", "fatura", "32.000", "dólares", "salário", "2k", "grana", "caro", "pagar")):
            action_beat = "phone_dilemma" if ("ligou" in narr_low or "telefone" in narr_low or prev_beat != "phone_dilemma") else "heated_confrontation"
            prop_main = "phone"
            overlay_cue = "invoice_call"

        elif any(k in narr_low for k in ("vinho", "taça", "jantar", "ação de graças", "alimentos")):
            action_beat = "alone_routine" if idx == 1 else ("tense_dialogue" if prev_beat != "tense_dialogue" else "heated_confrontation")
            prop_main = "wine_glass" if "vinho" in narr_low or "álcool" in narr_low else "mug"

        elif any(k in narr_low for k in ("corri", "saí correndo", "fugi", "acelerei", "escap")):
            # Só usa fuga correndo quando a narração realmente fala que o personagem correu/fugiu!
            action_beat = "flee_escape"
            door_state = "open_dark"

        elif idx == total:
            action_beat = "lingering_horror_ending" if is_horror else "audience_judgment_ending"
            if is_horror:
                overlay_cue = "heartbeat"

        elif is_horror and any(k in narr_low for k in ("não tenho ideia", "transtornado", "pasmo", "lembro em detalhes", "pessoas de confiança", "jamais esqueceria")):
            # Reflexão perturbada sozinho (sem inventar vilão dentro do quarto nem corrida falsa!)
            action_beat = "alone_disturbed_reflection"
            prop_main = "phone"

        elif is_horror and any(k in narr_low for k in ("ouvi", "barulho", "porta bateu", "fechou", "estalos", "passos", "sensação estranha")):
            action_beat = "hear_strange_sound"
            door_state = "creaking"
            overlay_cue = "sound_knock"

        else:
            action_beat = "alone_routine" if idx == 1 else ("alone_disturbed_reflection" if is_horror else "tense_dialogue")

        action_beat = _avoid_repeated_dramatic_beat(action_beat, prev_beat, narr_low, idx, total, best_env)

        # 3) Enquadramento Cinematográfico Coerente (nunca usa over_shoulder com silhueta intrusa sem motivo!)
        if action_beat in ("intruder_on_couch_reveal", "monster_or_stalker_reveal", "mirror_scare", "phone_video_evidence_shock"):
            cam = "push_in"
        elif action_beat in ("panic_lock_door", "flee_escape", "heated_confrontation", "stranger_confront_dialogue"):
            cam = "medium_two" if prev_cam == "handheld_tense" else ("handheld_tense" if "irritado" in narr_low or action_beat != "stranger_confront_dialogue" else "medium_two")
        elif action_beat == "stranger_approaches":
            cam = "wide_pan"
        else:
            cam_options = ["wide_pan", "medium_two", "push_in"]
            cam = next(c for c in cam_options if c != prev_cam)

        clk = _extract_clock_time(
            scene.narration,
            default_horror=f"21:{(10 + idx * 5) % 60:02d}" if best_env == "street_night_bus" else f"23:{(15 + idx * 6) % 60:02d}",
            default_relatos=f"{19 + (idx % 4)}:{(15 + idx * 8) % 60:02d}",
        )

        action_beat, prop_main = _sanitize_descend_flashlight(best_env, action_beat, prop_main)

        directives.append(
            SceneDirective(
                scene_index=idx,
                total_scenes=total,
                env_id=best_env,
                action_beat=action_beat,
                camera_mode=cam,
                clock_text=clk,
                prop_main=prop_main,
                overlay_cue=overlay_cue,
                door_state=door_state,
                weather=weather if has_rain or is_horror else "clear_night",
                is_horror=is_horror,
                entity_appearance=_resolve_scene_entity_appearance(scene, full_low),
            )
        )
        prev_beat = action_beat
        prev_cam = cam

    facts = _story_facts(script)
    return apply_companion_persistence(
        apply_entity_pacing(apply_prop_persistence(directives, script.scenes), script.scenes),
        script.scenes,
        has_companion=facts["has_companion"],
    )


# ------------------------------------------------------------------------------
# 2B. DIRETOR DE TERROR: CENÁRIO + AÇÃO + ELENCO PRESENTE FIEL A CADA FRASE
# ------------------------------------------------------------------------------

# Regras com fronteira de palavra (\b) — "pia" NÃO casa com "piano", "carro" sozinho NÃO vira ônibus.
# Em empate de acertos, vence a regra listada primeiro.
_HORROR_ENV_RULES: list[tuple[str, re.Pattern]] = [
    (env_id, re.compile(r"\b(?:" + pat + r")\b", re.IGNORECASE))
    for env_id, pat in (
        ("dark_hallway_door", r"corredor|porta do porão|porta selada|batendo na porta|bati na porta|tranquei a porta|trancar a porta|fechadura|maçaneta|atrás da porta|corri para dentro"),
        ("basement_cellar", r"por[aã]o|porões|fornalha|adega|tijolos"),
        ("car_road_night", r"dentro do ônibus|no ônibus|ônibus|assentos|máquina de bilhetes|segunda parada|abriu as portas|abre as portas|viajando de ônibus|ficar vazio|mudou de assento"),
        ("car_driving_night", r"dentro do carro|no carro|no meu carro|meu carro|voltei para o (?:meu )?carro|entrei no carro|dirigindo|dirigia|dirig[íi]amos|dirigir|volante|estrada|estradas? de terra|rodovia|banco de trás|banco do passageiro|retrovisor|abaixou a janela|meia-volta|entregador de pizza|entregas? noturnas?|caminhonete|picape|pickup|4x4|jipe|suv|acelerei|acelerador|pisei fundo|velocidade|km/h|por hora|para-brisa|parabrisa|farol|far[óo]is|cabine|carona"),
        ("gas_station_night", r"posto de gasolina|bombas? de gasolina|loja de conveniência|caixa o reconheceu"),
        ("bathroom_mirror", r"banheiro|escovar os dentes|escovando os dentes|pia|chuveiro|lavabo|espelho do banheiro"),
        ("house_exterior", r"porta da frente|saindo do carro|saiu do carro|varanda|quintal|jardim|à sua porta|na porta de casa|fachada|casa parecia|casa abandonada|campainha|toquei a campainha|endereço|luzes dentro de casa|todo o quintal"),
        ("street_night_bus", r"banca de jornal|banca|jornaleiro|ponto de ônibus|avenida|esquina|calçada|na rua|pela rua|biblioteca|voltava .{0,20}para casa|indo para casa|caminho movimentado|minha parada|vindo na mesma direção|a pé|quarteirão"),
        ("woods_basement", r"floresta|mata|trilha|cemitério|bosque|[áa]rvores?|mato|acampamento|barraca|clareira|fogueira"),
        ("kitchen_dining", r"cozinha|mesa de jantar|geladeira|fogão"),
        ("office_desk", r"escritório|computador|monitor"),
        ("bedroom_night", r"quarto|cama|dormir|dormindo|acordei|travesseiro|madrugada|colchão|cobertor|cobertores|debaixo da cama|sob a cama|berço"),
        ("living_room_couch", r"sofá|sala|espreguiçadeira|piano|televisão|apartamento|ao chegar em casa|cheguei em casa|quando cheguei em casa|voltei para casa|entrei em casa"),
    )
]


def _rx(pat: str, low: str) -> bool:
    """Busca com fronteira de palavra no início (permite radicais: 'filh' casa com 'filhos')."""
    return re.search(r"\b(?:" + pat + r")", low) is not None


_HORROR_VEHICLE_CTX_RE = re.compile(
    r"\b(?:carro|dirigind\w*|dirigia|dirig[íi]amos|dirigir|volante|banco de tr[áa]s|banco\s+do\s+passageiro|"
    r"retrovisor|entregador|meia-volta|viatura|caminh[ãa]o|caminhonete|picape|pickup|4x4|jipe|suv|"
    r"estradas?\s+de\s+terra|acelerei|acelerador|pisei\s+fundo|velocidade|km/h|por\s+hora|"
    r"para-brisa|parabrisa|cabine|carona|asfalto|farol|far[óo]is)\b",
    re.IGNORECASE,
)
_HORROR_WEAK_OUTDOOR_RE = re.compile(r"^(?:[áa]rvores?|trilha)$", re.IGNORECASE)
_HORROR_OUTDOOR_MOVE_RE = re.compile(
    r"\b(?:sa[íi]|entrei\s+n[ao]|fui\s+para|floresta|mata|acampamento|barraca|bosque|clareira|fogueira)\b",
    re.IGNORECASE,
)
_EXIT_VEHICLE_RE = re.compile(
    r"\b(?:sa[íi]\s+d[oa]\s+(?:carro|caminhonete|picape|pickup|ve[íi]culo|jipe|suv|cabine|[ôo]nibus)|"
    r"desci\s+d[oa]\s+(?:carro|caminhonete|picape|pickup|ve[íi]culo|jipe|suv|cabine|[ôo]nibus)|"
    r"saiu\s+d[oa]\s+(?:carro|caminhonete|picape|pickup|ve[íi]culo|jipe|suv)|"
    r"sa[íi]mos\s+d[oa]\s+(?:carro|caminhonete|picape|pickup|ve[íi]culo|jipe|suv)|"
    r"descemos\s+d[oa]\s+(?:carro|caminhonete|picape|pickup|ve[íi]culo|jipe|suv)|"
    r"a\s+p[ée]|corri\s+para\s+dentro|entrei\s+(?:em|na)\s+(?:casa|mata|floresta|cabana))\b",
    re.IGNORECASE,
)
_INDOOR_HOME_ENVS: frozenset[str] = frozenset(
    {"bedroom_night", "living_room_couch", "kitchen_dining", "dark_hallway_door", "bathroom_mirror"}
)


def _horror_env_for(low: str, cur_env: str = "") -> str:
    best_env, best_hits = "", 0
    has_vehicle_ctx = bool(_HORROR_VEHICLE_CTX_RE.search(low))
    has_outdoor_move = bool(_HORROR_OUTDOOR_MOVE_RE.search(low))
    for env_id, rx in _HORROR_ENV_RULES:
        matches = rx.findall(low)
        hits = len(matches)
        if not hits:
            continue
        if (
            env_id == "car_driving_night"
            and cur_env
            and cur_env != "car_driving_night"
            and not has_vehicle_ctx
            and all(m.lower() in ("estrada", "rodovia") for m in matches)
        ):
            continue
        if (
            env_id == "woods_basement"
            and cur_env in _INDOOR_HOME_ENVS
            and not has_outdoor_move
            and all(_HORROR_WEAK_OUTDOOR_RE.match(m) for m in matches)
        ):
            continue
        if hits > best_hits or (hits == best_hits and env_id == cur_env):
            best_hits, best_env = hits, env_id
    return best_env


_GENERIC_HORROR_BEATS = {"alone_disturbed_reflection", "search_look", "hear_strange_sound", "spouse_dialogue"}
_CONTINUABLE_BEATS = {"phone_message", "read_document"}

_CREATURE_STRONG_RE = re.compile(
    r"\b(?:curvad[oa]|p[áa]lid[oa]|apareceu|reapareceu|observava|me\s+observando|nos\s+observando|"
    r"me\s+olhando|nos\s+olhando|olhando\s+para\s+(?:mim|n[óo]s)|encarando|vigiando|espreitando|espiando|"
    r"de\s+p[ée]\s+(?:atr[áa]s|entre|no\s+escuro)|"
    r"canto\s+do\s+olho|vulto\s+(?:passou|correu|no\s+canto)|algo\s+se\s+mexeu\s+no\s+escuro|"
    r"atr[áa]s\s+d[aeo]s?\s+[áa]rvores?|skinwalker|vulto|criatura|entidade|"
    r"silhueta|monstro|olhos\s+(?:brilh\w*|enormes|vermelh\w*|negros|vazios|amarel\w*|p[áa]lidos))\b",
    re.IGNORECASE,
)
_CREATURE_NO_ESCURO_RE = re.compile(
    r"\bno\s+escuro\b.{0,45}\b(?:vi|algo|coisa|vulto|sombra|criatura|figura|silhueta|entidade|monstro|"
    r"olhos|rosto|forma|parad[oa]|observ\w*|aparec\w*|reaparec\w*|sorri\w*|estic\w*|bra[çc]os)\b"
    r"|\b(?:vi|algo|coisa|vulto|sombra|criatura|figura|silhueta|entidade|monstro|olhos|rosto|forma|"
    r"parad[oa]|observ\w*|aparec\w*|reaparec\w*)\b.{0,45}\bno\s+escuro\b",
    re.IGNORECASE,
)
_HOME_RETURN_LOCK_RE = re.compile(
    r"\b(?:tranquei|trancar|trancando|trancamos|me\s+tranquei|fechei\s+a\s+(?:porta|janela)|"
    r"escorei\s+a\s+porta|escorar\s+a\s+porta|travei\s+a\s+porta|passei\s+a\s+chave|"
    r"corri\s+para\s+dentro|corri\s+(?:para|pro|at[ée])\s+(?:o\s+(?:meu\s+)?)?quarto|"
    r"fugi\s+(?:para|pra)\s+(?:dentro|casa|o\s+(?:meu\s+)?quarto)|"
    r"voltei\s+(?:correndo\s+)?(?:para|pra)\s+(?:casa|dentro)|entrei\s+em\s+casa|"
    r"entramos\s+(?:em|na)\s+(?:casa|cabana))\b",
    re.IGNORECASE,
)
_EXPLICIT_LOCK_RE = re.compile(
    r"\b(?:tranquei|trancar|trancando|trancamos|me\s+tranquei|fechei\s+a\s+(?:porta|janela)|"
    r"escorei\s+a\s+porta|escorar\s+a\s+porta|travei\s+a\s+porta|passei\s+a\s+chave|"
    r"corri\s+para\s+dentro|corri\s+(?:para|pro|at[ée])\s+(?:o\s+(?:meu\s+)?)?quarto|"
    r"fugi\s+(?:para|pra)\s+(?:dentro|o\s+(?:meu\s+)?quarto))\b",
    re.IGNORECASE,
)
_OPEN_OR_VEHICLE_ENVS: frozenset[str] = frozenset(
    {"woods_basement", "street_night_bus", "car_driving_night", "car_road_night"}
)
_FACADE_BEATS: frozenset[str] = frozenset(
    {
        "approach_ring_bell",
        "muddy_boots_doorstep",
        "ring_bell_door_opens_reveal",
        "arrival_at_door",
        "doorstep_visitors",
    }
)
_REFLECTIVE_MEM_RE = re.compile(
    r"\b(?:at[ée]\s+hoje|anos\s+depois|meses\s+depois|nunca\s+mais\s+esqueci|jamais\s+esqueci|"
    r"ainda\s+penso|fico\s+pensando|sempre\s+me\s+pergunto|n[ãa]o\s+consigo\s+tirar\s+da\s+cabe[çc]a|"
    r"quando\s+lembro|toda\s+vez\s+que\s+lembro|lembran[çc]a|mem[óo]ria)\b",
    re.IGNORECASE,
)
_RESIDENTIAL_EXTERIOR_RE = re.compile(
    r"\b(?:primeiras\s+casas|casas\s+d[aeo]|(?:[áa]rea|zona|regi[ãa]o)\s+residencial|"
    r"bairro|vizinhan[çc]a|periferia|entrada\s+da\s+cidade|primeiras\s+luzes\s+da\s+cidade)\b",
    re.IGNORECASE,
)
_ENTITY_VANISHED_RE = re.compile(
    r"\b(?:sumiu|tinha\s+sumido|havia\s+sumido|desapareceu|tinha\s+desaparecido|"
    r"n[ãa]o\s+estava\s+mais|n[ãa]o\s+[ao]\s+vi\s+mais|foi\s+embora|"
    r"deixou\s+de\s+(?:nos\s+|me\s+)?seguir|parou\s+de\s+(?:nos\s+|me\s+)?seguir|"
    r"n[ãa]o\s+nos\s+seguia\s+mais)\b",
    re.IGNORECASE,
)
_REVEAL_INTRUDER_BEATS: frozenset[str] = frozenset(
    {"bed_intruder_reveal", "monster_or_stalker_reveal", "intruder_on_couch_reveal"}
)
_EXPLICIT_FLASHBACK_RE = re.compile(
    r"\b(?:h[áa]\s+(?:2|dois)\s+meses|dois\s+meses\s+atr[áa]s|meses\s+atr[áa]s|"
    r"anos\s+atr[áa]s|flashback|naquela\s+[ée]poca)\b",
    re.IGNORECASE,
)
_INDOOR_WALL_ENVS: frozenset[str] = frozenset(
    {
        "bedroom_night", "living_room_couch", "bathroom_mirror", "dark_hallway_door",
        "kitchen_dining", "office_desk", "cafe_restaurant", "basement_cellar",
    }
)
_DRAMATIC_NO_REPEAT_BEATS: frozenset[str] = frozenset(
    {
        "monster_or_stalker_reveal", "bed_intruder_reveal", "intruder_on_couch_reveal",
        "mirror_scare", "captive_reveal", "ring_bell_door_opens_reveal",
        "panic_lock_door", "flee_escape", "handover_and_flee_house",
    }
)
_BREATHER_OBSERVE_BEATS: frozenset[str] = frozenset(
    {"investigate_darkness", "hear_strange_sound", "search_look", "alone_disturbed_reflection"}
)
_REVEAL_CONVERTIBLE_BEATS: frozenset[str] = frozenset(
    {
        "monster_or_stalker_reveal", "bed_intruder_reveal", "intruder_on_couch_reveal",
        "mirror_scare", "captive_reveal", "ring_bell_door_opens_reveal",
    }
)
_ROUTINE_NO_ENTITY_BEATS: frozenset[str] = frozenset(
    {
        "alone_routine", "search_look", "read_document", "phone_message",
        "panic_lock_door", "safe_home_exhausted", "alone_disturbed_reflection",
    }
)
_ENTITY_DIRECT_BEATS: frozenset[str] = frozenset(
    {
        "monster_or_stalker_reveal", "bed_intruder_reveal", "intruder_on_couch_reveal",
        "mirror_scare", "captive_reveal", "ring_bell_door_opens_reveal",
        "wake_spouse", "entity_retreat", "flee_escape", "handover_and_flee_house",
        "street_stalker_following", "car_followed_night", "car_window_confrontation",
        "bus_driver_turns_climax", "bus_stalker_behind", "bus_stalker_moves_next",
        "under_bed_claw_reach", "under_bed_ominous_ending",
    }
)


def _avoid_repeated_dramatic_beat(
    beat: str,
    prev_beat: str,
    narr_low: str,
    idx: int,
    total: int,
    env_id: str,
) -> str:
    """Evita repetição consecutiva de beats de revelação/pânico mantendo transição narrativa coerente."""
    if not prev_beat or beat != prev_beat or beat not in _DRAMATIC_NO_REPEAT_BEATS:
        return beat
    if env_id == "car_driving_night":
        return "car_followed_night" if prev_beat != "car_followed_night" else "car_night_drive"
    if _rx(r"corri|correu|correndo|fugi|fugimos|escap|aceler|pisei\s+fundo", narr_low) and prev_beat != "flee_escape":
        return "flee_escape"
    if _rx(r"recuou|se\s+afast\w*|afastou", narr_low) and prev_beat != "entity_retreat":
        return "entity_retreat"
    if _ENTITY_VANISHED_RE.search(narr_low) and not _rx(r"reapareceu|voltou\s+a\s+aparecer|apareceu\s+de\s+novo", narr_low):
        return "lingering_horror_ending" if idx == total else "alone_disturbed_reflection"
    if idx == total and prev_beat != "lingering_horror_ending":
        return "lingering_horror_ending"
    if (env_id == "woods_basement" or _rx(r"escuro|escurid[ãa]o|lanterna|procur|vasculh|olhei|ilumin", narr_low)) and prev_beat != "investigate_darkness":
        return "investigate_darkness"
    return "hear_strange_sound" if prev_beat != "hear_strange_sound" else "investigate_darkness"


def _has_creature_presence(low: str) -> bool:
    """Detecta descrição física ou aparição visual da criatura/vulto evitando falsos positivos comuns."""
    if _ENTITY_VANISHED_RE.search(low) and not _rx(r"reapareceu|voltou\s+a\s+aparecer|apareceu\s+de\s+novo", low):
        return False
    if _REFLECTIVE_MEM_RE.search(low) and not re.search(
        r"\b(?:agora\s+est[áa]|ainda\s+est[áa]\s+(?:ali|l[áa]|na\s+janela|na\s+porta)|acabou\s+de\s+aparecer)\b",
        low,
    ):
        return False
    if _CREATURE_STRONG_RE.search(low) or _CREATURE_NO_ESCURO_RE.search(low):
        return True
    if re.search(r"\bpele\b", low) and not re.search(
        r"\b(?:arrepio\s+na\s+pele|frio\s+na\s+pele|minha\s+pele|pr[óo]pria\s+pele)\b",
        low,
    ):
        if re.search(
            r"\bpele\s+(?:p[áa]lid[oa]|cinz\w*|branc[oa]|esticad[oa]|solta|podre|fria|transl[úu]cid[oa]|"
            r"estranh[oa]|saltada|enrugada|morta|escura|seca)\b",
            low,
        ) or re.search(r"\b(?:criatura|monstro|vulto|entidade|ser|coisa|skinwalker)\b", low):
            return True
    if re.search(r"\balt[oa]\b", low) and not re.search(
        r"\b(?:voz|m[úu]sica|som|velocidade|conta|hora|madrugada|em\s+voz|temperatura|febre|press[ãa]o|mar[ée]|noite|grama|cerca|parede|muro|escada)\s+alt[oa]\b"
        r"|\bem\s+alt[oa]\s+som\b",
        low,
    ):
        if re.search(
            r"\b(?:figura|criatura|silhueta|vulto|homem|mulher|pessoa|estranho|entidade|monstro|coisa|ser|corpo|estatura|magr[oa]|curvad[oa]|p[áa]lid[oa])\b",
            low,
        ):
            return True
    if re.search(r"\bolhos\b", low) and not re.search(
        r"\b(?:meus\s+olhos|pr[óo]prios\s+olhos|olhos\s+(?:fechados|cansados|marejados|vermelhos\s+de\s+chorar)|"
        r"tirar\s+os\s+olhos|piscar\s+os\s+olhos|(?:fechei|abri|esfreguei|sobre|limpei|lavei)\s+(?:os\s+)?olhos)\b",
        low,
    ):
        if re.search(
            r"\b(?:brilh\w*|enormes|vazios|amarel\w*|vermelh\w*|negros|escuros|p[áa]lidos|sem\s+p[áa]lpebras|"
            r"fixos|me\s+encar\w*|nos\s+encar\w*|no\s+escuro|na\s+janela|no\s+espelho|na\s+porta|atr[áa]s|"
            r"criatura|vulto|figura|sombra|monstro|entidade|rosto)\b",
            low,
        ):
            return True
    if re.search(r"\bparad[oa]\b", low) and not re.search(
        r"\b(?:fiquei\s+parad[oa]|fomos\s+parad[oa]s|parada\s+de\s+[ôo]nibus|parada\s+(?:r[áa]pida|card[íi]aca|t[ée]cnica|brusca)|"
        r"minha\s+parada|segunda\s+parada|pr[óo]xima\s+parada|ponto\s+de\s+parada|hora\s+parada)\b",
        low,
    ):
        if re.search(
            r"\b(?:ela|ele|algu[ée]m|figura|vulto|sombra|criatura|mulher|homem|menina|garota|jovem|pessoa|"
            r"silhueta|entidade|l[áa]|ali|porta|janela|esquina|estrada|corredor|cama|sof[áa]|observ\w*|olhando|encarando)\b",
            low,
        ):
            return True
    return False


def apply_entity_pacing(directives: list[SceneDirective], scenes: list[Any]) -> list[SceneDirective]:
    """Garante respiro visual: impede entidade na abertura sem aparição física e limita aparições consecutivas a no máximo 2 cenas."""
    if not directives:
        return directives

    total = len(directives)
    consec_entity = 0
    prev_beat = ""

    for idx, d in enumerate(directives):
        sc = scenes[idx] if idx < len(scenes) else None
        narr_low = str(getattr(sc, "narration", "") or "").lower()
        extras = list(d.extras)
        is_last = (idx == total - 1)

        # Cena 1 (abertura): não exibe silhueta/entidade se o texto da abertura não descreve aparição física
        if (
            idx == 0
            and d.is_horror
            and not _has_creature_presence(narr_low)
            and d.action_beat not in ("flee_escape", "bed_intruder_reveal", "intruder_on_couch_reveal", "ring_bell_door_opens_reveal")
        ):
            extras = [e for e in extras if e not in ("entity", "threat_present")]
            if d.action_beat == "monster_or_stalker_reveal":
                d.action_beat = "investigate_darkness" if (d.env_id == "woods_basement" or d.prop_main == "flashlight") else "search_look"
                if d.overlay_cue == "heartbeat":
                    d.overlay_cue = ""

        # Com luzes acesas ou lights_on_empty, nunca exibe silhueta de entidade oculta
        if "lights_on" in extras or d.action_beat == "lights_on_empty":
            extras = [e for e in extras if e not in ("entity", "threat_present")]

        shows_entity = (
            (d.action_beat in _ENTITY_DIRECT_BEATS)
            or ("entity" in extras)
            or ("threat_present" in extras)
        )
        is_final_climax = is_last and d.action_beat in (
            "monster_or_stalker_reveal", "lingering_horror_ending",
            "bed_intruder_reveal", "bus_driver_turns_climax", "under_bed_ominous_ending",
        )

        # Cooldown: nunca mais de 2 cenas consecutivas exibindo a entidade (exceto fuga/clímax final)
        if shows_entity and consec_entity >= 2 and d.action_beat != "flee_escape" and not is_final_climax:
            extras = [e for e in extras if e not in ("entity", "threat_present")]
            if d.action_beat in _REVEAL_INTRUDER_BEATS or d.action_beat in _ENTITY_DIRECT_BEATS:
                if d.env_id == "car_driving_night":
                    breathers = ("car_night_drive",)
                elif d.env_id == "car_road_night":
                    breathers = ("bus_night_ride",)
                else:
                    breathers = ("investigate_darkness", "hear_strange_sound", "search_look")
                d.action_beat = next((b for b in breathers if b != prev_beat), breathers[0])
                if d.overlay_cue == "heartbeat":
                    d.overlay_cue = ""
            shows_entity = False

        d.extras = tuple(dict.fromkeys(extras))
        consec_entity = consec_entity + 1 if shows_entity else 0
        prev_beat = d.action_beat

    return directives


def _detect_horror_beat(
    low: str, idx: int, total: int, f: dict, prev_beat: str, env: str, prev_prop: str = ""
) -> tuple[str, str, str, str, str]:
    """Retorna (beat, prop, overlay_cue, door_state, env_forçado) a partir do que a frase REALMENTE descreve."""
    prop, cue, door, env_force = "", "", "closed", ""

    if _rx(r"botas|sapatos|calçados", low) and _rx(r"lama|porta da frente|molhad|cadarços", low):
        beat, env_force, prop = "muddy_boots_doorstep", "house_exterior", "boots"
    elif f["has_under_bed_threat"] and _rx(r"garra|dedinhos do pé|arranhou|corte", low):
        beat, env_force, cue = "under_bed_claw_reach", "bedroom_night", "heartbeat"
    elif f["has_under_bed_threat"] and _rx(r"assumiria a partir daí|nada disso aconteceu", low):
        beat, env_force, cue = "under_bed_ominous_ending", "bedroom_night", "heartbeat"
    elif f["has_under_bed_threat"] and _rx(r"berço|tir[áa]-lo do berço|bebê chorando|pegá-lo do berço|coloque-o debaixo da cama|deite-se no chão|entregue-o", low):
        beat, env_force = "crib_scoop_to_bed", "bedroom_night"
    elif f["has_under_bed_threat"] and _rx(r"contava coisas|morrer|acordo|pechincha|irmãozinho|novo bebê", low):
        beat, env_force = "under_bed_whisper", "bedroom_night"
    elif f["has_under_bed_threat"] and _rx(r"debaixo da cama|sob a cama|cobertores|colchão|monstro", low):
        beat, env_force = "child_in_bed_tucked", "bedroom_night"
    elif env == "car_driving_night":
        if _rx(r"abaixou a janela|meia-volta|difícil de alcançar|serviços de emergência|dizendo|disse:", low):
            beat = "car_window_confrontation"
            if _rx(r"telefone|celular|emergência", low):
                prop = "phone"
        elif _rx(r"mesmo carro|atrás de mim|me seguindo|seguiu|percebi que o|virou|pelo retrovisor|no retrovisor|faróis atrás", low):
            beat = "car_followed_night"
        else:
            beat = "car_night_drive"
    elif env == "gas_station_night":
        if _rx(r"câmeras|caixa o reconheceu|manhã seguinte|banido", low):
            beat = "gas_station_check"
        else:
            beat = "gas_station_night_stop"
    elif env == "car_road_night":
        if f["has_driver"]:
            if _rx(r"virou-se|olhou para mim|olhando para o espelho|vá em frente|pode ir", low):
                beat, cue = "bus_driver_turns_climax", "heartbeat"
                door = "open_dark" if _rx(r"porta|portas|parada|parou|abri|abert", low) else "closed"
            elif _rx(r"abre as portas|abriu as portas|frio entra|parada|parou|trinta segundos", low):
                beat, door = "bus_stopped_open_doors", "open_dark"
            else:
                beat = "bus_night_ride"
        else:
            if f["has_bystander_female"] and _rx(r"outra garota|uma garota|assento à minha frente|sentou-se ao lado dela|conversar com ela", low):
                beat = "bus_stalker_harasses_other"
            elif _rx(r"mudou de assento|ao meu lado|meu lado|continuou olhando|encarando|olhar", low):
                beat = "bus_stalker_moves_next"
            elif _rx(r"sentado atrás de mim|cant(?:ando|ar|ava)|murmurando|respirando atrás de mim|sussurrando atrás de mim", low) or (
                _rx(r"atrás de mim", low)
                and _rx(r"homem|cara|estranho|sujeito|passageiro|alguém|ele|sentou|sentado|respir|sussurr|cant|falando|olhando|sopro|bafo", low)
            ):
                beat = "bus_stalker_behind"
                if _rx(r"cant(?:ando|ar|ava)|música", low):
                    prop = "music_notes"
            else:
                beat = "bus_night_ride"
    elif _rx(r"vindo na mesma direção|me seguiu|me seguindo|ele parou também|atrás de mim na rua|andar atrás dele", low) or (
        f["has_ally_helper"] and _rx(r"encontrei um parente|parente e ele se foi", low)
    ):
        if f["has_ally_helper"] and _rx(r"parente|pai|irmão|amigo|vizinho|ele se foi|foi embora", low):
            beat, env_force = "street_followed_then_rescued", "street_night_bus"
        else:
            beat, env_force = "street_stalker_following", "street_night_bus"
    elif env == "living_room_couch" and _rx(r"ao chegar em casa|cheguei em casa|esgotad[oa]|exausta|cidade que considero segura|crime ser mulher", low) and not _rx(r"espiei|espiou|janela|tranquei|trancar|fechadura|vulto|criatura", low):
        beat = "safe_home_exhausted"
    elif _rx(r"campainha|porta se abriu|abriu a porta", low) and _rx(r"jovem parada|menina|garota|mulher|homem|alguém|figura|vestido branco", low):
        beat, env_force, door, cue = "ring_bell_door_opens_reveal", "house_exterior", "open_dark", "heartbeat"
        prop = "pizza_box" if f["is_delivery"] else ("flashlight" if _rx(r"lanterna", low) else "")
    elif (_rx(r"entreguei|dei a pizza", low) and _rx(r"fugi|corri|saí correndo", low)) or _rx(r"luzes dentro d[ae] casa se apagaram", low):
        beat, env_force, door, cue = "handover_and_flee_house", "house_exterior", "open_dark", "heartbeat"
    elif env == "house_exterior" and _rx(r"toquei a campainha|peguei minha lanterna|caminhei até a porta da frente", low):
        beat, env_force = "approach_ring_bell", "house_exterior"
        prop = "flashlight" if _rx(r"lanterna", low) else ("pizza_box" if f["is_delivery"] else "")
    elif env == "house_exterior" and _rx(r"casa parecia|abandonada|nenhuma luz|cheguei mais perto do endereço|verifiquei o endereço", low):
        beat = "approach_abandoned_house"
        prop = "pizza_box" if f["is_delivery"] else ""
    elif f["has_victim"] and _rx(r"sibilou|sussurrou|sussurrando|corra|não deveria estar aqui|você não deveria", low):
        beat, env_force, cue = "captive_warning", "basement_cellar", "heartbeat"
        prop = "flashlight"
    elif f["has_victim"] and _rx(r"havia uma (?:mulher|garota|menina|pessoa)|(?:mulher|garota) lá dentro|pres[ao]|algemad|acorrentad|amarrad|pulsos|a luz a encontrou", low):
        beat, env_force, cue = "captive_reveal", "basement_cellar", "heartbeat"
        prop = "flashlight"
    elif _rx(r"ferrolho|se trancar|trancou|trancad[oa]|porta se fechou|bateu a porta atrás", low) and not _rx(r"tranquei|trancamos|trancar", low):
        beat, cue, door = "trap_locked", "heartbeat", "pounding"
        env_force = "basement_cellar" if (env == "basement_cellar" or prev_beat.startswith("captive")) else "dark_hallway_door"
        prop = "flashlight" if env_force == "basement_cellar" else ""
    elif env == "basement_cellar" and _rx(r"desci|descer|desço|fornalha|escada|lanterna", low):
        beat, prop = "descend_flashlight", "flashlight"
    elif _rx(r"parad[oa] (?:na frente|ao pé|diante) d[ae] (?:nossa |minha )?cama|nos observando|me observando dormir|observando .{0,25}dormi|acordei e vi", low):
        beat, env_force, cue = "bed_intruder_reveal", "bedroom_night", "heartbeat"
    elif f["has_spouse"] and _rx(r"acordei (?:o |meu |minha |a )?(?:marido|esposa|esposo|namorad)", low):
        beat, env_force = "wake_spouse", "bedroom_night"
    elif _rx(r"acendemos as luzes|acendemos a luz|acendi a luz|acendi as luzes|luzes acesas|não consegui mais vê|não estava mais lá", low):
        beat = "lights_on_empty"
    elif f["has_visible_threat"] and _ENTITY_VANISHED_RE.search(low) and not _rx(r"reapareceu|voltou\s+a\s+aparecer|apareceu\s+de\s+novo", low):
        beat = "car_night_drive" if env == "car_driving_night" else ("lingering_horror_ending" if idx == total else "alone_disturbed_reflection")
    elif f["has_visible_threat"] and _rx(r"se afastar|se afastando|afastou|recuou|percebeu que eu|perceber que eu", low):
        beat = "entity_retreat"
    elif f["has_doctor"] and _rx(r"médic|medic|enfermeir", low):
        beat, env_force = "doorstep_visitors", "house_exterior"
    elif _rx(r"saindo do carro|saiu do carro|caminhando até a porta|caminhou até a porta", low):
        beat, env_force = "arrival_at_door", "house_exterior"
    elif _rx(r"carro lá fora|carro do lado de fora|um carro lá|há um carro|tem um carro", low) or (
        _rx(r"janela|persiana|cortina", low) and _rx(r"espiou|espiei|olhou|olhei|vi |viu", low)
    ):
        beat = "window_peek_outside"
        env_force = env if env == "bedroom_night" else "living_room_couch"
    elif _rx(r"sentado no (?:meu )?sofá|quem é você|cara assustador|olhos enormes|olhos brilh", low):
        beat = "intruder_on_couch_reveal" if _rx(r"sofá|sala", low) else "monster_or_stalker_reveal"
        cue = "heartbeat"
        door = "closed" if (beat == "monster_or_stalker_reveal" and env in _OPEN_OR_VEHICLE_ENVS) else "open_dark"
        if beat == "intruder_on_couch_reveal":
            env_force = "living_room_couch"
    elif f["n_kids"] and _rx(r"desculpe|gritou para|todos pararam|em coro", low):
        beat, env_force = "kids_chaos", "living_room_couch"
    elif _rx(r"enxaqueca|dor de cabeça|deitad[ao]|espreguiçadeira|braço sobre os olhos", low):
        beat, env_force = "recline_noise", "living_room_couch"
    elif f["n_kids"] and _rx(r"piano", low):
        beat, env_force, prop = "kids_piano", "living_room_couch", "piano"
    elif f["n_kids"] and _rx(r"arrumar|empacot|malas|se mudar|mudança|roupas e brinquedos|nova casa|nova aventura", low):
        beat = "family_packing"
    elif f["n_kids"] and _rx(r"gritando|gritaram|correndo|pulando|desculpe|todos pararam|em coro", low):
        beat = "kids_chaos"
    elif _rx(r"jornal|artigo|exemplar|manchete|impress|palavras-código|diário|carta|bilhete|caderno", low):
        beat = "read_document"
        prop = "letter" if (_rx(r"carta|diário|bilhete|caderno|anotação", low) and not _rx(r"jornal|impress|exemplar", low)) else "newspaper"
    elif _rx(r"mensagem|mandei|enviei|enviou|liguei|ligou|celular|telefone", low):
        beat, prop, cue = "phone_message", "phone", "chat_bubbles"
    elif _rx(r"se aproximou|aproximou-se|veio até mim|me cumprimentou|puxou assunto", low):
        beat = "stranger_approaches"
    elif f["has_spouse"] and _rx(r"(?:meu |o |seu )?(?:marido|esposa|esposo|namorad[oa]) (?:diz|disse|falou|acha|insiste|riu)|ele diz|ele disse|diz que", low):
        beat = "spouse_dialogue"
        if _rx(r"batid|arranh|barulh", low):
            door = "creaking"
    elif _rx(r"tranquei|trancar|trancando|me tranquei|corri para dentro|corri (?:para|pro|at[ée]) (?:o (?:meu )?)?quarto|fugi para (?:dentro|o (?:meu )?quarto)|trancamos|batendo na porta|fechei a porta|fechei a janela|bati a porta|escorei a porta|escorar a porta|travei a porta|passei a chave", low):
        beat, door, cue = "panic_lock_door", "pounding", "sound_knock"
        env_force = "bedroom_night" if _rx(r"quarto|janela|cama", low) else "dark_hallway_door"
    elif _rx(r"olho\s+m[áa]gico|fresta\s+da\s+porta|espia\w*\s+pela\s+porta", low):
        env_force, door, cue = "dark_hallway_door", "creaking", "heartbeat"
        beat = "monster_or_stalker_reveal" if (_has_creature_presence(low) or _rx(r"algu[ée]m|homem|mulher|estranho|figura|vulto|rosto|sombra", low)) else "search_look"
    elif _has_creature_presence(low):
        beat, cue = "monster_or_stalker_reveal", "heartbeat"
        door = "closed" if env in _OPEN_OR_VEHICLE_ENVS else "open_dark"
        if _rx(r"lanterna", low) or env == "woods_basement":
            prop = "flashlight"
    elif _rx(r"corri|saí correndo|fugi|correu|escap", low):
        has_door_exit_ctx = _rx(r"porta|saída|saí da casa|portão|entrada|casa|corredor|quarto|porão", low)
        beat = "flee_escape"
        door = "open_dark" if (has_door_exit_ctx and env not in _OPEN_OR_VEHICLE_ENVS) else "closed"
        if _rx(r"lanterna", low) or env == "woods_basement":
            prop = "flashlight"
    elif _rx(r"luz(?:es)?\s+(?:come[çc]\w+\s+a\s+)?(?:pisc\w*|apag\w*|falh\w*)|l[âa]mpada\s+(?:pisc\w*|apag\w*|queim\w*)|energia\s+(?:caiu|acabou)|ficou\s+tudo\s+escuro", low):
        beat, cue = "investigate_darkness", "heartbeat"
        if _rx(r"lanterna|escuro|apag", low):
            prop = "flashlight"
    elif _rx(r"lanterna", low):
        beat, prop = "investigate_darkness", "flashlight"
    elif _rx(r"ouvi|ouço|ouvia|barulho|batidas|batida|arranh|passos|chorando|choro|arrastar|rangendo|rangido|respira[çc][ãa]o|ofegante|fungando|sussurr\w*|assobio|assobiando|estalo|estalos", low):
        beat = "hear_strange_sound"
        door = "closed" if env in _OPEN_OR_VEHICLE_ENVS else "creaking"
        cue = "heartbeat" if _rx(r"respira[çc][ãa]o|ofegante|sussurr", low) else ""
    elif _rx(r"procurei|procurando|procurava|vasculhei|vasculhava|examinou|examinei|examinava|olhei em volta|olhando", low):
        beat = "search_look"
    elif idx == total:
        beat = "lingering_horror_ending"
        if f["has_visible_threat"]:
            cue = "heartbeat"
    elif _rx(r"pensamento|acredito|pergunt|não sei|processar|lembr|tentando entender", low):
        beat = "alone_disturbed_reflection"
    elif prev_beat in _CONTINUABLE_BEATS:
        beat = prev_beat
        if prev_beat == "phone_message":
            prop = "phone"
            cue = "chat_bubbles"
        else:
            if _rx(r"jornal|artigo|exemplar|manchete|impress", low):
                prop = "newspaper"
            elif prev_prop == "letter" or _rx(r"carta|diário|bilhete|caderno|anotação", low):
                prop = "letter"
            else:
                prop = prev_prop or "newspaper"
    else:
        beat = "search_look" if prev_beat != "search_look" else "hear_strange_sound"

    # Anti-repetição: nunca dois planos genéricos idênticos seguidos
    if beat == prev_beat and beat in _GENERIC_HORROR_BEATS:
        if beat == "spouse_dialogue":
            beat, door = "hear_strange_sound", "creaking"
        else:
            beat = next(b for b in ("search_look", "hear_strange_sound", "alone_disturbed_reflection") if b != prev_beat)
            if beat == "hear_strange_sound":
                door = "closed" if env in _OPEN_OR_VEHICLE_ENVS else "creaking"
    if beat == prev_beat == "recline_noise":
        beat = "kids_chaos" if f["n_kids"] else "alone_disturbed_reflection"
    if beat == prev_beat == "family_packing" and _rx(r"gritar|correndo|silêncio", low):
        beat = "kids_chaos"
    if beat == prev_beat == "read_document" and not _rx(r"jornal|diário|carta|impress|página|páginas|escrito|dizia|assinado|letra|folha|texto|bilhete|caderno|recado|anotaç|lendo", low):
        beat = "search_look"
        prop = ""

    return beat, prop, cue, door, env_force


_REVEAL_BEATS = {
    "bed_intruder_reveal", "captive_reveal", "trap_locked", "intruder_on_couch_reveal",
    "monster_or_stalker_reveal", "mirror_scare", "ring_bell_door_opens_reveal",
    "under_bed_claw_reach", "under_bed_ominous_ending",
}
_TENSE_BEATS = {
    "wake_spouse", "flee_escape", "panic_lock_door", "captive_warning", "handover_and_flee_house",
    "street_stalker_following", "car_followed_night", "car_window_confrontation",
    "window_peek_outside", "bus_stalker_moves_next", "bus_stalker_behind", "investigate_darkness",
}
_WIDE_BEATS = {"arrival_at_door", "doorstep_visitors", "kids_chaos", "family_packing", "descend_flashlight", "stranger_approaches", "approach_abandoned_house", "approach_ring_bell", "crib_scoop_to_bed"}


def _plan_horror_directives(script: AdaptedScript, channel_key: str) -> list[SceneDirective]:
    """Storyboard de terror: cada cena recebe local real, ação real e TODOS os personagens citados nela."""
    facts = _story_facts(script)
    total = len(script.scenes)
    full_low = script.full_narration().lower()
    weather = "rain" if re.search(r"\b(?:chuva|tempestade)", full_low) else "fog"

    first_low = script.scenes[0].narration.lower() if script.scenes else ""
    cur_env = _horror_env_for(f"{script.hook_title_pt.lower()} {first_low}")
    if not cur_env:
        if facts["is_delivery"] or facts["has_car"]:
            cur_env = "car_driving_night"
        else:
            for sc in script.scenes[1:]:
                cand_env = _horror_env_for(sc.narration.lower())
                if cand_env:
                    cur_env = cand_env
                    break
            if not cur_env:
                cur_env = "bedroom_night" if re.search(r"\b(?:quarto|cama|dormir|acordei|cobertor)\b", full_low) else "living_room_couch"
    lights_turned_on = False
    house_lights_off = False
    escaped_to_safety = False
    returned_home = False
    exited_vehicle = False
    strong_vehicle_story = bool(facts["has_car"] and _HORROR_VEHICLE_CTX_RE.search(f"{script.hook_title_pt} {first_low}"))

    directives: list[SceneDirective] = []
    prev_beat = ""
    prev_cam = ""
    prev_prop = ""

    for idx, scene in enumerate(script.scenes, start=1):
        cfg = scene.shot_config if isinstance(scene.shot_config, dict) else {}
        if cfg.get("env_id") and cfg.get("action_beat"):
            d_env = str(cfg["env_id"])
            d_beat, d_prop = _sanitize_descend_flashlight(d_env, str(cfg["action_beat"]), str(cfg.get("prop_main", "")))
            d_cam = str(cfg.get("camera_mode") or ("wide_pan" if idx == 1 else "medium_two"))
            directives.append(
                SceneDirective(
                    scene_index=idx,
                    total_scenes=total,
                    env_id=d_env,
                    action_beat=d_beat,
                    camera_mode=d_cam,
                    clock_text=str(cfg.get("clock_text") or _extract_clock_time(scene.narration)),
                    prop_main=d_prop,
                    overlay_cue=str(cfg.get("overlay_cue", "")),
                    door_state=str(cfg.get("door_state", "closed")),
                    weather=str(cfg.get("weather", weather)),
                    is_horror=True,
                    extras=tuple(cfg.get("extras", ())),
                )
            )
            cur_env = d_env
            prev_beat, prev_cam, prev_prop = d_beat, d_cam, d_prop
            continue

        low = scene.narration.lower()
        raw_env = _horror_env_for(low, cur_env=cur_env)
        if not raw_env and cur_env == "street_night_bus" and _rx(r"diário|gato|mensagem|irmã|casa|sofá", low):
            env = "living_room_couch"
        else:
            env = raw_env or cur_env

        if _EXIT_VEHICLE_RE.search(low) and not _rx(r"entrei\s+n[oa]\s+(?:carro|caminhonete|picape|pickup|jipe)|voltei\s+para\s+[oa]\s+(?:carro|caminhonete|picape)", low):
            exited_vehicle = True
        elif _HORROR_VEHICLE_CTX_RE.search(low) and not _EXIT_VEHICLE_RE.search(low):
            exited_vehicle = False

        if (cur_env == "car_driving_night" or (strong_vehicle_story and not exited_vehicle)) and env == "woods_basement" and not _EXIT_VEHICLE_RE.search(low):
            env = "car_driving_night"

        # Prioridade de transição: saída do veículo para a rua / chegada segura em casa / pós-fuga
        if _rx(r"chegar à minha parada|desci do ônibus|saí do ônibus|corri para sair|vindo na mesma direção|encontrei um parente", low) and not _rx(r"viajando de ônibus|dentro do ônibus|mudou de assento", low):
            env = "street_night_bus"
        elif _rx(r"ao chegar em casa|cheguei em casa|quando cheguei em casa|estou completamente esgotad", low) and not _rx(r"prestes a chegar|quase chegando|vindo na mesma direção", low):
            env = "living_room_couch"
        elif idx > 1 and (escaped_to_safety or cur_env in ("house_exterior", "gas_station_night", "car_driving_night")) and not raw_env and _rx(r"largando aquele trabalho|larguei|estou pensando demais|não consigo tirar essa imagem|ainda penso nisso|e você\.\.\.", low):
            env = "living_room_couch"

        # Evita retornar para woods_basement em reflexão retrospectiva após já ter voltado para casa
        if returned_home and env == "woods_basement" and _rx(r"nunca mais|até hoje|daquela mata|naquela floresta|ainda penso|dentro de casa", low):
            env = cur_env if cur_env in ("bedroom_night", "dark_hallway_door", "living_room_couch") else "bedroom_night"

        beat, prop, cue, door, env_force = _detect_horror_beat(low, idx, total, facts, prev_beat, env, prev_prop=prev_prop)
        if env_force:
            env = env_force

        # Regra (c): Retorno coerente para casa/porta trancada — nunca prender em cenário externo ao voltar/trancar
        is_vehicle_door = _rx(r"porta do carro|porta d[ao] caminhonete|porta do [ôo]nibus|banco de tr[áa]s", low)
        is_outdoor_env = cur_env in ("woods_basement", "house_exterior", "street_night_bus", "car_driving_night") or env in ("woods_basement", "house_exterior", "street_night_bus", "car_driving_night")
        is_explicit_lock = bool(_EXPLICIT_LOCK_RE.search(low))
        has_room_entry = _rx(r"meu\s+quarto|no\s+quarto|na\s+cama|dormir|entrei\s+em\s+casa|voltei\s+para\s+casa", low)
        is_res_ext = bool(_RESIDENTIAL_EXTERIOR_RE.search(low)) and not is_explicit_lock and not has_room_entry
        if is_outdoor_env and _HOME_RETURN_LOCK_RE.search(low) and not is_vehicle_door and not is_res_ext and (beat not in _FACADE_BEATS or is_explicit_lock):
            env = "bedroom_night" if _rx(r"quarto|janela|cama", low) else "dark_hallway_door"
            if is_explicit_lock:
                beat = "panic_lock_door"
                door = "pounding"
                if not cue:
                    cue = "sound_knock"
        if is_res_ext and env in ("bedroom_night", "dark_hallway_door"):
            env = cur_env if cur_env in ("car_driving_night", "car_road_night", "street_night_bus", "woods_basement", "house_exterior") else "house_exterior"

        entity_vanished = bool(_ENTITY_VANISHED_RE.search(low)) and not _rx(r"reapareceu|voltou\s+a\s+aparecer|apareceu\s+de\s+novo", low)
        if entity_vanished and beat in _REVEAL_INTRUDER_BEATS:
            beat = "car_night_drive" if env == "car_driving_night" else ("lingering_horror_ending" if idx == total else "alone_disturbed_reflection")
            cue = ""
        beat_before_dedup = beat
        beat = _avoid_repeated_dramatic_beat(beat, prev_beat, low, idx, total, env)
        was_reveal_cooled = (
            beat != beat_before_dedup
            and beat_before_dedup in _REVEAL_CONVERTIBLE_BEATS
            and beat in _BREATHER_OBSERVE_BEATS
        )
        if was_reveal_cooled and cue == "heartbeat":
            cue = ""

        if idx > 1 and env == "living_room_couch" and (
            _rx(r"largando aquele trabalho|estou pensando demais|não consigo tirar essa imagem|ainda penso nisso", low)
            or (escaped_to_safety and idx == total and beat not in ("flee_escape", "panic_lock_door", "monster_or_stalker_reveal"))
        ):
            beat = "safe_home_exhausted"
        if env == "bathroom_mirror" and beat in ("search_look", "alone_disturbed_reflection") and _rx(r"escov|pasta de dente|pia", low):
            beat = "alone_routine"
        cur_env = env
        beat, prop = _sanitize_descend_flashlight(env, beat, prop)

        if env in ("bedroom_night", "dark_hallway_door", "living_room_couch") and (
            beat == "panic_lock_door" or _rx(r"voltei.{0,15}casa|corri para dentro|entrei em casa|tranquei", low)
        ):
            returned_home = True

        if beat in ("handover_and_flee_house", "flee_escape", "car_window_confrontation"):
            escaped_to_safety = True

        if beat == "lights_on_empty":
            lights_turned_on = True
        elif _rx(r"apagou|apaguei|escuro novamente|noite seguinte|dia seguinte", low):
            lights_turned_on = False

        if _rx(r"abandonada|nenhuma luz acesa|sem luz|luzes dentro d[ae] casa se apagaram", low):
            house_lights_off = True
        elif _rx(r"luz se acendeu|luzes se acenderam|acendeu uma luz", low):
            house_lights_off = False

        # Regra (b): Lanterna automática na mata/escuridão à noite
        if not prop and (
            env == "woods_basement"
            or beat in ("investigate_darkness", "descend_flashlight")
            or (
                _rx(r"noite|escuro|escurid[ãa]o|madrugada", low)
                and _rx(r"procur\w*|vasculh\w*|ilumin\w*|investig\w*|trilha|mata|floresta", low)
                and env not in ("car_road_night", "car_driving_night", "office_desk")
            )
        ):
            prop = "flashlight"
            if beat == "search_look" and _rx(r"escuro|escurid[ãa]o|ilumin\w*|procur\w*|vasculh\w*|investig\w*|lanterna|sombras?", low):
                beat = "investigate_darkness"

        if env == "bedroom_night" and facts["mentions_tv"] and not prop:
            prop = "tv"

        extras: list[str] = []
        if _rx(r"de manhã|pela manhã|amanhecer|naquela manhã|manhã seguinte", low):
            extras.append("dawn")
        if env == "house_exterior" and house_lights_off:
            extras.append("house_dark")
        if env == "house_exterior" and re.search(r"\b(?:abandonada|folhas)\b", full_low):
            extras.append("abandoned_yard")
        if env == "bedroom_night" and facts["has_baby_crib"] and (beat in ("crib_scoop_to_bed", "under_bed_ominous_ending") or _rx(r"berço|bebê chorando|irmãozinho|novo bebê", low)):
            extras.append("crib")
        if facts["has_spouse"] and _rx(r"marido|esposo|esposa|namorad|noiv", low):
            extras.append("spouse")
        if facts["n_kids"] and _rx(r"filh|crianç|bebê|garotinh", low):
            extras.append("children")
        if _rx(r"gat[oa]s?\b|gatinh", low) and env in ("living_room_couch", "bedroom_night", "kitchen_dining", "house_exterior"):
            extras.append("cat")
        if lights_turned_on and env == "bedroom_night":
            extras.append("lights_on")
            if facts["has_spouse"] and "spouse" not in extras:
                extras.append("spouse")

        has_creature = _has_creature_presence(low)
        creature_in_scene = (
            (not entity_vanished)
            and (not was_reveal_cooled)
            and (not lights_turned_on)
            and (beat == "monster_or_stalker_reveal" or (has_creature and beat not in _ROUTINE_NO_ENTITY_BEATS))
        )
        if creature_in_scene or (
            not entity_vanished
            and not was_reveal_cooled
            and not lights_turned_on
            and facts["has_visible_threat"]
            and beat in ("bed_intruder_reveal", "wake_spouse", "entity_retreat", "intruder_on_couch_reveal")
        ):
            extras.append("entity")

        # Regra (a): Presença visual da criatura garante heartbeat + push_in + entity
        if beat == "monster_or_stalker_reveal" and not entity_vanished:
            cue = "heartbeat"
            if "entity" not in extras:
                extras.append("entity")

        if (
            not entity_vanished
            and not was_reveal_cooled
            and not lights_turned_on
            and idx == total
            and beat == "lingering_horror_ending"
            and facts["has_visible_threat"]
        ):
            if _rx(r"sombra|vulto|monstro|olhos|atrás de mim|no quarto|na janela|porta|ainda está", low) and not _rx(r"larguei|largando|fugi|nunca mais|manhã seguinte|dia seguinte|estou pensando demais|ainda penso nisso", low):
                extras.append("threat_present")
        if entity_vanished or was_reveal_cooled or lights_turned_on or beat == "lights_on_empty":
            extras = [e for e in extras if e not in ("entity", "threat_present")]

        if beat in _REVEAL_BEATS or beat == "bus_driver_turns_climax":
            cam = "push_in"
        elif beat in _TENSE_BEATS:
            if prev_cam != "handheld_tense":
                cam = "handheld_tense"
            elif beat in ("window_peek_outside", "bus_stalker_moves_next", "car_window_confrontation"):
                cam = "push_in"
            else:
                cam = "medium_two"
        elif beat in _WIDE_BEATS:
            cam = "wide_pan" if prev_cam != "wide_pan" else "medium_two"
        else:
            cam = next(c for c in ("medium_two", "wide_pan", "push_in") if c != prev_cam)

        clk = _extract_clock_time(scene.narration, default_horror=f"23:{(15 + idx * 6) % 60:02d}")

        directives.append(
            SceneDirective(
                scene_index=idx,
                total_scenes=total,
                env_id=env,
                action_beat=beat,
                camera_mode=cam,
                clock_text=clk,
                prop_main=prop,
                overlay_cue=cue,
                door_state=door,
                weather=weather,
                is_horror=True,
                extras=tuple(extras),
                entity_appearance=_resolve_scene_entity_appearance(scene, full_low),
            )
        )
        prev_beat, prev_cam, prev_prop = beat, cam, prop

    return apply_companion_persistence(
        apply_entity_pacing(apply_prop_persistence(directives, script.scenes), script.scenes),
        script.scenes,
        has_companion=facts["has_companion"],
    )


_VALID_25D_ENV_IDS: frozenset[str] = frozenset(
    {
        "bedroom_night", "living_room_couch", "bathroom_mirror", "dark_hallway_door",
        "kitchen_dining", "office_desk", "cafe_restaurant", "street_night_bus",
        "car_road_night", "car_driving_night", "gas_station_night", "woods_basement",
        "recreation_park", "basement_cellar", "house_exterior",
    }
)
_VALID_25D_CAMERA_MODES: frozenset[str] = frozenset(
    {"wide_pan", "medium_two", "push_in", "over_shoulder", "handheld_tense"}
)
_VALID_25D_DOOR_STATES: frozenset[str] = frozenset({"closed", "creaking", "open_dark", "pounding"})
_VALID_25D_OVERLAY_CUES: frozenset[str] = frozenset(
    {"", "heartbeat", "sound_knock", "chat_bubbles", "dating_cards", "invoice_call", "video_proof_pip"}
)
_VALID_25D_PROPS: frozenset[str] = frozenset(
    {
        "", "flashlight", "phone", "dual_phones", "mug", "wine_glass", "toothbrush",
        "newspaper", "letter", "pizza_box", "baby_bundle", "bag", "basket",
        "crowbar", "boots", "piano", "tv", "music_notes",
    }
)
_VALID_25D_EXTRAS: frozenset[str] = frozenset(
    {
        "spouse", "children", "entity", "cat", "lights_on",
        "dawn", "house_dark", "abandoned_yard", "crib", "threat_present", "companion",
    }
)
_VALID_25D_ACTION_BEATS: frozenset[str] = frozenset(
    {
        "bed_intruder_reveal", "wake_spouse", "entity_retreat", "lights_on_empty",
        "descend_flashlight", "captive_reveal", "captive_warning", "trap_locked",
        "recline_noise", "kids_piano", "kids_chaos", "family_packing", "window_peek_outside",
        "arrival_at_door", "doorstep_visitors", "muddy_boots_doorstep",
        "street_stalker_following", "street_followed_then_rescued", "safe_home_exhausted",
        "gas_station_night_stop", "gas_station_check",
        "approach_abandoned_house", "approach_ring_bell", "ring_bell_door_opens_reveal", "handover_and_flee_house",
        "child_in_bed_tucked", "under_bed_claw_reach", "under_bed_whisper",
        "crib_scoop_to_bed", "under_bed_ominous_ending",
        "read_document", "phone_message", "spouse_dialogue", "search_look",
        "monster_or_stalker_reveal", "intruder_on_couch_reveal", "panic_lock_door",
        "hear_strange_sound", "investigate_darkness", "flee_escape",
        "lingering_horror_ending", "alone_disturbed_reflection", "alone_routine",
        "mirror_scare", "stranger_approaches", "stranger_confront_dialogue",
        "memory_flashback_friends", "phone_video_evidence_shock",
        "dual_phones_scheme", "phone_dilemma", "tense_dialogue",
        "heated_confrontation", "audience_judgment_ending",
        "bus_driver_turns_climax", "bus_stopped_open_doors", "bus_night_ride",
        "bus_stalker_harasses_other", "bus_stalker_moves_next", "bus_stalker_behind",
        "car_window_confrontation", "car_followed_night", "car_night_drive",
    }
)


def _plan_25d_directives_with_gemini(script: AdaptedScript, channel_key: str) -> list[SceneDirective] | None:
    """Diretor Cinematográfico 2.5D via Gemini: planeja SceneDirective cena a cena com fallback seguro."""
    import json
    import src.config as _cfg
    from src.gemini_client import _call_gemini_with_retry

    if not _cfg.GEMINI_API_KEY or not script.scenes:
        return None

    # Preserva roteiros curados que já possuem shot explícito ou diretriz 2.5D completa
    if all(
        isinstance(sc.shot_config, dict)
        and (sc.shot_config.get("shot") or (sc.shot_config.get("env_id") and sc.shot_config.get("action_beat")))
        for sc in script.scenes
    ):
        return None

    try:
        from google.genai import types
    except Exception:
        return None

    baseline = (
        _plan_horror_directives(script, channel_key)
        if channel_key == "terror"
        else _plan_legacy_directives(script, channel_key)
    )
    is_horror = channel_key in ("terror", "lendas", "apocalipse")
    scene_lines = [
        f"Cena {idx}: {sc.narration.strip()}"
        for idx, sc in enumerate(script.scenes, start=1)
    ]

    prompt = (
        f"Canal: {channel_key} | Título: {script.hook_title_pt}\n"
        f"env_id válidos: {', '.join(sorted(_VALID_25D_ENV_IDS))}\n"
        f"action_beat válidos: {', '.join(sorted(_VALID_25D_ACTION_BEATS))}\n"
        f"camera_mode válidos: {', '.join(sorted(_VALID_25D_CAMERA_MODES))}\n"
        f"prop_main válidos: {', '.join(sorted(p for p in _VALID_25D_PROPS if p))} (ou string vazia '')\n"
        f"door_state válidos: {', '.join(sorted(_VALID_25D_DOOR_STATES))}\n"
        f"overlay_cue válidos: {', '.join(sorted(c for c in _VALID_25D_OVERLAY_CUES if c))} (ou '')\n"
        f"extras válidos: {', '.join(sorted(_VALID_25D_EXTRAS))}\n\n"
        "Roteiro cena a cena:\n"
        + "\n".join(scene_lines)
        + "\n\nRetorne APENAS JSON válido no formato:\n"
        '{"directives": [{"index": 1, "env_id": "...", "action_beat": "...", '
        '"camera_mode": "...", "prop_main": "", "door_state": "closed", '
        '"overlay_cue": "", "extras": []}]}\n\n'
        "REGRAS OBRIGATÓRIAS:\n"
        "1. O que é narrado na cena DEVE aparecer visualmente na cena exata.\n"
        "2. CONTINUIDADE DE CENÁRIO: preserve o cenário principal (ex: acampamento/floresta = 'woods_basement', "
        "casa = 'living_room_couch'/'bedroom_night'). NUNCA mude para 'car_road_night'/'car_driving_night' ou "
        "'woods_basement' por menções incidentais de 'estrada', 'rodovia', 'trilha' ou 'árvore' sem mudança explícita de local.\n"
        "3. Se houver descrição física, aparição ou observação de criatura/vulto/olhos/sombra, use "
        "action_beat='monster_or_stalker_reveal', camera_mode='push_in', overlay_cue='heartbeat' e inclua 'entity' em extras.\n"
        "4. Em env_id='woods_basement' (ou busca no escuro à noite), defina prop_main='flashlight' se não houver outro prop.\n"
        "5. Quando a narração voltar para casa/interior ou mencionar trancar porta/janela/quarto, mude env_id para "
        "'bedroom_night' ou 'dark_hallway_door' com action_beat='panic_lock_door' e door_state='pounding'.\n"
        "6. Varie camera_mode entre cenas consecutivas sempre que possível."
    )

    try:
        resp = _call_gemini_with_retry(
            contents=prompt,
            config=types.GenerateContentConfig(
                response_mime_type="application/json",
                temperature=0.4,
            ),
            model=_cfg.GEMINI_MODEL,
            api_key=_cfg.GEMINI_API_KEY,
        )
        parsed = json.loads(resp.text or "{}")
        items = parsed.get("directives")
        if not isinstance(items, list) or not items:
            return None

        by_idx: dict[int, dict] = {}
        for pos, item in enumerate(items, start=1):
            if isinstance(item, dict):
                try:
                    idx_val = int(item.get("index") or pos)
                except (TypeError, ValueError):
                    idx_val = pos
                by_idx[idx_val] = item

        total = len(script.scenes)
        out: list[SceneDirective] = []
        prev_cam = ""
        prev_beat = ""
        prev_env = ""
        for idx, base_dir in enumerate(baseline, start=1):
            raw = by_idx.get(idx) or (items[idx - 1] if idx - 1 < len(items) and isinstance(items[idx - 1], dict) else {})
            narr_low = script.scenes[idx - 1].narration.lower()

            env_id = str(raw.get("env_id") or "").strip()
            if env_id not in _VALID_25D_ENV_IDS:
                env_id = base_dir.env_id

            action_beat = str(raw.get("action_beat") or "").strip()
            if action_beat not in _VALID_25D_ACTION_BEATS:
                action_beat = base_dir.action_beat

            camera_mode = str(raw.get("camera_mode") or "").strip()
            if camera_mode not in _VALID_25D_CAMERA_MODES:
                camera_mode = base_dir.camera_mode

            prop_main = str(raw.get("prop_main") if raw.get("prop_main") is not None else "").strip()
            if prop_main not in _VALID_25D_PROPS:
                prop_main = base_dir.prop_main

            door_state = str(raw.get("door_state") or "").strip()
            if door_state not in _VALID_25D_DOOR_STATES:
                door_state = base_dir.door_state

            overlay_cue = str(raw.get("overlay_cue") if raw.get("overlay_cue") is not None else "").strip()
            if overlay_cue not in _VALID_25D_OVERLAY_CUES:
                overlay_cue = base_dir.overlay_cue

            raw_extras = raw.get("extras")
            if isinstance(raw_extras, list):
                extras_list = [str(e).strip() for e in raw_extras if str(e).strip() in _VALID_25D_EXTRAS]
            else:
                extras_list = list(base_dir.extras)

            # Garantias determinísticas sobre o output do LLM
            if (
                (prev_env == "car_driving_night" or (base_dir.env_id == "car_driving_night" and _HORROR_VEHICLE_CTX_RE.search(narr_low)))
                and env_id == "woods_basement"
                and not _EXIT_VEHICLE_RE.search(narr_low)
            ):
                env_id = "car_driving_night"

            is_explicit_lock_llm = bool(_EXPLICIT_LOCK_RE.search(narr_low))
            has_room_entry_llm = _rx(r"meu\s+quarto|no\s+quarto|na\s+cama|dormir|entrei\s+em\s+casa|voltei\s+para\s+casa", narr_low)
            is_res_ext_llm = bool(_RESIDENTIAL_EXTERIOR_RE.search(narr_low)) and not is_explicit_lock_llm and not has_room_entry_llm
            if (
                is_horror
                and _HOME_RETURN_LOCK_RE.search(narr_low)
                and env_id in ("woods_basement", "house_exterior", "street_night_bus", "car_driving_night")
                and not _rx(r"porta do carro|porta d[ao] caminhonete|porta do [ôo]nibus", narr_low)
                and not is_res_ext_llm
                and (action_beat not in _FACADE_BEATS or is_explicit_lock_llm)
            ):
                env_id = "bedroom_night" if _rx(r"quarto|janela|cama", narr_low) else "dark_hallway_door"
                if is_explicit_lock_llm:
                    action_beat = "panic_lock_door"
                    door_state = "pounding"
                    if not overlay_cue:
                        overlay_cue = "sound_knock"
            if is_res_ext_llm and env_id in ("bedroom_night", "dark_hallway_door"):
                env_id = prev_env if prev_env in ("car_driving_night", "car_road_night", "street_night_bus", "woods_basement", "house_exterior") else (
                    base_dir.env_id if base_dir.env_id not in ("bedroom_night", "dark_hallway_door") else "house_exterior"
                )

            if action_beat == "memory_flashback_friends" and not _EXPLICIT_FLASHBACK_RE.search(narr_low):
                action_beat = base_dir.action_beat if base_dir.action_beat != "memory_flashback_friends" else "alone_disturbed_reflection"

            entity_vanished_llm = bool(_ENTITY_VANISHED_RE.search(narr_low)) and not _rx(r"reapareceu|voltou\s+a\s+aparecer|apareceu\s+de\s+novo", narr_low)
            if entity_vanished_llm:
                extras_list = [e for e in extras_list if e not in ("entity", "threat_present")]
                if action_beat in _REVEAL_INTRUDER_BEATS:
                    action_beat = "car_night_drive" if env_id == "car_driving_night" else ("lingering_horror_ending" if idx == total else "alone_disturbed_reflection")
                    if overlay_cue == "heartbeat":
                        overlay_cue = ""
            elif is_horror and _has_creature_presence(narr_low) and action_beat in (
                "search_look", "hear_strange_sound", "alone_routine",
                "alone_disturbed_reflection", "investigate_darkness",
            ):
                action_beat = "monster_or_stalker_reveal"

            beat_before_dedup_llm = action_beat
            action_beat = _avoid_repeated_dramatic_beat(action_beat, prev_beat, narr_low, idx, total, env_id)
            was_reveal_cooled_llm = (
                action_beat != beat_before_dedup_llm
                and beat_before_dedup_llm in _REVEAL_CONVERTIBLE_BEATS
                and action_beat in _BREATHER_OBSERVE_BEATS
            )
            if was_reveal_cooled_llm or "lights_on" in extras_list or action_beat == "lights_on_empty":
                extras_list = [e for e in extras_list if e not in ("entity", "threat_present")]
                if was_reveal_cooled_llm and overlay_cue == "heartbeat":
                    overlay_cue = ""

            if action_beat == "monster_or_stalker_reveal" and not entity_vanished_llm:
                camera_mode = "push_in"
                overlay_cue = "heartbeat"
                if "entity" not in extras_list:
                    extras_list.append("entity")
            elif camera_mode == prev_cam:
                cam_cycle = ("wide_pan", "medium_two", "handheld_tense", "push_in")
                camera_mode = next((c for c in cam_cycle if c != prev_cam), camera_mode)

            if camera_mode == "over_shoulder" and env_id not in _INDOOR_WALL_ENVS:
                camera_mode = "medium_two" if prev_cam != "medium_two" else "push_in"

            if env_id in _OPEN_OR_VEHICLE_ENVS and action_beat in (
                "monster_or_stalker_reveal",
                "hear_strange_sound",
                "flee_escape",
            ):
                door_state = "closed"

            action_beat, prop_main = _sanitize_descend_flashlight(env_id, action_beat, prop_main)

            if not prop_main and (env_id == "woods_basement" or action_beat in ("investigate_darkness", "descend_flashlight")):
                prop_main = "flashlight"

            out.append(
                SceneDirective(
                    scene_index=idx,
                    total_scenes=total,
                    env_id=env_id,
                    action_beat=action_beat,
                    camera_mode=camera_mode,
                    clock_text=base_dir.clock_text,
                    prop_main=prop_main,
                    overlay_cue=overlay_cue,
                    door_state=door_state,
                    weather=base_dir.weather,
                    is_horror=base_dir.is_horror,
                    extras=tuple(dict.fromkeys(extras_list)),
                    entity_appearance=_resolve_scene_entity_appearance(script.scenes[idx - 1], script.full_narration()),
                )
            )
            prev_cam = camera_mode
            prev_beat = action_beat
            prev_env = env_id
        facts = _story_facts(script)
        return apply_companion_persistence(
            apply_entity_pacing(apply_prop_persistence(out, script.scenes), script.scenes),
            script.scenes,
            has_companion=facts["has_companion"],
        )
    except Exception as exc:
        print(f"[Aviso] Diretor 2.5D Gemini indisponível ({exc}); usando storyboard determinístico.")
        return None


def plan_story_directives(script: AdaptedScript, channel_key: str) -> list[SceneDirective]:
    """Ponto de entrada do storyboard 2.5D: tenta Diretor Gemini e faz fallback determinístico seguro."""
    gemini_dirs = _plan_25d_directives_with_gemini(script, channel_key)
    if gemini_dirs and len(gemini_dirs) == len(script.scenes):
        return gemini_dirs
    if channel_key == "terror":
        return _plan_horror_directives(script, channel_key)
    return _plan_legacy_directives(script, channel_key)


# ==============================================================================
# 3. COMPONENTES ARQUITETÔNICOS DETALHADOS (TEXTURAS, QUADROS, JANELAS, PORTAS)
# ==============================================================================

def _draw_wall_clock(ctx: cairo.Context, x: float, y: float, r: float, clock_text: str, dim: float = 1.0) -> None:
    """Relógio de parede ou digital que mostra o horário exato mencionado na história!"""
    ctx.save()
    ctx.set_source_rgb(0.14 * dim, 0.16 * dim, 0.22 * dim)
    ctx.arc(x, y, r, 0, math.tau)
    ctx.fill()
    ctx.set_source_rgb(0.90 * dim, 0.92 * dim, 0.96 * dim)
    ctx.arc(x, y, r * 0.82, 0, math.tau)
    ctx.fill()

    parts = clock_text.split(":")
    hh = int(parts[0]) if parts and parts[0].isdigit() else 3
    mm = int(parts[1]) if len(parts) > 1 and parts[1].isdigit() else 15
    h_ang = -math.pi * 0.5 + ((hh % 12) + mm / 60.0) * (math.tau / 12.0)
    m_ang = -math.pi * 0.5 + (mm / 60.0) * math.tau

    ctx.set_line_cap(cairo.LINE_CAP_ROUND)
    ctx.set_source_rgb(0.12, 0.14, 0.18)
    ctx.set_line_width(3.8)
    ctx.move_to(x, y)
    ctx.line_to(x + math.cos(h_ang) * r * 0.46, y + math.sin(h_ang) * r * 0.46)
    ctx.stroke()
    ctx.set_source_rgb(0.78, 0.18, 0.22)
    ctx.set_line_width(2.6)
    ctx.move_to(x, y)
    ctx.line_to(x + math.cos(m_ang) * r * 0.66, y + math.sin(m_ang) * r * 0.66)
    ctx.stroke()
    ctx.restore()


def _draw_framed_art(ctx: cairo.Context, x: float, y: float, w: float, h: float, dim: float = 1.0, crooked: float = 0.0) -> None:
    ctx.save()
    ctx.translate(x + w * 0.5, y + h * 0.5)
    ctx.rotate(crooked)
    ctx.translate(-w * 0.5, -h * 0.5)
    # Sombra do quadro
    ctx.set_source_rgba(0, 0, 0, 0.32)
    _rounded_rect(ctx, 5, 7, w, h, 5)
    ctx.fill()
    # Moldura de madeira
    ctx.set_source_rgb(0.28 * dim, 0.20 * dim, 0.15 * dim)
    _rounded_rect(ctx, 0, 0, w, h, 5)
    ctx.fill()
    # Passe-partout + arte abstrata de paisagem noturna
    ctx.set_source_rgb(0.82 * dim, 0.84 * dim, 0.88 * dim)
    _rounded_rect(ctx, 9, 9, w - 18, h - 18, 3)
    ctx.fill()
    ctx.set_source_rgb(0.18 * dim, 0.28 * dim, 0.42 * dim)
    _rounded_rect(ctx, 16, 16, w - 32, h - 32, 2)
    ctx.fill()
    ctx.set_source_rgba(0.92 * dim, 0.72 * dim, 0.42 * dim, 0.75)
    ctx.arc(w * 0.65, h * 0.38, min(w, h) * 0.12, 0, math.tau)
    ctx.fill()
    ctx.set_source_rgb(0.10 * dim, 0.15 * dim, 0.24 * dim)
    ctx.move_to(16, h - 16)
    ctx.line_to(w * 0.42, h * 0.54)
    ctx.line_to(w - 16, h - 16)
    ctx.close_path()
    ctx.fill()
    ctx.restore()


def _draw_potted_plant(ctx: cairo.Context, x: float, floor_y: float, scale: float = 1.0, dim: float = 1.0) -> None:
    ctx.save()
    ctx.translate(x, floor_y)
    ctx.scale(scale, scale)
    # Vaso cerâmico terracota/grafite
    ctx.set_source_rgb(0.26 * dim, 0.28 * dim, 0.34 * dim)
    ctx.move_to(-38, -88)
    ctx.line_to(38, -88)
    ctx.line_to(28, 0)
    ctx.line_to(-28, 0)
    ctx.close_path()
    ctx.fill()
    ctx.set_source_rgb(0.32 * dim, 0.35 * dim, 0.42 * dim)
    _rounded_rect(ctx, -43, -98, 86, 16, 6)
    ctx.fill()
    # Folhas orgânicas em camadas
    leaf_cols = [
        (0.12 * dim, 0.38 * dim, 0.26 * dim),
        (0.16 * dim, 0.48 * dim, 0.32 * dim),
        (0.20 * dim, 0.56 * dim, 0.38 * dim),
    ]
    leaves = [(-18, -145, -0.45), (20, -155, 0.42), (-6, -182, -0.12), (28, -125, 0.72), (-30, -122, -0.68)]
    for idx_l, (lx, ly, rot) in enumerate(leaves):
        ctx.save()
        ctx.translate(0, -92)
        ctx.rotate(rot)
        ctx.set_source_rgb(*leaf_cols[idx_l % len(leaf_cols)])
        _rounded_rect(ctx, -14, ly + 92, 28, 72, 14)
        ctx.fill()
        ctx.restore()
    ctx.restore()


def _draw_window_with_night_sky(
    ctx: cairo.Context,
    x: float,
    y: float,
    w: float,
    h: float,
    t: float,
    weather: str = "clear_night",
    dim: float = 1.0,
    curtains: bool = True,
) -> None:
    """Janela arquitetônica detalhada com luar, prédios distantes, chuva/neblina e cortinas de tecido."""
    sky = cairo.LinearGradient(x, y, x, y + h)
    sky.add_color_stop_rgb(0.0, 0.03, 0.05, 0.11)
    sky.add_color_stop_rgb(1.0, 0.08, 0.13, 0.24)
    ctx.set_source(sky)
    _rounded_rect(ctx, x, y, w, h, 8)
    ctx.fill()

    ctx.save()
    _rounded_rect(ctx, x, y, w, h, 8)
    ctx.clip()

    # Lua + halo suave
    ctx.set_source_rgba(0.86, 0.92, 1.0, 0.85)
    ctx.arc(x + w * 0.74, y + h * 0.24, 28, 0, math.tau)
    ctx.fill()

    # Silhueta urbana distante
    ctx.set_source_rgb(0.05, 0.07, 0.13)
    for bi in range(5):
        bw = w * 0.22
        bh = h * (0.32 + (bi % 3) * 0.12)
        bx = x + bi * (w * 0.21)
        ctx.rectangle(bx, y + h - bh, bw, bh)
    ctx.fill()

    # Janelinhas acesas ao longe
    ctx.set_source_rgba(0.95, 0.80, 0.45, 0.45)
    for wi in range(7):
        ctx.rectangle(x + 28 + wi * (w * 0.13), y + h - 95 - (wi % 3) * 38, 10, 14)
    ctx.fill()

    if weather == "rain":
        ctx.set_source_rgba(0.65, 0.82, 1.0, 0.34)
        ctx.set_line_width(2.0)
        for ri in range(26):
            rx = x + ((ri * 43 + t * 95) % w)
            ry = y + ((ri * 67 + t * 440) % h)
            ctx.move_to(rx, ry)
            ctx.line_to(rx - 7, ry + 24)
        ctx.stroke()
    ctx.restore()

    # Esquadria dupla + travessas
    ctx.set_source_rgb(0.16 * dim, 0.19 * dim, 0.25 * dim)
    ctx.set_line_width(12)
    _rounded_rect(ctx, x, y, w, h, 8)
    ctx.stroke()
    ctx.rectangle(x + w * 0.5 - 5, y, 10, h)
    ctx.rectangle(x, y + h * 0.52 - 4, w, 8)
    ctx.fill()
    # Peitoril saliente
    ctx.set_source_rgb(0.22 * dim, 0.25 * dim, 0.32 * dim)
    _rounded_rect(ctx, x - 14, y + h - 4, w + 28, 16, 5)
    ctx.fill()

    # Cortinas laterais com dobras verticais
    if curtains:
        for side_x in (x - 10, x + w - 46):
            c_grad = cairo.LinearGradient(side_x, y, side_x + 56, y)
            c_grad.add_color_stop_rgb(0.0, 0.22 * dim, 0.26 * dim, 0.36 * dim)
            c_grad.add_color_stop_rgb(0.5, 0.30 * dim, 0.35 * dim, 0.48 * dim)
            c_grad.add_color_stop_rgb(1.0, 0.18 * dim, 0.21 * dim, 0.30 * dim)
            ctx.set_source(c_grad)
            _rounded_rect(ctx, side_x, y - 16, 56, h + 46, 10)
            ctx.fill()

    # Feixe de luar diagonal sutil projetado na sala
    moon_spill = cairo.LinearGradient(x + w * 0.5, y + h * 0.3, x + w * 0.2, y + h + 320)
    moon_spill.add_color_stop_rgba(0.0, 0.62, 0.78, 1.0, 0.12)
    moon_spill.add_color_stop_rgba(1.0, 0.62, 0.78, 1.0, 0.0)
    ctx.set_source(moon_spill)
    ctx.move_to(x + 20, y + h)
    ctx.line_to(x + w - 20, y + h)
    ctx.line_to(x + w - 120, y + h + 340)
    ctx.line_to(x - 110, y + h + 340)
    ctx.close_path()
    ctx.fill()


def _draw_interior_door(
    ctx: cairo.Context,
    x: float,
    floor_y: float,
    door_state: str = "closed",
    t: float = 0.0,
    prog: float = 0.0,
    dim: float = 1.0,
    peeking_eyes: bool = False,
) -> None:
    """Porta de madeira em escala arquitetônica real (2,10m vs adulto 1,78m) com maçaneta na altura da mão."""
    dw, dh = 232.0, 565.0
    dy = floor_y - dh
    vib_x = math.sin(t * 42.0) * 4.5 if door_state == "pounding" else 0.0

    # Vão escuro atrás da porta (visível quando entreaberta ou aberta!)
    ctx.set_source_rgb(0.02, 0.03, 0.05)
    _rounded_rect(ctx, x, dy, dw, dh, 6)
    ctx.fill()

    # Batente arquitetônico
    ctx.set_source_rgb(0.18 * dim, 0.14 * dim, 0.12 * dim)
    ctx.set_line_width(14)
    _rounded_rect(ctx, x - 4, dy - 4, dw + 8, dh + 4, 6)
    ctx.stroke()

    open_ratio = 0.0
    if door_state == "creaking":
        open_ratio = min(0.32, max(0.05, prog * 0.36))
    elif door_state == "open_dark":
        open_ratio = 0.58

    leaf_w = dw * (1.0 - open_ratio)
    ctx.save()
    ctx.translate(vib_x, 0)
    d_grad = cairo.LinearGradient(x, dy, x + leaf_w, dy)
    d_grad.add_color_stop_rgb(0.0, 0.25 * dim, 0.18 * dim, 0.14 * dim)
    d_grad.add_color_stop_rgb(1.0, 0.33 * dim, 0.24 * dim, 0.18 * dim)
    ctx.set_source(d_grad)
    _rounded_rect(ctx, x, dy, leaf_w, dh, 4)
    ctx.fill()

    # Almofadas clássicas da porta de madeira + maçaneta na altura da cintura/mão (floor_y - 255)
    ctx.set_source_rgba(0.14 * dim, 0.09 * dim, 0.07 * dim, 0.65)
    ctx.set_line_width(3)
    if leaf_w > 80:
        _rounded_rect(ctx, x + 22, dy + 32, leaf_w - 44, 215, 4)
        _rounded_rect(ctx, x + 22, dy + 285, leaf_w - 44, 235, 4)
        ctx.stroke()
        ctx.set_source_rgb(0.82 * dim, 0.74 * dim, 0.48 * dim)
        ctx.arc(x + leaf_w - 26, dy + 305, 9, 0, math.tau)
        ctx.fill()
    ctx.restore()

    # Olhos pálidos espiando na fresta escura na altura real de um rosto humano!
    if peeking_eyes and open_ratio >= 0.14:
        ex_base = x + leaf_w + (dw - leaf_w) * 0.45
        ctx.set_source_rgba(0.92, 0.96, 1.0, 0.90)
        ctx.arc(ex_base - 7, floor_y - 420, 4.2, 0, math.tau)
        ctx.arc(ex_base + 9, floor_y - 420, 4.2, 0, math.tau)
        ctx.fill()

    # Ondas visuais de impacto quando há batida/pancada na porta!
    if door_state in ("pounding", "creaking"):
        pulse = (t * 2.6) % 1.0
        ctx.set_source_rgba(0.95, 0.35, 0.35 if door_state == "pounding" else 0.85, (1.0 - pulse) * 0.55)
        ctx.set_line_width(4.0)
        cx_d, cy_d = x + dw * 0.5, dy + 250
        for r_off in (0.0, 28.0):
            ctx.arc(cx_d, cy_d, 35 + pulse * 95 + r_off, -0.65 * math.pi, 0.65 * math.pi)
            ctx.stroke()


# ==============================================================================
# 4. OS 10 CENÁRIOS 2.5D DETALHADOS COM PARALAXE REAL
# ==============================================================================

def _draw_base_room_shell(
    ctx: cairo.Context,
    cam_x: float,
    floor_y: float,
    top_rgb: tuple[float, float, float],
    bot_rgb: tuple[float, float, float],
    wainscot_rgb: tuple[float, float, float],
    floor_rgb: tuple[float, float, float],
    dim: float = 1.0,
) -> None:
    """Estrutura arquitetônica interna com pintura degradê, boiserie/lambril, sanca no teto, rodapé e tábuas do piso."""
    wall = cairo.LinearGradient(0, 0, 0, floor_y)
    wall.add_color_stop_rgb(0.0, top_rgb[0] * dim, top_rgb[1] * dim, top_rgb[2] * dim)
    wall.add_color_stop_rgb(1.0, bot_rgb[0] * dim, bot_rgb[1] * dim, bot_rgb[2] * dim)
    ctx.set_source(wall)
    ctx.rectangle(-120, -80, W + 240, floor_y + 80)
    ctx.fill()

    # Sanca superior
    ctx.set_source_rgba(1, 1, 1, 0.06 * dim)
    ctx.rectangle(-120, 140, W + 240, 14)
    ctx.fill()

    # Boiserie / meia-parede arquitetônica elegante
    wain_top = floor_y - 340
    ctx.set_source_rgb(wainscot_rgb[0] * dim, wainscot_rgb[1] * dim, wainscot_rgb[2] * dim)
    ctx.rectangle(-120, wain_top, W + 240, 340)
    ctx.fill()
    ctx.set_source_rgba(1, 1, 1, 0.08 * dim)
    ctx.rectangle(-120, wain_top - 8, W + 240, 10)
    ctx.fill()

    # Molduras retangulares da boiserie com paralaxe
    ctx.set_source_rgba(0, 0, 0, 0.18)
    ctx.set_line_width(3)
    off_w = (-cam_x * 0.55) % 220
    for bx in np.arange(off_w - 220, W + 220, 220):
        _rounded_rect(ctx, float(bx) + 18, wain_top + 28, 180, 265, 4)
    ctx.stroke()

    # Piso de madeira corrida com brilho sutil + rodapé alto
    f_grad = cairo.LinearGradient(0, floor_y, 0, H + 80)
    f_grad.add_color_stop_rgb(0.0, floor_rgb[0] * dim, floor_rgb[1] * dim, floor_rgb[2] * dim)
    f_grad.add_color_stop_rgb(1.0, floor_rgb[0] * 0.55 * dim, floor_rgb[1] * 0.55 * dim, floor_rgb[2] * 0.55 * dim)
    ctx.set_source(f_grad)
    ctx.rectangle(-120, floor_y, W + 240, H - floor_y + 120)
    ctx.fill()

    ctx.set_source_rgba(0, 0, 0, 0.22)
    ctx.set_line_width(2)
    for py in range(int(floor_y) + 46, H + 40, 56):
        ctx.move_to(-120, py)
        ctx.line_to(W + 120, py)
    ctx.stroke()

    # Rodapé
    ctx.set_source_rgb(wainscot_rgb[0] * 1.18 * dim, wainscot_rgb[1] * 1.18 * dim, wainscot_rgb[2] * 1.18 * dim)
    ctx.rectangle(-120, floor_y - 18, W + 240, 20)
    ctx.fill()


def _draw_env_bedroom(ctx: cairo.Context, cam_x: float, floor_y: float, t: float, prog: float, d: SceneDirective, dim: float) -> None:
    _draw_base_room_shell(ctx, cam_x, floor_y, (0.09, 0.12, 0.20), (0.14, 0.18, 0.28), (0.11, 0.14, 0.22), (0.15, 0.11, 0.09), dim)
    _draw_window_with_night_sky(ctx, 590 - cam_x * 0.45, 340, 360, 460, t, d.weather, dim, curtains=True)
    _draw_interior_door(ctx, 65 - cam_x * 0.55, floor_y, d.door_state, t, prog, dim, peeking_eyes=("entity" in d.extras and d.door_state != "closed"))
    if d.prop_main == "tv":
        # TV na parede do quarto (citada no relato)
        tvx = 330 - cam_x * 0.50
        ctx.set_source_rgb(0.05, 0.06, 0.08)
        _rounded_rect(ctx, tvx, 440, 230, 140, 8)
        ctx.fill()
        ctx.set_source_rgba(0.35, 0.45, 0.62, 0.18 + 0.06 * math.sin(t * 9.0))
        _rounded_rect(ctx, tvx + 8, 448, 214, 124, 5)
        ctx.fill()
    else:
        _draw_framed_art(ctx, 365 - cam_x * 0.50, 420, 155, 195, dim)

    # Cama elevada com vão escuro visível embaixo, cabeceira, travesseiros e edredom
    bx = 520 - cam_x * 0.68
    ctx.set_source_rgb(0.24 * dim, 0.17 * dim, 0.13 * dim)
    _rounded_rect(ctx, bx + 280, floor_y - 320, 210, 320, 12)  # cabeceira
    ctx.fill()
    # Vão escuro sob a cama + pés da cama
    ctx.set_source_rgb(0.02, 0.02, 0.04)
    ctx.rectangle(bx + 14, floor_y - 44, 462, 44)
    ctx.fill()
    ctx.set_source_rgb(0.18 * dim, 0.12 * dim, 0.09 * dim)
    _rounded_rect(ctx, bx - 6, floor_y - 44, 22, 44, 4)
    _rounded_rect(ctx, bx + 468, floor_y - 44, 22, 44, 4)
    ctx.fill()
    ctx.set_source_rgb(0.86 * dim, 0.88 * dim, 0.94 * dim)
    _rounded_rect(ctx, bx + 310, floor_y - 235, 135, 55, 18)   # travesseiro
    ctx.fill()
    ctx.set_source_rgb(0.20 * dim, 0.34 * dim, 0.52 * dim)
    _rounded_rect(ctx, bx, floor_y - 195, 475, 145, 18)        # colchão/edredom
    ctx.fill()
    ctx.set_source_rgb(0.20 * dim, 0.14 * dim, 0.10 * dim)
    _rounded_rect(ctx, bx - 8, floor_y - 78, 492, 36, 6)       # estrado elevado
    ctx.fill()

    if "crib" in d.extras:
        # Berço posicionado entre a porta e a cama (sem colidir com criado-mudo ou mãos) + relógio na parede
        _draw_baby_crib(
            ctx,
            310 - cam_x * 0.64,
            floor_y,
            t,
            dim,
            crying=(d.action_beat == "crib_scoop_to_bed" and prog < 0.12),
            has_baby=(d.action_beat not in ("crib_scoop_to_bed", "under_bed_ominous_ending") or prog < 0.12),
        )
        _draw_wall_clock(ctx, 225 - cam_x * 0.50, 520, 38, d.clock_text, dim)
    else:
        # Criado-mudo + abajur aceso + relógio digital vermelho/ciano mostrando a hora da história!
        nx = 360 - cam_x * 0.66
        ctx.set_source_rgb(0.22 * dim, 0.16 * dim, 0.12 * dim)
        _rounded_rect(ctx, nx, floor_y - 165, 130, 165, 8)
        ctx.fill()
        # Abajur
        lamp_glow = cairo.RadialGradient(nx + 45, floor_y - 235, 10, nx + 45, floor_y - 235, 220)
        lamp_glow.add_color_stop_rgba(0.0, 1.0, 0.82, 0.48, 0.30 * dim)
        lamp_glow.add_color_stop_rgba(1.0, 1.0, 0.82, 0.48, 0.0)
        ctx.set_source(lamp_glow)
        ctx.arc(nx + 45, floor_y - 235, 220, 0, math.tau)
        ctx.fill()
        ctx.set_source_rgb(0.92 * dim, 0.82 * dim, 0.62 * dim)
        ctx.move_to(nx + 18, floor_y - 205)
        ctx.line_to(nx + 72, floor_y - 205)
        ctx.line_to(nx + 60, floor_y - 258)
        ctx.line_to(nx + 30, floor_y - 258)
        ctx.close_path()
        ctx.fill()
        # Despertador digital
        ctx.set_source_rgb(0.06, 0.07, 0.10)
        _rounded_rect(ctx, nx + 74, floor_y - 196, 52, 28, 5)
        ctx.fill()
        ctx.set_source_rgb(1.0, 0.26, 0.30) if d.is_horror else ctx.set_source_rgb(0.28, 0.90, 0.78)
        ctx.select_font_face("Segoe UI", cairo.FONT_SLANT_NORMAL, cairo.FONT_WEIGHT_BOLD)
        ctx.set_font_size(15)
        ctx.move_to(nx + 80, floor_y - 177)
        ctx.show_text(d.clock_text)


def _draw_env_living_room(ctx: cairo.Context, cam_x: float, floor_y: float, t: float, prog: float, d: SceneDirective, dim: float) -> float:
    """Retorna a coordenada X do sofá para permitir sentar personagens ou invasores exatamente nele!"""
    _draw_base_room_shell(ctx, cam_x, floor_y, (0.11, 0.14, 0.21), (0.17, 0.21, 0.30), (0.13, 0.16, 0.24), (0.17, 0.12, 0.10), dim)
    _draw_interior_door(ctx, 55 - cam_x * 0.55, floor_y, d.door_state, t, prog, dim, peeking_eyes=("entity" in d.extras and d.action_beat != "intruder_on_couch_reveal"))
    _draw_window_with_night_sky(ctx, 735 - cam_x * 0.45, 330, 290, 440, t, d.weather, dim, curtains=True)
    _draw_framed_art(ctx, 355 - cam_x * 0.50, 390, 145, 185, dim)
    _draw_wall_clock(ctx, 595 - cam_x * 0.50, 445, 44, d.clock_text, dim)
    if d.prop_main == "piano":
        _draw_upright_piano(ctx, 880 - cam_x * 0.62, floor_y, dim)
    else:
        _draw_potted_plant(ctx, 1015 - cam_x * 0.62, floor_y, scale=0.95, dim=dim)

    # Luminária de piso alta criando atmosfera acolhedora ou tensa
    lx = 345 - cam_x * 0.62
    ctx.set_source_rgb(0.26 * dim, 0.28 * dim, 0.34 * dim)
    ctx.rectangle(lx - 4, floor_y - 430, 8, 430)
    _rounded_rect(ctx, lx - 32, floor_y - 12, 64, 12, 5)
    ctx.fill()
    lg = cairo.RadialGradient(lx, floor_y - 445, 15, lx, floor_y - 340, 340)
    lg.add_color_stop_rgba(0.0, 1.0, 0.84, 0.52, 0.26 * dim)
    lg.add_color_stop_rgba(1.0, 1.0, 0.84, 0.52, 0.0)
    ctx.set_source(lg)
    ctx.arc(lx, floor_y - 360, 340, 0, math.tau)
    ctx.fill()
    ctx.set_source_rgb(0.90 * dim, 0.82 * dim, 0.65 * dim)
    _rounded_rect(ctx, lx - 44, floor_y - 490, 88, 62, 12)
    ctx.fill()

    # Tapete sala
    sofa_x = 435 - cam_x * 0.68
    ctx.set_source_rgba(0.24 * dim, 0.30 * dim, 0.42 * dim, 0.85)
    _rounded_rect(ctx, sofa_x - 45, floor_y + 18, 560, 52, 24)
    ctx.fill()

    # Sofá estofado de 3 lugares com encosto, braços e almofadas
    ctx.set_source_rgb(0.26 * dim, 0.31 * dim, 0.42 * dim)
    _rounded_rect(ctx, sofa_x, floor_y - 265, 470, 195, 28)       # encosto
    ctx.fill()
    ctx.set_source_rgb(0.31 * dim, 0.37 * dim, 0.50 * dim)
    _rounded_rect(ctx, sofa_x + 18, floor_y - 155, 434, 118, 20)  # assento
    _rounded_rect(ctx, sofa_x - 16, floor_y - 195, 52, 165, 20)   # braço esq
    _rounded_rect(ctx, sofa_x + 434, floor_y - 195, 52, 165, 20)  # braço dir
    ctx.fill()
    # Almofadas decorativas
    ctx.set_source_rgb(0.76 * dim, 0.52 * dim, 0.30 * dim)
    _rounded_rect(ctx, sofa_x + 42, floor_y - 225, 76, 72, 16)
    _rounded_rect(ctx, sofa_x + 352, floor_y - 225, 76, 72, 16)
    ctx.fill()
    return sofa_x


def _draw_env_bathroom_mirror(
    ctx: cairo.Context,
    cam_x: float,
    floor_y: float,
    t: float,
    prog: float,
    d: SceneDirective,
    cast: StoryCast,
    dim: float,
) -> None:
    """Banheiro azulejado com pia, iluminação fria e ESPELHO REAL refletindo o protagonista e a porta atrás!"""
    # Parede superior + revestimento de azulejos claros com rejunte
    ctx.set_source_rgb(0.10 * dim, 0.16 * dim, 0.21 * dim)
    ctx.rectangle(-100, -60, W + 200, floor_y + 60)
    ctx.fill()

    tile_y = 690
    ctx.set_source_rgb(0.58 * dim, 0.68 * dim, 0.74 * dim)
    ctx.rectangle(-100, tile_y, W + 200, floor_y - tile_y)
    ctx.fill()
    ctx.set_source_rgba(0.36 * dim, 0.45 * dim, 0.52 * dim, 0.48)
    ctx.set_line_width(2)
    off_t = (-cam_x * 0.55) % 64
    for tx in np.arange(off_t - 64, W + 64, 64):
        ctx.move_to(float(tx), tile_y)
        ctx.line_to(float(tx), floor_y)
    for ty in range(tile_y + 48, int(floor_y), 48):
        ctx.move_to(-100, ty)
        ctx.line_to(W + 100, ty)
    ctx.stroke()
    ctx.set_source_rgb(0.18 * dim, 0.52 * dim, 0.62 * dim)
    ctx.rectangle(-100, tile_y - 12, W + 200, 14)
    ctx.fill()

    # Piso cerâmico escuro
    ctx.set_source_rgb(0.11 * dim, 0.15 * dim, 0.19 * dim)
    ctx.rectangle(-100, floor_y, W + 200, H - floor_y + 100)
    ctx.fill()

    # Porta do banheiro à esquerda
    _draw_interior_door(ctx, 65 - cam_x * 0.52, floor_y, d.door_state, t, prog, dim, peeking_eyes=("entity" in d.extras and d.door_state != "closed"))

    # Grande Espelho sobre a pia à direita (com reflexo dinâmico lá dentro!)
    mx = 515 - cam_x * 0.65
    my, mw, mh = 430, 390, 490
    ctx.set_source_rgb(0.22 * dim, 0.27 * dim, 0.33 * dim)
    _rounded_rect(ctx, mx - 14, my - 14, mw + 28, mh + 28, 18)
    ctx.fill()

    ctx.save()
    _rounded_rect(ctx, mx, my, mw, mh, 12)
    ctx.clip()
    # Fundo refletido no espelho
    m_bg = cairo.LinearGradient(mx, my, mx, my + mh)
    m_bg.add_color_stop_rgb(0.0, 0.14 * dim, 0.22 * dim, 0.28 * dim)
    m_bg.add_color_stop_rgb(1.0, 0.26 * dim, 0.36 * dim, 0.44 * dim)
    ctx.set_source(m_bg)
    ctx.rectangle(mx, my, mw, mh)
    ctx.fill()

    # Se for scare no espelho, uma silhueta sombria passa/aparece atrás no reflexo após prog > 0.36!
    if d.action_beat == "mirror_scare" and prog > 0.36:
        appear_a = min(1.0, (prog - 0.36) * 2.8)
        ctx.save()
        ctx.translate(mx + 95, my + mh + 135)
        ctx.scale(0.68, 0.68)
        ctx.set_source_rgba(0.03, 0.04, 0.07, 0.88 * appear_a)
        ctx.arc(0, -390, 38, 0, math.tau)
        _rounded_rect(ctx, -42, -350, 84, 210, 30)
        ctx.fill()
        ctx.set_source_rgba(0.95, 0.96, 1.0, 0.92 * appear_a)
        ctx.arc(-10, -392, 4.5, 0, math.tau)
        ctx.arc(10, -392, 4.5, 0, math.tau)
        ctx.fill()
        ctx.restore()

    # Reflexo frontal do protagonista no espelho (mesma ação do plano!)
    p = cast.protagonist
    brushing = d.action_beat in ("mirror_scare", "alone_routine")
    _draw_stylized_rig(
        ctx,
        x=mx + mw * 0.62,
        foot_y=my + mh + 210,
        scale=0.86,
        facing=-1,
        coat_rgb=tuple(c * 0.88 for c in p.coat_rgb),
        pants_rgb=p.pants_rgb,
        hair_rgb=p.hair_rgb,
        skin_rgb=p.skin_rgb,
        hair_style=p.hair_style,
        pose="brush_teeth" if brushing else "stand_watch",
        emotion="terrified" if (d.action_beat == "mirror_scare" and prog > 0.42) else ("calm" if brushing else "uneasy"),
        t=t,
        prop="toothbrush" if brushing else "",
        outfit_style=p.outfit_style,
        glasses=p.glasses,
        is_female=p.is_female,
    )
    # Brilho diagonal de vidro no espelho
    ctx.set_source_rgba(1, 1, 1, 0.12)
    ctx.move_to(mx + 40, my)
    ctx.line_to(mx + 125, my)
    ctx.line_to(mx + 20, my + mh)
    ctx.line_to(mx - 40, my + mh)
    ctx.close_path()
    ctx.fill()
    ctx.restore()

    # Arandela LED branca acima do espelho
    ctx.set_source_rgb(0.92, 0.98, 1.0)
    _rounded_rect(ctx, mx + 65, my - 42, mw - 130, 16, 8)
    ctx.fill()

    # Bancada e cuba de porcelana da pia + torneira cromada + copo com escovas
    ctx.set_source_rgb(0.24 * dim, 0.29 * dim, 0.36 * dim)
    _rounded_rect(ctx, mx - 20, floor_y - 350, mw + 40, 350, 10)
    ctx.fill()
    ctx.set_source_rgb(0.90 * dim, 0.94 * dim, 0.97 * dim)
    _rounded_rect(ctx, mx - 30, floor_y - 372, mw + 60, 32, 8)
    _rounded_rect(ctx, mx + 85, floor_y - 405, 220, 42, 16)
    ctx.fill()
    ctx.set_source_rgb(0.68 * dim, 0.74 * dim, 0.80 * dim)
    _rounded_rect(ctx, mx + 188, floor_y - 450, 14, 48, 5)
    _rounded_rect(ctx, mx + 162, floor_y - 450, 40, 12, 5)
    ctx.fill()


def _draw_env_hallway(ctx: cairo.Context, cam_x: float, floor_y: float, t: float, prog: float, d: SceneDirective, dim: float) -> None:
    flick = 0.55 if (d.is_horror and math.sin(t * 19.0) > 0.78) else 1.0
    L = dim * flick
    _draw_base_room_shell(ctx, cam_x, floor_y, (0.08, 0.09, 0.14), (0.13, 0.14, 0.21), (0.10, 0.11, 0.17), (0.12, 0.09, 0.09), L)
    _draw_framed_art(ctx, 180 - cam_x * 0.50, 450, 135, 175, L, crooked=0.06 if d.is_horror else 0.0)
    _draw_framed_art(ctx, 825 - cam_x * 0.50, 465, 135, 175, L, crooked=-0.04 if d.is_horror else 0.0)
    _draw_wall_clock(ctx, 395 - cam_x * 0.52, 465, 42, d.clock_text, L)

    # Arandelas de parede
    for sx in (360 - cam_x * 0.52, 760 - cam_x * 0.52):
        sg = cairo.RadialGradient(sx, 360, 8, sx, 380, 210)
        sg.add_color_stop_rgba(0.0, 1.0, 0.76, 0.42, 0.28 * L)
        sg.add_color_stop_rgba(1.0, 1.0, 0.76, 0.42, 0.0)
        ctx.set_source(sg)
        ctx.arc(sx, 380, 210, 0, math.tau)
        ctx.fill()
        ctx.set_source_rgb(0.95 * L, 0.80 * L, 0.52 * L)
        _rounded_rect(ctx, sx - 14, 340, 28, 42, 8)
        ctx.fill()

    # Porta focal no centro-direita do corredor
    _draw_interior_door(ctx, 485 - cam_x * 0.58, floor_y, d.door_state, t, prog, L, peeking_eyes=("entity" in d.extras and d.door_state != "closed"))

    # Passadeira vermelha/bordô no corredor
    ctx.set_source_rgba(0.42 * L, 0.12 * L, 0.16 * L, 0.82)
    _rounded_rect(ctx, -80, floor_y + 22, W + 160, 56, 8)
    ctx.fill()


def _draw_env_kitchen_dining(ctx: cairo.Context, cam_x: float, floor_y: float, t: float, prog: float, d: SceneDirective, dim: float) -> float:
    _draw_base_room_shell(ctx, cam_x, floor_y, (0.13, 0.15, 0.20), (0.19, 0.22, 0.28), (0.16, 0.19, 0.24), (0.18, 0.14, 0.11), dim)
    _draw_window_with_night_sky(ctx, 730 - cam_x * 0.45, 340, 270, 360, t, d.weather, dim, curtains=False)
    _draw_wall_clock(ctx, 590 - cam_x * 0.48, 390, 40, d.clock_text, dim)

    # Armários planejados + bancada na altura real da cintura (0,90m ≈ 245px) à esquerda
    kx = 50 - cam_x * 0.55
    ctx.set_source_rgb(0.22 * dim, 0.26 * dim, 0.32 * dim)
    _rounded_rect(ctx, kx, floor_y - 590, 430, 195, 8)  # armário aéreo proporcional
    _rounded_rect(ctx, kx, floor_y - 235, 430, 235, 8)  # balcão inferior na altura da cintura
    ctx.fill()
    ctx.set_source_rgb(0.78 * dim, 0.80 * dim, 0.84 * dim)
    _rounded_rect(ctx, kx - 8, floor_y - 252, 446, 20, 6)  # pedra granito
    ctx.fill()
    # Cafeteira proporcional sobre a pedra
    ctx.set_source_rgb(0.12, 0.14, 0.18)
    _rounded_rect(ctx, kx + 295, floor_y - 332, 66, 80, 10)
    ctx.fill()
    ctx.set_source_rgba(0.95, 0.96, 1.0, 0.30)
    ctx.arc(kx + 328, floor_y - 348 - (t * 22) % 30, 12, 0, math.tau)
    ctx.fill()

    # Lustre pendente quente sobre a mesa de jantar
    tbl_x = 560 - cam_x * 0.68
    lx = tbl_x + 190
    ctx.set_source_rgb(0.12, 0.13, 0.16)
    ctx.rectangle(lx - 3, 0, 6, 330)
    ctx.fill()
    lg = cairo.RadialGradient(lx, 365, 18, lx, 520, 380)
    lg.add_color_stop_rgba(0.0, 1.0, 0.84, 0.52, 0.30 * dim)
    lg.add_color_stop_rgba(1.0, 1.0, 0.84, 0.52, 0.0)
    ctx.set_source(lg)
    ctx.arc(lx, 480, 380, 0, math.tau)
    ctx.fill()
    ctx.set_source_rgb(0.28 * dim, 0.22 * dim, 0.16 * dim)
    ctx.arc(lx, 355, 56, math.pi, math.tau)
    ctx.fill()

    # Mesa de jantar posta (com pratos + garrafa/taças de vinho ou xícaras de café conforme a cena!)
    ctx.set_source_rgb(0.28 * dim, 0.19 * dim, 0.13 * dim)
    _rounded_rect(ctx, tbl_x, floor_y - 210, 380, 24, 8)
    ctx.rectangle(tbl_x + 32, floor_y - 186, 18, 186)
    ctx.rectangle(tbl_x + 330, floor_y - 186, 18, 186)
    ctx.fill()

    if d.prop_main == "wine_glass":
        # Garrafa de vinho verde-escura + 2 taças rubi sobre a mesa!
        ctx.set_source_rgb(0.10, 0.28, 0.16)
        _rounded_rect(ctx, tbl_x + 176, floor_y - 305, 28, 95, 8)
        ctx.rectangle(tbl_x + 185, floor_y - 332, 10, 30)
        ctx.fill()
        for gx in (tbl_x + 115, tbl_x + 255):
            ctx.set_source_rgba(0.88, 0.94, 1.0, 0.72)
            _rounded_rect(ctx, gx, floor_y - 258, 22, 24, 8)
            ctx.rectangle(gx + 9.5, floor_y - 234, 3, 24)
            ctx.fill()
            ctx.set_source_rgba(0.68, 0.10, 0.18, 0.90)
            _rounded_rect(ctx, gx + 3, floor_y - 246, 16, 11, 5)
            ctx.fill()
    else:
        # Canecas fumegantes
        ctx.set_source_rgb(0.92 * dim, 0.90 * dim, 0.86 * dim)
        _rounded_rect(ctx, tbl_x + 120, floor_y - 244, 30, 34, 6)
        _rounded_rect(ctx, tbl_x + 235, floor_y - 244, 30, 34, 6)
        ctx.fill()
    return tbl_x


def _draw_env_office(ctx: cairo.Context, cam_x: float, floor_y: float, t: float, prog: float, d: SceneDirective, dim: float) -> float:
    _draw_base_room_shell(ctx, cam_x, floor_y, (0.08, 0.11, 0.17), (0.13, 0.17, 0.25), (0.11, 0.14, 0.20), (0.12, 0.14, 0.18), dim)
    _draw_window_with_night_sky(ctx, 95 - cam_x * 0.45, 290, 560, 440, t, d.weather, dim, curtains=False)
    _draw_wall_clock(ctx, 760 - cam_x * 0.50, 360, 42, d.clock_text, dim)
    _draw_potted_plant(ctx, 985 - cam_x * 0.58, floor_y, scale=0.92, dim=dim)

    # Estante corporativa com pastas arquivadas
    sx = 835 - cam_x * 0.55
    ctx.set_source_rgb(0.18 * dim, 0.21 * dim, 0.28 * dim)
    _rounded_rect(ctx, sx, 460, 185, floor_y - 460, 8)
    ctx.fill()
    for sy in (590, 740, 890, 1040):
        ctx.set_source_rgb(0.12 * dim, 0.14 * dim, 0.19 * dim)
        ctx.rectangle(sx + 10, sy, 165, 10)
        ctx.fill()
        for bi in range(5):
            ctx.set_source_rgb(0.22 + (bi % 3) * 0.18, 0.42, 0.68)
            _rounded_rect(ctx, sx + 18 + bi * 29, sy - 62, 22, 62, 3)
            ctx.fill()

    # Estação de trabalho executiva com 2 monitores (mostrando gráficos / faturas!)
    dx = 260 - cam_x * 0.68
    ctx.set_source_rgb(0.24 * dim, 0.19 * dim, 0.15 * dim)
    _rounded_rect(ctx, dx, floor_y - 195, 510, 24, 6)
    ctx.fill()
    ctx.set_source_rgb(0.15 * dim, 0.17 * dim, 0.22 * dim)
    ctx.rectangle(dx + 28, floor_y - 171, 18, 171)
    ctx.rectangle(dx + 464, floor_y - 171, 18, 171)
    ctx.fill()

    for m_idx, mx_off in enumerate((75, 285)):
        mx, my, mw, mh = dx + mx_off, floor_y - 365, 190, 125
        ctx.set_source_rgb(0.06, 0.07, 0.10)
        _rounded_rect(ctx, mx - 7, my - 7, mw + 14, mh + 14, 8)
        ctx.rectangle(mx + mw * 0.5 - 10, my + mh + 7, 20, 38)
        ctx.fill()
        is_alert = d.overlay_cue == "invoice_call" and m_idx == 1
        ctx.set_source_rgb(*(0.78, 0.18, 0.22) if is_alert else (0.12, 0.28, 0.48))
        _rounded_rect(ctx, mx, my, mw, mh, 5)
        ctx.fill()
        # Barras de dados / linhas de sistema na tela!
        ctx.set_source_rgba(0.75, 0.94, 1.0, 0.80)
        for li in range(4):
            bar_w = 55 + ((li * 37 + int(t * 15)) % 95)
            _rounded_rect(ctx, mx + 16, my + 20 + li * 24, bar_w, 10, 4)
        ctx.fill()
    return dx


def _draw_env_cafe_restaurant(ctx: cairo.Context, cam_x: float, floor_y: float, t: float, prog: float, d: SceneDirective, dim: float) -> float:
    _draw_base_room_shell(ctx, cam_x, floor_y, (0.13, 0.09, 0.10), (0.21, 0.14, 0.13), (0.16, 0.10, 0.09), (0.16, 0.11, 0.08), dim)
    _draw_window_with_night_sky(ctx, 85 - cam_x * 0.45, 310, 520, 480, t, d.weather, dim, curtains=False)

    # Prateleira iluminada do bar/bistrô à direita
    bx = 685 - cam_x * 0.58
    glow = cairo.RadialGradient(bx + 160, 520, 20, bx + 160, 520, 260)
    glow.add_color_stop_rgba(0.0, 1.0, 0.58, 0.24, 0.32 * dim)
    glow.add_color_stop_rgba(1.0, 1.0, 0.58, 0.24, 0.0)
    ctx.set_source(glow)
    ctx.arc(bx + 160, 520, 260, 0, math.tau)
    ctx.fill()

    ctx.set_source_rgb(0.24 * dim, 0.15 * dim, 0.11 * dim)
    _rounded_rect(ctx, bx, 380, 320, 280, 12)
    ctx.fill()
    for row_y in (475, 595):
        ctx.set_source_rgb(0.38 * dim, 0.24 * dim, 0.16 * dim)
        ctx.rectangle(bx + 14, row_y, 292, 10)
        ctx.fill()
        for gi in range(6):
            ctx.set_source_rgba(0.35 + (gi % 3) * 0.25, 0.72, 0.55, 0.75)
            _rounded_rect(ctx, bx + 28 + gi * 46, row_y - 54, 18, 54, 5)
            ctx.fill()

    # Mesa de encontro com luminária intimista / vela
    tx = 395 - cam_x * 0.68
    ctx.set_source_rgb(0.14, 0.10, 0.08)
    ctx.rectangle(tx + 125, floor_y - 190, 20, 190)
    ctx.fill()
    ctx.set_source_rgb(0.88 * dim, 0.84 * dim, 0.80 * dim)
    _rounded_rect(ctx, tx, floor_y - 210, 270, 28, 10)
    ctx.fill()
    # Vela acesa no centro da mesa
    ctx.set_source_rgb(0.95, 0.92, 0.84)
    _rounded_rect(ctx, tx + 127, floor_y - 242, 16, 32, 4)
    ctx.fill()
    ctx.set_source_rgba(1.0, 0.76, 0.22, 0.92)
    ctx.arc(tx + 135, floor_y - 250 + math.sin(t * 9.0) * 1.5, 7, 0, math.tau)
    ctx.fill()
    return tx


def _draw_env_street_night(ctx: cairo.Context, cam_x: float, floor_y: float, t: float, prog: float, d: SceneDirective, dim: float) -> None:
    sky = cairo.LinearGradient(0, 0, 0, floor_y)
    sky.add_color_stop_rgb(0.0, 0.03, 0.05, 0.10)
    sky.add_color_stop_rgb(1.0, 0.09, 0.14, 0.25)
    ctx.set_source(sky)
    ctx.rectangle(-120, -80, W + 240, floor_y + 80)
    ctx.fill()

    # Skyline de prédios urbanos com janelas acesas em 2 camadas de paralaxe
    for i in range(6):
        bx = -140 + i * 245 - cam_x * 0.38
        bh = 620 + (i % 3) * 150
        ctx.set_source_rgb(0.08 * dim, 0.11 * dim, 0.18 * dim)
        _rounded_rect(ctx, bx, floor_y - bh, 210, bh, 8)
        ctx.fill()
        for wy in range(int(floor_y - bh + 45), int(floor_y - 110), 76):
            for wx_o in (28, 92, 152):
                if (i * 7 + wy + wx_o) % 4 == 0:
                    ctx.set_source_rgba(0.96, 0.80, 0.46, 0.42)
                    _rounded_rect(ctx, bx + wx_o, wy, 26, 38, 4)
                    ctx.fill()

    # Postes de iluminação pública em escala urbana real (3,5m = 760px, bem acima dos humanos!)
    for lx_b in (230, 810):
        lx = lx_b - cam_x * 0.56
        ctx.set_source_rgb(0.22, 0.26, 0.34)
        ctx.rectangle(lx - 6, floor_y - 760, 12, 760)
        _rounded_rect(ctx, lx - 8, floor_y - 772, 92, 16, 6)
        ctx.fill()
        flick = 0.45 if (d.is_horror and lx_b == 810 and math.sin(t * 16.0) > 0.72) else 1.0
        cone = cairo.LinearGradient(lx + 46, floor_y - 756, lx + 46, floor_y + 30)
        cone.add_color_stop_rgba(0.0, 1.0, 0.82, 0.48, 0.32 * flick)
        cone.add_color_stop_rgba(1.0, 1.0, 0.82, 0.48, 0.0)
        ctx.set_source(cone)
        ctx.move_to(lx + 46, floor_y - 756)
        ctx.line_to(lx - 155, floor_y + 30)
        ctx.line_to(lx + 245, floor_y + 30)
        ctx.close_path()
        ctx.fill()

    # Abrigo iluminado de ponto de ônibus em escala real (2,55m = 560px, teto acima da cabeça dos passageiros!)
    bs_x = 75 - cam_x * 0.62
    ctx.set_source_rgba(0.14, 0.20, 0.28, 0.90)
    _rounded_rect(ctx, bs_x, floor_y - 555, 275, 555, 8)
    ctx.fill()
    ctx.set_source_rgb(0.24, 0.31, 0.42)
    _rounded_rect(ctx, bs_x - 20, floor_y - 575, 315, 24, 6)
    ctx.fill()
    ctx.set_source_rgba(0.55, 0.84, 1.0, 0.24)
    _rounded_rect(ctx, bs_x + 18, floor_y - 520, 165, 360, 6)
    ctx.fill()
    # Painel luminoso de mapa/horários no ponto + banco de espera (altura do joelho = 110px)
    ctx.set_source_rgba(0.92, 0.96, 1.0, 0.78)
    _rounded_rect(ctx, bs_x + 198, floor_y - 470, 58, 190, 5)
    ctx.fill()
    ctx.set_source_rgb(0.28, 0.34, 0.44)
    _rounded_rect(ctx, bs_x + 22, floor_y - 112, 158, 18, 5)
    ctx.fill()
    # Placa azul de parada de ônibus
    ctx.set_source_rgb(0.16, 0.48, 0.82)
    _rounded_rect(ctx, bs_x + 302, floor_y - 615, 52, 68, 8)
    ctx.fill()
    ctx.set_source_rgb(0.22, 0.26, 0.34)
    ctx.rectangle(bs_x + 325, floor_y - 547, 6, 547)
    ctx.fill()

    # Fiação urbana sutil no alto conectando os postes
    ctx.set_source_rgba(0.04, 0.05, 0.08, 0.75)
    ctx.set_line_width(2.5)
    ctx.move_to(-80, floor_y - 755)
    ctx.curve_to(320, floor_y - 705, 680, floor_y - 710, W + 80, floor_y - 760)
    ctx.stroke()

    # Calçada ladrilhada + meio-fio + asfalto úmido com faixas e reflexos noturnos!
    ctx.set_source_rgb(0.14, 0.17, 0.23)
    ctx.rectangle(-120, floor_y, W + 240, 82)
    ctx.fill()
    ctx.set_source_rgba(0.08, 0.10, 0.14, 0.55)
    ctx.set_line_width(2)
    for sx_t in range(-100, W + 140, 78):
        px_t = sx_t - (cam_x * 0.65) % 78
        ctx.move_to(px_t, floor_y)
        ctx.line_to(px_t - 24, floor_y + 82)
    ctx.stroke()
    ctx.set_source_rgb(0.28, 0.33, 0.42)
    ctx.rectangle(-120, floor_y + 78, W + 240, 12)
    ctx.fill()

    # Asfalto escuro com reflexos dourados dos postes e faixa tracejada
    ctx.set_source_rgb(0.06, 0.08, 0.12)
    ctx.rectangle(-120, floor_y + 90, W + 240, H - floor_y)
    ctx.fill()
    ctx.set_source_rgba(1.0, 0.80, 0.42, 0.10)
    _rounded_rect(ctx, 160 - cam_x * 0.56, floor_y + 115, 190, 26, 12)
    _rounded_rect(ctx, 740 - cam_x * 0.56, floor_y + 125, 190, 26, 12)
    ctx.fill()
    ctx.set_source_rgba(0.75, 0.78, 0.84, 0.22)
    for rx_d in range(-80, W + 160, 180):
        ctx.rectangle(rx_d - (cam_x * 0.75) % 180, floor_y + 230, 95, 10)
    ctx.fill()

    if d.prop_main in ("newspaper", "letter"):
        _draw_newsstand(ctx, 650 - cam_x * 0.60, floor_y, dim)


def _draw_env_car_or_bus(ctx: cairo.Context, cam_x: float, floor_y: float, t: float, prog: float, d: SceneDirective, cast: StoryCast, dim: float) -> None:
    """Cena em movimento ou parado na estrada à noite (ônibus com motorista, máquina de bilhetes, garrafa térmica, espelho retrovisor e portas abrindo)."""
    is_stopped = d.action_beat in ("bus_stopped_open_doors", "bus_driver_turns_climax") or d.door_state == "open_dark"
    sky = cairo.LinearGradient(0, 0, 0, floor_y)
    sky.add_color_stop_rgb(0.0, 0.03, 0.05, 0.11)
    sky.add_color_stop_rgb(1.0, 0.10, 0.14, 0.24)
    ctx.set_source(sky)
    ctx.rectangle(-120, -80, W + 240, H + 160)
    ctx.fill()

    # Árvores e postes lá fora (param quando o ônibus para!)
    scroll = 0.0 if is_stopped else (t * 460.0) % 300.0
    for ti in range(-1, 6):
        tx = ti * 300.0 - scroll
        ctx.set_source_rgb(0.05, 0.08, 0.13)
        ctx.move_to(tx, 950)
        ctx.line_to(tx + 70, 500)
        ctx.line_to(tx + 140, 950)
        ctx.close_path()
        ctx.fill()
        if ti % 2 == 0 and not is_stopped:
            ctx.set_source_rgba(1.0, 0.82, 0.45, 0.35)
            ctx.arc(tx + 190, 580, 14, 0, math.tau)
            ctx.fill()

    # Embaçamento sutil nas janelas do ônibus a partir da 2ª cena
    if d.scene_index >= 2:
        fog_w = cairo.LinearGradient(0, 815, 0, 945)
        fog_w.add_color_stop_rgba(0.0, 0.72, 0.84, 0.96, 0.0)
        fog_w.add_color_stop_rgba(1.0, 0.72, 0.84, 0.96, 0.18)
        ctx.set_source(fog_w)
        ctx.rectangle(-100, 815, W + 200, 130)
        ctx.fill()

    # Cabine interna do ônibus em corte cinematográfico + teto iluminado + balaústres metálicos!
    ctx.set_source_rgb(0.11 * dim, 0.14 * dim, 0.20 * dim)
    ctx.rectangle(-100, 0, W + 200, 410)
    ctx.rectangle(-100, 940, W + 200, H - 940 + 100)
    ctx.fill()
    for lx_c in (280, 780):
        ctx.set_source_rgba(0.85, 0.94, 1.0, 0.65)
        _rounded_rect(ctx, lx_c - 90, 365, 180, 14, 6)
        ctx.fill()

    if cast.driver is not None:
        # Colunas das janelas + porta dianteira articulada do ônibus (entre x=655 e x=755)
        ctx.set_source_rgb(0.16 * dim, 0.20 * dim, 0.27 * dim)
        for wx_p in (80, 520, 980):
            ctx.rectangle(wx_p, 395, 36, 560)
        ctx.fill()
        ctx.set_source_rgb(0.76 * dim, 0.64 * dim, 0.22 * dim)
        ctx.rectangle(-80, 445, W + 160, 10)
        ctx.rectangle(410, 445, 10, floor_y - 445)
        ctx.rectangle(640, 445, 10, floor_y - 445)
        ctx.fill()

        # Porta dianteira do ônibus (x=655..755): fechada ou escancarada para a escuridão com névoa fria entrando!
        door_x, door_w = 655.0, 100.0
        if is_stopped:
            ctx.set_source_rgb(0.02, 0.03, 0.05)
            _rounded_rect(ctx, door_x, 430, door_w, floor_y - 430, 6)
            ctx.fill()
            # Folhas dobradas nos cantos
            ctx.set_source_rgb(0.18 * dim, 0.23 * dim, 0.30 * dim)
            _rounded_rect(ctx, door_x - 6, 430, 18, floor_y - 430, 4)
            _rounded_rect(ctx, door_x + door_w - 12, 430, 18, floor_y - 430, 4)
            ctx.fill()
            # Ar frio entrando pelas portas abertas
            cold = cairo.LinearGradient(door_x + door_w * 0.5, floor_y - 140, 310, floor_y + 20)
            cold.add_color_stop_rgba(0.0, 0.65, 0.85, 1.0, 0.30)
            cold.add_color_stop_rgba(1.0, 0.65, 0.85, 1.0, 0.0)
            ctx.set_source(cold)
            ctx.move_to(door_x, 680)
            ctx.line_to(door_x + door_w, 680)
            ctx.line_to(door_x + door_w + 40, floor_y + 40)
            ctx.line_to(260, floor_y + 40)
            ctx.close_path()
            ctx.fill()
        else:
            ctx.set_source_rgba(0.18, 0.25, 0.34, 0.55)
            _rounded_rect(ctx, door_x, 430, door_w, floor_y - 430, 6)
            ctx.fill()
            ctx.set_source_rgb(0.16 * dim, 0.20 * dim, 0.27 * dim)
            ctx.rectangle(door_x + door_w * 0.5 - 3, 430, 6, floor_y - 430)
            ctx.fill()

        # Bancos dos passageiros (atrás x=235, meio x=465) + poltrona do motorista (x=780)
        for bx_s in (235, 465):
            ctx.set_source_rgb(0.18 * dim, 0.27 * dim, 0.42 * dim)
            _rounded_rect(ctx, bx_s, floor_y - 290, 58, 250, 18)
            _rounded_rect(ctx, bx_s + 18, floor_y - 135, 148, 60, 16)
            ctx.fill()
            ctx.set_source_rgb(0.12, 0.14, 0.18)
            ctx.rectangle(bx_s + 42, floor_y - 75, 16, 75)
            ctx.fill()

        # Poltrona do motorista (x=790)
        ctx.set_source_rgb(0.16 * dim, 0.22 * dim, 0.32 * dim)
        _rounded_rect(ctx, 785, floor_y - 310, 58, 270, 18)
        _rounded_rect(ctx, 800, floor_y - 135, 140, 60, 16)
        ctx.fill()
        ctx.set_source_rgb(0.12, 0.14, 0.18)
        ctx.rectangle(830, floor_y - 75, 16, 75)
        ctx.fill()

        # Piso emborrachado do ônibus
        ctx.set_source_rgb(0.08, 0.09, 0.12)
        ctx.rectangle(-100, floor_y, W + 200, H - floor_y + 100)
        ctx.fill()

        # Console dianteiro, volante, máquina de bilhetes e garrafa térmica xadrez do Len!
        ctx.set_source_rgb(0.15 * dim, 0.17 * dim, 0.22 * dim)
        _rounded_rect(ctx, 905, floor_y - 245, 95, 245, 14)
        ctx.fill()
        # Coluna e volante
        ctx.set_source_rgb(0.09, 0.10, 0.13)
        ctx.set_line_width(10)
        ctx.move_to(940, floor_y - 220)
        ctx.line_to(902, floor_y - 285)
        ctx.stroke()
        ctx.set_line_width(9)
        ctx.move_to(876, floor_y - 296)
        ctx.line_to(926, floor_y - 274)
        ctx.stroke()
        # Máquina de bilhetes cinza
        ctx.set_source_rgb(0.32, 0.36, 0.42)
        _rounded_rect(ctx, 868, floor_y - 238, 34, 42, 5)
        ctx.fill()
        # Garrafa térmica xadrez (vermelho/verde/tampa metálica) ao lado da máquina de bilhetes
        ctx.set_source_rgb(0.68, 0.14, 0.18)
        _rounded_rect(ctx, 892, floor_y - 302, 24, 52, 5)
        ctx.fill()
        ctx.set_source_rgba(0.12, 0.48, 0.24, 0.78)
        ctx.rectangle(892, floor_y - 284, 24, 10)
        ctx.rectangle(900, floor_y - 302, 7, 52)
        ctx.fill()
        ctx.set_source_rgb(0.76, 0.80, 0.84)
        _rounded_rect(ctx, 894, floor_y - 314, 20, 12, 3)
        ctx.fill()

        # Espelho retrovisor interno superior (que mostra os assentos!)
        ctx.set_source_rgb(0.12, 0.14, 0.18)
        ctx.rectangle(912, 395, 8, 36)
        _rounded_rect(ctx, 868, 426, 94, 34, 6)
        ctx.fill()
        ctx.set_source_rgb(0.24, 0.34, 0.46)
        _rounded_rect(ctx, 874, 432, 82, 22, 4)
        ctx.fill()
        if d.action_beat == "bus_driver_turns_climax":
            ctx.set_source_rgba(0.95, 0.96, 1.0, 0.92)
            ctx.arc(902, 443, 3.0, 0, math.tau)
            ctx.arc(916, 443, 3.0, 0, math.tau)
            ctx.fill()

        # Motorista Len sentado na cabine dianteira (no clímax, vira-se na cadeira olhando para trás!)
        turn_back = d.action_beat == "bus_driver_turns_climax" and prog > 0.26
        _draw_char(
            ctx,
            cast.driver,
            x=845,
            foot_y=floor_y + 24,
            scale=1.00,
            facing=-1 if turn_back else 1,
            pose="talk_gesture" if turn_back else "sit_bench",
            emotion="creepy_smile" if turn_back else "calm",
            t=t * 0.8,
            look_offset=-3.0 if turn_back else 0.0,
        )

        # Narrador(a) único sentado no banco dos passageiros (x=315) olhando para frente
        _draw_char(
            ctx,
            cast.protagonist,
            x=315,
            foot_y=floor_y + 24,
            scale=1.02,
            facing=1,
            pose="sit_bench",
            emotion="terrified" if d.action_beat == "bus_driver_turns_climax" else ("uneasy" if d.is_horror else "calm"),
            t=t,
            prop=d.prop_main,
        )
        return

    # Colunas das janelas + barra horizontal superior de apoio com alças (ônibus sem motorista identificado)
    ctx.set_source_rgb(0.16 * dim, 0.20 * dim, 0.27 * dim)
    for wx_p in (80, 520, 960):
        ctx.rectangle(wx_p, 395, 38, 560)
    ctx.fill()
    ctx.set_source_rgb(0.76 * dim, 0.64 * dim, 0.22 * dim)
    ctx.rectangle(-80, 445, W + 160, 10)
    ctx.rectangle(430, 445, 10, floor_y - 445)
    ctx.rectangle(850, 445, 10, floor_y - 445)
    ctx.fill()

    # 3 filas de assentos voltadas para frente (+X = direita): trás x=185, meio x=495, frente x=805
    for bx_s in (185, 495, 805):
        ctx.set_source_rgb(0.18 * dim, 0.27 * dim, 0.42 * dim)
        _rounded_rect(ctx, bx_s, floor_y - 290, 58, 250, 18)
        _rounded_rect(ctx, bx_s + 18, floor_y - 135, 148, 60, 16)
        ctx.fill()
        ctx.set_source_rgb(0.12, 0.14, 0.18)
        ctx.rectangle(bx_s + 42, floor_y - 75, 16, 75)
        ctx.fill()

    ctx.set_source_rgb(0.08, 0.09, 0.12)
    ctx.rectangle(-100, floor_y, W + 200, H - floor_y + 100)
    ctx.fill()

    beat = d.action_beat
    if beat == "bus_stalker_behind":
        # Protagonista no banco do meio (570) e cara atrás (260) cantando e olhando
        _draw_char(
            ctx,
            cast.antagonist,
            x=260,
            foot_y=floor_y + 24,
            scale=1.00,
            facing=1,
            pose="sit_bench",
            emotion="creepy_smile",
            t=t * 0.8,
            look_offset=3.0,
        )
        if d.prop_main == "music_notes":
            # Notas musicais flutuando atrás do assento (cara cantando!)
            for ni, (nx_o, ny_o, ph_o) in enumerate(((295, -355, 0.0), (345, -395, 1.4), (390, -345, 2.7))):
                ny_f = floor_y + ny_o + math.sin(t * 3.5 + ph_o) * 10.0
                ctx.set_source_rgba(0.62, 0.86, 1.0, 0.86)
                ctx.arc(nx_o, ny_f, 7.5, 0, math.tau)
                ctx.fill()
                ctx.set_line_width(3.5)
                ctx.move_to(nx_o + 5.5, ny_f)
                ctx.line_to(nx_o + 5.5, ny_f - 28)
                ctx.line_to(nx_o + 18, ny_f - 22)
                ctx.stroke()
        _draw_char(
            ctx,
            cast.protagonist,
            x=570,
            foot_y=floor_y + 24,
            scale=1.02,
            facing=1,
            pose="sit_bench",
            emotion="uneasy",
            t=t,
            look_offset=-2.0,
        )
    elif beat == "bus_stalker_moves_next":
        # Cara sai do banco de trás (260) e senta bem ao lado dela (505) encarando!
        if prog < 0.42:
            wp = prog / 0.42
            _draw_char(
                ctx,
                cast.antagonist,
                x=260 + 245 * wp,
                foot_y=floor_y + 32,
                scale=1.00,
                facing=1,
                pose="walk",
                emotion="creepy_smile",
                t=t,
                look_offset=3.0,
            )
        else:
            _draw_char(
                ctx,
                cast.antagonist,
                x=505,
                foot_y=floor_y + 24,
                scale=1.00,
                facing=1,
                pose="sit_bench",
                emotion="creepy_smile",
                t=t * 0.5,
                look_offset=3.5,
            )
        _draw_char(
            ctx,
            cast.protagonist,
            x=615,
            foot_y=floor_y + 24,
            scale=1.02,
            facing=1 if prog < 0.45 else -1,
            pose="sit_bench",
            emotion="uneasy" if prog < 0.45 else "angry",
            t=t,
            look_offset=-3.0 if prog >= 0.45 else 0.0,
        )
    elif beat == "bus_stalker_harasses_other":
        # Protagonista atrás observando (535); outra garota no banco da frente (885); cara inclinado nela (765)
        other_girl = cast.bystander_female or CharacterLook(
            coat_rgb=(0.56, 0.34, 0.58),
            pants_rgb=(0.14, 0.16, 0.22),
            hair_rgb=(0.24, 0.15, 0.10),
            skin_rgb=(0.90, 0.74, 0.62),
            hair_style="bob",
            outfit_style="sweater",
            is_female=True,
        )
        _draw_char(
            ctx,
            cast.protagonist,
            x=535,
            foot_y=floor_y + 24,
            scale=1.00,
            facing=1,
            pose="sit_bench",
            emotion="tense",
            t=t,
            look_offset=2.0,
        )
        _draw_char(
            ctx,
            other_girl,
            x=895,
            foot_y=floor_y + 24,
            scale=1.00,
            facing=1,
            pose="sit_bench",
            emotion="terrified",
            t=t * 0.7,
            look_offset=-3.0,
        )
        _draw_char(
            ctx,
            cast.antagonist,
            x=770,
            foot_y=floor_y + 24,
            scale=1.00,
            facing=1,
            pose="talk_gesture" if prog > 0.25 else "walk",
            emotion="creepy_smile",
            t=t,
            look_offset=3.0,
        )
    else:
        _draw_char(
            ctx,
            cast.protagonist,
            x=595,
            foot_y=floor_y + 24,
            scale=1.02,
            facing=1,
            pose="sit_bench",
            emotion="uneasy" if d.is_horror else "calm",
            t=t,
            prop=d.prop_main,
        )
        if d.is_horror and cast.has_visible_threat:
            _draw_char(
                ctx,
                cast.antagonist,
                x=260,
                foot_y=floor_y + 24,
                scale=0.98,
                facing=1,
                pose="sit_bench",
                emotion="shadow_eyes" if cast.antagonist.hair_style == "silhouette" else "creepy_smile",
                t=t * 0.4,
                look_offset=3.0,
            )


def _draw_env_woods_or_basement(ctx: cairo.Context, cam_x: float, floor_y: float, t: float, prog: float, d: SceneDirective, dim: float) -> None:
    sky = cairo.LinearGradient(0, 0, 0, floor_y)
    sky.add_color_stop_rgb(0.0, 0.03, 0.06, 0.10)
    sky.add_color_stop_rgb(1.0, 0.08, 0.15, 0.18)
    ctx.set_source(sky)
    ctx.rectangle(-120, -80, W + 240, floor_y + 80)
    ctx.fill()

    # Lua cheia com halo místico entre as copas das árvores
    mx_l = 760 - cam_x * 0.15
    halo = cairo.RadialGradient(mx_l, 330, 20, mx_l, 330, 240)
    halo.add_color_stop_rgba(0.0, 0.78, 0.90, 1.0, 0.28)
    halo.add_color_stop_rgba(1.0, 0.78, 0.90, 1.0, 0.0)
    ctx.set_source(halo)
    ctx.arc(mx_l, 330, 240, 0, math.tau)
    ctx.fill()
    ctx.set_source_rgba(0.90, 0.95, 0.98, 0.86)
    ctx.arc(mx_l, 330, 54, 0, math.tau)
    ctx.fill()

    # Pinheiros e árvores retorcidas orgânicas em 3 planos de profundidade + galhos e arbustos!
    ctx.set_line_cap(cairo.LINE_CAP_ROUND)
    for layer_idx, (par, col_v, w_tr) in enumerate(((0.25, 0.13, 30), (0.48, 0.09, 44), (0.70, 0.05, 58))):
        ctx.set_source_rgb(col_v * 0.72, col_v, col_v * 1.05)
        for ti in range(5):
            tx = -70 + ti * 265 + layer_idx * 75 - cam_x * par
            # Copa densa de pinheiro/floresta no topo
            for cy_f, r_f in ((220, 115), (340, 135), (470, 110)):
                ctx.arc(tx, cy_f + (ti % 2) * 35, r_f, 0, math.tau)
            ctx.fill()
            # Tronco curvo + galhos laterais
            ctx.set_line_width(w_tr)
            ctx.move_to(tx, floor_y)
            ctx.curve_to(tx - 16, floor_y - 350, tx + 18, floor_y - 700, tx - 6, 320)
            ctx.stroke()
            ctx.set_line_width(w_tr * 0.42)
            ctx.move_to(tx - 4, 680 + (ti % 2) * 60)
            ctx.line_to(tx - 95, 560 + (ti % 2) * 40)
            ctx.move_to(tx + 4, 620)
            ctx.line_to(tx + 105, 505)
            ctx.stroke()

    # Cerca de madeira rústica ao longo da trilha
    ctx.set_source_rgb(0.11, 0.09, 0.08)
    for fx_p in range(-100, W + 200, 135):
        px_f = fx_p - (cam_x * 0.58) % 135
        ctx.rectangle(px_f, floor_y - 105, 12, 105)
    ctx.rectangle(-120, floor_y - 80, W + 240, 7)
    ctx.rectangle(-120, floor_y - 42, W + 240, 7)
    ctx.fill()

    # Solo de trilha + arbustos baixos + neblina rasteira volumétrica
    ctx.set_source_rgb(0.06, 0.08, 0.08)
    ctx.rectangle(-120, floor_y, W + 240, H - floor_y + 120)
    ctx.fill()

    mist = cairo.LinearGradient(0, floor_y - 230, 0, floor_y + 130)
    mist.add_color_stop_rgba(0.0, 0.52, 0.72, 0.78, 0.0)
    mist.add_color_stop_rgba(1.0, 0.52, 0.72, 0.78, 0.30)
    ctx.set_source(mist)
    ctx.rectangle(-120, floor_y - 230, W + 240, 360)
    ctx.fill()


def _draw_env_recreation_park(ctx: cairo.Context, cam_x: float, floor_y: float, t: float, dim: float = 1.0) -> None:
    """Ginásio / Parque de Trampolins indoor com iluminação néon ciano/roxa, redes de proteção e camas elásticas!"""
    bg = cairo.LinearGradient(0, 0, 0, floor_y)
    bg.add_color_stop_rgb(0.0, 0.08 * dim, 0.06 * dim, 0.16 * dim)
    bg.add_color_stop_rgb(1.0, 0.14 * dim, 0.10 * dim, 0.26 * dim)
    ctx.set_source(bg)
    ctx.rectangle(-120, -80, W + 240, floor_y + 80)
    ctx.fill()

    # Treliças metálicas de teto + tubos LED néon magenta e ciano
    ctx.set_source_rgb(0.18 * dim, 0.16 * dim, 0.28 * dim)
    ctx.rectangle(-120, 220, W + 240, 22)
    ctx.fill()
    for ni, nx_b in enumerate((210, 560, 910)):
        nx = nx_b - cam_x * 0.42
        ncol = (0.95, 0.24, 0.68) if ni % 2 == 0 else (0.18, 0.84, 0.98)
        glow = cairo.RadialGradient(nx, 290, 15, nx, 420, 320)
        glow.add_color_stop_rgba(0.0, ncol[0], ncol[1], ncol[2], 0.26)
        glow.add_color_stop_rgba(1.0, ncol[0], ncol[1], ncol[2], 0.0)
        ctx.set_source(glow)
        ctx.arc(nx, 360, 320, 0, math.tau)
        ctx.fill()
        ctx.set_source_rgb(*ncol)
        _rounded_rect(ctx, nx - 110, 255, 220, 12, 6)
        ctx.fill()

    # Parede acolchoada geométrica + grade/rede de segurança ao fundo
    pad_top = floor_y - 460
    ctx.set_source_rgba(0.22, 0.28, 0.48, 0.55)
    ctx.set_line_width(2.5)
    for gx in range(-60, W + 120, 58):
        px_g = gx - (cam_x * 0.52) % 58
        ctx.move_to(px_g, pad_top)
        ctx.line_to(px_g, floor_y - 120)
    ctx.stroke()

    for pi in range(5):
        px_pad = -40 + pi * 245 - cam_x * 0.55
        pcol = (0.20, 0.52, 0.86) if pi % 2 == 0 else (0.86, 0.30, 0.52)
        ctx.set_source_rgb(*(c * 0.78 for c in pcol))
        _rounded_rect(ctx, px_pad, floor_y - 250, 225, 145, 16)
        ctx.fill()

    # Piso de camas elásticas (lonas pretas esticadas + bordas acolchoadas vibrantes!)
    ctx.set_source_rgb(0.10, 0.11, 0.16)
    ctx.rectangle(-120, floor_y - 105, W + 240, H - floor_y + 225)
    ctx.fill()
    for m_i in range(3):
        mx_t = 70 + m_i * 340 - cam_x * 0.68
        # Borda de espuma neon
        ctx.set_source_rgb(0.95, 0.42, 0.16)
        _rounded_rect(ctx, mx_t - 18, floor_y - 46, 316, 68, 18)
        ctx.fill()
        # Lona elástica central
        ctx.set_source_rgb(0.06, 0.07, 0.10)
        _rounded_rect(ctx, mx_t + 8, floor_y - 34, 264, 44, 12)
        ctx.fill()


# ==============================================================================
# 4B. NOVOS CENÁRIOS DE TERROR (PORÃO, FACHADA DA CASA) + PROPS NARRATIVOS
# ==============================================================================

def _draw_sedan(
    ctx: cairo.Context,
    x: float,
    ground_y: float,
    scale: float = 1.0,
    facing: int = 1,
    dim: float = 1.0,
    headlights: bool = True,
    has_driver: bool = False,
) -> None:
    """Carro sedã em escala humana real (~396px alt x 920px comp vs adulto 489px, pneus touching y=0)."""
    ctx.save()
    ctx.translate(x, ground_y)
    ctx.scale(scale * facing, scale)
    if headlights:
        cone = cairo.LinearGradient(448, -180, 1120, -140)
        cone.add_color_stop_rgba(0.0, 1.0, 0.94, 0.72, 0.44)
        cone.add_color_stop_rgba(0.55, 1.0, 0.94, 0.72, 0.18)
        cone.add_color_stop_rgba(1.0, 1.0, 0.94, 0.72, 0.0)
        ctx.set_source(cone)
        ctx.move_to(452, -202)
        ctx.line_to(1140, -350)
        ctx.line_to(1140, 55)
        ctx.line_to(452, -160)
        ctx.close_path()
        ctx.fill()
    ctx.save()
    ctx.scale(1.0, 0.14)
    ctx.set_source_rgba(0, 0, 0, 0.46)
    ctx.arc(0, 0, 465, 0, math.tau)
    ctx.fill()
    ctx.restore()

    b_grad = cairo.LinearGradient(0, -396, 0, -76)
    b_grad.add_color_stop_rgb(0.0, 0.24 * dim, 0.27 * dim, 0.36 * dim)
    b_grad.add_color_stop_rgb(0.55, 0.19 * dim, 0.22 * dim, 0.30 * dim)
    b_grad.add_color_stop_rgb(1.0, 0.12 * dim, 0.14 * dim, 0.20 * dim)
    ctx.set_source(b_grad)
    ctx.new_path()
    ctx.move_to(-454, -84)
    ctx.line_to(-455, -236)
    ctx.line_to(-355, -392)
    ctx.line_to(105, -396)
    ctx.line_to(235, -242)
    ctx.line_to(448, -222)
    ctx.line_to(458, -92)
    ctx.line_to(436, -74)
    ctx.line_to(-438, -74)
    ctx.close_path()
    ctx.fill()

    # Janelas laterais com coluna B
    ctx.set_source_rgb(0.08, 0.12, 0.19)
    ctx.move_to(-332, -248)
    ctx.line_to(-272, -372)
    ctx.line_to(-52, -372)
    ctx.line_to(-52, -248)
    ctx.close_path()
    ctx.fill()
    ctx.move_to(-28, -248)
    ctx.line_to(-28, -372)
    ctx.line_to(96, -372)
    ctx.line_to(206, -248)
    ctx.close_path()
    ctx.fill()

    if has_driver:
        ctx.set_source_rgb(0.68 * dim, 0.56 * dim, 0.48 * dim)
        ctx.arc(46, -322, 24, 0, math.tau)
        ctx.fill()
        ctx.set_source_rgb(0.16 * dim, 0.14 * dim, 0.16 * dim)
        ctx.arc(42, -330, 25, math.pi, math.tau)
        ctx.fill()
        ctx.set_source_rgb(0.20 * dim, 0.22 * dim, 0.28 * dim)
        _rounded_rect(ctx, 14, -296, 64, 48, 12)
        ctx.fill()

    # Vinco das portas, maçanetas e retrovisor lateral
    ctx.set_source_rgba(0, 0, 0, 0.28)
    ctx.set_line_width(3.0)
    ctx.move_to(-40, -248)
    ctx.line_to(-40, -86)
    ctx.move_to(210, -244)
    ctx.line_to(205, -86)
    ctx.stroke()
    ctx.set_source_rgb(0.42 * dim, 0.46 * dim, 0.54 * dim)
    _rounded_rect(ctx, -12, -214, 34, 10, 4)
    _rounded_rect(ctx, -205, -214, 34, 10, 4)
    _rounded_rect(ctx, 178, -252, 28, 18, 6)
    ctx.fill()

    # Arcos de roda e pneus reais (diâmetro = 152px)
    for wx in (-282.0, 290.0):
        ctx.set_source_rgb(0.03, 0.04, 0.06)
        ctx.arc(wx, -76, 86, math.pi, math.tau)
        ctx.fill()
        ctx.set_source_rgb(0.06, 0.07, 0.09)
        ctx.arc(wx, -76, 76, 0, math.tau)
        ctx.fill()
        ctx.set_source_rgb(0.58, 0.62, 0.68)
        ctx.arc(wx, -76, 42, 0, math.tau)
        ctx.fill()
        ctx.set_source_rgb(0.24, 0.27, 0.34)
        ctx.arc(wx, -76, 13, 0, math.tau)
        ctx.fill()

    ctx.set_source_rgb(1.0, 0.94, 0.72) if headlights else ctx.set_source_rgb(0.55, 0.55, 0.52)
    _rounded_rect(ctx, 434, -198, 24, 32, 8)
    ctx.fill()
    ctx.set_source_rgb(0.86, 0.12, 0.14)
    _rounded_rect(ctx, -458, -198, 18, 30, 6)
    ctx.fill()
    ctx.restore()


def _draw_env_car_driving_night(
    ctx: cairo.Context, cam_x: float, floor_y: float, t: float, prog: float, d: SceneDirective, cast: "StoryCast", dim: float
) -> None:
    """Cena dirigindo carro próprio à noite ou confronto janela-a-janela com carro perseguidor."""
    if d.action_beat == "car_window_confrontation":
        sky = cairo.LinearGradient(0, 0, 0, floor_y)
        sky.add_color_stop_rgb(0.0, 0.03, 0.04, 0.09)
        sky.add_color_stop_rgb(1.0, 0.09, 0.13, 0.22)
        ctx.set_source(sky)
        ctx.rectangle(-120, -80, W + 240, floor_y + 80)
        ctx.fill()
        for ti in range(5):
            tx = -40 + ti * 260 - cam_x * 0.25
            ctx.set_source_rgb(0.05, 0.08, 0.12)
            ctx.move_to(tx, floor_y)
            ctx.line_to(tx + 95, floor_y - 420)
            ctx.line_to(tx + 190, floor_y)
            ctx.close_path()
            ctx.fill()
        ctx.set_source_rgb(0.07, 0.08, 0.11)
        ctx.rectangle(-120, floor_y, W + 240, H - floor_y + 120)
        ctx.fill()
        ctx.set_source_rgba(0.80, 0.76, 0.42, 0.30)
        for rx_d in range(-80, W + 160, 180):
            ctx.rectangle(rx_d - cam_x * 0.6, floor_y + 165, 90, 10)
        ctx.fill()
        # Carro do perseguidor fazendo meia-volta / encostado à esquerda + carro do protagonista à direita
        _draw_sedan(ctx, 290 - cam_x * 0.50, floor_y + 150, scale=0.84, facing=1, dim=dim, headlights=True, has_driver=True)
        _draw_sedan(ctx, 845 - cam_x * 0.60, floor_y + 150, scale=0.84, facing=1, dim=dim, headlights=True, has_driver=True)
        # Ondas de fala saindo da janela do carro perseguidor
        pulse = (t * 2.2) % 1.0
        ctx.set_source_rgba(0.95, 0.45, 0.45, (1.0 - pulse) * 0.60)
        ctx.set_line_width(3.5)
        for r_off in (0.0, 22.0):
            ctx.arc(365 - cam_x * 0.50, floor_y - 110, 24 + pulse * 55 + r_off, -0.45 * math.pi, 0.45 * math.pi)
            ctx.stroke()
        if d.prop_main == "phone":
            px = 865 - cam_x * 0.60
            py = floor_y - 125
            ctx.set_source_rgb(0.28, 0.88, 1.0)
            _rounded_rect(ctx, px, py, 14, 24, 3)
            ctx.fill()
        return

    # Corte interno do carro em movimento na estrada noturna
    sky = cairo.LinearGradient(0, 0, 0, floor_y)
    sky.add_color_stop_rgb(0.0, 0.02, 0.04, 0.09)
    sky.add_color_stop_rgb(1.0, 0.08, 0.12, 0.22)
    ctx.set_source(sky)
    ctx.rectangle(-120, -80, W + 240, H + 160)
    ctx.fill()

    scroll = (t * 480.0) % 300.0
    for ti in range(-1, 6):
        tx = ti * 300.0 - scroll
        ctx.set_source_rgb(0.04, 0.07, 0.11)
        ctx.move_to(tx, 960)
        ctx.line_to(tx + 70, 520)
        ctx.line_to(tx + 140, 960)
        ctx.close_path()
        ctx.fill()
        if ti % 2 == 0:
            ctx.set_source_rgba(1.0, 0.84, 0.46, 0.36)
            ctx.arc(tx + 190, 585, 13, 0, math.tau)
            ctx.fill()

    # Teto e assoalho da cabine de carro sedã (janelas mais baixas e painel dianteiro à direita)
    ctx.set_source_rgb(0.10 * dim, 0.12 * dim, 0.18 * dim)
    ctx.rectangle(-100, 0, W + 200, 455)
    ctx.rectangle(-100, 960, W + 200, H - 960 + 100)
    ctx.fill()
    ctx.set_source_rgb(0.14 * dim, 0.17 * dim, 0.24 * dim)
    for px_c in (60, 485, 985):
        ctx.rectangle(px_c, 435, 34, 540)
    ctx.fill()

    # Faróis do carro perseguidor pela janela traseira quando seguido
    if d.action_beat == "car_followed_night":
        hl_glow = cairo.RadialGradient(210, 825, 10, 210, 825, 190)
        hl_glow.add_color_stop_rgba(0.0, 1.0, 0.94, 0.72, 0.65)
        hl_glow.add_color_stop_rgba(1.0, 1.0, 0.94, 0.72, 0.0)
        ctx.set_source(hl_glow)
        ctx.arc(210, 825, 190, 0, math.tau)
        ctx.fill()
        ctx.set_source_rgb(1.0, 0.96, 0.82)
        ctx.arc(178, 825, 12, 0, math.tau)
        ctx.arc(242, 825, 12, 0, math.tau)
        ctx.fill()

    # Bancos do carro (traseiro x=215, motorista x=615)
    for bx_s in (215, 615):
        ctx.set_source_rgb(0.18 * dim, 0.21 * dim, 0.28 * dim)
        _rounded_rect(ctx, bx_s, floor_y - 310, 62, 270, 20)
        _rounded_rect(ctx, bx_s + 22, floor_y - 135, 160, 62, 18)
        ctx.fill()
        ctx.set_source_rgb(0.11, 0.12, 0.16)
        ctx.rectangle(bx_s + 46, floor_y - 75, 18, 75)
        ctx.fill()

    # Caixas de pizza térmicas no banco traseiro se for entrega de pizza
    if cast.is_delivery:
        for pi in range(3):
            ctx.set_source_rgb(0.76 * dim, 0.58 * dim, 0.36 * dim)
            _rounded_rect(ctx, 256, floor_y - 156 - pi * 20, 105, 18, 4)
            ctx.fill()
            ctx.set_source_rgb(0.84, 0.22, 0.20)
            _rounded_rect(ctx, 290, floor_y - 156 - pi * 20, 34, 6, 2)
            ctx.fill()

    # Assoalho + painel + coluna e aro nítido de volante + retrovisor
    ctx.set_source_rgb(0.07, 0.08, 0.11)
    ctx.rectangle(-100, floor_y, W + 200, H - floor_y + 100)
    ctx.fill()
    ctx.set_source_rgb(0.14 * dim, 0.16 * dim, 0.21 * dim)
    _rounded_rect(ctx, 845, floor_y - 255, 175, 255, 18)
    ctx.fill()
    ctx.set_source_rgba(0.28, 0.85, 0.96, 0.80)
    ctx.select_font_face("Segoe UI", cairo.FONT_SLANT_NORMAL, cairo.FONT_WEIGHT_BOLD)
    ctx.set_font_size(20)
    ctx.move_to(885, floor_y - 210)
    ctx.show_text(d.clock_text)
    # Coluna de direção e volante claro na altura das mãos do motorista
    ctx.set_source_rgb(0.12, 0.13, 0.17)
    ctx.set_line_width(12)
    ctx.move_to(855, floor_y - 222)
    ctx.line_to(795, floor_y - 268)
    ctx.stroke()
    ctx.set_source_rgb(0.28, 0.31, 0.38)
    ctx.set_line_width(10)
    ctx.move_to(776, floor_y - 294)
    ctx.line_to(814, floor_y - 242)
    ctx.stroke()

    # Espelho retrovisor interno (mostra dois faróis atrás quando seguido!)
    ctx.set_source_rgb(0.11, 0.13, 0.17)
    ctx.rectangle(875, 455, 8, 30)
    _rounded_rect(ctx, 825, 482, 108, 36, 6)
    ctx.fill()
    ctx.set_source_rgb(0.18, 0.24, 0.34)
    _rounded_rect(ctx, 831, 488, 96, 24, 4)
    ctx.fill()
    if d.action_beat == "car_followed_night":
        ctx.set_source_rgba(1.0, 0.95, 0.72, 0.94)
        ctx.arc(864, 500, 4.5, 0, math.tau)
        ctx.arc(894, 500, 4.5, 0, math.tau)
        ctx.fill()

    _draw_char(
        ctx,
        cast.protagonist,
        x=695,
        foot_y=floor_y + 24,
        scale=1.02,
        facing=1,
        pose="hold_phone" if d.prop_main == "phone" else "sit_bench",
        emotion="uneasy" if d.action_beat == "car_night_drive" else "terrified",
        t=t,
        look_offset=-3.0 if d.action_beat == "car_followed_night" else 0.0,
        prop=d.prop_main,
    )


def _draw_env_gas_station_night(
    ctx: cairo.Context, cam_x: float, floor_y: float, t: float, prog: float, d: SceneDirective, cast: "StoryCast", dim: float
) -> None:
    """Posto de gasolina 24h com marquise iluminada, bombas, loja com geladeiras e carro em escala real."""
    is_dawn = "dawn" in d.extras
    sky = cairo.LinearGradient(0, 0, 0, floor_y)
    if is_dawn:
        sky.add_color_stop_rgb(0.0, 0.18, 0.25, 0.36)
        sky.add_color_stop_rgb(1.0, 0.42, 0.48, 0.56)
    else:
        sky.add_color_stop_rgb(0.0, 0.03, 0.05, 0.10)
        sky.add_color_stop_rgb(1.0, 0.09, 0.13, 0.22)
    ctx.set_source(sky)
    ctx.rectangle(-120, -80, W + 240, floor_y + 80)
    ctx.fill()

    # Loja de conveniência iluminada à direita (x=540..1040) com geladeiras no fundo!
    sx = 540 - cam_x * 0.55
    ctx.set_source_rgb(0.18 * dim, 0.22 * dim, 0.29 * dim)
    _rounded_rect(ctx, sx, floor_y - 540, 500, 540, 10)
    ctx.fill()
    # Vitrine de vidro acesa
    ctx.set_source_rgb(0.84, 0.90, 0.96) if not is_dawn else ctx.set_source_rgb(0.72, 0.80, 0.88)
    _rounded_rect(ctx, sx + 28, floor_y - 440, 444, 320, 8)
    ctx.fill()
    # Geladeiras de bebidas visíveis lá dentro
    for fi in range(3):
        fx_g = sx + 55 + fi * 95
        ctx.set_source_rgb(0.24, 0.36, 0.48)
        _rounded_rect(ctx, fx_g, floor_y - 415, 78, 250, 6)
        ctx.fill()
        ctx.set_source_rgba(0.68, 0.90, 1.0, 0.72)
        _rounded_rect(ctx, fx_g + 8, floor_y - 402, 62, 185, 4)
        ctx.fill()
    # Balcão do caixa à direita
    ctx.set_source_rgb(0.24, 0.20, 0.18)
    _rounded_rect(ctx, sx + 355, floor_y - 250, 105, 128, 6)
    ctx.fill()
    # Letreiro da loja
    ctx.set_source_rgb(0.12, 0.52, 0.38)
    _rounded_rect(ctx, sx + 120, floor_y - 520, 260, 56, 8)
    ctx.fill()
    ctx.set_source_rgb(0.98, 0.98, 0.94)
    ctx.select_font_face("Segoe UI", cairo.FONT_SLANT_NORMAL, cairo.FONT_WEIGHT_BOLD)
    ctx.set_font_size(26)
    ctx.move_to(sx + 162, floor_y - 483)
    ctx.show_text("POSTO 24H")

    # Marquise e bombas de combustível à esquerda (x=60..480)
    cx_p = 50 - cam_x * 0.58
    ctx.set_source_rgb(0.16, 0.24, 0.36)
    _rounded_rect(ctx, cx_p, floor_y - 720, 460, 74, 10)
    ctx.fill()
    ctx.set_source_rgb(0.92, 0.28, 0.24)
    ctx.rectangle(cx_p, floor_y - 662, 460, 14)
    ctx.fill()
    ctx.set_source_rgb(0.26, 0.30, 0.38)
    ctx.rectangle(cx_p + 210, floor_y - 648, 32, 648)
    ctx.fill()
    # Bomba de gasolina
    ctx.set_source_rgb(0.76, 0.20, 0.22)
    _rounded_rect(ctx, cx_p + 130, floor_y - 235, 92, 235, 10)
    ctx.fill()
    ctx.set_source_rgb(0.88, 0.94, 0.98)
    _rounded_rect(ctx, cx_p + 144, floor_y - 210, 64, 52, 5)
    ctx.fill()

    # Piso de concreto + pista asfáltica
    ctx.set_source_rgb(0.18, 0.20, 0.25)
    ctx.rectangle(-120, floor_y, W + 240, 86)
    ctx.fill()
    ctx.set_source_rgb(0.08, 0.10, 0.14)
    ctx.rectangle(-120, floor_y + 86, W + 240, H - floor_y)
    ctx.fill()

    _draw_sedan(
        ctx,
        290 - cam_x * 0.65,
        floor_y + 185,
        scale=0.86,
        facing=1,
        dim=dim,
        headlights=not is_dawn,
    )


def _draw_env_basement_cellar(ctx: cairo.Context, cam_x: float, floor_y: float, t: float, prog: float, d: SceneDirective, dim: float) -> None:
    """Porão de tijolos: escada de madeira com porta no topo (esq.), arco do quarto selado (centro) e fornalha (dir.)."""
    k = 0.6
    wall = cairo.LinearGradient(0, 0, 0, floor_y)
    wall.add_color_stop_rgb(0.0, 0.06 * dim, 0.05 * dim, 0.05 * dim)
    wall.add_color_stop_rgb(1.0, 0.14 * dim, 0.10 * dim, 0.09 * dim)
    ctx.set_source(wall)
    ctx.rectangle(-120, -80, W + 240, floor_y + 80)
    ctx.fill()

    # Alvenaria de tijolos aparentes com paralaxe
    bh, bw = 38.0, 92.0
    for row, by in enumerate(range(180, int(floor_y), int(bh))):
        off = (row % 2) * bw * 0.5 - (cam_x * 0.55) % bw
        for bxp in np.arange(off - bw, W + bw, bw):
            shade = 0.82 + 0.18 * (((row * 7 + int(bxp)) // 13) % 3) / 2.0
            ctx.set_source_rgb(0.30 * dim * shade, 0.16 * dim * shade, 0.12 * dim * shade)
            _rounded_rect(ctx, float(bxp) + 3, by + 3, bw - 6, bh - 6, 3)
            ctx.fill()

    # Canos e vigas no teto
    ctx.set_source_rgb(0.16 * dim, 0.12 * dim, 0.10 * dim)
    ctx.rectangle(-120, 120, W + 240, 46)
    ctx.fill()
    ctx.set_source_rgb(0.30 * dim, 0.30 * dim, 0.32 * dim)
    ctx.rectangle(-120, 190, W + 240, 14)
    ctx.fill()

    # Arco do quarto de tijolos nos fundos (antes "selado") — vão escuro ao centro
    ax = 520 - cam_x * k
    aw, ah = 300.0, 480.0
    ctx.set_source_rgb(0.20 * dim, 0.11 * dim, 0.08 * dim)
    ctx.move_to(ax - 26, floor_y)
    ctx.line_to(ax - 26, floor_y - ah + aw * 0.5)
    ctx.arc(ax + aw * 0.5, floor_y - ah + aw * 0.5, aw * 0.5 + 26, math.pi, math.tau)
    ctx.line_to(ax + aw + 26, floor_y)
    ctx.close_path()
    ctx.fill()
    ctx.set_source_rgb(0.02, 0.02, 0.03)
    ctx.move_to(ax, floor_y)
    ctx.line_to(ax, floor_y - ah + aw * 0.5)
    ctx.arc(ax + aw * 0.5, floor_y - ah + aw * 0.5, aw * 0.5, math.pi, math.tau)
    ctx.line_to(ax + aw, floor_y)
    ctx.close_path()
    ctx.fill()
    # Tijolos soltos/arrancados no chão em frente ao arco
    ctx.set_source_rgb(0.32 * dim, 0.17 * dim, 0.12 * dim)
    for bi, (ox, oy) in enumerate(((-40, 18), (310, 26), (-10, 40), (285, 8))):
        ctx.save()
        ctx.translate(ax + ox, floor_y + oy)
        ctx.rotate(0.3 * (bi - 1.5))
        _rounded_rect(ctx, -26, -10, 52, 20, 3)
        ctx.fill()
        ctx.restore()

    # Fornalha / caldeira antiga de ferro com brilho alaranjado na grade
    fx = 860 - cam_x * k
    ctx.set_source_rgb(0.12 * dim, 0.12 * dim, 0.14 * dim)
    _rounded_rect(ctx, fx, floor_y - 430, 190, 430, 18)
    ctx.fill()
    ctx.rectangle(fx + 78, 160, 34, floor_y - 430 - 160)
    ctx.fill()
    flick = 0.75 + 0.25 * math.sin(t * 11.0) * math.sin(t * 3.7)
    glow = cairo.RadialGradient(fx + 95, floor_y - 150, 10, fx + 95, floor_y - 150, 260)
    glow.add_color_stop_rgba(0.0, 1.0, 0.45, 0.12, 0.42 * flick)
    glow.add_color_stop_rgba(1.0, 1.0, 0.45, 0.12, 0.0)
    ctx.set_source(glow)
    ctx.arc(fx + 95, floor_y - 150, 260, 0, math.tau)
    ctx.fill()
    ctx.set_source_rgb(0.98 * flick, 0.46 * flick, 0.14)
    for gi in range(4):
        _rounded_rect(ctx, fx + 40 + gi * 30, floor_y - 190, 18, 70, 4)
    ctx.fill()

    # Piso de cimento
    ctx.set_source_rgb(0.10 * dim, 0.09 * dim, 0.09 * dim)
    ctx.rectangle(-120, floor_y, W + 240, H - floor_y + 120)
    ctx.fill()

    # Escada de madeira descendo da porta (topo à esquerda) até o piso
    sx = 40 - cam_x * k
    top_y = floor_y - 600
    # Porta no topo da escada (aberta e iluminada só no plano da armadilha)
    ctx.set_source_rgb(0.16 * dim, 0.11 * dim, 0.08 * dim)
    _rounded_rect(ctx, sx - 52, top_y - 312, 174, 314, 6)
    ctx.fill()
    if d.action_beat == "trap_locked":
        lg = cairo.LinearGradient(sx, top_y - 300, sx, top_y)
        lg.add_color_stop_rgb(0.0, 0.85, 0.70, 0.45)
        lg.add_color_stop_rgb(1.0, 0.55, 0.42, 0.26)
        ctx.set_source(lg)
    else:
        ctx.set_source_rgb(0.26 * dim, 0.17 * dim, 0.12 * dim)
    _rounded_rect(ctx, sx - 40, top_y - 300, 150, 300, 4)
    ctx.fill()
    # Patamar
    ctx.set_source_rgb(0.24 * dim, 0.16 * dim, 0.11 * dim)
    ctx.rectangle(sx - 70, top_y, 200, 22)
    ctx.fill()
    # Longarina diagonal + degraus
    ctx.set_line_width(22)
    ctx.set_line_cap(cairo.LINE_CAP_ROUND)
    ctx.move_to(sx + 100, top_y + 14)
    ctx.line_to(sx + 410, floor_y)
    ctx.stroke()
    for i in range(8):
        s = (i + 1) / 8.0
        stx = sx + 100 + 300 * s
        sty = top_y + 600 * s
        ctx.set_source_rgb(0.30 * dim, 0.20 * dim, 0.14 * dim)
        _rounded_rect(ctx, stx - 46, sty - 10, 70, 14, 3)
        ctx.fill()
    # Corrimão
    ctx.set_source_rgb(0.20 * dim, 0.14 * dim, 0.10 * dim)
    ctx.set_line_width(8)
    ctx.move_to(sx + 110, top_y - 170)
    ctx.line_to(sx + 420, floor_y - 170)
    ctx.stroke()

    # Lâmpada nua pendurada balançando (apagada, só um brilho fraco)
    lx = 420 - cam_x * 0.5 + math.sin(t * 1.3) * 10
    ctx.set_source_rgb(0.08, 0.08, 0.08)
    ctx.set_line_width(2.5)
    ctx.move_to(420 - cam_x * 0.5, 166)
    ctx.line_to(lx, 330)
    ctx.stroke()
    ctx.set_source_rgba(0.95, 0.88, 0.62, 0.55)
    ctx.arc(lx, 342, 13, 0, math.tau)
    ctx.fill()

    # Escuridão geral do porão
    ctx.set_source_rgba(0.0, 0.0, 0.02, 0.22)
    ctx.rectangle(0, 0, W, H)
    ctx.fill()


def _draw_env_house_exterior(
    ctx: cairo.Context, cam_x: float, floor_y: float, t: float, prog: float, d: SceneDirective, cast: "StoryCast", dim: float
) -> None:
    """Fachada da casa (noite/manhã, luzes acesas/apagadas, porta abrindo e carro em escala real)."""
    is_dawn = "dawn" in d.extras
    house_dark = "house_dark" in d.extras
    if d.action_beat == "ring_bell_door_opens_reveal":
        house_dark = prog < 0.14
    elif d.action_beat == "approach_ring_bell":
        house_dark = prog < 0.72
    elif d.action_beat == "handover_and_flee_house":
        house_dark = prog >= 0.42

    sky = cairo.LinearGradient(0, 0, 0, floor_y)
    if is_dawn:
        sky.add_color_stop_rgb(0.0, 0.18, 0.24, 0.34)
        sky.add_color_stop_rgb(1.0, 0.38, 0.44, 0.52)
    else:
        sky.add_color_stop_rgb(0.0, 0.03, 0.05, 0.10)
        sky.add_color_stop_rgb(1.0, 0.10, 0.14, 0.24)
    ctx.set_source(sky)
    ctx.rectangle(-120, -80, W + 240, floor_y + 80)
    ctx.fill()
    if not is_dawn:
        ctx.set_source_rgba(0.88, 0.93, 1.0, 0.85)
        ctx.arc(880 - cam_x * 0.12, 260, 46, 0, math.tau)
        ctx.fill()
    ctx.set_source_rgb(0.07, 0.11, 0.12) if is_dawn else ctx.set_source_rgb(0.05, 0.08, 0.10)
    for ti in range(6):
        tx = -60 + ti * 230 - cam_x * 0.25
        ctx.arc(tx, floor_y - 640 + (ti % 2) * 60, 150, 0, math.tau)
    ctx.fill()

    hx = 40 - cam_x * 0.6
    hw = 640.0
    wall_top = floor_y - 720
    ctx.set_source_rgb(0.10 * dim, 0.09 * dim, 0.12 * dim)
    ctx.move_to(hx - 50, wall_top + 10)
    ctx.line_to(hx + hw * 0.5, wall_top - 250)
    ctx.line_to(hx + hw + 50, wall_top + 10)
    ctx.close_path()
    ctx.fill()
    ctx.set_source_rgb(0.22 * dim, 0.24 * dim, 0.32 * dim)
    ctx.rectangle(hx, wall_top, hw, 720)
    ctx.fill()
    ctx.set_source_rgba(0, 0, 0, 0.18)
    ctx.set_line_width(2)
    for ly in range(int(wall_top + 34), int(floor_y), 34):
        ctx.move_to(hx, ly)
        ctx.line_to(hx + hw, ly)
    ctx.stroke()

    # Porta da frente + luz da varanda + abertura dinâmica revelando quem está dentro
    dxp = hx + 110
    lights_on_house = (not is_dawn) and (not house_dark)
    if lights_on_house:
        porch = cairo.RadialGradient(dxp + 100, floor_y - 520, 10, dxp + 100, floor_y - 420, 340)
        porch.add_color_stop_rgba(0.0, 1.0, 0.80, 0.45, 0.40)
        porch.add_color_stop_rgba(1.0, 1.0, 0.80, 0.45, 0.0)
        ctx.set_source(porch)
        ctx.arc(dxp + 100, floor_y - 420, 340, 0, math.tau)
        ctx.fill()
    ctx.set_source_rgb(0.14 * dim, 0.10 * dim, 0.08 * dim)
    _rounded_rect(ctx, dxp - 10, floor_y - 482, 220, 482, 6)
    ctx.fill()

    door_open_ratio = 0.0
    if d.action_beat == "ring_bell_door_opens_reveal":
        if prog >= 0.46:
            door_open_ratio = min(0.68, (prog - 0.46) / 0.18 * 0.68)
    elif d.action_beat == "handover_and_flee_house":
        if prog < 0.44:
            door_open_ratio = 0.68
        else:
            door_open_ratio = max(0.0, 0.68 * (1.0 - (prog - 0.44) / 0.16))
    elif d.door_state == "open_dark":
        door_open_ratio = 0.64
    elif d.door_state == "creaking":
        door_open_ratio = 0.30

    if door_open_ratio > 0.04:
        ctx.set_source_rgb(0.24, 0.20, 0.14) if lights_on_house else ctx.set_source_rgb(0.03, 0.04, 0.06)
        _rounded_rect(ctx, dxp, floor_y - 470, 200, 470, 4)
        ctx.fill()
        if d.action_beat in ("ring_bell_door_opens_reveal", "handover_and_flee_house") and door_open_ratio > 0.25:
            _draw_char(
                ctx,
                cast.antagonist,
                dxp + 104,
                floor_y + 4,
                0.96,
                1,
                "stand_watch",
                _entity_emotion(cast.antagonist),
                t * 0.5,
            )

    leaf_w = max(14.0, 200.0 * (1.0 - door_open_ratio))
    ctx.set_source_rgb(0.34 * dim, 0.20 * dim, 0.14 * dim)
    _rounded_rect(ctx, dxp, floor_y - 470, leaf_w, 470, 4)
    ctx.fill()
    if leaf_w > 45:
        ctx.set_source_rgb(0.86, 0.76, 0.46)
        ctx.arc(dxp + leaf_w - 28, floor_y - 230, 9, 0, math.tau)
        ctx.fill()
    ctx.set_source_rgb(1.0, 0.88, 0.55) if lights_on_house else ctx.set_source_rgb(0.36, 0.38, 0.42)
    ctx.arc(dxp - 34, floor_y - 410, 12, 0, math.tau)
    ctx.fill()

    # Janela da sala (acesa só se house_dark=False)
    wx, wy, ww, wh = hx + 390, floor_y - 600, 220.0, 270.0
    if is_dawn:
        w_rgb = (0.36, 0.46, 0.58)
    elif house_dark:
        w_rgb = (0.05, 0.07, 0.12)
    else:
        w_rgb = (0.95, 0.80, 0.50)
    ctx.set_source_rgb(*w_rgb)
    _rounded_rect(ctx, wx, wy, ww, wh, 6)
    ctx.fill()
    if d.action_beat == "arrival_at_door":
        ctx.save()
        _rounded_rect(ctx, wx, wy, ww, wh, 6)
        ctx.clip()
        _draw_char(ctx, cast.protagonist, wx + ww * 0.45, wy + wh + 160, 0.70, 1, "peek_window", "terrified", t * 0.5)
        ctx.restore()
    ctx.set_source_rgba(0.20, 0.16, 0.12, 0.55)
    for si in range(6):
        ctx.rectangle(wx, wy + 8 + si * 18, ww, 9)
    ctx.fill()
    ctx.set_source_rgb(0.16 * dim, 0.14 * dim, 0.16 * dim)
    ctx.set_line_width(10)
    _rounded_rect(ctx, wx, wy, ww, wh, 6)
    ctx.stroke()
    ctx.rectangle(wx + ww * 0.5 - 4, wy, 8, wh)
    ctx.fill()

    # Gramado + folhas secas no quintal abandonado + calçada + rua
    ctx.set_source_rgb(0.07, 0.12, 0.09)
    ctx.rectangle(-120, floor_y, W + 240, 70)
    ctx.fill()
    if "abandoned_yard" in d.extras:
        for li in range(18):
            lx_f = hx + 18 + (li * 47) % 620
            ly_f = floor_y + 14 + (li * 29) % 52
            ctx.set_source_rgb(0.38, 0.24, 0.12) if li % 2 == 0 else ctx.set_source_rgb(0.46, 0.30, 0.14)
            _rounded_rect(ctx, lx_f, ly_f, 18, 8, 3)
            ctx.fill()
    ctx.set_source_rgb(0.24, 0.24, 0.28)
    ctx.rectangle(-120, floor_y + 70, W + 240, 60)
    ctx.fill()
    ctx.set_source_rgb(0.34, 0.34, 0.38)
    ctx.rectangle(-120, floor_y + 128, W + 240, 10)
    ctx.fill()
    ctx.set_source_rgb(0.06, 0.07, 0.10)
    ctx.rectangle(-120, floor_y + 138, W + 240, H - floor_y)
    ctx.fill()
    ctx.set_source_rgb(0.26, 0.26, 0.30)
    _rounded_rect(ctx, dxp + 40, floor_y, 120, 72, 4)
    ctx.fill()

    # Poste
    lpx = 990 - cam_x * 0.62
    ctx.set_source_rgb(0.22, 0.26, 0.34)
    ctx.rectangle(lpx - 6, floor_y - 700, 12, 830)
    _rounded_rect(ctx, lpx - 90, floor_y - 712, 98, 16, 6)
    ctx.fill()
    if not is_dawn:
        cone = cairo.LinearGradient(lpx - 50, floor_y - 700, lpx - 50, floor_y + 140)
        cone.add_color_stop_rgba(0.0, 1.0, 0.82, 0.48, 0.28)
        cone.add_color_stop_rgba(1.0, 1.0, 0.82, 0.48, 0.0)
        ctx.set_source(cone)
        ctx.move_to(lpx - 50, floor_y - 700)
        ctx.line_to(lpx - 260, floor_y + 140)
        ctx.line_to(lpx + 160, floor_y + 140)
        ctx.close_path()
        ctx.fill()

    # Par de botas sujas de lama e carrapichos na soleira da porta da frente!
    if d.prop_main == "boots" or d.action_beat == "muddy_boots_doorstep":
        bx_b, by_b = dxp + 86, floor_y + 18
        for idx_b, ox_b in enumerate((0.0, 38.0)):
            ctx.set_source_rgb(0.18, 0.14, 0.11)
            _rounded_rect(ctx, bx_b + ox_b, by_b - 48, 22, 34, 5)
            _rounded_rect(ctx, bx_b + ox_b, by_b - 18, 34, 16, 6)
            ctx.fill()
            # Lama espessa na sola e lateral
            ctx.set_source_rgb(0.36, 0.22, 0.12)
            _rounded_rect(ctx, bx_b + ox_b - 2, by_b - 10, 38, 10, 4)
            ctx.fill()
            # Carrapatos/espinhos cinzentos presos nos cadarços
            ctx.set_source_rgb(0.60, 0.62, 0.58)
            ctx.arc(bx_b + ox_b + 14, by_b - 22 + idx_b * 3, 3.8, 0, math.tau)
            ctx.arc(bx_b + ox_b + 22, by_b - 18, 3.2, 0, math.tau)
            ctx.fill()


def _should_draw_house_car(d: SceneDirective, cast: "StoryCast") -> bool:
    return cast.has_car or d.action_beat in (
        "arrival_at_door",
        "approach_abandoned_house",
        "approach_ring_bell",
        "ring_bell_door_opens_reveal",
        "handover_and_flee_house",
    )


def _draw_newsstand(ctx: cairo.Context, x: float, floor_y: float, dim: float = 1.0) -> None:
    """Banca de jornal verde com toldo, revistas penduradas e pilha de jornais no balcão."""
    ctx.set_source_rgb(0.12 * dim, 0.34 * dim, 0.26 * dim)
    _rounded_rect(ctx, x, floor_y - 440, 340, 440, 10)
    ctx.fill()
    for si in range(7):
        ctx.set_source_rgb(*((0.80, 0.80, 0.76) if si % 2 == 0 else (0.14, 0.40, 0.30)))
        ctx.move_to(x - 20 + si * 54, floor_y - 440)
        ctx.line_to(x + 34 + si * 54, floor_y - 440)
        ctx.line_to(x + 38 + si * 54, floor_y - 390)
        ctx.line_to(x - 16 + si * 54, floor_y - 390)
        ctx.close_path()
        ctx.fill()
    ctx.set_source_rgb(0.06, 0.08, 0.08)
    _rounded_rect(ctx, x + 20, floor_y - 370, 300, 200, 6)
    ctx.fill()
    for ri in range(2):
        for ci in range(5):
            col = ((0.85, 0.30, 0.30), (0.30, 0.55, 0.85), (0.92, 0.80, 0.30), (0.75, 0.75, 0.78), (0.40, 0.75, 0.50))[(ri + ci) % 5]
            ctx.set_source_rgb(col[0] * dim, col[1] * dim, col[2] * dim)
            _rounded_rect(ctx, x + 34 + ci * 56, floor_y - 356 + ri * 92, 44, 78, 4)
            ctx.fill()
    ctx.set_source_rgb(0.20 * dim, 0.24 * dim, 0.22 * dim)
    _rounded_rect(ctx, x - 10, floor_y - 160, 360, 26, 6)
    ctx.fill()
    ctx.set_source_rgb(0.90 * dim, 0.88 * dim, 0.82 * dim)
    for pi in range(3):
        _rounded_rect(ctx, x + 40 + pi * 95, floor_y - 182 - pi * 3, 80, 22, 3)
    ctx.fill()
    ctx.set_source_rgb(0.96, 0.96, 0.92)
    ctx.select_font_face("Segoe UI", cairo.FONT_SLANT_NORMAL, cairo.FONT_WEIGHT_BOLD)
    ctx.set_font_size(30)
    ctx.move_to(x + 120, floor_y - 402)
    ctx.show_text("BANCA")


def _draw_upright_piano(ctx: cairo.Context, x: float, floor_y: float, dim: float = 1.0) -> None:
    ctx.set_source_rgb(0.16 * dim, 0.09 * dim, 0.07 * dim)
    _rounded_rect(ctx, x, floor_y - 330, 210, 330, 10)
    ctx.fill()
    ctx.set_source_rgb(0.95, 0.95, 0.92)
    ctx.rectangle(x - 8, floor_y - 186, 226, 24)
    ctx.fill()
    ctx.set_source_rgb(0.05, 0.05, 0.06)
    for ki in range(13):
        if ki % 7 not in (2, 6):
            ctx.rectangle(x + 4 + ki * 16, floor_y - 186, 8, 14)
    ctx.fill()
    ctx.set_source_rgb(0.22 * dim, 0.13 * dim, 0.10 * dim)
    ctx.rectangle(x - 8, floor_y - 162, 226, 18)
    ctx.fill()
    ctx.set_source_rgb(0.92, 0.90, 0.84)
    _rounded_rect(ctx, x + 70, floor_y - 270, 70, 54, 3)
    ctx.fill()


def _draw_moving_boxes(ctx: cairo.Context, x: float, floor_y: float, dim: float = 1.0) -> None:
    for ox, oy, w, h in ((0, 0, 150, 120), (160, 0, 130, 160), (40, -120, 110, 90)):
        ctx.set_source_rgb(0.62 * dim, 0.46 * dim, 0.30 * dim)
        _rounded_rect(ctx, x + ox, floor_y + 40 + oy - h, w, h, 4)
        ctx.fill()
        ctx.set_source_rgba(0.85, 0.80, 0.62, 0.65)
        ctx.rectangle(x + ox + w * 0.5 - 8, floor_y + 40 + oy - h, 16, h)
        ctx.fill()
    ctx.set_source_rgb(0.46 * dim, 0.14 * dim, 0.16 * dim)
    _rounded_rect(ctx, x + 310, floor_y - 110, 110, 150, 14)
    ctx.fill()
    ctx.set_source_rgb(0.16, 0.16, 0.18)
    ctx.set_line_width(6)
    ctx.arc(x + 365, floor_y - 112, 22, math.pi, math.tau)
    ctx.stroke()


def _draw_house_cat(ctx: cairo.Context, x: float, floor_y: float, t: float, dim: float = 1.0) -> None:
    """Desenha um gato doméstico sentado (~75px de altura) com cauda balançando."""
    ctx.save()
    ctx.translate(x, floor_y)
    # Sombra suave
    ctx.save()
    ctx.scale(1.0, 0.25)
    ctx.set_source_rgba(0, 0, 0, 0.35)
    ctx.arc(0, 0, 34, 0, math.tau)
    ctx.fill()
    ctx.restore()

    fur = (0.76 * dim, 0.44 * dim, 0.20 * dim)
    stripe = (0.56 * dim, 0.28 * dim, 0.12 * dim)
    # Cauda curvada balançando
    ctx.set_line_cap(cairo.LINE_CAP_ROUND)
    ctx.set_line_width(8.0)
    ctx.set_source_rgb(*fur)
    sway = math.sin(t * 2.5) * 10.0
    ctx.move_to(14, -12)
    ctx.curve_to(38, -22 + sway, 46, -54 + sway, 32, -68 + sway)
    ctx.stroke()
    # Corpo sentado
    ctx.set_source_rgb(*fur)
    _rounded_rect(ctx, -18, -50, 36, 50, 16)
    ctx.fill()
    # Listras sutis no dorso
    ctx.set_source_rgb(*stripe)
    _rounded_rect(ctx, -15, -36, 16, 5, 2)
    _rounded_rect(ctx, -15, -24, 14, 5, 2)
    ctx.fill()
    # Cabeça + orelhas triangulares
    ctx.set_source_rgb(*fur)
    ctx.arc(0, -60, 16, 0, math.tau)
    ctx.fill()
    for sx in (-1, 1):
        ctx.move_to(sx * 4, -71)
        ctx.line_to(sx * 14, -84)
        ctx.line_to(sx * 15, -66)
        ctx.close_path()
        ctx.fill()
    # Olhos âmbar brilhantes + focinho + bigodes
    ctx.set_source_rgb(0.98, 0.80, 0.24)
    ctx.arc(-6, -62, 2.8, 0, math.tau)
    ctx.arc(6, -62, 2.8, 0, math.tau)
    ctx.fill()
    ctx.set_source_rgb(0.95, 0.65, 0.68)
    ctx.arc(0, -56, 2.0, 0, math.tau)
    ctx.fill()
    ctx.set_source_rgba(0.92, 0.92, 0.96, 0.72)
    ctx.set_line_width(1.2)
    for sx in (-1, 1):
        ctx.move_to(sx * 6, -56)
        ctx.line_to(sx * 22, -58)
        ctx.move_to(sx * 6, -54)
        ctx.line_to(sx * 22, -51)
    ctx.stroke()
    ctx.restore()


def _draw_window_view_car(ctx: cairo.Context, wx: float, wy: float, ww: float, wh: float, t: float) -> None:
    """Vista pela janela: o carro parado lá fora com os faróis acesos + persiana entreaberta."""
    ctx.save()
    _rounded_rect(ctx, wx, wy, ww, wh, 8)
    ctx.clip()
    ctx.set_source_rgba(0.12, 0.13, 0.18, 0.95)
    ctx.rectangle(wx, wy + wh * 0.70, ww, wh * 0.30)
    ctx.fill()
    _draw_sedan(ctx, wx + ww * 0.52, wy + wh - 24, scale=0.22, facing=-1, dim=0.9, headlights=True)
    ctx.restore()
    ctx.set_source_rgba(0.80, 0.78, 0.70, 0.85)
    for si in range(9):
        ctx.rectangle(wx, wy + 6 + si * 20, ww, 9)
    ctx.fill()


def _draw_baby_crib(
    ctx: cairo.Context, x: float, floor_y: float, t: float, dim: float = 1.0, crying: bool = True, has_baby: bool = True
) -> None:
    """Berço do bebê no quarto com grades, mantinha e ondas de choro."""
    ctx.set_source_rgb(0.46 * dim, 0.34 * dim, 0.26 * dim)
    _rounded_rect(ctx, x, floor_y - 165, 185, 14, 5)
    _rounded_rect(ctx, x, floor_y - 76, 185, 22, 6)
    ctx.rectangle(x + 8, floor_y - 165, 14, 165)
    ctx.rectangle(x + 163, floor_y - 165, 14, 165)
    ctx.fill()
    for gi in range(6):
        ctx.rectangle(x + 32 + gi * 22, floor_y - 154, 7, 80)
    ctx.fill()
    if has_baby:
        ctx.set_source_rgb(0.76 * dim, 0.85 * dim, 0.94 * dim)
        _rounded_rect(ctx, x + 34, floor_y - 108, 114, 34, 14)
        ctx.fill()
        ctx.set_source_rgb(0.92 * dim, 0.78 * dim, 0.68 * dim)
        ctx.arc(x + 54, floor_y - 104, 16, 0, math.tau)
        ctx.fill()
        if crying:
            pulse = (t * 2.4) % 1.0
            ctx.set_source_rgba(0.95, 0.68, 0.72, (1.0 - pulse) * 0.65)
            ctx.set_line_width(3.0)
            for ro in (0.0, 20.0):
                ctx.arc(x + 54, floor_y - 140, 18 + pulse * 48 + ro, 1.1 * math.pi, 1.9 * math.pi)
                ctx.stroke()


def _draw_under_bed_monster(
    ctx: cairo.Context, bx: float, floor_y: float, t: float, prog: float, mode: str = "eyes"
) -> None:
    """Olhos brilhantes, garras sombrias e sussurros saindo DEBAIXO da cama."""
    # Olhos pálidos/avermelhados espiando no vão escuro sob a cama (y = floor_y - 22)
    ex = bx + 115.0
    ey = floor_y - 22.0
    alpha_e = 0.75 + 0.25 * math.sin(t * 4.0)
    ctx.set_source_rgba(0.96, 0.26, 0.30, alpha_e) if mode in ("claw", "climax") else ctx.set_source_rgba(0.90, 0.95, 1.0, alpha_e)
    ctx.arc(ex, ey, 5.2, 0, math.tau)
    ctx.arc(ex + 24, ey, 5.2, 0, math.tau)
    ctx.fill()

    if mode in ("claw", "climax"):
        reach = min(1.0, prog * 1.4) if mode == "claw" else 1.0
        cx_arm = bx + 45 - 85 * reach
        ctx.set_source_rgb(0.04, 0.05, 0.08)
        ctx.set_line_cap(cairo.LINE_CAP_ROUND)
        ctx.set_line_width(22)
        ctx.move_to(bx + 100, floor_y - 18)
        ctx.line_to(cx_arm, floor_y - 28 - (65 * reach if mode == "claw" else 22))
        ctx.stroke()
        # Três garras afiadas pálidas
        ctx.set_source_rgba(0.86, 0.88, 0.94, 0.92)
        ctx.set_line_width(3.2)
        top_y = floor_y - 28 - (65 * reach if mode == "claw" else 22)
        for dy_c in (-8, 0, 8):
            ctx.move_to(cx_arm - 2, top_y + dy_c)
            ctx.line_to(cx_arm - 26, top_y + dy_c - (12 if mode == "claw" else 4))
        ctx.stroke()

    if mode == "whisper":
        for wi in range(3):
            ph = (t * 1.6 + wi * 0.33) % 1.0
            ctx.set_source_rgba(0.75, 0.88, 1.0, (1.0 - ph) * 0.55)
            ctx.set_line_width(3.0)
            ctx.arc(bx + 125, floor_y - 34, 24 + ph * 85, 1.12 * math.pi, 1.88 * math.pi)
            ctx.stroke()


def _draw_bed_blanket(ctx: cairo.Context, bx: float, floor_y: float, dim: float) -> None:
    ctx.set_source_rgb(0.22 * dim, 0.36 * dim, 0.56 * dim)
    _rounded_rect(ctx, bx - 6, floor_y - 212, 318, 150, 26)
    ctx.fill()
    ctx.set_source_rgba(1, 1, 1, 0.10)
    _rounded_rect(ctx, bx + 252, floor_y - 212, 60, 150, 20)
    ctx.fill()


# ==============================================================================
# 4C. ATORES: DESENHO UNIFICADO (FEMININO/CRIANÇA/FANTASMA) + PLANOS DE TERROR
# ==============================================================================

def _draw_char(
    ctx: cairo.Context,
    look: CharacterLook | None,
    x: float,
    foot_y: float,
    scale: float,
    facing: int,
    pose: str,
    emotion: str,
    t: float,
    look_offset: float = 0.0,
    prop: str = "",
    alpha: float = 1.0,
    rotate: float = 0.0,
    entity_preset: str = "",
) -> None:
    """Desenha qualquer personagem respeitando gênero, idade (criança = 64%), fantasma translúcido e rotação (deitado)."""
    if look is None:
        return
    s = scale * (0.64 if look.is_child else 1.0)
    preset = str(entity_preset or "").strip().lower()
    preset_alpha = float(ENTITY_APPEARANCE_PRESETS.get(preset, {}).get("alpha", 1.0)) if preset else 1.0
    a = alpha * (0.60 if look.is_ghost else preset_alpha)
    if look.is_ghost and emotion != "asleep":
        emotion = "faceless"
    use_group = a < 0.995 or look.is_ghost
    ctx.save()
    ctx.translate(x, foot_y)
    if rotate:
        ctx.rotate(rotate)
    if use_group:
        ctx.push_group()
    if look.is_ghost:
        glow = cairo.RadialGradient(0, -230 * s, 20, 0, -230 * s, 270 * s)
        glow.add_color_stop_rgba(0.0, 0.70, 0.86, 1.0, 0.38)
        glow.add_color_stop_rgba(1.0, 0.70, 0.86, 1.0, 0.0)
        ctx.set_source(glow)
        ctx.arc(0, -230 * s, 270 * s, 0, math.tau)
        ctx.fill()
    _draw_stylized_rig(
        ctx,
        x=0.0,
        foot_y=0.0,
        scale=s,
        facing=facing,
        coat_rgb=look.coat_rgb,
        pants_rgb=look.pants_rgb,
        hair_rgb=look.hair_rgb,
        skin_rgb=look.skin_rgb,
        hair_style=look.hair_style,
        pose=pose,
        emotion=emotion,
        t=t,
        look_offset=look_offset,
        prop=prop,
        outfit_style=look.outfit_style,
        glasses=look.glasses,
        is_female=look.is_female,
        entity_preset=preset,
    )
    if use_group:
        ctx.pop_group_to_source()
        ctx.paint_with_alpha(max(0.0, min(1.0, a)))
    ctx.restore()


def _draw_kids(
    ctx: cairo.Context, cast: StoryCast, cam_x: float, floor_y: float, t: float, mode: str,
    x0: float = 560.0, x1: float = 960.0, skip: int = 0,
) -> None:
    kids = cast.children[skip:]
    n = len(kids)
    for i, kid in enumerate(kids):
        base = x0 + (x1 - x0) * (i + 0.5) / max(1, n)
        if mode == "play":
            ph = t * 1.6 + i * 1.9
            x = base + math.sin(ph) * 70
            facing = 1 if math.cos(ph) > 0 else -1
            pose, em = "kids_play", "happy"
        elif mode == "pack":
            x, facing, pose, em = base, (1 if i % 2 else -1), "pack_items", ("sad" if i else "uneasy")
        else:  # freeze
            x, facing, pose, em = base, -1, "stand_watch", "uneasy"
        _draw_char(ctx, kid, x - cam_x * 0.78, floor_y + 52 + (i % 2) * 14, 1.0, facing, pose, em, t + i * 0.7)


_HORROR_BEATS = {
    "bed_intruder_reveal", "wake_spouse", "entity_retreat", "lights_on_empty",
    "descend_flashlight", "captive_reveal", "captive_warning", "trap_locked",
    "recline_noise", "kids_piano", "kids_chaos", "family_packing", "window_peek_outside",
    "arrival_at_door", "doorstep_visitors", "muddy_boots_doorstep",
    "street_stalker_following", "street_followed_then_rescued", "safe_home_exhausted",
    "gas_station_night_stop", "gas_station_check",
    "approach_abandoned_house", "approach_ring_bell", "ring_bell_door_opens_reveal", "handover_and_flee_house",
    "child_in_bed_tucked", "under_bed_claw_reach", "under_bed_whisper",
    "crib_scoop_to_bed", "under_bed_ominous_ending",
    "read_document", "phone_message", "spouse_dialogue", "search_look",
}


def _effective_entity_preset(d: SceneDirective, cast: StoryCast) -> str:
    app = str(getattr(d, "entity_appearance", "") or "").strip().lower()
    if app in ("white_glow", "ghost_pale", "silhouette_red_eyes"):
        return app
    if cast.antagonist.is_ghost:
        return "ghost_pale"
    if cast.antagonist.hair_style == "silhouette":
        return "shadow"
    return ""


def _entity_emotion(look: CharacterLook, preset: str = "") -> str:
    if preset in ("white_glow", "ghost_pale", "silhouette_red_eyes"):
        return str(ENTITY_APPEARANCE_PRESETS[preset]["emotion"])
    if look.default_emotion:
        return look.default_emotion
    if look.is_ghost:
        return "faceless"
    return "shadow_eyes" if look.hair_style == "silhouette" else "creepy_smile"


def _render_bed_scene(ctx: cairo.Context, d: SceneDirective, cast: StoryCast, prog: float, t: float, cam_x: float, floor_y: float, dim: float) -> None:
    """Casal na cama (cônjuge deitado/acordando) + figura parada ao pé da cama, fiel ao relato."""
    beat = d.action_beat
    bx = 520 - cam_x * 0.68
    P, S, E = cast.protagonist, cast.spouse, cast.antagonist
    ent_preset = _effective_entity_preset(d, cast)

    spouse_up = beat in ("lights_on_empty", "entity_retreat") or (beat == "wake_spouse" and prog > 0.42)
    if S is not None:
        if spouse_up:
            _draw_char(ctx, S, bx + 395, floor_y - 80, 0.92, -1, "sit_couch",
                       "uneasy" if beat == "lights_on_empty" else "terrified", t * 0.8, look_offset=-3.0)
        else:
            _draw_char(ctx, S, bx + 40, floor_y - 222, 0.80, -1, "stand_watch", "asleep", t * 0.3, rotate=math.pi / 2)

    if beat == "bed_intruder_reveal":
        p_em = "uneasy" if prog < 0.30 else "terrified"
    elif beat == "lights_on_empty":
        p_em = "shocked"
    else:
        p_em = "terrified"
    ent_x = (bx - 90 - 230 * prog) if beat == "entity_retreat" else (bx - 100)
    prot_facing = compute_auto_facing(bx + 285, ent_x, -1, beat, beat != "lights_on_empty")
    _draw_char(ctx, P, bx + 285, floor_y - 82, 0.94, prot_facing, "sit_couch", p_em, t, look_offset=-3.0)
    _draw_bed_blanket(ctx, bx, floor_y, dim)

    if beat == "lights_on_empty":
        return
    if beat == "entity_retreat":
        _draw_char(
            ctx, E, ent_x, floor_y + 30, 1.12, -1, "walk",
            _entity_emotion(E, ent_preset), t * 0.5, alpha=1.0 - 0.65 * prog, entity_preset=ent_preset,
        )
    else:
        a = min(1.0, 0.12 + prog * 2.2) if beat == "bed_intruder_reveal" else 1.0
        _draw_char(
            ctx, E, ent_x, floor_y + 30, 1.12, 1, "stand_watch",
            _entity_emotion(E, ent_preset), t * 0.4, alpha=a, entity_preset=ent_preset,
        )


def _render_horror_beat(
    ctx: cairo.Context, d: SceneDirective, cast: StoryCast, prog: float, t: float,
    cam_x: float, floor_y: float, anchor_x: float, dim: float,
    extras_entity_x: float | None = None,
) -> bool:
    """Encena os planos de terror com TODOS os personagens presentes. Retorna False se o beat não for deste módulo."""
    beat = d.action_beat
    if beat not in _HORROR_BEATS:
        return False
    P = cast.protagonist
    ent_preset = _effective_entity_preset(d, cast)

    if beat in ("bed_intruder_reveal", "wake_spouse", "entity_retreat", "lights_on_empty"):
        if d.env_id == "bedroom_night":
            _render_bed_scene(ctx, d, cast, prog, t, cam_x, floor_y, dim)
            return True
        # Fora do quarto: protagonista reage e a figura aparece/some no ambiente
        prot_x = 330 - cam_x * 0.78
        ent_x = 760 - cam_x * 0.74
        ent_vis = beat != "lights_on_empty"
        prot_fac = compute_auto_facing(prot_x, ent_x, 1, beat, ent_vis)
        _draw_char(ctx, P, prot_x, floor_y + 46, 1.02, prot_fac, "step_back", "terrified", t, prop=d.prop_main)
        if ent_vis:
            a = 1.0 - 0.65 * prog if beat == "entity_retreat" else min(1.0, 0.15 + prog * 2.0)
            _draw_char(
                ctx, cast.antagonist, ent_x, floor_y + 34, 1.08, -1, "stand_watch",
                _entity_emotion(cast.antagonist, ent_preset), t * 0.4, alpha=a, entity_preset=ent_preset,
            )
        if cast.spouse is not None and "spouse" in d.extras:
            _draw_char(ctx, cast.spouse, 520 - cam_x * 0.78, floor_y + 40, 0.98, 1, "step_back", "terrified", t)
        return True

    if beat == "descend_flashlight":
        if d.env_id == "basement_cellar":
            sx = 40 - cam_x * 0.6
            if prog < 0.7:
                s = prog / 0.7
                fx, fy = sx + 100 + 300 * s, floor_y - 600 + 600 * s
            else:
                s2 = (prog - 0.7) / 0.3
                fx, fy = sx + 400 + 110 * s2, floor_y
            _draw_char(ctx, P, fx, fy + 6, 0.96, 1, "walk", "uneasy", t, prop=d.prop_main or "flashlight")
        else:
            px = (280 + 190 * prog) - cam_x * 0.78
            fac = compute_auto_facing(px, extras_entity_x, 1, "investigate_darkness", extras_entity_x is not None)
            _draw_char(
                ctx, P, px, floor_y + 46, 1.0, fac,
                "walk", "uneasy", t,
                look_offset=2.4 * math.sin(t * 1.6),
                prop=d.prop_main or "flashlight",
            )
        return True

    if beat in ("captive_reveal", "captive_warning", "trap_locked"):
        vx = 670 - cam_x * 0.6
        if beat == "captive_reveal":
            reveal = max(0.0, min(1.0, (prog - 0.18) * 2.4))
        else:
            reveal = 1.0
        if reveal > 0:
            spot = cairo.RadialGradient(vx, floor_y - 120, 10, vx, floor_y - 120, 230)
            spot.add_color_stop_rgba(0.0, 1.0, 0.95, 0.75, 0.30 * reveal)
            spot.add_color_stop_rgba(1.0, 1.0, 0.95, 0.75, 0.0)
            ctx.set_source(spot)
            ctx.arc(vx, floor_y - 120, 230, 0, math.tau)
            ctx.fill()
        _draw_char(ctx, cast.victim, vx, floor_y + 8, 0.92, -1, "captive_floor", "terrified", t * 0.6,
                   look_offset=-2.0, alpha=0.20 + 0.80 * reveal)

        if beat == "captive_warning":
            # Ondas de sussurro saindo da boca da vítima
            mx, my = vx - 34, floor_y - 236
            for wi in range(3):
                ph = (t * 1.8 + wi * 0.33) % 1.0
                ctx.set_source_rgba(0.95, 0.92, 0.85, (1.0 - ph) * 0.55)
                ctx.set_line_width(3.0)
                ctx.arc(mx, my, 14 + ph * 60, 0.75 * math.pi, 1.25 * math.pi)
                ctx.stroke()

        if beat == "trap_locked":
            sx = 40 - cam_x * 0.6
            top_y = floor_y - 600
            closing = min(1.0, max(0.0, (prog - 0.32) / 0.26))
            threat = cast.spouse if cast.spouse is not None else cast.antagonist
            if closing < 1.0:
                _draw_char(ctx, threat, sx + 64, top_y + 4, 0.80, 1, "stand_watch",
                           "creepy_smile" if threat is cast.spouse else _entity_emotion(threat), t * 0.4)
            ctx.set_source_rgb(0.26 * dim, 0.17 * dim, 0.12 * dim)
            leaf_w = 150 * closing
            if leaf_w > 1:
                _rounded_rect(ctx, sx - 40, top_y - 300, leaf_w, 300, 4)
                ctx.fill()
            if closing >= 1.0:
                pulse = (t * 2.6) % 1.0
                ctx.set_source_rgba(0.95, 0.30, 0.30, (1.0 - pulse) * 0.65)
                ctx.set_line_width(4.0)
                for r_off in (0.0, 26.0):
                    ctx.arc(sx + 90, top_y - 150, 24 + pulse * 80 + r_off, -0.6 * math.pi, 0.6 * math.pi)
                    ctx.stroke()
            _draw_char(ctx, P, 470 - cam_x * 0.78, floor_y + 46, 1.0, -1, "step_back", "terrified", t, prop="flashlight")
        elif beat == "captive_warning":
            _draw_char(ctx, P, 300 - cam_x * 0.78, floor_y + 46, 1.0, 1, "step_back", "terrified", t, prop="flashlight")
        else:
            walk = min(1.0, prog * 2.0)
            _draw_char(ctx, P, 230 + 110 * walk - cam_x * 0.78, floor_y + 46, 1.0, 1,
                       "walk" if walk < 0.98 else "hold_flashlight",
                       "uneasy" if prog < 0.45 else "terrified",
                       t if walk < 0.98 else t * 0.4, prop="flashlight")
        return True

    if beat == "recline_noise":
        _draw_char(ctx, P, anchor_x + 150, floor_y + 22, 1.0, 1, "recline_headache", "tense", t * 0.6)
        if cast.children:
            _draw_kids(ctx, cast, cam_x, floor_y, t, "play", x0=640, x1=1010)
        return True

    if beat == "kids_piano":
        _draw_char(ctx, P, anchor_x + 110, floor_y + 6, 1.0, 1, "recline_headache", "tense", t * 0.6)
        px = 880 - cam_x * 0.62
        if cast.children:
            ctx.set_source_rgb(0.20 * dim, 0.13 * dim, 0.10 * dim)
            _rounded_rect(ctx, px - 92, floor_y - 74, 76, 16, 5)
            ctx.rectangle(px - 62, floor_y - 58, 14, 58)
            ctx.fill()
            _draw_char(ctx, cast.children[0], px - 54, floor_y - 6, 1.0, 1, "play_piano", "calm", t)
            _draw_kids(ctx, cast, cam_x, floor_y, t, "play", x0=470, x1=760, skip=1)
        return True

    if beat == "kids_chaos":
        stopped = prog > 0.55
        _draw_char(ctx, P, 290 - cam_x * 0.78, floor_y + 46, 1.0, 1,
                   "point_argue" if not stopped else "hands_on_head", "angry" if not stopped else "tense", t)
        if cast.children:
            _draw_kids(ctx, cast, cam_x, floor_y, t, "freeze" if stopped else "play", x0=560, x1=1000)
        return True

    if beat == "family_packing":
        _draw_moving_boxes(ctx, 560 - cam_x * 0.7, floor_y, dim)
        _draw_char(ctx, P, 280 - cam_x * 0.78, floor_y + 46, 1.0, 1, "stand_watch", "uneasy", t * 0.6, look_offset=2.0)
        if cast.children:
            _draw_kids(ctx, cast, cam_x, floor_y, t, "pack", x0=500, x1=1000)
        return True

    if beat == "window_peek_outside":
        if d.env_id == "living_room_couch":
            wx = 735 - cam_x * 0.45
            px = wx - 115
        else:
            wx = 590 - cam_x * 0.45
            px = wx - 115
        if cast.children:
            _draw_char(ctx, cast.children[0], px - 210, floor_y + 50, 1.0, 1, "stand_watch", "uneasy", t)
        _draw_char(ctx, P, px, floor_y + 44, 1.0, 1, "peek_window", "uneasy" if prog < 0.35 else "shocked", t * 0.6)
        return True

    if beat == "arrival_at_door":
        dxc = 250 - cam_x * 0.6
        car_x = 1090 - cam_x * 0.72
        threat = cast.spouse if cast.spouse is not None else cast.antagonist
        walk = min(1.0, prog * 1.15)
        start_x, end_x = car_x - 380, dxc + 150
        fx = start_x + (end_x - start_x) * walk
        _draw_char(ctx, threat, fx, floor_y + 44, 0.98, -1,
                   "walk" if walk < 0.98 else "knock_door",
                   "calm" if threat is cast.spouse else _entity_emotion(threat), t)
        return True

    if beat == "gas_station_night_stop":
        _draw_char(ctx, P, 455 - cam_x * 0.72, floor_y + 42, 0.98, 1, "walk", "uneasy", t, prop="mug")
        _draw_char(ctx, cast.antagonist, 745 - cam_x * 0.65, floor_y + 22, 0.96, -1, "stand_watch", _entity_emotion(cast.antagonist), t * 0.4, look_offset=-3.0)
        return True

    if beat == "gas_station_check":
        _draw_char(ctx, P, 595 - cam_x * 0.68, floor_y + 42, 1.00, 1, "talk_gesture", "tense", t)
        _draw_char(ctx, cast.secondary, 895 - cam_x * 0.62, floor_y + 18, 0.96, -1, "talk_gesture", "uneasy", t * 0.8)
        return True

    if beat == "approach_abandoned_house":
        px = 710 - 280 * min(1.0, prog * 1.15) - cam_x * 0.72
        _draw_char(ctx, P, px, floor_y + 68, 1.00, -1, "walk", "uneasy", t, prop=d.prop_main)
        return True

    if beat == "approach_ring_bell":
        dxp = 150 - cam_x * 0.60
        walk_p = min(1.0, prog * 1.6)
        px = (dxp + 370) - 135 * walk_p
        _draw_char(ctx, P, px, floor_y + 22, 1.00, -1, "walk" if prog < 0.48 else "knock_door", "uneasy", t, prop=d.prop_main)
        return True

    if beat == "ring_bell_door_opens_reveal":
        dxp = 150 - cam_x * 0.60
        if prog < 0.30:
            _draw_char(ctx, P, dxp + 235, floor_y + 22, 1.00, -1, "knock_door", "uneasy", t, prop=d.prop_main)
        else:
            _draw_char(ctx, P, dxp + 265, floor_y + 22, 1.00, -1, "step_back", "terrified", t, prop=d.prop_main)
        return True

    if beat == "handover_and_flee_house":
        dxp = 150 - cam_x * 0.60
        if prog < 0.34:
            _draw_char(ctx, P, dxp + 225, floor_y + 22, 1.00, -1, "step_back", "terrified", t, prop="pizza_box" if prog < 0.18 else "")
        else:
            fp = (prog - 0.34) / 0.66
            _draw_char(ctx, P, dxp + 235 + 425 * fp, floor_y + 72, 1.00, 1, "rush_out", "terrified", t)
        return True

    if beat == "child_in_bed_tucked":
        bx = 520 - cam_x * 0.68
        kid = cast.children[0] if cast.children else P
        _draw_char(ctx, kid, bx + 275, floor_y - 78, 1.05, -1, "sit_couch", "uneasy", t, look_offset=-3.0)
        _draw_bed_blanket(ctx, bx, floor_y, dim)
        _draw_under_bed_monster(ctx, bx, floor_y, t, prog, mode="eyes")
        return True

    if beat == "under_bed_claw_reach":
        bx = 520 - cam_x * 0.68
        kid = cast.children[0] if cast.children else P
        _draw_char(ctx, kid, bx + 285, floor_y - 78, 1.05, -1, "sit_couch", "terrified", t, look_offset=-3.0)
        _draw_bed_blanket(ctx, bx, floor_y, dim)
        _draw_under_bed_monster(ctx, bx, floor_y, t, prog, mode="claw")
        return True

    if beat == "under_bed_whisper":
        bx = 520 - cam_x * 0.68
        kid = cast.children[0] if cast.children else P
        _draw_char(ctx, kid, bx + 275, floor_y - 78, 1.05, -1, "sit_couch", "tense", t * 0.8, look_offset=-3.0)
        _draw_bed_blanket(ctx, bx, floor_y, dim)
        _draw_under_bed_monster(ctx, bx, floor_y, t, prog, mode="whisper")
        return True

    if beat == "crib_scoop_to_bed":
        bx = 520 - cam_x * 0.68
        cx_crib = 310 - cam_x * 0.64
        kid = cast.children[0] if cast.children else P
        if prog < 0.48:
            wp = prog / 0.48
            _draw_char(ctx, kid, cx_crib + 90 + (bx - 125 - (cx_crib + 90)) * wp, floor_y + 38, 1.00, 1, "walk", "uneasy", t, prop="baby_bundle")
            _draw_under_bed_monster(ctx, bx, floor_y, t, prog, mode="eyes")
        else:
            _draw_char(ctx, kid, bx - 125, floor_y + 38, 1.00, 1, "crouch_hide", "tense", t * 0.6, prop="baby_bundle")
            _draw_under_bed_monster(ctx, bx, floor_y, t, (prog - 0.48) / 0.52, mode="climax")
        return True

    if beat == "under_bed_ominous_ending":
        bx = 520 - cam_x * 0.68
        kid = cast.children[0] if cast.children else P
        _draw_char(ctx, kid, bx - 135, floor_y + 40, 1.02, 1, "step_back", "terrified", t * 0.5, look_offset=3.0)
        _draw_under_bed_monster(ctx, bx, floor_y, t, prog, mode="climax")
        return True

    if beat == "doorstep_visitors":
        dxc = 250 - cam_x * 0.6
        _draw_char(ctx, P, dxc, floor_y + 6, 0.98, 1, "step_back", "shocked", t * 0.6)
        visitors = [
            (cast.doctor, "talk_gesture", "tense"),
            (cast.mother, "stand_watch", "uneasy"),
            (cast.sister, "stand_watch", "sad"),
        ]
        vx = dxc + 275
        for look, pose, em in visitors:
            if look is None:
                continue
            _draw_char(ctx, look, vx, floor_y + 82, 0.98, -1, pose, em, t * 0.8)
            vx += 165
        return True

    if beat == "muddy_boots_doorstep":
        dxc = 250 - cam_x * 0.6
        _draw_char(ctx, P, dxc - 25, floor_y + 12, 0.98, 1, "step_back", "shocked", t * 0.5, look_offset=3.0)
        return True

    if beat == "street_stalker_following":
        _draw_char(ctx, cast.antagonist, 160 + 210 * prog - cam_x * 0.74, floor_y + 42, 1.00, 1, "walk", "creepy_smile", t)
        _draw_char(ctx, P, 480 + 220 * prog - cam_x * 0.78, floor_y + 46, 1.02, 1, "walk", "terrified", t, look_offset=-3.0)
        return True

    if beat == "street_followed_then_rescued":
        if prog < 0.52:
            p1 = prog / 0.52
            _draw_char(
                ctx,
                cast.antagonist,
                x=140 + 140 * min(1.0, p1 * 1.5) - cam_x * 0.74,
                foot_y=floor_y + 42,
                scale=1.00,
                facing=1,
                pose="walk" if p1 < 0.68 else "stand_watch",
                emotion="creepy_smile",
                t=t,
            )
            _draw_char(
                ctx,
                P,
                x=420 + 130 * min(1.0, p1 * 1.5) - cam_x * 0.78,
                foot_y=floor_y + 46,
                scale=1.02,
                facing=1 if p1 < 0.65 else -1,
                pose="walk" if p1 < 0.65 else "step_back",
                emotion="terrified",
                t=t,
                look_offset=-3.0 if p1 < 0.65 else 0.0,
            )
        else:
            p2 = (prog - 0.52) / 0.48
            helper = cast.ally_helper or cast.secondary
            _draw_char(
                ctx,
                cast.antagonist,
                x=(280 - 260 * p2) - cam_x * 0.74,
                foot_y=floor_y + 42,
                scale=1.00,
                facing=-1,
                pose="walk",
                emotion="angry",
                t=t,
            )
            _draw_char(
                ctx,
                P,
                x=550 - cam_x * 0.78,
                foot_y=floor_y + 46,
                scale=1.02,
                facing=1,
                pose="talk_gesture",
                emotion="uneasy",
                t=t,
            )
            _draw_char(
                ctx,
                helper,
                x=(930 - 210 * min(1.0, p2 * 1.6)) - cam_x * 0.78,
                foot_y=floor_y + 46,
                scale=1.02,
                facing=-1,
                pose="walk" if p2 < 0.6 else "talk_gesture",
                emotion="tense",
                t=t,
            )
        return True

    if beat == "safe_home_exhausted":
        _draw_char(
            ctx,
            P,
            x=anchor_x + 215,
            foot_y=floor_y + 24,
            scale=1.02,
            facing=1,
            pose="sit_couch",
            emotion="sad",
            t=t * 0.5,
        )
        return True

    if beat == "read_document":
        if d.env_id == "street_night_bus":
            px = 470 - cam_x * 0.78
        else:
            px = 480 - cam_x * 0.78
        _draw_char(ctx, P, px, floor_y + 46, 1.02, 1, "read_paper",
                   "uneasy" if prog < 0.55 else "tense", t * 0.5, prop=d.prop_main or "newspaper")
        return True

    if beat == "phone_message":
        _draw_char(ctx, P, 480 - cam_x * 0.78, floor_y + 46, 1.04, 1, "hold_phone", "uneasy", t, prop="phone")
        return True

    if beat == "spouse_dialogue":
        _draw_char(ctx, P, 345 - cam_x * 0.78, floor_y + 46, 1.02, 1, "talk_gesture", "uneasy", t)
        other = cast.spouse if cast.spouse is not None else cast.secondary
        _draw_char(ctx, other, 735 - cam_x * 0.78, floor_y + 46, 1.02, -1, "arms_crossed", "calm", t * 0.7)
        return True

    if beat == "search_look":
        if prog < 0.48:
            sub_p = prog / 0.48
            px = 290 + 250 * sub_p - cam_x * 0.78
            pose = "hold_flashlight" if d.prop_main == "flashlight" else "walk"
            facing = 1
            em = "uneasy"
        elif prog < 0.78:
            px = 540 - cam_x * 0.78
            pose = "hold_flashlight" if d.prop_main == "flashlight" else "search_look"
            facing = -1 if d.prop_main != "flashlight" else 1
            em = "tense"
        else:
            sub_p = (prog - 0.78) / 0.22
            px = 540 - 70 * sub_p - cam_x * 0.78
            pose = "step_back" if d.prop_main != "flashlight" else "hold_flashlight"
            facing = 1
            em = "uneasy" if d.prop_main == "flashlight" else "tense"
        _draw_char(
            ctx, P, px, floor_y + 46, 1.02,
            compute_auto_facing(px, extras_entity_x, facing, beat, extras_entity_x is not None),
            pose, em, t, look_offset=3.2 * math.sin(t * 1.8), prop=d.prop_main,
        )
        return True

    return False


_EXTRA_FRIENDLY_BEATS = {
    "hear_strange_sound", "alone_disturbed_reflection", "search_look", "investigate_darkness",
    "read_document", "phone_message", "lingering_horror_ending", "panic_lock_door",
}
_EXTRAS_ENTITY_ALLOWED_BEATS: frozenset[str] = frozenset({"hear_strange_sound", "investigate_darkness"})


_COMPANION_SELF_HANDLED_BEATS: frozenset[str] = frozenset(
    {
        "tense_dialogue", "heated_confrontation", "stranger_confront_dialogue",
        "memory_flashback_friends", "spouse_dialogue", "doorstep_visitors",
    }
)


def _draw_scene_extras(ctx: cairo.Context, d: SceneDirective, cast: StoryCast, prog: float, t: float, cam_x: float, floor_y: float) -> None:
    """Coloca em cena o coadjuvante (`companion`), cônjuge/filhos citados e entidades sutis de fundo."""
    if d.env_id in ("car_road_night", "car_driving_night"):
        return

    if "companion" in d.extras and d.action_beat not in _COMPANION_SELF_HANDLED_BEATS:
        if d.action_beat == "flee_escape":
            comp_x = 465 - cam_x * 0.74
            comp_facing = -1
            comp_pose = "run_panic"
            comp_emotion = "terrified"
        elif d.action_beat in ("monster_or_stalker_reveal", "intruder_on_couch_reveal", "bed_intruder_reveal", "ring_bell_door_opens_reveal"):
            comp_x = 245 - cam_x * 0.74
            comp_facing = 1
            comp_pose = "step_back"
            comp_emotion = "terrified"
        elif d.action_beat in ("investigate_darkness", "search_look"):
            comp_x = 250 - cam_x * 0.74
            comp_facing = 1
            comp_pose = "walk"
            comp_emotion = "worried"
        else:
            comp_x = 265 - cam_x * 0.74
            comp_facing = 1
            comp_pose = "stand_watch"
            comp_emotion = "worried" if d.is_horror else "calm"
        _draw_char(ctx, cast.secondary, comp_x, floor_y + 42, 0.96, comp_facing, comp_pose, comp_emotion, t * 0.92)

    if d.action_beat not in _EXTRA_FRIENDLY_BEATS:
        return
    if "spouse" in d.extras and cast.spouse is not None:
        _draw_char(ctx, cast.spouse, 820 - cam_x * 0.74, floor_y + 36, 0.96, -1, "arms_crossed", "calm", t * 0.7)
    if "children" in d.extras and cast.children:
        _draw_kids(ctx, cast, cam_x, floor_y, t, "freeze", x0=640, x1=1010)
    if "cat" in d.extras:
        _draw_house_cat(ctx, 690 - cam_x * 0.76, floor_y + 42, t, dim=0.92)
    if "entity" in d.extras and d.action_beat in _EXTRAS_ENTITY_ALLOWED_BEATS:
        ent_preset = _effective_entity_preset(d, cast)
        _draw_char(
            ctx,
            cast.antagonist,
            865 - cam_x * 0.62,
            floor_y + 24,
            0.88,
            -1,
            "stand_watch",
            _entity_emotion(cast.antagonist, ent_preset),
            t * 0.35,
            alpha=0.50,
            entity_preset=ent_preset,
        )


# ==============================================================================
# 5. ELEMENTOS VISUAIS NARRATIVOS (CARTÕES DIEGÉTICOS & PLAYER DE VÍDEO NO CELULAR)
# ==============================================================================

def _draw_narrative_visual_cue(ctx: cairo.Context, cue: str, t: float, prog: float, cast: StoryCast | None = None) -> None:
    """Ícones/cartões visuais e Prova em Vídeo Picture-in-Picture que ilustram exatamente o assunto narrado!"""
    if not cue:
        return

    pop = min(1.0, prog * 3.2)
    float_y = math.sin(t * 3.0) * 7.0

    if cue == "video_proof_pip" and cast is not None:
        # TELA DE VÍDEO NO CELULAR MOSTRANDO A GRAVAÇÃO ONDE O VILÃO APARECE AO LADO DO PROTAGONISTA E DO AMIGO!
        vx, vy, vw, vh = 150.0, 215.0 + float_y * 0.4, 780.0, 490.0
        ctx.save()
        # Sombra externa + moldura de smartphone horizontal (player de vídeo)
        ctx.set_source_rgba(0, 0, 0, 0.62 * pop)
        _rounded_rect(ctx, vx - 14, vy - 10, vw + 28, vh + 36, 34)
        ctx.fill()
        ctx.set_source_rgba(0.08, 0.10, 0.15, 0.96 * pop)
        _rounded_rect(ctx, vx - 12, vy - 12, vw + 24, vh + 24, 30)
        ctx.fill()
        ctx.set_source_rgba(0.92, 0.20, 0.28, 0.92 * pop)
        ctx.set_line_width(4.5)
        _rounded_rect(ctx, vx - 12, vy - 12, vw + 24, vh + 24, 30)
        ctx.stroke()

        # Área interna do vídeo gravado no parque de trampolins!
        _rounded_rect(ctx, vx, vy, vw, vh, 20)
        ctx.clip()

        v_bg = cairo.LinearGradient(vx, vy, vx, vy + vh)
        v_bg.add_color_stop_rgb(0.0, 0.12, 0.08, 0.24)
        v_bg.add_color_stop_rgb(1.0, 0.20, 0.14, 0.36)
        ctx.set_source(v_bg)
        ctx.rectangle(vx, vy, vw, vh)
        ctx.fill()

        # Luzes neon e cama elástica lá no fundo da gravação
        ctx.set_source_rgb(0.18, 0.82, 0.96)
        _rounded_rect(ctx, vx + 90, vy + 45, 220, 10, 5)
        ctx.fill()
        ctx.set_source_rgb(0.95, 0.28, 0.68)
        _rounded_rect(ctx, vx + 470, vy + 45, 220, 10, 5)
        ctx.fill()
        ctx.set_source_rgb(0.94, 0.42, 0.16)
        _rounded_rect(ctx, vx + 60, vy + vh - 78, vw - 120, 78, 14)
        ctx.fill()
        ctx.set_source_rgb(0.07, 0.08, 0.12)
        _rounded_rect(ctx, vx + 85, vy + vh - 64, vw - 170, 56, 10)
        ctx.fill()

        v_floor = vy + vh - 22
        bounce_friend = abs(math.sin(t * 5.2)) * 22.0
        # 1) Protagonista no vídeo (esquerda)
        _draw_protagonist(
            ctx, cast.protagonist, x=vx + 205, foot_y=v_floor - bounce_friend * 0.7,
            scale=0.68, facing=1, pose="talk_gesture", emotion="happy", t=t,
        )
        # 2) Amigo Josh no vídeo (centro)
        _draw_protagonist(
            ctx, cast.secondary, x=vx + 390, foot_y=v_floor - bounce_friend,
            scale=0.68, facing=-1, pose="talk_gesture", emotion="happy", t=t + 0.8,
        )
        # 3) O ESTRANHO ALEX CLARAMENTE PRESENTE NA GRAVAÇÃO (direita, destacado por círculo vermelho!)
        _draw_protagonist(
            ctx, cast.antagonist, x=vx + 585, foot_y=v_floor,
            scale=0.70, facing=-1, pose="talk_gesture", emotion="creepy_smile", t=t * 0.6,
        )
        # Círculo vermelho pulsante de evidência destacando Alex no vídeo!
        if prog > 0.22:
            ring_a = 0.55 + 0.40 * abs(math.sin(t * 6.0))
            ctx.set_source_rgba(1.0, 0.18, 0.24, ring_a)
            ctx.set_line_width(5.0)
            ctx.arc(vx + 585, v_floor - 195, 86, 0, math.tau)
            ctx.stroke()

        # Scanlines leves + Barra de reprodução de vídeo + selo REC
        ctx.set_source_rgba(1, 1, 1, 0.04)
        for sy_v in range(int(vy), int(vy + vh), 10):
            ctx.rectangle(vx, sy_v, vw, 2)
        ctx.fill()

        ctx.set_source_rgba(0.04, 0.05, 0.08, 0.78)
        ctx.rectangle(vx, vy + vh - 46, vw, 46)
        ctx.fill()
        ctx.set_source_rgb(0.95, 0.22, 0.28)
        _rounded_rect(ctx, vx + 68, vy + vh - 27, (vw - 110) * prog, 8, 4)
        ctx.fill()
        ctx.set_source_rgba(1, 1, 1, 0.35)
        _rounded_rect(ctx, vx + 68, vy + vh - 27, vw - 110, 8, 4)
        ctx.stroke()
        # Ícone Play
        ctx.set_source_rgb(1, 1, 1)
        ctx.move_to(vx + 28, vy + vh - 33)
        ctx.line_to(vx + 28, vy + vh - 13)
        ctx.line_to(vx + 46, vy + vh - 23)
        ctx.close_path()
        ctx.fill()

        # Badge superior "VÍDEO NO CELULAR"
        ctx.set_source_rgba(0.06, 0.07, 0.11, 0.84)
        _rounded_rect(ctx, vx + 18, vy + 16, 255, 38, 19)
        ctx.fill()
        if int(t * 2.5) % 2 == 0:
            ctx.set_source_rgb(1.0, 0.20, 0.26)
            ctx.arc(vx + 40, vy + 35, 7, 0, math.tau)
            ctx.fill()
        ctx.set_source_rgb(0.96, 0.98, 1.0)
        ctx.select_font_face("Segoe UI", cairo.FONT_SLANT_NORMAL, cairo.FONT_WEIGHT_BOLD)
        ctx.set_font_size(19)
        ctx.move_to(vx + 58, vy + 42)
        ctx.show_text("VÍDEO • 2 MESES ATRÁS")
        ctx.restore()
        return

    if cue == "dating_cards":
        # Cartão visual de app de relacionamento deslizando (swipe)
        cx, cy = 690 + prog * 45, 560 + float_y
        ctx.save()
        ctx.translate(cx, cy)
        ctx.rotate(0.08 * math.sin(t * 2.5))
        ctx.set_source_rgba(0.10, 0.12, 0.18, 0.92 * pop)
        _rounded_rect(ctx, -110, -145, 220, 290, 24)
        ctx.fill()
        ctx.set_source_rgba(0.96, 0.28, 0.48, 0.92 * pop)
        ctx.set_line_width(4)
        _rounded_rect(ctx, -110, -145, 220, 290, 24)
        ctx.stroke()
        # Silhueta avatar no cartão + botões X / Coração
        ctx.set_source_rgba(0.24, 0.30, 0.44, pop)
        _rounded_rect(ctx, -90, -125, 180, 175, 16)
        ctx.fill()
        ctx.set_source_rgba(0.95, 0.78, 0.68, pop)
        ctx.arc(0, -58, 32, 0, math.tau)
        _rounded_rect(ctx, -42, -18, 84, 62, 24)
        ctx.fill()
        ctx.set_source_rgba(0.95, 0.26, 0.36, pop)
        ctx.arc(-42, 96, 24, 0, math.tau)
        ctx.fill()
        ctx.set_source_rgba(0.22, 0.84, 0.56, pop)
        ctx.arc(42, 96, 24, 0, math.tau)
        ctx.fill()
        ctx.restore()

    elif cue == "invoice_call":
        # Card flutuante de fatura / cobrança / dinheiro em destaque
        cx, cy = 680, 520 + float_y
        ctx.save()
        ctx.set_source_rgba(0.08, 0.12, 0.18, 0.92 * pop)
        _rounded_rect(ctx, cx - 145, cy - 82, 290, 164, 20)
        ctx.fill()
        ctx.set_source_rgba(0.96, 0.68, 0.18, 0.92 * pop)
        ctx.set_line_width(4)
        _rounded_rect(ctx, cx - 145, cy - 82, 290, 164, 20)
        ctx.stroke()
        ctx.set_source_rgba(0.22, 0.82, 0.52, pop)
        ctx.arc(cx - 88, cy, 34, 0, math.tau)
        ctx.fill()
        ctx.select_font_face("Segoe UI", cairo.FONT_SLANT_NORMAL, cairo.FONT_WEIGHT_BOLD)
        ctx.set_font_size(38)
        ctx.set_source_rgba(0.06, 0.12, 0.08, pop)
        ctx.move_to(cx - 101, cy + 13)
        ctx.show_text("$")
        for li in range(3):
            ctx.set_source_rgba(0.86, 0.90, 0.96, (0.85 - li * 0.2) * pop)
            _rounded_rect(ctx, cx - 34, cy - 42 + li * 34, 148 - li * 24, 16, 6)
            ctx.fill()
        ctx.restore()

    elif cue == "chat_bubbles":
        # Dois balões de chamada/mensagem sincronizados (ex: fingindo leads nos 2 celulares!)
        for bi, (bx_b, by_b, col_b) in enumerate(((260, 540, (0.20, 0.68, 0.96)), (760, 500, (0.24, 0.84, 0.56)))):
            b_pop = max(0.0, min(1.0, (prog - bi * 0.18) * 3.0))
            if b_pop > 0.05:
                ctx.set_source_rgba(col_b[0], col_b[1], col_b[2], 0.90 * b_pop)
                _rounded_rect(ctx, bx_b - 85, by_b + float_y * (1 if bi == 0 else -1), 170, 74, 22)
                ctx.fill()
                ctx.set_source_rgba(1, 1, 1, 0.92 * b_pop)
                for dot_i in range(3):
                    ctx.arc(bx_b - 32 + dot_i * 32, by_b + 37 + float_y * (1 if bi == 0 else -1), 8, 0, math.tau)
                ctx.fill()

    elif cue == "heartbeat":
        # Vinheta vermelha pulsante sincronizada com batimento cardíaco nos clímax de terror!
        beat = max(0.0, math.sin(t * 5.2)) ** 4
        hb = cairo.RadialGradient(W * 0.5, H * 0.5, H * 0.25, W * 0.5, H * 0.5, H * 0.68)
        hb.add_color_stop_rgba(0.0, 0.65, 0.04, 0.08, 0.0)
        hb.add_color_stop_rgba(1.0, 0.68, 0.04, 0.08, 0.28 * beat)
        ctx.set_source(hb)
        ctx.rectangle(0, 0, W, H)
        ctx.fill()


# ==============================================================================
# 6. RENDERIZADOR PRINCIPAL DE CENA DIRIGIDA (JUNTA CENÁRIO + ATORES + CÂMERA)
# ==============================================================================

def _draw_protagonist(
    ctx: cairo.Context,
    look: CharacterLook,
    x: float,
    foot_y: float,
    scale: float,
    facing: int,
    pose: str,
    emotion: str,
    t: float,
    look_offset: float = 0.0,
    prop: str = "",
    entity_preset: str = "",
) -> None:
    _draw_char(
        ctx, look, x, foot_y, scale, facing, pose, emotion, t,
        look_offset=look_offset, prop=prop, entity_preset=entity_preset,
    )


_CAM_TENSION_ZOOM_BEATS: frozenset[str] = frozenset(
    {
        "monster_or_stalker_reveal", "bed_intruder_reveal", "intruder_on_couch_reveal",
        "mirror_scare", "captive_reveal", "lingering_horror_ending",
        "hear_strange_sound", "investigate_darkness", "under_bed_eyes",
        "under_bed_claw", "under_bed_claw_reach", "under_bed_ominous_ending",
        "ring_bell_door_opens_reveal", "bus_driver_turns_climax", "window_peek_outside",
    }
)
_CAM_FLEE_SHAKE_BEATS: frozenset[str] = frozenset(
    {
        "flee_escape", "handover_and_flee_house", "car_followed_night",
        "trap_locked", "panic_lock_door",
    }
)
_CAM_IMPACT_SHAKE_BEATS: frozenset[str] = frozenset(
    {
        "monster_or_stalker_reveal", "bed_intruder_reveal", "intruder_on_couch_reveal",
        "mirror_scare", "captive_reveal", "ring_bell_door_opens_reveal",
        "under_bed_claw_reach", "under_bed_eyes", "under_bed_claw",
    }
)
_CAM_ENTITY_RIGHT_BEATS: frozenset[str] = frozenset(
    {
        "monster_or_stalker_reveal", "bed_intruder_reveal", "intruder_on_couch_reveal",
        "captive_reveal", "lingering_horror_ending", "hear_strange_sound",
        "investigate_darkness",
    }
)


def compute_camera_transform(
    directive: SceneDirective,
    prog: float,
    t: float,
    duration_sec: float = 5.0,
) -> dict[str, float]:
    """Calcula zoom Ken Burns e pan/drift cinematográfico liso e estável (sem shake/oscilação)."""
    p = max(0.0, min(1.0, float(prog)))
    smooth = p * p * (3.0 - 2.0 * p)
    long_boost = max(0.0, min(1.5, (float(duration_sec) - 5.0) / 4.5))
    long_k = min(1.0, long_boost)

    beat = directive.action_beat
    mode = directive.camera_mode
    entity_right = (
        ("entity" in directive.extras)
        or ("threat_present" in directive.extras)
        or (beat in _CAM_ENTITY_RIGHT_BEATS and directive.is_horror)
    )

    if beat in _CAM_TENSION_ZOOM_BEATS or mode == "push_in":
        zoom = 1.04 + (0.20 + 0.04 * long_k) * smooth
        cam_x = -22.0 + 52.0 * smooth
        cam_y = -12.0 * smooth
        tilt = 0.0
        pivot_y = H * 0.51
        pivot_x = W * (0.50 + 0.045 * smooth) if entity_right else W * 0.50
    elif mode == "medium_two":
        zoom = 1.08 + (0.09 + 0.03 * long_k) * smooth
        cam_x = 12.0 + 30.0 * smooth
        cam_y = -6.0 * smooth
        tilt = 0.0
        pivot_x = W * 0.50
        pivot_y = H * 0.52
    elif mode == "handheld_tense":
        zoom = 1.06 + (0.10 + 0.04 * long_k) * smooth
        cam_x = -20.0 + 55.0 * smooth
        cam_y = -8.0 * smooth
        tilt = 0.0
        pivot_x = W * 0.50
        pivot_y = H * 0.51
    elif mode == "over_shoulder":
        zoom = 1.04 + (0.10 + 0.04 * long_k) * smooth
        cam_x = -60.0 + 120.0 * smooth
        cam_y = -8.0 * smooth
        tilt = 0.0
        pivot_x = W * 0.50
        pivot_y = H * 0.51
    else:  # wide_pan
        zoom = 1.02 + (0.09 + 0.03 * long_k) * smooth
        cam_x = -52.0 + 104.0 * smooth
        cam_y = -6.0 * smooth
        tilt = 0.0
        pivot_x = W * 0.50
        pivot_y = H * 0.52

    shake_x = 0.0
    shake_y = 0.0
    shake_rot = 0.0

    # Overscan estático apenas para garantir que cam_y nunca exponha borda sem pulsar zoom
    if abs(cam_y) > 1e-6:
        req_zoom = 1.0
        if cam_y > 0.0 and pivot_y > 0.0:
            req_zoom = max(req_zoom, (pivot_y + cam_y) / pivot_y)
        elif cam_y < 0.0 and H > pivot_y:
            req_zoom = max(req_zoom, (H - pivot_y - cam_y) / (H - pivot_y))
        zoom = max(zoom, req_zoom + 0.002)

    return {
        "zoom": float(zoom),
        "cam_x": float(cam_x),
        "cam_y": float(cam_y),
        "tilt": float(tilt),
        "pivot_x": float(pivot_x),
        "pivot_y": float(pivot_y),
        "shake_x": float(shake_x),
        "shake_y": float(shake_y),
        "shake_rot": float(shake_rot),
    }


def render_directed_scene_frame(
    ctx: cairo.Context,
    directive: SceneDirective,
    cast: StoryCast,
    prog: float,
    t: float,
    particles: np.ndarray,
    duration_sec: float = 5.0,
) -> None:
    """Encena um frame 1080x1920 completo onde cenário, câmera e atuação contam exatamente o trecho narrado!"""
    floor_y = 1385.0
    dim = 0.84 if directive.is_horror else 1.0
    if directive.action_beat == "lights_on_empty" or "lights_on" in directive.extras:
        dim = 1.10

    # 1) Configuração dinâmica da Câmera 2.5D por cena (zoom de tensão, foco e shake em screen-space)
    cam = compute_camera_transform(directive, prog, t, duration_sec=duration_sec)
    zoom = cam["zoom"]
    cam_x = cam["cam_x"]
    cam_y = cam["cam_y"]
    tilt = cam["tilt"]
    pivot_x = cam["pivot_x"]
    pivot_y = cam["pivot_y"]
    shake_x = cam["shake_x"]
    shake_y = cam["shake_y"]
    shake_rot = cam["shake_rot"]

    ctx.save()
    ctx.translate(pivot_x + shake_x, pivot_y + cam_y + shake_y)
    ctx.scale(zoom, zoom)
    total_rot = tilt + shake_rot
    if total_rot != 0.0:
        ctx.rotate(total_rot)
    ctx.translate(-pivot_x, -pivot_y)

    # 2) Desenho do Cenário específico da cena
    anchor_x = 450.0
    if directive.env_id == "bedroom_night":
        _draw_env_bedroom(ctx, cam_x, floor_y, t, prog, directive, dim)
    elif directive.env_id == "living_room_couch":
        anchor_x = _draw_env_living_room(ctx, cam_x, floor_y, t, prog, directive, dim)
    elif directive.env_id == "bathroom_mirror":
        _draw_env_bathroom_mirror(ctx, cam_x, floor_y, t, prog, directive, cast, dim)
    elif directive.env_id == "dark_hallway_door":
        _draw_env_hallway(ctx, cam_x, floor_y, t, prog, directive, dim)
    elif directive.env_id == "kitchen_dining":
        anchor_x = _draw_env_kitchen_dining(ctx, cam_x, floor_y, t, prog, directive, dim)
    elif directive.env_id == "office_desk":
        anchor_x = _draw_env_office(ctx, cam_x, floor_y, t, prog, directive, dim)
    elif directive.env_id == "cafe_restaurant":
        anchor_x = _draw_env_cafe_restaurant(ctx, cam_x, floor_y, t, prog, directive, dim)
    elif directive.env_id == "car_road_night":
        _draw_env_car_or_bus(ctx, cam_x, floor_y, t, prog, directive, cast, dim)
    elif directive.env_id == "car_driving_night":
        _draw_env_car_driving_night(ctx, cam_x, floor_y, t, prog, directive, cast, dim)
    elif directive.env_id == "gas_station_night":
        _draw_env_gas_station_night(ctx, cam_x, floor_y, t, prog, directive, cast, dim)
    elif directive.env_id == "woods_basement":
        _draw_env_woods_or_basement(ctx, cam_x, floor_y, t, prog, directive, dim)
    elif directive.env_id == "recreation_park":
        _draw_env_recreation_park(ctx, cam_x, floor_y, t, dim=1.0)
    elif directive.env_id == "basement_cellar":
        _draw_env_basement_cellar(ctx, cam_x, floor_y, t, prog, directive, dim)
    elif directive.env_id == "house_exterior":
        _draw_env_house_exterior(ctx, cam_x, floor_y, t, prog, directive, cast, dim)
    else:
        _draw_env_street_night(ctx, cam_x, floor_y, t, prog, directive, dim)

    # 2b) Ajustes de luz/vista narrativos
    if directive.action_beat == "lights_on_empty" or "lights_on" in directive.extras:
        ctx.set_source_rgba(1.0, 0.88, 0.62, 0.12)
        ctx.rectangle(-200, -200, W + 400, H + 400)
        ctx.fill()
    if directive.action_beat == "window_peek_outside":
        if directive.env_id == "living_room_couch":
            _draw_window_view_car(ctx, 735 - cam_x * 0.45, 330, 290, 440, t)
        elif directive.env_id == "bedroom_night":
            _draw_window_view_car(ctx, 590 - cam_x * 0.45, 340, 360, 460, t)

    # 3) Encenação Dramática dos Personagens (100% fiel a quem está presente na cena!)
    beat = directive.action_beat
    ent_preset = _effective_entity_preset(directive, cast)
    has_extras_entity = (
        "entity" in directive.extras
        and directive.env_id != "car_road_night"
        and beat in _EXTRAS_ENTITY_ALLOWED_BEATS
    )
    extras_entity_x = (865 - cam_x * 0.62) if has_extras_entity else None

    if directive.env_id in ("car_road_night", "car_driving_night"):
        pass
    elif _render_horror_beat(ctx, directive, cast, prog, t, cam_x, floor_y, anchor_x, dim, extras_entity_x=extras_entity_x):
        pass
    elif directive.env_id == "bathroom_mirror" and beat in ("mirror_scare", "alone_routine"):
        _draw_protagonist(
            ctx,
            cast.protagonist,
            x=615 - cam_x * 0.78,
            foot_y=floor_y + 48,
            scale=1.02,
            facing=1 if prog < 0.55 else -1,
            pose="brush_teeth" if prog < 0.55 else "step_back",
            emotion="terrified" if (beat == "mirror_scare" and prog > 0.42) else "calm",
            t=t,
            prop="toothbrush",
        )

    elif directive.env_id != "car_road_night":
        if beat == "stranger_approaches":
            # Protagonista esperando no ponto/local, e o estranho entra caminhando e cumprimenta!
            arr_p = min(1.0, prog * 1.45)
            prot_x = 310 - cam_x * 0.78
            ent_x = (960 - 275 * arr_p) - cam_x * 0.78
            _draw_protagonist(
                ctx,
                cast.protagonist,
                x=prot_x,
                foot_y=floor_y + 46,
                scale=1.02,
                facing=compute_auto_facing(prot_x, ent_x, 1, beat, True),
                pose="hold_phone" if arr_p < 0.50 else "step_back",
                emotion="calm" if arr_p < 0.48 else "uneasy",
                t=t,
                prop="phone" if arr_p < 0.50 else "",
            )
            _draw_protagonist(
                ctx,
                cast.antagonist,
                x=ent_x,
                foot_y=floor_y + 46,
                scale=1.02,
                facing=-1,
                pose="walk" if arr_p < 0.92 else "talk_gesture",
                emotion="creepy_smile" if directive.is_horror else "smirk",
                t=t,
                entity_preset=ent_preset,
            )

        elif beat == "stranger_confront_dialogue":
            # Conversa tensa cara a cara no MESMO local com o estranho irritado insistindo que conhece o protagonista!
            prot_x = 325 - cam_x * 0.78
            ent_x = 705 - cam_x * 0.78
            _draw_protagonist(
                ctx,
                cast.protagonist,
                x=prot_x,
                foot_y=floor_y + 46,
                scale=1.04,
                facing=compute_auto_facing(prot_x, ent_x, 1, beat, True),
                pose="talk_gesture" if prog < 0.55 else "step_back",
                emotion="uneasy",
                t=t,
            )
            _draw_protagonist(
                ctx,
                cast.antagonist,
                x=ent_x,
                foot_y=floor_y + 46,
                scale=1.04,
                facing=-1,
                pose="point_argue",
                emotion="angry",
                t=t * 1.1,
                entity_preset=ent_preset,
            )

        elif beat == "memory_flashback_friends":
            # Memória original (2 meses atrás): APENAS o protagonista e seu amigo verdadeiro se divertindo (SEM o vilão!)
            jump_a = abs(math.sin(t * 5.4)) * (38.0 if directive.env_id == "recreation_park" else 0.0)
            jump_b = abs(math.cos(t * 5.4)) * (42.0 if directive.env_id == "recreation_park" else 0.0)
            _draw_protagonist(
                ctx,
                cast.protagonist,
                x=355 - cam_x * 0.75,
                foot_y=floor_y + 18 - jump_a,
                scale=1.00,
                facing=1,
                pose="talk_gesture",
                emotion="happy",
                t=t,
            )
            _draw_protagonist(
                ctx,
                cast.secondary,
                x=695 - cam_x * 0.75,
                foot_y=floor_y + 18 - jump_b,
                scale=1.00,
                facing=-1,
                pose="talk_gesture",
                emotion="happy",
                t=t + 0.7,
            )

        elif beat == "phone_video_evidence_shock":
            # De volta ao ponto de ônibus: o estranho mostra/envia o vídeo no celular e o protagonista congela ao ver a gravação!
            _draw_protagonist(
                ctx,
                cast.protagonist,
                x=335 - cam_x * 0.78,
                foot_y=floor_y + 52,
                scale=1.02,
                facing=1,
                pose="hold_phone",
                emotion="terrified",
                t=t,
                prop="phone",
            )
            _draw_protagonist(
                ctx,
                cast.antagonist,
                x=735 - cam_x * 0.78,
                foot_y=floor_y + 52,
                scale=1.02,
                facing=-1,
                pose="hold_phone",
                emotion="creepy_smile",
                t=t * 0.4,
                prop="phone",
            )

        elif beat == "alone_disturbed_reflection":
            # Protagonista SOZINHO em casa: evolui da observação inquieta para mãos na cabeça
            if prog < 0.36:
                r_pose = "hold_phone" if directive.prop_main == "phone" else "stand_watch"
                r_em = "uneasy"
                r_fac = 1
                r_prop = "phone" if directive.prop_main == "phone" else directive.prop_main
            elif prog < 0.68:
                r_pose = "search_look"
                r_em = "tense"
                r_fac = -1
                r_prop = directive.prop_main
            else:
                r_pose = "hands_on_head"
                r_em = "terrified"
                r_fac = -1
                r_prop = "" if directive.prop_main != "flashlight" else directive.prop_main
            prot_x = 465 - 25 * max(0.0, prog - 0.36) - cam_x * 0.78
            _draw_protagonist(
                ctx,
                cast.protagonist,
                x=prot_x,
                foot_y=floor_y + 48,
                scale=1.05,
                facing=compute_auto_facing(prot_x, extras_entity_x, r_fac, beat, extras_entity_x is not None),
                pose=r_pose,
                emotion=r_em,
                t=t * 0.65,
                look_offset=2.4 * math.sin(t * 1.4),
                prop=r_prop,
            )

        elif beat == "intruder_on_couch_reveal":
            # O invasor bizarro sentado bem no sofá encarando, enquanto o protagonista entra e congela!
            ent_x = anchor_x + 255
            _draw_protagonist(
                ctx,
                cast.antagonist,
                x=ent_x,
                foot_y=floor_y + 24,
                scale=1.00,
                facing=-1,
                pose="sit_couch",
                emotion=_entity_emotion(cast.antagonist, ent_preset),
                t=t * 0.35,
                look_offset=-2.0,
                entity_preset=ent_preset,
            )
            walk_in = min(1.0, prog * 2.4)
            px = 195 + 115 * walk_in - cam_x * 0.78
            _draw_protagonist(
                ctx,
                cast.protagonist,
                x=px,
                foot_y=floor_y + 46,
                scale=1.02,
                facing=compute_auto_facing(px, ent_x, 1, beat, True),
                pose="walk" if walk_in < 0.95 else "hands_on_head",
                emotion="uneasy" if walk_in < 0.85 else "terrified",
                t=t,
                prop=directive.prop_main,
            )

        elif beat == "monster_or_stalker_reveal":
            ent_x = 785 - 80 * prog - cam_x * 0.74
            prot_x = 355 - 65 * prog - cam_x * 0.80
            is_sil = bool(ent_preset) or cast.antagonist.hair_style == "silhouette"
            ent_pose = "stand_watch" if (prog < 0.40 and is_sil) else (
                "reach_claws" if is_sil else ("walk" if prog > 0.55 else "stand_watch")
            )
            ent_em = _entity_emotion(cast.antagonist, ent_preset)
            if not ent_preset and cast.antagonist.hair_style == "silhouette":
                ent_em = "hollow_red_eyes"
            _draw_protagonist(
                ctx,
                cast.antagonist,
                x=ent_x,
                foot_y=floor_y + 34,
                scale=1.06 + 0.04 * prog,
                facing=-1 if ent_x >= prot_x else 1,
                pose=ent_pose,
                emotion=ent_em,
                t=t,
                entity_preset=ent_preset,
            )
            p_pose = "stand_watch" if prog < 0.28 else ("step_back" if prog < 0.76 else ("hold_flashlight" if directive.prop_main == "flashlight" else "hands_on_head"))
            _draw_protagonist(
                ctx,
                cast.protagonist,
                x=prot_x,
                foot_y=floor_y + 48,
                scale=1.02,
                facing=compute_auto_facing(prot_x, ent_x, 1, beat, True),
                pose=p_pose,
                emotion="shocked" if prog < 0.28 else "terrified",
                t=t,
                prop=directive.prop_main,
            )

        elif beat == "panic_lock_door":
            # Corre até a porta/quarto e coloca as mãos na cabeça em pânico enquanto a porta vibra!
            run_p = min(1.0, prog * 1.9)
            _draw_protagonist(
                ctx,
                cast.protagonist,
                x=640 - 290 * run_p - cam_x * 0.78,
                foot_y=floor_y + 46,
                scale=1.02,
                facing=-1 if run_p < 0.95 else 1,
                pose="rush_out" if run_p < 0.95 else ("step_back" if prog > 0.75 else "hands_on_head"),
                emotion="terrified",
                t=t,
                prop=directive.prop_main,
            )

        elif beat == "hear_strange_sound":
            # Fazendo rotina -> congela olhando para a porta -> recua em alerta!
            froze = prog > 0.34
            step_b = prog > 0.72
            prot_x = 540 - (45 * ((prog - 0.72) / 0.28) if step_b else 0.0) - cam_x * 0.78
            def_fac = 1 if not froze else -1
            _draw_protagonist(
                ctx,
                cast.protagonist,
                x=prot_x,
                foot_y=floor_y + 44,
                scale=1.02,
                facing=compute_auto_facing(prot_x, extras_entity_x, def_fac, beat, extras_entity_x is not None),
                pose="step_back" if step_b else ("hold_mug" if (directive.prop_main == "mug" and not froze) else ("hold_flashlight" if directive.prop_main == "flashlight" else "stand_watch")),
                emotion="calm" if not froze else ("tense" if step_b else "uneasy"),
                t=t if not froze else t * 0.45,
                look_offset=-3.0 if froze else 0.0,
                prop=directive.prop_main,
            )

        elif beat == "investigate_darkness":
            walk_p = min(1.0, prog / 0.58)
            sweeping = prog >= 0.58
            prot_x = 265 + 240 * walk_p - cam_x * 0.78
            def_fac = 1 if prog < 0.82 else -1
            _draw_protagonist(
                ctx,
                cast.protagonist,
                x=prot_x,
                foot_y=floor_y + 46,
                scale=1.00,
                facing=compute_auto_facing(prot_x, extras_entity_x, def_fac, beat, extras_entity_x is not None),
                pose="hold_flashlight" if (sweeping or directive.prop_main == "flashlight") else "walk",
                emotion="uneasy" if not sweeping else "tense",
                t=t,
                look_offset=2.8 * math.sin(t * 2.0) if sweeping else 0.0,
                prop=directive.prop_main or "flashlight",
            )

        elif beat in ("dual_phones_scheme", "phone_dilemma"):
            p_pose = "dual_phones" if beat == "dual_phones_scheme" else "hold_phone"
            _draw_protagonist(
                ctx,
                cast.protagonist,
                x=495 - cam_x * 0.78,
                foot_y=floor_y + 46,
                scale=1.05,
                facing=1,
                pose=p_pose,
                emotion="smirk" if beat == "dual_phones_scheme" else "uneasy",
                t=t,
                prop=directive.prop_main or "phone",
            )

        elif beat in ("tense_dialogue", "heated_confrontation"):
            is_fight = beat == "heated_confrontation"
            # Dois personagens atuando frente a frente (diálogo ou confronto!)
            _draw_protagonist(
                ctx,
                cast.protagonist,
                x=345 - cam_x * 0.78,
                foot_y=floor_y + 46,
                scale=1.02,
                facing=1,
                pose="point_argue" if is_fight else ("hold_mug" if directive.prop_main in ("mug", "wine_glass") else "talk_gesture"),
                emotion="angry" if is_fight else "uneasy",
                t=t,
                prop=directive.prop_main,
            )
            other = cast.antagonist if (directive.is_horror and is_fight) else cast.secondary
            _draw_protagonist(
                ctx,
                other,
                x=735 - cam_x * 0.78,
                foot_y=floor_y + 46,
                scale=1.02,
                facing=-1,
                pose="step_back" if (directive.is_horror and is_fight) else "arms_crossed",
                emotion="angry" if is_fight else "tense",
                t=t * 0.7,
            )

        elif beat == "flee_escape":
            _draw_protagonist(
                ctx,
                cast.protagonist,
                x=680 - 460 * prog - cam_x * 0.75,
                foot_y=floor_y + 48,
                scale=1.00,
                facing=-1,
                pose="rush_out",
                emotion="terrified" if directive.is_horror else "tense",
                t=t,
                prop=directive.prop_main or "bag",
            )
            if directive.is_horror and cast.has_visible_threat:
                _draw_protagonist(
                    ctx,
                    cast.antagonist,
                    x=840 - 180 * prog - cam_x * 0.70,
                    foot_y=floor_y + 38,
                    scale=0.98,
                    facing=-1,
                    pose="walk",
                    emotion=_entity_emotion(cast.antagonist, ent_preset),
                    t=t,
                    entity_preset=ent_preset,
                )

        elif beat == "lingering_horror_ending":
            end_ent_visible = bool(
                cast.has_visible_threat
                and "threat_present" in directive.extras
                and "lights_on" not in directive.extras
            )
            end_ent_x = (790 - cam_x * 0.64) if end_ent_visible else None
            prot_x = 340 - 30 * max(0.0, prog - 0.5) - cam_x * 0.80
            def_fac = 1 if prog < 0.65 else -1
            _draw_protagonist(
                ctx,
                cast.protagonist,
                x=prot_x,
                foot_y=floor_y + 48,
                scale=1.02,
                facing=compute_auto_facing(prot_x, end_ent_x, def_fac, beat, end_ent_visible),
                pose="stand_watch" if prog < 0.55 else "step_back",
                emotion="terrified",
                t=t * 0.5,
                look_offset=3.0 if (end_ent_visible or prog < 0.65) else -3.0,
                prop=directive.prop_main,
            )
            # Figura inquietante ao fundo SOMENTE se há ameaça presente ativa nesta cena final
            if end_ent_visible and end_ent_x is not None:
                _draw_protagonist(
                    ctx,
                    cast.antagonist,
                    x=end_ent_x,
                    foot_y=floor_y + 32,
                    scale=1.00,
                    facing=-1,
                    pose="stand_watch",
                    emotion=_entity_emotion(cast.antagonist, ent_preset),
                    t=t * 0.3,
                    entity_preset=ent_preset,
                )

        elif beat == "audience_judgment_ending":
            _draw_protagonist(
                ctx,
                cast.protagonist,
                x=535 - cam_x * 0.78,
                foot_y=floor_y + 52,
                scale=1.08,
                facing=1,
                pose="shrug_judge",
                emotion="uneasy",
                t=t,
                prop=directive.prop_main,
            )

        else:  # alone_routine
            is_desk = directive.env_id == "office_desk"
            _draw_protagonist(
                ctx,
                cast.protagonist,
                x=(anchor_x + 190 if is_desk else 280 + 210 * min(1.0, prog * 1.5)) - cam_x * (0.0 if is_desk else 0.76),
                foot_y=floor_y + (28 if is_desk else 45),
                scale=1.02,
                facing=1,
                pose="sit_desk" if is_desk else ("hold_mug" if directive.prop_main == "mug" else ("walk" if prog < 0.62 else "fold_clothes")),
                emotion="uneasy" if directive.is_horror else "calm",
                t=t,
                prop=directive.prop_main,
            )

    _draw_scene_extras(ctx, directive, cast, prog, t, cam_x, floor_y)

    # Carro em primeiro plano na via pública (à frente dos personagens na calçada)
    if directive.env_id == "house_exterior" and _should_draw_house_car(directive, cast):
        car_on = (directive.action_beat == "arrival_at_door" and prog < 0.28) or directive.action_beat in (
            "approach_ring_bell",
            "ring_bell_door_opens_reveal",
            "handover_and_flee_house",
        )
        _draw_sedan(ctx, 1090 - cam_x * 0.72, floor_y + 190, scale=0.92, facing=-1, dim=dim, headlights=car_on)

    # 4) Camada 2.5D de Primeiro Plano (Over-The-Shoulder / Batente / Observador Oculto apenas em internos!)
    if directive.camera_mode == "over_shoulder" and directive.env_id in _INDOOR_WALL_ENVS:
        fg_x = 890 - cam_x * 1.35
        ctx.set_source_rgba(0.02, 0.03, 0.06, 0.92)
        _rounded_rect(ctx, fg_x + 70, -100, 260, H + 200, 24)
        ctx.fill()
        if directive.is_horror and cast.has_visible_threat:
            _draw_protagonist(
                ctx,
                cast.antagonist,
                x=fg_x - 10,
                foot_y=1720,
                scale=1.52,
                facing=-1,
                pose="stand_watch",
                emotion=_entity_emotion(cast.antagonist, ent_preset),
                t=t * 0.35,
                look_offset=-3.0,
                entity_preset=ent_preset,
            )

    ctx.restore()

    # 5) Partículas atmosféricas APENAS em ambientes externos ou cenas de terror sobrenatural
    is_outdoor_particle_env = directive.env_id in (
        "street_night_bus", "forest_woods", "woods_basement", "house_exterior",
        "parking_garage", "car_road_night", "gas_station_night", "recreation_park",
    )
    if directive.weather == "rain" and is_outdoor_particle_env:
        _draw_snow_or_dust(ctx, particles, t, cam_x, mode="rain")
    elif directive.env_id in ("street_night_bus", "forest_woods", "woods_basement", "parking_garage"):
        _draw_snow_or_dust(ctx, particles, t, cam_x, mode="dust")
    _draw_narrative_visual_cue(ctx, directive.overlay_cue, t, prog, cast=cast)

    # Sutil assinatura de cor por vídeo
    tr, tg, tb = cast.palette_tint
    ctx.set_source_rgba(max(0.0, tr - 0.92), max(0.0, tg - 0.92), max(0.0, tb - 0.92), 0.06)
    ctx.rectangle(0, 0, W, H)
    ctx.fill()

    _draw_vignette_and_grain(ctx, 0.56 if directive.is_horror else 0.42)


# ==============================================================================
# 5. PLANEJADOR SEMÂNTICO 3D LOW-POLY / PS1 HORROR (CENAS CURTAS E LONGAS)
# ==============================================================================

_3D_ENV_PATTERNS: list[tuple[str, re.Pattern[str]]] = [
    (
        "bathroom",
        re.compile(
            r"\b(?:banheiro|pia\s+do\s+banheiro|lavabo|espelho\s+do\s+banheiro|chuveiro|vaso\s+sanit[áa]rio|box\s+do\s+banheiro|pia|espelho)\b",
            re.I,
        ),
    ),
    (
        "bedroom_door",
        re.compile(
            r"(?:ma[çc]aneta|fechadura|batidas?\s+na\s+porta|porta\s+do\s+(?:meu\s+)?quarto|porta\s+entreaberta|"
            r"fresta\s+da\s+porta|tranc\w+\s+a\s+porta|algu[ée]m\s+do\s+outro\s+lado)",
            re.I,
        ),
    ),
    (
        "kitchen",
        re.compile(
            r"\b(?:cozinha|bancada|ilha\s+da\s+cozinha|geladeira|fog[ãa]o|banqueta|copo|caneca|x[íi]cara|mesa\s+da\s+cozinha)\b",
            re.I,
        ),
    ),
    (
        "attic_or_storage",
        re.compile(
            r"\b(?:s[óo]t[ãa]o|sotao|por[ãa]o|porao|dep[óo]sito|caixas?\s+de\s+papel[ãa]o|pilha\s+de\s+caixas|cadeira\s+de\s+balan[çc]o|l[âa]mpada\s+pendente)\b",
            re.I,
        ),
    ),
    (
        "backyard_firepit",
        re.compile(
            r"\b(?:quintal|cerca\s+de\s+madeira|fogueira\s+no\s+quintal|fundos\s+da\s+casa)\b",
            re.I,
        ),
    ),
    (
        "living_room",
        re.compile(
            r"\b(?:sala\s+de\s+estar|na\s+sala|da\s+sala|sof[áa]|sofa|poltrona|abajur|televis[ãa]o|\btv\b|estante)\b",
            re.I,
        ),
    ),
    (
        "bedroom",
        re.compile(
            r"\b(?:meu\s+quarto|no\s+quarto|do\s+quarto|cama|beliche|cobertor|len[çc]ol|travesseiro|guarda-roupa)\b",
            re.I,
        ),
    ),
    (
        "porch_night",
        re.compile(
            r"\b(?:varanda|alpendre|sacada|quintal|port[ãa]o\s+de\s+casa|gramado|frente\s+de\s+casa)\b",
            re.I,
        ),
    ),
    (
        "campsite_night",
        re.compile(
            r"\b(?:acampamento|acamp\w*|barraca|tenda|fogueira|clareira|saco\s+de\s+dormir)\b",
            re.I,
        ),
    ),
    (
        "underground_garage",
        re.compile(
            r"\b(?:garagem\s+subterr[âa]nea|subsolo|estacionamento|vagas?\s+cobertas?|pilar(?:es)?\s+da\s+garagem)\b",
            re.I,
        ),
    ),
    (
        "security_room",
        re.compile(
            r"\b(?:sala\s+de\s+seguran[çc]a|sala\s+de\s+monitoramento|guarita|monitores|c[âa]meras\s+de\s+seguran[çc]a|\bcftv\b|turno\s+da\s+vigil[âa]ncia|central\s+de\s+monitoramento)\b",
            re.I,
        ),
    ),
    (
        "forest_night",
        re.compile(
            r"\b(?:floresta|mata|árvore|arvore|árvores|arvores|trilha|skinwalker|mato|bosque|serra|corpo-seco|cemitério|cemiterio)\b",
            re.I,
        ),
    ),
    (
        "empty_road",
        re.compile(
            r"(?:\bponto de ônibus\b|\bponto de onibus\b|\bterreno baldio\b|\b(?:estrada|rodovia|asfalto|rua|avenida|calçada|calcada|ônibus|onibus|carro|caminhão|caminhao|caminhonete|túnel|tunel|poste|farol|far[óo]is|setealem|setealém|varginha)\b)",
            re.I,
        ),
    ),
    (
        "stairwell",
        re.compile(
            r"(?:\b7º andar\b|\bsétimo andar\b|\bdesci as escadas\b|\b(?:escadaria|corta-fogo|lances\s+de\s+escada|duto)\b)",
            re.I,
        ),
    ),
    (
        "home_hallway",
        re.compile(
            r"\b(?:corredor\s+de\s+casa|hall\s+de\s+entrada|casa|apartamento|minha\s+m[ãa]e|meu\s+pai|meu\s+irm[ãa]o|minha\s+irm[ãa]|fam[íi]lia|pisadeira)\b",
            re.I,
        ),
    ),
    (
        "dark_corridor",
        re.compile(
            r"\b(?:corredor|prédio|predio|bloco|elevador|hospital|escritório|escritorio|lavanderia|turno|vigilância|vigilancia|fluorescente|recepção|recepcao)\b",
            re.I,
        ),
    ),
    (
        "abandoned_house",
        re.compile(
            r"\b(?:casa\s+abandonada|ru[íi]nas|t[áa]buas|tabuas|casebre|cabana\s+velha)\b",
            re.I,
        ),
    ),
]

_PROP_NOUN_MAP: tuple[tuple[re.Pattern[str], str], ...] = (
    (re.compile(r"\b(?:sof[áa]|sofa|poltrona)\b", re.I), "sofa"),
    (re.compile(r"\b(?:ma[çc]aneta|macaneta|fechadura)\b", re.I), "door_handle"),
    (re.compile(r"\b(?:porta|batente|fresta)\b", re.I), "door"),
    (re.compile(r"\b(?:copo|caneca|x[íi]cara|ta[çc]a)\b", re.I), "cup"),
    (re.compile(r"\b(?:tv|televis[ãa]o)\b", re.I), "tv"),
    (re.compile(r"\b(?:monitor|monitores|cftv|c[âa]meras?\s+de\s+seguran[çc]a)\b", re.I), "monitor"),
    (re.compile(r"\b(?:bancada|balc[ãa]o)\b", re.I), "counter"),
    (re.compile(r"\b(?:fogueira|chamas?)\b", re.I), "campfire"),
    (re.compile(r"\b(?:barraca|tenda)\b", re.I), "tent"),
    (re.compile(r"\b(?:farol|far[óo]is)\b", re.I), "headlights"),
    (re.compile(r"\b(?:celular|telefone)\b", re.I), "phone"),
    (re.compile(r"\b(?:cama|beliche|colch[ãa]o)\b", re.I), "bed"),
    (re.compile(r"\b(?:janela|vidra[çc]a|persiana|cortina)\b", re.I), "window"),
    (re.compile(r"\b(?:pia|lavabo|torneira)\b", re.I), "sink"),
    (re.compile(r"\b(?:espelho|reflexo)\b", re.I), "mirror"),
    (re.compile(r"\b(?:abajur|lumin[áa]ria)\b", re.I), "lamp"),
    (re.compile(r"\b(?:caixas?|papel[ãa]o)\b", re.I), "boxes"),
    (re.compile(r"\b(?:cadeira\s+de\s+balan[çc]o|balan[çc]o)\b", re.I), "chair"),
    (re.compile(r"\b(?:cordinha|l[âa]mpada\s+pendente|l[âa]mpada\s+do\s+teto)\b", re.I), "bulb"),
    (re.compile(r"\b(?:carro|caminhonete|ve[íi]culo|sed[ãa]|picape)\b", re.I), "car"),
    (re.compile(r"\b(?:[áa]rvore|[áa]rvores|arvore|arvores|tronco|mata)\b", re.I), "tree"),
)

_GROUP_NPC_RE = re.compile(
    r"\b(?:amigos?|colegas?|fam[íi]lia|meus\s+pais|nossos?\s+pais|irm[ãa]os?|irm[ãa]s?|"
    r"todos\s+n[óo]s|n[óo]s\s+(?:dois|tr[êe]s|quatro)|grupo|turma|jantar|visitas?|equipe)\b",
    re.I,
)

_COMMERCIAL_CONTEXT_RE = re.compile(
    r"\b(?:hospital|recep[çc][ãa]o|escrit[óo]rio|pr[ée]dio\s+comercial|corredor\s+comercial|ala\s+fechada|"
    r"garagem\s+subterr[âa]nea|estacionamento|turno\s+da\s+(?:noite|madrugada)|vigil[âa]ncia|guarda\s+noturno|"
    r"sala\s+de\s+(?:monitoramento|seguran[çc]a)|guarita|monitores|\bcftv\b|escada\s+de\s+emerg[êe]ncia|"
    r"lavanderia|loja|mercado|supermercado|empresa|f[áa]brica|dep[óo]sito|galp[ãa]o|placa\s+de\s+sa[íi]da|sa[íi]da\s+de\s+emerg[êe]ncia)\b",
    re.I,
)

_ABANDONED_RUIN_RE = re.compile(
    r"\b(?:casa\s+abandonada|casebre\s+abandonado|pr[ée]dio\s+abandonado|ru[íi]nas|t[áa]buas\s+pregadas)\b",
    re.I,
)

_EXPLORER_GEAR_RE = re.compile(
    r"\b(?:mochila|lanterna|acampamento|barraca|trilha|mata|floresta|rodovia|estrada|turno\s+da\s+madrugada)\b",
    re.I,
)

_3D_ACTION_PATTERNS: list[tuple[str, re.Pattern[str]]] = [
    (
        "panic_run",
        re.compile(
            r"(?:\batrás de mim\b|\batras de mim\b|\b(?:corri|correr|fugi|fugir|dispar|aceler|pânico|panico|persegu|horda|escap)\w*)",
            re.I,
        ),
    ),
    (
        "creep_zoom",
        re.compile(
            r"\b(?:olhos|vulto|sombra|silhueta|figura|parado|parada|imóvel|imovel|encarando|apareceu|paralis\w*|espelho|janela|fresta|clímax)\b",
            re.I,
        ),
    ),
    (
        "look_around",
        re.compile(
            r"\b(?:ouvi|barulho|sussurr\w*|estática|estatica|rádio|radio|lanterna|procur\w*|olhei|escutei|batida|batidas|rangido|passos|silêncio|silencio)\b",
            re.I,
        ),
    ),
]

_3D_TERROR_ENV_CYCLE = ("dark_corridor", "abandoned_house", "forest_night", "empty_road")


def _infer_3d_env_from_shot_name(shot_name: str) -> str:
    low = shot_name.lower()
    if any(k in low for k in ("forest", "woods", "camp", "skinwalker", "4x4", "pine")):
        return "forest_night"
    if any(k in low for k in ("road", "street", "bus", "car", "setealem", "truck")):
        return "empty_road"
    if any(k in low for k in ("stair", "escada", "zumbi")):
        return "stairwell"
    if any(k in low for k in ("corridor", "laundromat", "hallway", "garage")):
        return "dark_corridor"
    if any(k in low for k in ("house", "bed", "room", "pisadeira", "window", "couch")):
        return "abandoned_house"
    return ""


def _extract_required_props(narration: str) -> list[str]:
    """Extrai props obrigatórios citados explicitamente na narração em PT-BR."""
    props: list[str] = []
    for pat, prop_id in _PROP_NOUN_MAP:
        if pat.search(narration or "") and prop_id not in props:
            props.append(prop_id)
    return props


_EXPLICIT_LYING_IN_BED_RE = re.compile(
    r"\b(?:deitad[oa]\s+na\s+cama|estava\s+deitad[oa]|fiquei\s+deitad[oa]|"
    r"dormindo\s+na\s+cama|debaixo\s+do\s+cobertor|enrolad[oa]\s+no\s+cobertor|"
    r"na\s+cama\s+tentando\s+dormir)\b",
    re.I,
)

SCENE_TEMPLATES: dict[str, dict[str, object]] = {
    "protagonist_in_bed_hearing_noise": {
        "location_context": "bedroom_night",
        "environment_type": "bedroom_night",
        "camera_shot": "medium_character",
        "focus_prop": "bed",
        "prop_action": "idle_subtle",
        "character_outfit": "casual_home",
        "default_anim": "idle_nervous",
        "allow_entity": False,
    },
    "looking_out_window_at_yard": {
        "location_context": "bedroom_night",
        "environment_type": "bedroom_night",
        "camera_shot": "mirror_or_window_view",
        "focus_prop": "window",
        "prop_action": "idle_subtle",
        "character_outfit": "casual_home",
        "default_anim": "looking_out_window",
        "allow_entity": True,
    },
    "porch_night_watch": {
        "location_context": "front_porch_night",
        "environment_type": "porch_night",
        "camera_shot": "over_shoulder",
        "focus_prop": "porch",
        "prop_action": "idle_subtle",
        "character_outfit": "casual_home",
        "default_anim": "idle_nervous",
        "allow_entity": True,
    },
    "backyard_night_watch": {
        "location_context": "backyard_firepit",
        "environment_type": "backyard_firepit",
        "camera_shot": "medium_character",
        "focus_prop": "fence",
        "prop_action": "idle_subtle",
        "character_outfit": "casual_home",
        "default_anim": "idle_nervous",
        "allow_entity": True,
    },
    "walking_forest_flashlight": {
        "location_context": "forest_trail_night",
        "environment_type": "forest_night",
        "camera_shot": "over_shoulder",
        "focus_prop": "tree",
        "prop_action": "idle_subtle",
        "character_outfit": "explorer_night",
        "default_anim": "walk_cautious",
        "allow_entity": False,
    },
    "creature_peeking_trees": {
        "location_context": "forest_trail_night",
        "environment_type": "forest_night",
        "camera_shot": "entity_reveal",
        "focus_prop": "tree",
        "prop_action": "idle_subtle",
        "character_outfit": "explorer_night",
        "default_anim": "recoil_fear",
        "allow_entity": True,
    },
    "campsite_friends_fire": {
        "location_context": "campsite_forest",
        "environment_type": "campsite_forest",
        "camera_shot": "medium_character",
        "focus_prop": "campfire",
        "prop_action": "power_on_flicker",
        "character_outfit": "explorer_night",
        "default_anim": "idle_nervous",
        "allow_entity": True,
    },
    "car_headlights_empty_road": {
        "location_context": "empty_highway",
        "environment_type": "empty_highway",
        "camera_shot": "action_focus",
        "focus_prop": "car",
        "prop_action": "power_on_flicker",
        "character_outfit": "explorer_night",
        "default_anim": "walk_cautious",
        "allow_entity": True,
    },
    "door_handle_shaking_hallway": {
        "location_context": "bedroom_door",
        "environment_type": "bedroom_door",
        "camera_shot": "action_focus",
        "focus_prop": "door_handle",
        "prop_action": "vibrate_shake",
        "character_outfit": "casual_home",
        "default_anim": "recoil_fear",
        "allow_entity": False,
    },
    "hallway_transition_casual": {
        "location_context": "home_hallway",
        "environment_type": "home_hallway",
        "camera_shot": "over_shoulder",
        "focus_prop": "door",
        "prop_action": "creak_open",
        "character_outfit": "casual_home",
        "default_anim": "walk_cautious",
        "allow_entity": True,
    },
    "tv_static_living_room": {
        "location_context": "living_room_cozy",
        "environment_type": "living_room_cozy",
        "camera_shot": "action_focus",
        "focus_prop": "tv",
        "prop_action": "power_on_flicker",
        "character_outfit": "casual_home",
        "default_anim": "sitting_couch",
        "allow_entity": True,
    },
    "cup_sliding_kitchen": {
        "location_context": "kitchen_dining",
        "environment_type": "kitchen_dining",
        "camera_shot": "action_focus",
        "focus_prop": "cup",
        "prop_action": "slide_across",
        "character_outfit": "casual_home",
        "default_anim": "idle_nervous",
        "allow_entity": False,
    },
    "mirror_reflection_bathroom": {
        "location_context": "bathroom_mirror",
        "environment_type": "bathroom_mirror",
        "camera_shot": "mirror_or_window_view",
        "focus_prop": "mirror",
        "prop_action": "idle_subtle",
        "character_outfit": "casual_home",
        "default_anim": "idle_nervous",
        "allow_entity": True,
    },
    "attic_boxes_falling": {
        "location_context": "attic_or_storage",
        "environment_type": "attic_or_storage",
        "camera_shot": "action_focus",
        "focus_prop": "boxes",
        "prop_action": "topple_fall",
        "character_outfit": "casual_home",
        "default_anim": "recoil_fear",
        "allow_entity": True,
    },
    "security_monitors_shift": {
        "location_context": "night_shift_facility",
        "environment_type": "night_shift_facility",
        "camera_shot": "action_focus",
        "focus_prop": "monitor",
        "prop_action": "power_on_flicker",
        "character_outfit": "explorer_night",
        "default_anim": "idle_nervous",
        "allow_entity": True,
    },
}

_EXPLICIT_VISUAL_THREAT_RE = re.compile(
    r"(?:\b(?:skin\s*walker|crawler|wendigo|mimic\w*|imitador\w*|mim[ée]tic\w*|criatura|monstro|"
    r"homem[\s-]mariposa|mothman|espantalho|vulto|silhueta|fantasma|apari[çc][ãa]o|espectro|invasor|intruso|encapuzado|mascarado|"
    r"mulher\s+p[áa]lida|vestido\s+branco|pisadeira|seteal[ée]m|rastej\w*)\b|"
    r"\bolhos\s+(?:brilh\w*|vermelh\w*|amarel\w*|enormes|acesos|no\s+escuro|piscando)\b|"
    r"\b(?:vi|enxerguei|avistei|apareceu|estava)\s+(?:um|uma|o|a)?\s*(?:vulto|sombra|figura|silhueta|criatura|mulher|homem|algu[ée]m|estranho|coisa)\b|"
    r"\b(?:figura|sombra|homem|mulher|estranho|algu[ée]m)\s+(?:parad[oa]|im[óo]vel|olhando|encarando|espreitando|na\s+janela|na\s+porta|no\s+sof[áa]|no\s+quintal|at[r]?[áa]s\s+da\s+[áa]rvore|no\s+canto)\b|"
    r"\bat[r]?[áa]s\s+(?:da\s+[áa]rvore|do\s+vidro|de\s+mim)\b|"
    r"\breflexo\s+(?:se\s+mex\w*|sorr\w*|estranh\w*|diferente|at[r]?[áa]s)\b)",
    re.I,
)

_CREATURE_DETAIL_CUE_RE = re.compile(
    r"\b(?:altura|metros|galhada\w*|chifre\w*|asas?|olhos|dentes|garras|rosto|face|pele|pesco[çc]o|sorriso|"
    r"p[áa]lida|deformad\w*|enorme|at[r]?[áa]s\s+da\s+[áa]rvore|espreit\w*|balan[çc]\w*|p[êe]ndulo|badal\w*)\b",
    re.I,
)


def filter_props_by_biome(props: list[str], loc_ctx: str, env_type: str) -> list[str]:
    """Frente 3: garante isolamento estrito de props por bioma (sem poste na floresta, sem lanterna em casa)."""
    from src.project_manifest import FOREST_OUTDOOR_CONTEXTS, RESIDENTIAL_CONTEXTS

    is_forest = loc_ctx in FOREST_OUTDOOR_CONTEXTS or env_type in FOREST_OUTDOOR_CONTEXTS
    is_res = loc_ctx in RESIDENTIAL_CONTEXTS or env_type in RESIDENTIAL_CONTEXTS
    is_road = loc_ctx in ("empty_road", "empty_highway") or env_type in ("empty_road", "empty_highway")

    cleaned: list[str] = []
    for p in props:
        if p == "street_lamp" and (is_forest or not is_road):
            continue
        if p == "flashlight_beam" and is_res:
            continue
        if p not in cleaned:
            cleaned.append(p)
    return cleaned


def select_scene_template(
    narration: str,
    loc_ctx: str = "",
    horror_theme: str = "",
    has_visual_threat: bool = False,
    requested_template: str = "",
) -> str:
    """Seleciona ou valida um template de cena 3D sincronizado com os fatos da narração."""
    if requested_template in SCENE_TEMPLATES:
        tpl = SCENE_TEMPLATES[requested_template]
        if has_visual_threat and not tpl.get("allow_entity", True):
            # Se há ameaça visual explícita e o template não permite entidade, promove para o equivalente de observação
            if tpl["location_context"] in ("bedroom_night", "bedroom"):
                return "looking_out_window_at_yard"
            if tpl["location_context"] in ("forest_trail_night", "forest_trail", "forest_night"):
                return "creature_peeking_trees"
        return requested_template

    low = (narration or "").lower()
    if (
        re.search(r"\b(?:espelho|reflexo)\b", low)
        and not re.search(r"\b(?:retrovisor|carro|estrada|rodovia)\b", low)
        and loc_ctx in ("bathroom", "bathroom_mirror", "")
    ):
        return "mirror_reflection_bathroom"
    if loc_ctx in ("bathroom", "bathroom_mirror"):
        return "mirror_reflection_bathroom"
    if re.search(r"\b(?:s[óo]t[ãa]o|sotao|por[ãa]o|dep[óo]sito|caixas?)\b", low) or loc_ctx == "attic_or_storage":
        return "attic_boxes_falling"
    if loc_ctx in ("security_room", "night_shift_facility") or re.search(r"\b(?:monitores|\bcftv\b|guarita|seguran[çc]a|monitoramento)\b", low):
        return "security_monitors_shift"
    if loc_ctx in ("commercial_hallway", "dark_corridor", "underground_garage", "stairwell") or re.search(
        r"\b(?:corredor\s+comercial|ala\s+fechada|placa\s+de\s+sa[íi]da|garagem\s+subterr[âa]nea|escada\s+de\s+emerg[êe]ncia)\b",
        low,
    ):
        return "hallway_transition_casual"
    if loc_ctx in ("campsite_night", "campsite_forest") or re.search(r"\b(?:acampamento|barraca|fogueira)\b", low):
        return "campsite_friends_fire"
    if loc_ctx in ("empty_road", "empty_highway") or re.search(r"\b(?:carro|far[óo]is?|estrada|rodovia|dirigindo)\b", low):
        return "car_headlights_empty_road"
    if loc_ctx in ("forest_trail", "forest_trail_night", "forest_night") or re.search(r"\b(?:floresta|mata|trilha|[áa]rvore|pinheiro|pinheiros|bosque|tronco)\b", low):
        return "creature_peeking_trees" if has_visual_threat else "walking_forest_flashlight"
    if loc_ctx == "bedroom_door" or re.search(r"\b(?:ma[çc]aneta|fechadura|batidas?\s+na\s+porta|porta\s+do\s+quarto)\b", low):
        return "door_handle_shaking_hallway"
    if loc_ctx in ("kitchen", "kitchen_dining") or re.search(r"\b(?:cozinha|bancada)\b", low):
        return "cup_sliding_kitchen"
    if loc_ctx in ("living_room", "living_room_cozy") or re.search(r"\b(?:sof[áa]|sala|\btv\b|televis[ãa]o|abajur)\b", low):
        return "tv_static_living_room"
    if loc_ctx in ("porch_night", "front_porch_night") or (
        re.search(r"\b(?:varanda|alpendre|sacada|vizinho)\b", low) and loc_ctx not in ("bedroom", "bedroom_night")
    ):
        return "porch_night_watch"
    if loc_ctx == "backyard_firepit" or (
        re.search(r"\b(?:quintal|cerca|fundos\s+da\s+casa)\b", low)
        and loc_ctx not in ("bedroom", "bedroom_night", "living_room", "living_room_cozy")
    ):
        return "looking_out_window_at_yard" if re.search(r"\b(?:janela|vidro|cortina|olhei\s+para\s+fora)\b", low) else "backyard_night_watch"
    if re.search(r"\b(?:janela|olhei\s+para\s+fora)\b", low) and loc_ctx in ("bedroom", "bedroom_night", "living_room", "living_room_cozy", ""):
        return "looking_out_window_at_yard"
    if loc_ctx in ("bedroom", "bedroom_night") or re.search(r"\b(?:cama|quarto|deitad\w*|cobertor|acordei|dormindo)\b", low):
        return "looking_out_window_at_yard" if has_visual_threat else "protagonist_in_bed_hearing_noise"
    if loc_ctx == "home_hallway":
        return "hallway_transition_casual"
    return (
        ("creature_peeking_trees" if horror_theme == "skinwalker" and not loc_ctx else "looking_out_window_at_yard")
        if has_visual_threat
        else ("walking_forest_flashlight" if horror_theme == "skinwalker" else "protagonist_in_bed_hearing_noise")
    )


def _resolve_location_context(
    low: str,
    env_type: str,
    channel_key: str,
    horror_theme: str,
    prev_location: str = "",
    explicit_loc: str = "",
) -> tuple[str, str]:
    """Determina `(location_context, normalized_environment_type)` com catálogo modular genérico."""
    from src.project_manifest import ALLOWED_LOCATION_CONTEXTS, RESIDENTIAL_CONTEXTS

    if explicit_loc in ALLOWED_LOCATION_CONTEXTS:
        if explicit_loc in (
            "home_hallway", "living_room", "living_room_cozy", "kitchen", "kitchen_dining",
            "bedroom_door", "bedroom", "bedroom_night", "bathroom", "bathroom_mirror",
            "porch_night", "front_porch_night", "attic_or_storage", "backyard_firepit",
            "campsite_night", "campsite_forest", "underground_garage", "security_room",
            "night_shift_facility", "empty_road", "empty_highway",
        ):
            return explicit_loc, explicit_loc
        if explicit_loc == "residential_house":
            return explicit_loc, "home_hallway" if not _ABANDONED_RUIN_RE.search(low) else "abandoned_house"
        if explicit_loc == "commercial_hallway":
            return explicit_loc, "dark_corridor"
        if explicit_loc in ("forest_trail", "forest_trail_night"):
            return explicit_loc, "forest_night"

    if re.search(r"\b(?:s[óo]t[ãa]o|sotao|por[ãa]o|porao|dep[óo]sito|pilha\s+de\s+caixas|cadeira\s+de\s+balan[çc]o)\b", low):
        return "attic_or_storage", "attic_or_storage"
    if re.search(r"\b(?:banheiro|pia\s+do\s+banheiro|lavabo|chuveiro|espelho\s+do\s+banheiro)\b", low) or (
        re.search(r"\bespelho\b", low) and not re.search(r"\b(?:quarto|cama|sala|corredor|retrovisor|carro|estrada|rodovia)\b", low)
    ):
        return "bathroom_mirror", "bathroom_mirror"
    if re.search(r"\b(?:retrovisor|rodovia|estrada|acostamento)\b", low) and not re.search(r"\b(?:garagem|subsolo)\b", low):
        return "empty_highway", "empty_highway"
    if re.search(r"\b(?:garagem\s+subterr[âa]nea|subsolo|estacionamento\s*(?:subterr[âa]neo|coberto)?)\b", low):
        return "underground_garage", "underground_garage"
    if re.search(r"\b(?:sala\s+de\s+seguran[çc]a|sala\s+de\s+monitoramento|guarita|monitores|\bcftv\b|central\s+de\s+monitoramento|c[âa]meras\s+de\s+seguran[çc]a)\b", low):
        return "night_shift_facility", "night_shift_facility"
    if _COMMERCIAL_CONTEXT_RE.search(low) or (
        prev_location in ("commercial_hallway", "night_shift_facility", "security_room", "underground_garage")
        and re.search(r"\b(?:corredor|escada|porta|telefone|mesa|cadeira|vidro|janela)\b", low)
    ):
        if re.search(r"\b(?:garagem|far[óo]is|carro)\b", low):
            return "underground_garage", "underground_garage"
        return "commercial_hallway", ("stairwell" if env_type == "stairwell" else "commercial_hallway")
    if re.search(
        r"(?:ma[çc]aneta|fechadura|batidas?\s+na\s+porta|porta\s+do\s+(?:meu\s+)?quarto|"
        r"porta\s+entreaberta|fresta\s+da\s+porta|tranc\w+\s+a\s+porta|porta\s+(?:se\s+)?abr)",
        low,
    ):
        return "bedroom_door", "bedroom_door"
    if re.search(r"\b(?:cozinha|bancada|ilha|geladeira|fog[ãa]o|banqueta)\b", low) or (
        re.search(r"\b(?:copo|caneca|x[íi]cara)\b", low) and not re.search(r"\b(?:quarto|cama|sala|varanda)\b", low)
    ):
        return "kitchen", "kitchen"
    if re.search(r"\b(?:sof[áa]|sofa|sala\s+de\s+estar|na\s+sala|da\s+sala|abajur|poltrona|televis[ãa]o|\btv\b)\b", low):
        return "living_room", "living_room"
    if re.search(r"\b(?:quarto|cama|beliche|cobertor|len[çc]ol|travesseiro|deitad[oa])\b", low):
        return "bedroom_night", "bedroom_night"
    if re.search(r"\b(?:quintal|cerca\s+de\s+madeira|fundos\s+da\s+casa)\b", low):
        return "backyard_firepit", "backyard_firepit"
    if re.search(r"\b(?:varanda|alpendre|sacada|vizinho|frente\s+de\s+casa)\b", low):
        return "front_porch_night", "porch_night"
    if re.search(r"\b(?:acampamento|acamp\w*|barraca|tenda|fogueira|clareira)\b", low):
        return "campsite_night", "campsite_night"

    has_home_cue = bool(
        re.search(
            r"\b(?:casa|apartamento|cozinha|corredor|escada|m[ãa]e|pai|irm[ãa]o|irm[ãa]|"
            r"fam[íi]lia|porta|janela|quarto|sala|espelho)\b",
            low,
        )
    )
    if env_type == "forest_night":
        return "forest_trail", "forest_night"
    if env_type in ("campsite_night", "empty_road", "kitchen", "underground_garage", "security_room", "bathroom", "bedroom_door", "living_room", "bedroom", "porch_night", "home_hallway"):
        return env_type, env_type
    if has_home_cue or (prev_location in RESIDENTIAL_CONTEXTS and not _EXPLORER_GEAR_RE.search(low)):
        if _ABANDONED_RUIN_RE.search(low):
            return "residential_house", "abandoned_house"
        return "home_hallway", "home_hallway"
    if env_type == "abandoned_house":
        if _ABANDONED_RUIN_RE.search(low):
            return "residential_house", "abandoned_house"
        return "living_room", "living_room"
    if env_type in ("dark_corridor", "stairwell"):
        if channel_key == "apocalipse" or _COMMERCIAL_CONTEXT_RE.search(low):
            return "commercial_hallway", env_type
        if horror_theme == "assombracao" and not _COMMERCIAL_CONTEXT_RE.search(low):
            return "living_room", "living_room"
        return "commercial_hallway", env_type
    if horror_theme == "skinwalker":
        return "forest_trail", "forest_night"
    return "living_room", "living_room"


def plan_3d_scene_metadata(
    narration: str,
    channel_key: str = "terror",
    scene_idx: int = 1,
    total_scenes: int = 1,
    chapter_role: str = "",
    prev_env: str = "",
    prev_action: str = "",
    prev_shot: str = "",
    prev_location: str = "",
    shot_config: dict | None = None,
    horror_theme: str = "",
    protagonist_profile: dict | None = None,
) -> dict[str, object]:
    """Mapeia uma cena PT-BR e seu tema para metadados 3D modulares (`PropFactory3D` + `EntityFactory3D`)."""
    from src.project_manifest import (
        ALLOWED_ANIM_STATES,
        ALLOWED_CAMERA_ACTIONS,
        ALLOWED_CAMERA_MODES,
        ALLOWED_CAMERA_SHOTS,
        ALLOWED_CHARACTER_TYPES,
        ALLOWED_ENTITIES,
        ALLOWED_ENVIRONMENTS,
        ALLOWED_LIGHTING_MOODS,
        RESIDENTIAL_CONTEXTS,
    )

    cfg = shot_config if isinstance(shot_config, dict) else {}
    low = (narration or "").lower()

    # 1. Ambiente 3D procedural + location_context + scene_template sincronizado
    requested_tpl = str(cfg.get("scene_template", "")).strip()
    tpl_data = SCENE_TEMPLATES.get(requested_tpl, {})

    env_type = str(cfg.get("environment_type", "")).strip()
    if env_type not in ALLOWED_ENVIRONMENTS:
        env_type = ""
        if cfg.get("shot"):
            env_type = _infer_3d_env_from_shot_name(str(cfg["shot"]))
        if not env_type:
            for cand_env, pat in _3D_ENV_PATTERNS:
                if pat.search(low):
                    env_type = cand_env
                    break
        if not env_type and tpl_data.get("environment_type") in ALLOWED_ENVIRONMENTS:
            env_type = str(tpl_data["environment_type"])
        if not env_type and cfg.get("env_id"):
            env_type = _infer_3d_env_from_shot_name(str(cfg["env_id"]))
        if not env_type:
            if prev_env in ALLOWED_ENVIRONMENTS:
                env_type = prev_env
            elif horror_theme == "skinwalker":
                env_type = "forest_night" if scene_idx % 3 != 0 else "empty_road"
            elif horror_theme == "assombracao":
                env_type = "bedroom_night" if scene_idx % 2 == 1 else "living_room"
            elif channel_key == "apocalipse":
                env_type = "dark_corridor"
            elif channel_key == "lendas":
                env_type = "forest_night"
            elif channel_key == "relatos":
                env_type = "home_hallway"
            else:
                env_type = _3D_TERROR_ENV_CYCLE[(max(1, scene_idx) - 1) % len(_3D_TERROR_ENV_CYCLE)]

    explicit_loc = str(cfg.get("location_context", "")).strip()
    loc_ctx, env_type = _resolve_location_context(
        low=low,
        env_type=env_type,
        channel_key=channel_key,
        horror_theme=horror_theme,
        prev_location=prev_location,
        explicit_loc=explicit_loc,
    )
    is_residential = loc_ctx in RESIDENTIAL_CONTEXTS
    is_exit_allowed = loc_ctx in ("commercial_hallway", "night_shift_facility")
    has_exit_sign = bool(cfg.get("has_exit_sign", False)) if is_exit_allowed else False
    if is_exit_allowed and "has_exit_sign" not in cfg:
        has_exit_sign = True

    # 2. Figurino e equipamentos (casa casual STRICTAMENTE SEM mochila/lanterna vs explorador noturno)
    if is_residential:
        outfit = "casual_home"
        has_backpack = False
        has_flashlight = False
    else:
        outfit = "explorer_night"
        has_backpack = not bool(re.search(r"\b(?:sem\s+mochila|pijama|descal[çc]o)\b", low))
        has_flashlight = True

    # 3. Props obrigatórios e ação genérica de objeto (`prop_action`)
    required_props = _extract_required_props(narration)
    if loc_ctx == "bedroom_door":
        for p in ("door", "door_handle"):
            if p not in required_props:
                required_props.append(p)
    elif loc_ctx == "living_room" and "sofa" not in required_props:
        required_props.append("sofa")
    elif loc_ctx == "kitchen" and "counter" not in required_props:
        required_props.append("counter")
    elif loc_ctx == "bedroom" and "bed" not in required_props:
        required_props.append("bed")
    elif loc_ctx in ("bathroom", "bathroom_mirror"):
        for p in ("sink", "mirror"):
            if p not in required_props:
                required_props.append(p)
    elif loc_ctx == "attic_or_storage":
        for p in ("boxes", "bulb"):
            if p not in required_props:
                required_props.append(p)
    elif loc_ctx == "backyard_firepit":
        for p in ("campfire", "fence"):
            if p not in required_props:
                required_props.append(p)
    elif loc_ctx in ("campsite_night", "campsite_forest") and "campfire" not in required_props:
        required_props.append("campfire")
    elif loc_ctx in ("security_room", "night_shift_facility") and "monitor" not in required_props:
        required_props.append("monitor")
    elif loc_ctx == "underground_garage" and "car" not in required_props:
        required_props.append("car")

    prop_action = str(cfg.get("prop_action", "")).strip()
    if not prop_action:
        if re.search(r"\b(?:ca[íi]r\w*|caiu|desab\w*|derrub\w*|tomb\w*)\b", low) and "boxes" in required_props:
            prop_action = "topple_fall"
        elif re.search(r"\b(?:balan[çc]\w*|oscil\w*|pendurad\w*|cordinha|cadeira\s+de\s+balan[çc]o)\b", low):
            prop_action = "swing_or_rock"
        elif re.search(
            r"\b(?:desliz\w*|escorreg\w*|arrast\w*\s+sozinh|moveu\s+sozinh|escorregou\s+pela\s+(?:bancada|mesa))\b",
            low,
        ):
            prop_action = "slide_across"
        elif re.search(
            r"(?:porta\s+(?:se\s+)?abr\w*|abrindo\s+devagar|abriu\s+sozinh\w*|rang\w*\s+(?:ao\s+)?abrir|"
            r"\bfresta\s+da\s+porta\b|entreaberta\s+sozinha)",
            low,
        ):
            prop_action = "creak_open"
        elif re.search(
            r"(?:(?:far[óo]is?|tv|televis[ãa]o|monitor(?:es)?|tela|l[âa]mpada)\s+(?:acend\w*|pisc\w*|lig\w*)|"
            r"pisc\w*\s+sozinh|acendeu\s+sozinh|est[áa]tica\s+na\s+tela)",
            low,
        ):
            prop_action = "power_on_flicker"
        elif "door_handle" in required_props or re.search(
            r"(?:ma[çc]aneta\s+(?:trem\w*|gir\w*|mex\w*|vibr\w*)|batidas?\s+na\s+porta|"
            r"tent\w+\s+abrir\s+a\s+porta|celular\s+vibr\w*|\bvibr\w+\s+na\s+mesa\b)",
            low,
        ):
            prop_action = "vibrate_shake"
        elif "door" in required_props and loc_ctx == "bedroom_door":
            prop_action = "vibrate_shake"

    focus_prop = str(cfg.get("focus_prop", "")).strip()
    if not focus_prop:
        for priority_prop in (
            "door_handle",
            "cup",
            "headlights",
            "tv",
            "monitor",
            "phone",
            "mirror",
            "boxes",
            "bulb",
            "chair",
            "campfire",
            "sofa",
            "bed",
            "sink",
            "window",
            "car",
            "door",
            "lamp",
            "counter",
            "tent",
            "tree",
        ):
            if priority_prop in required_props:
                focus_prop = priority_prop
                break

    # 4. Ação de câmera base
    cam_action = str(cfg.get("camera_action", "")).strip()
    if cam_action not in ALLOWED_CAMERA_ACTIONS:
        cam_action = ""
        for cand_act, pat in _3D_ACTION_PATTERNS:
            if pat.search(low):
                cam_action = cand_act
                break
        if not cam_action:
            if chapter_role in ("cold_open", "act_3") and scene_idx % 3 == 0:
                cam_action = "creep_zoom"
            else:
                cam_action = "look_around" if prev_action == "walk_forward" else "walk_forward"
        if cam_action == "walk_forward" and prev_action == "walk_forward":
            cam_action = "look_around"
        elif cam_action == "look_around" and prev_action == "look_around" and not _3D_ACTION_PATTERNS[2][1].search(low):
            cam_action = "walk_forward"

    # 5. Clima de iluminação
    lighting_mood = str(cfg.get("lighting_mood", "")).strip()
    if lighting_mood not in ALLOWED_LIGHTING_MOODS:
        if not is_residential and (
            re.search(r"\b(?:emergência|emergencia|alerta|sirene|alarme|corta-fogo|garagem|apocalipse)\b", low)
            or (channel_key == "apocalipse" and env_type in ("stairwell", "dark_corridor"))
        ):
            lighting_mood = "emergency_red"
        elif is_residential:
            if re.search(r"\b(?:breu|escuridão|escuridao|apagaram|sem luz|escuro absoluto|luzes?\s+apagad)\b", low):
                lighting_mood = "pitch_dark"
            elif loc_ctx == "bathroom" and re.search(r"\b(?:pisc\w*|fluorescente|l[âa]mpada\s+fraca)\b", low):
                lighting_mood = "fluorescent_flicker"
            elif re.search(r"\b(?:abajur|sala|corredor|quarto|casa|varanda|sof[áa]|porta)\b", low) and not re.search(
                r"\b(?:luar|janela\s+azul|lua)\b", low
            ):
                lighting_mood = "warm_domestic"
            else:
                lighting_mood = "cold_moonlight"
        elif re.search(r"\b(?:corredor|fluorescente|hospital|bloco|escritório|escritorio|lavanderia|monitor|câmera|camera|prédio|predio)\b", low):
            lighting_mood = "fluorescent_flicker"
        elif env_type == "empty_road" or re.search(r"\b(?:poste|farol|rodovia|rua|túnel|tunel)\b", low):
            lighting_mood = "sodium_amber"
        elif re.search(r"\b(?:breu|escuridão|escuridao|apagaram|sem luz|escuro absoluto)\b", low):
            lighting_mood = "pitch_dark"
        else:
            lighting_mood = "cold_moonlight"

    # 6. Entidade visual estritamente condicionada à presença explícita na narração (ZERO fallback aleatório)
    has_explicit_visual_threat = bool(_EXPLICIT_VISUAL_THREAT_RE.search(low)) and chapter_role != "cta"
    scene_template = select_scene_template(
        narration=narration,
        loc_ctx=loc_ctx,
        horror_theme=horror_theme,
        has_visual_threat=has_explicit_visual_threat,
        requested_template=requested_tpl,
    )
    tpl_spec = SCENE_TEMPLATES.get(scene_template, {})
    if not prop_action and tpl_spec.get("prop_action"):
        prop_action = str(tpl_spec["prop_action"])
    if not focus_prop and tpl_spec.get("focus_prop"):
        focus_prop = str(tpl_spec["focus_prop"])
    if focus_prop and focus_prop not in required_props:
        required_props.append(focus_prop)
    required_props = filter_props_by_biome(required_props, loc_ctx, env_type)
    if focus_prop and focus_prop not in required_props:
        focus_prop = required_props[0] if required_props else ""

    entity = str(cfg.get("entity", "")).strip()
    if not has_explicit_visual_threat:
        entity = "none"
    elif entity not in ALLOWED_ENTITIES or entity == "none":
        if re.search(r"(?:olhos brilh|olhos vermelhos|olhos enormes|olhos acesos|\b(?:skin\s*walker|criatura|monstro|imitador\w*|mim[ée]tic\w*|corpo-seco|zumbi|infectad\w*)\b)", low):
            entity = "both"
        elif re.search(r"(?:\bat[r]?[áa]s da porta\b|\bhomem parado\b|\balgu[ée]m parado\b|\b(?:vulto|sombra|figura|silhueta|estranho|intruso|invasor|encapuzado|mascarado|pisadeira|seteal[ée]m|espreit\w*|mulher\s+p[áa]lida)\b)", low):
            entity = "tall_silhouette"
        else:
            entity = "glowing_eyes"

    # 7. Enquadramento orientado à ação (`action_focus`, `medium_character`, `over_shoulder`, `entity_reveal`)
    cam_shot = str(cfg.get("camera_shot", "") or tpl_spec.get("camera_shot", "")).strip()
    has_group_cue = bool(_GROUP_NPC_RE.search(low))
    if re.search(r"\b(?:quatro\s+amigos|n[óo]s\s+quatro|4\s+amigos)\b", low):
        npc_count = 4
    elif re.search(r"\b(?:tr[êe]s\s+amigos|n[óo]s\s+tr[êe]s|3\s+amigos|meus\s+pais)\b", low):
        npc_count = 3
    elif has_group_cue:
        npc_count = 3 if loc_ctx in ("campsite_night", "campsite_forest", "kitchen", "living_room") else 2
    else:
        npc_count = 0
    group_mode = bool(cfg.get("group_mode", has_group_cue and npc_count >= 2))

    has_supernatural_reveal = has_explicit_visual_threat
    has_creature_detail_cue = has_explicit_visual_threat and bool(_CREATURE_DETAIL_CUE_RE.search(low))
    has_mirror_window_cue = bool(re.search(r"\b(?:espelho|reflexo|janela|vidra[çc]a)\b", low)) and not (
        prop_action in ("slide_across", "vibrate_shake", "topple_fall", "power_on_flicker")
    )
    if cam_shot not in ALLOWED_CAMERA_SHOTS or (cam_shot in ("entity_reveal", "creature_detail") and not has_explicit_visual_threat):
        if has_creature_detail_cue and prev_shot != "creature_detail":
            cam_shot = "creature_detail"
        elif has_mirror_window_cue and prev_shot != "mirror_or_window_view":
            cam_shot = "mirror_or_window_view"
        elif prop_action in ("slide_across", "vibrate_shake", "swing_or_rock", "power_on_flicker", "topple_fall", "creak_open", "slide_object", "vibrate_object", "handle_shake", "light_or_screen_flash", "door_creak_open") or (
            focus_prop in ("door_handle", "cup", "tv", "monitor", "headlights", "boxes", "bulb", "chair", "mirror", "sink", "window", "car", "campfire", "grandfather_clock", "porcelain_doll", "antique_music_box")
            and re.search(r"\b(?:ma[çc]aneta|trem\w*|vibr\w*|desliz\w*|escorreg\w*|copo|caneca|tv|televis[ãa]o|monitor|far[óo]is?|caixas?|cordinha|l[âa]mpada|espelho|pia|janela|batida|fresta|abajur|fogueira|abriu|caiu|balan[çc]|rel[óo]gio|p[êe]ndulo|badal\w*|boneca|caixinha)\b", low)
        ):
            cam_shot = "action_focus"
        elif has_supernatural_reveal:
            cam_shot = "creature_detail" if has_creature_detail_cue else "entity_reveal"
        elif cam_action == "look_around" and re.search(r"\b(?:ouvi|barulho|sussurr|olhei|escutei|sil[êe]ncio|escuro)\b", low):
            cam_shot = "pov_look"
        elif re.search(r"\b(?:caminh\w*|andando|andei|fui\s+at[ée]|entrei|subi|desci|atravessei|aproximei|corri|correndo|dirigi|fomos)\b", low):
            cam_shot = "over_shoulder"
        else:
            cam_shot = "medium_character"

    if prev_shot and cam_shot == prev_shot:
        alt_base = {
            "over_shoulder": ["medium_character", "action_focus", "pov_look", "mirror_or_window_view"],
            "medium_character": ["over_shoulder", "action_focus", "pov_look", "mirror_or_window_view"],
            "action_focus": ["pov_look", "medium_character", "over_shoulder", "mirror_or_window_view"],
            "mirror_or_window_view": ["action_focus", "medium_character", "over_shoulder", "pov_look"],
            "prop_closeup": ["medium_character", "over_shoulder", "action_focus", "pov_look"],
            "entity_reveal": ["creature_detail", "action_focus", "medium_character", "over_shoulder"],
            "creature_detail": ["over_shoulder", "action_focus", "medium_character", "pov_look"],
            "pov_look": ["medium_character", "over_shoulder", "action_focus"],
        }.get(cam_shot, ["medium_character", "over_shoulder", "action_focus", "pov_look"])
        if has_explicit_visual_threat:
            alt_base = ["creature_detail"] + alt_base + ["entity_reveal"]
        for cand_shot in alt_base:
            if cand_shot != prev_shot:
                cam_shot = cand_shot
                break

    cam_mode = str(cfg.get("camera_mode", "")).strip()
    if cam_mode not in ALLOWED_CAMERA_MODES or cam_mode != cam_shot:
        if cam_shot in ("entity_reveal", "creature_detail") and re.search(
            r"(?:bem na minha frente|\bpulou\b|\bavan[çc]ou\b|\bsaltou\b|\bgritou\b|correu na minha dire[çc][ãa]o|\batacou\b)",
            low,
        ):
            cam_mode = "jumpscare_zoom"
        else:
            cam_mode = cam_shot

    # 8. Personagens articulados coerentes com o ambiente e figurino (inclui entidades geradas registradas)
    from src.asset_registry import AssetRegistry
    _reg = AssetRegistry()
    raw_chars = cfg.get("characters")
    characters: list[dict] = []
    if isinstance(raw_chars, list) and raw_chars:
        for ch in raw_chars:
            ctype_cand = str(ch.get("type", "")) if isinstance(ch, dict) else ""
            valid_type = ctype_cand in ALLOWED_CHARACTER_TYPES or _reg.has_asset(ctype_cand, "entity")
            if (
                isinstance(ch, dict)
                and valid_type
                and ch.get("anim") in ALLOWED_ANIM_STATES
            ):
                clean_ch = dict(ch)
                if clean_ch.get("role") == "protagonist" or clean_ch["type"] in ("protagonist", "female_casual", "male_casual", "explorer_hiker", "ranger_guard"):
                    clean_ch["outfit"] = outfit
                    clean_ch["has_backpack"] = False if is_residential else bool(clean_ch.get("has_backpack", has_backpack))
                    clean_ch["has_flashlight"] = False if is_residential else bool(clean_ch.get("has_flashlight", has_flashlight))
                    if protagonist_profile and protagonist_profile.get("hair"):
                        clean_ch["hair"] = str(protagonist_profile["hair"])
                characters.append(clean_ch)

    if not characters and cam_mode not in ("pov", "pov_look"):
        prof = protagonist_profile or {}
        if is_residential:
            prot_type = "female_casual" if prof.get("gender") == "female" else "male_casual"
        elif loc_ctx in ("security_room", "night_shift_facility", "underground_garage"):
            prot_type = "ranger_guard"
        else:
            cand_p = str(prof.get("character_type") or "explorer_hiker")
            prot_type = "explorer_hiker" if cand_p in ("male_casual", "female_casual") else cand_p
        if is_residential and prot_type in ("explorer_hiker", "ranger_guard"):
            prot_type = "female_casual" if prof.get("gender") == "female" else "male_casual"

        if cam_shot in ("prop_closeup", "action_focus") and prop_action in ("handle_shake", "vibrate_object", "vibrate_shake"):
            prot_anim = "recoil_fear"
        elif cam_shot == "medium_character":
            if loc_ctx in ("bedroom", "bedroom_night") and _EXPLICIT_LYING_IN_BED_RE.search(low) and not re.search(r"\b(?:janela|olhei\s+para\s+fora|levantei)\b", low):
                prot_anim = "lying_bed"
            elif re.search(r"\b(?:atr[áa]s|virei|olhei\s+para\s+tr[áa]s|passos|cham\w+)\b", low):
                prot_anim = "look_back"
            elif "window" in required_props:
                prot_anim = "looking_out_window"
            elif loc_ctx == "bedroom_door":
                prot_anim = "recoil_fear"
            elif loc_ctx in ("living_room", "living_room_cozy") and re.search(r"\b(?:sof[áa]|sentad\w*)\b", low):
                prot_anim = "sitting_couch"
            else:
                cand_def = str(tpl_spec.get("default_anim", "idle_nervous"))
                prot_anim = "idle_nervous" if cand_def in ("lying_bed", "lying_sofa") else cand_def
        elif cam_action == "panic_run":
            prot_anim = "panic_run"
        elif cam_action == "creep_zoom":
            prot_anim = "walk_cautious"
        elif cam_action == "look_around":
            prot_anim = "look_back"
        else:
            prot_anim = "walk_cautious"

        is_tight_object_focus = cam_shot in ("prop_closeup", "action_focus", "mirror_or_window_view") and focus_prop in (
            "door_handle",
            "cup",
            "phone",
            "mirror",
            "tv",
            "monitor",
            "headlights",
            "door",
            "boxes",
            "bulb",
        )
        if cam_shot in ("medium_character", "over_shoulder") or (
            cam_shot in ("prop_closeup", "action_focus") and not is_tight_object_focus
        ):
            characters.append(
                {
                    "type": prot_type,
                    "role": "protagonist",
                    "anim": prot_anim,
                    "outfit": outfit,
                    "hair": str(prof.get("hair", "long" if prot_type == "female_casual" else "short")),
                    "has_backpack": has_backpack,
                    "has_flashlight": has_flashlight,
                }
            )

        has_sofa_pose = loc_ctx in ("living_room", "living_room_cozy") or "sofa" in required_props
        has_npc_cue = group_mode or bool(
            re.search(
                r"\b(?:amigo|companheiro|vigia|guarda|motorista|atendente|colega|irm[ãa]o?|pai|m[ãa]e|marido|esposa|fam[íi]lia)\b",
                low,
            )
        )
        has_skin_cue = bool(
            re.search(r"\b(?:skin\s*walker|mimic\w*|imitador\w*|criatura|crawler|rastej\w*|galhada)\b", low)
        )
        # REGRA ESTRITA: ameaça/monstro/fantasma APENAS quando o trecho cita presença visual explícita!
        needs_threat = has_explicit_visual_threat or has_npc_cue
        if cam_shot in ("prop_closeup", "action_focus") and prop_action in (
            "handle_shake", "vibrate_object", "vibrate_shake", "slide_object", "slide_across",
            "light_or_screen_flash", "power_on_flicker", "door_creak_open", "creak_open", "topple_fall",
        ) and not group_mode and not has_explicit_visual_threat:
            needs_threat = False
            entity = "none"
        if needs_threat and chapter_role != "cta":
            if group_mode and not has_explicit_visual_threat:
                for g_i in range(min(4, max(2, npc_count))):
                    characters.append(
                        {
                            "type": "partner_or_friend",
                            "anim": "idle_nervous" if g_i % 2 == 0 else "look_back",
                            "outfit": outfit,
                            "has_backpack": False if is_residential else (g_i == 0 and has_backpack),
                            "has_flashlight": False if is_residential else (g_i == 0 and has_flashlight),
                        }
                    )
            elif not has_explicit_visual_threat and has_npc_cue:
                characters.append(
                    {
                        "type": "partner_or_friend",
                        "anim": "idle_nervous",
                        "outfit": outfit,
                        "has_backpack": False if is_residential else has_backpack,
                        "has_flashlight": False if is_residential else has_flashlight,
                    }
                )
            elif has_explicit_visual_threat:
                # Mapeamento estrito e fiel ao substantivo da narração (ZERO fallback aleatório para fantasma/monstro)
                if re.search(r"\b(?:espelho|reflexo)\b", low):
                    threat_type = "mirror_reflection_entity"
                elif re.search(r"\b(?:teto|canto\s+do\s+teto|acima\s+de\s+mim|em\s+cima\s+da\s+cama)\b", low):
                    threat_type = "ceiling_corner_entity"
                elif re.search(r"\b(?:imitador\w*|mim[ée]tic\w*|minha\s+voz|mesma\s+cara|minha\s+c[óo]pia)\b", low):
                    threat_type = "mimic_doppleganger"
                elif re.search(r"\b(?:rastej\w*|quatro\s+patas|crawler)\b", low):
                    threat_type = "crawler_quadruped"
                elif re.search(r"\b(?:m[áa]scara|mascarado)\b", low):
                    threat_type = "masked_intruder"
                elif re.search(r"\b(?:capuz|encapuzado|perseguidor|invasor|intruso|stalker)\b", low):
                    threat_type = "hooded_stalker"
                elif re.search(r"\b(?:estranho|homem\s+parado)\b", low):
                    threat_type = "creepy_stranger"
                elif re.search(r"\b(?:mulher\s+p[áa]lida|vestido\s+branco|fantasma\s+feminina|apari[çc][ãa]o|fantasma|espectro)\b", low):
                    threat_type = "pale_woman_ghost"
                elif has_skin_cue or (not is_residential and horror_theme == "skinwalker" and re.search(r"\b(?:olhos|vulto|criatura|at[r]?[áa]s\s+da\s+[áa]rvore)\b", low)):
                    threat_type = "skinwalker_biped"
                else:
                    threat_type = "shadow_person"

                if has_sofa_pose and re.search(r"\b(?:deitad\w*|cochil\w*|esticad\w*|sof[áa])\b", low):
                    threat_anim = "lying_bed" if re.search(r"\b(?:deitad\w*|esticad\w*)\b", low) else "sitting_couch"
                elif cam_action == "panic_run" or cam_mode == "jumpscare_zoom" or re.search(
                    r"(?:correu na minha dire[çc][ãa]o|\bavan[çc]ou\b|\bpulou\b|\bsaltou\b|\batacou\b)",
                    low,
                ):
                    threat_anim = "sprint_charge"
                elif threat_type == "crawler_quadruped":
                    threat_anim = "stalk_crawl"
                elif threat_type in ("hooded_stalker", "creepy_stranger", "masked_intruder") and re.search(r"\b(?:bat\w*|vidro|janela|porta)\b", low):
                    threat_anim = "knock_window_door"
                elif re.search(r"(?:\bde costas\b|virou a cabe[çc]a|olhou para tr[áa]s|olhou devagar)", low):
                    threat_anim = "turn_head_slow"
                elif re.search(r"(?:\bespreit\w*\b|atr[áa]s da [áa]rvore|atr[áa]s da porta|\bna janela\b|\bentreaberta\b|\bfresta\b|\bescond\w*\b)", low):
                    threat_anim = "lurk_peek"
                elif threat_type in ("pale_woman_ghost", "mirror_reflection_entity"):
                    threat_anim = "float_hover"
                else:
                    threat_anim = "stand_staring" if threat_type in ("hooded_stalker", "masked_intruder", "creepy_stranger") else "idle_nervous"

                t_entry: dict[str, object] = {"type": threat_type, "anim": threat_anim}
                if threat_type in ("skinwalker_biped", "skinwalker_creature"):
                    t_entry["has_antlers"] = env_type in ("forest_night", "forest_trail_night", "empty_road", "empty_highway", "campsite_night", "campsite_forest")
                characters.append(t_entry)

    return {
        "scene_template": scene_template,
        "environment_type": env_type,
        "location_context": loc_ctx,
        "character_outfit": outfit,
        "camera_action": cam_action,
        "camera_shot": cam_shot,
        "lighting_mood": lighting_mood,
        "entity": entity,
        "camera_mode": cam_mode,
        "focus_prop": focus_prop,
        "required_props": required_props,
        "prop_action": prop_action,
        "has_backpack": has_backpack,
        "has_exit_sign": has_exit_sign,
        "npc_count": npc_count,
        "group_mode": group_mode,
        "characters": characters,
    }


def _canonical_env_group(loc_or_env: str) -> str:
    """Normaliza aliases de ambiente para detectar repetições consecutivas reais."""
    s = (loc_or_env or "").strip()
    aliases = {
        "forest_night": "forest_trail_night",
        "forest_trail": "forest_trail_night",
        "campsite_night": "campsite_forest",
        "empty_road": "empty_highway",
        "living_room": "living_room_cozy",
        "bedroom": "bedroom_night",
        "kitchen": "kitchen_dining",
        "bathroom": "bathroom_mirror",
        "porch_night": "front_porch_night",
        "security_room": "night_shift_facility",
        "dark_corridor": "commercial_hallway",
    }
    return aliases.get(s, s)


def plan_visual_storyboard_with_gemini(
    scenes: list[Any],
    horror_theme: str = "",
    protagonist_profile: dict | None = None,
    available_assets: dict[str, list[str]] | None = None,
) -> list[dict] | None:
    """Diretor Visual via Gemini: planeja progressão espacial, planos de câmera, props ativos e animações variadas."""
    import json
    import src.config as _cfg
    from src.asset_registry import NATIVE_ENTITY_SET, NATIVE_PROP_SET, AssetRegistry
    from src.gemini_client import _call_gemini_with_retry

    if not _cfg.GEMINI_API_KEY or not scenes:
        return None

    try:
        from google.genai import types
    except Exception:
        return None

    if available_assets is None:
        reg = AssetRegistry()
        gen_props = sorted(reg.list_generated_assets("prop").keys())
        gen_ents = sorted(reg.list_generated_assets("entity").keys())
        available_assets = {
            "props": sorted(NATIVE_PROP_SET | set(gen_props)),
            "entities": sorted(NATIVE_ENTITY_SET | set(gen_ents)),
        }

    scene_lines: list[str] = []
    for idx, sc in enumerate(scenes, start=1):
        narr = sc if isinstance(sc, str) else getattr(sc, "narration", str(sc))
        scene_lines.append(f"Cena {idx}: {str(narr).strip()}")

    prof_desc = json.dumps(protagonist_profile or {}, ensure_ascii=False)
    prompt = (
        f"Tema de terror: {horror_theme or 'geral'}\n"
        f"Perfil fixo do protagonista: {prof_desc}\n"
        f"Props disponíveis no catálogo: {', '.join(available_assets.get('props', []))}\n"
        f"Entidades disponíveis no catálogo: {', '.join(available_assets.get('entities', []))}\n\n"
        "Roteiro completo cena a cena:\n"
        + "\n".join(scene_lines)
        + "\n\n"
        "Retorne APENAS JSON válido no formato:\n"
        '{"storyboard": [{"index": 1, "environment_type": "...", "location_context": "...", '
        '"camera_shot": "...", "camera_action": "...", "required_props": ["..."], '
        '"focus_prop": "...", "prop_action": "...", '
        '"characters": [{"type": "...", "role": "protagonist", "anim": "..."}]}]}\n\n'
        "REGRAS RÍGIDAS DE DIREÇÃO:\n"
        "1. PROGRESSÃO ESPACIAL REAL (chegada -> exploração -> evento estranho -> confronto -> fuga): "
        "NUNCA repita o mesmo environment_type/location_context por mais de 2 cenas seguidas! "
        "Ambientes válidos: living_room_cozy, bedroom_night, bedroom_door, kitchen_dining, bathroom_mirror, "
        "front_porch_night, backyard_firepit, home_hallway, attic_or_storage, forest_trail_night, "
        "campsite_forest, empty_highway, night_shift_facility, commercial_hallway, underground_garage.\n"
        "2. PLANOS DE CÂMERA VARIADOS (nunca repita camera_shot consecutivo): "
        "action_focus, mirror_or_window_view, pov_look, creature_detail, entity_reveal, over_shoulder, medium_character.\n"
        "3. PROPS ATIVOS E NOVOS ATIVOS: associe required_props + focus_prop + prop_action "
        "(idle_subtle, vibrate_shake, slide_across, swing_or_rock, power_on_flicker, topple_fall, creak_open) "
        "ao objeto exato citado na fala. Se a história exigir um objeto ou criatura marcante fora do catálogo, "
        "invente um ID snake_case em inglês (ex: grandfather_clock, mothman_winged, rusty_wheelchair) para síntese sob demanda.\n"
        "4. ANIMAÇÕES VARIADAS (PROIBIDO deixar protagonista em walk_cautious por várias cenas seguidas): "
        "use lying_bed, sitting_couch, looking_out_window, holding_phone, recoil_fear, look_back, sneak, "
        "idle_nervous, panic_run; e para entidades use lurk_peek, stalk_crawl, sprint_charge, turn_head_slow, knock_window_door.\n"
        "5. Só inclua entidade/criatura na cena se a narração daquela cena mencionar presença visual, vulto, olhos ou criatura."
    )

    try:
        resp = _call_gemini_with_retry(
            contents=prompt,
            config=types.GenerateContentConfig(
                response_mime_type="application/json",
                temperature=0.45,
            ),
            model=_cfg.GEMINI_MODEL,
            api_key=_cfg.GEMINI_API_KEY,
        )
        parsed = json.loads(resp.text or "{}")
        items = parsed.get("storyboard")
        if not isinstance(items, list) or len(items) == 0:
            return None

        by_idx: dict[int, dict] = {}
        for pos, entry in enumerate(items, start=1):
            if isinstance(entry, dict):
                idx_val = int(entry.get("index") or pos)
                by_idx[idx_val] = entry

        out: list[dict] = []
        for idx in range(1, len(scenes) + 1):
            raw_entry = dict(by_idx.get(idx) or (items[idx - 1] if idx - 1 < len(items) and isinstance(items[idx - 1], dict) else {}))
            out.append(raw_entry)
        return out
    except Exception:
        return None


def validate_scene_cohesion(
    scene_metas: list[dict],
    narrations: list[str] | None = None,
    auto_fix: bool = True,
) -> list[dict]:
    """Valida coesão pré-render: teto <=20% de corredores, zero mochila/EXIT em casa, alternância e props."""
    from src.project_manifest import ALLOWED_CAMERA_SHOTS, HALLWAY_CONTEXTS, RESIDENTIAL_CONTEXTS
    from src.story_adapter import _sanitize_narration_text

    total = len(scene_metas)
    max_hallways = int(total * 0.15) if total >= 7 else (1 if total >= 3 else total)
    hallway_indices = [
        i
        for i, m in enumerate(scene_metas)
        if str(m.get("location_context", "")) in HALLWAY_CONTEXTS
        or str(m.get("environment_type", "")) in HALLWAY_CONTEXTS
    ]
    if len(hallway_indices) > max_hallways:
        if not auto_fix:
            raise ValueError(
                f"Excesso de cenas em corredor ({len(hallway_indices)}/{total} > máx {max_hallways})."
            )
        # Mantém apenas os primeiros corredores dentro da cota (<=15%) e reatribui os demais para cômodos já coerentes com a história (NUNCA sorteia cozinha/banheiro aleatoriamente)
        established_res = [
            str(m.get("location_context", ""))
            for m in scene_metas
            if str(m.get("location_context", "")) in RESIDENTIAL_CONTEXTS
            and str(m.get("location_context", "")) not in HALLWAY_CONTEXTS
            and str(m.get("location_context", "")) not in ("kitchen", "kitchen_dining", "bathroom", "bathroom_mirror")
        ]
        non_hallway_res = tuple(dict.fromkeys(established_res)) or ("bedroom_night", "living_room_cozy", "front_porch_night")
        non_hallway_comm = ("security_room", "underground_garage")
        res_cursor = 0
        comm_cursor = 0
        for excess_i in hallway_indices[max_hallways:]:
            m_ex = scene_metas[excess_i]
            cur_loc = str(m_ex.get("location_context", "home_hallway"))
            if cur_loc in RESIDENTIAL_CONTEXTS or cur_loc == "home_hallway":
                new_env = non_hallway_res[res_cursor % len(non_hallway_res)]
                res_cursor += 1
            else:
                new_env = non_hallway_comm[comm_cursor % len(non_hallway_comm)]
                comm_cursor += 1
            m_ex["location_context"] = new_env
            m_ex["environment_type"] = new_env

    prev_shot = ""
    prev_cam_action = ""
    prev_loc_canon = ""
    same_loc_run = 0
    prev_prot_anim = ""

    _PROTAGONIST_SET = {"protagonist", "female_casual", "male_casual", "explorer_hiker", "ranger_guard"}
    _FAMILY_OUTDOOR = ("forest_trail_night", "campsite_forest", "empty_highway")
    _FAMILY_COMMERCIAL = ("night_shift_facility", "commercial_hallway", "underground_garage")
    _FAMILY_RESIDENTIAL = (
        "living_room_cozy",
        "bedroom_night",
        "bedroom_door",
        "kitchen_dining",
        "front_porch_night",
        "backyard_firepit",
    )

    for idx, meta in enumerate(scene_metas):
        narr = narrations[idx] if (narrations and idx < len(narrations)) else str(meta.get("narration", ""))
        if narr:
            bad_reddit = re.search(
                r"(?:postagem\s+cruzada|cross[\s-]?post|\bedit\s*:|\bupdate\s*:|\btl\s*;?\s*dr\s*:|\br/[a-z0-9_]+|\*\*|[\\/])",
                narr,
                re.I,
            )
            if bad_reddit:
                if not auto_fix:
                    raise ValueError(f"Cena {idx + 1} contém texto/símbolo cru do Reddit: {narr[:80]!r}")
                narr = _sanitize_narration_text(narr)
                if narrations and idx < len(narrations):
                    narrations[idx] = narr
                if "narration" in meta:
                    meta["narration"] = narr

        loc = str(meta.get("location_context", "living_room") or "living_room")
        env = str(meta.get("environment_type", loc) or loc)
        loc_canon = _canonical_env_group(loc)

        # Progressão espacial real: nunca repetir o mesmo ambiente em mais de 2 cenas seguidas
        if loc_canon == prev_loc_canon:
            same_loc_run += 1
        else:
            same_loc_run = 1
        if auto_fix and same_loc_run > 2:
            if loc_canon in _FAMILY_OUTDOOR:
                pool = _FAMILY_OUTDOOR
            elif loc_canon in _FAMILY_COMMERCIAL:
                pool = _FAMILY_COMMERCIAL
            elif loc in RESIDENTIAL_CONTEXTS:
                pool = _FAMILY_RESIDENTIAL
            else:
                pool = _FAMILY_COMMERCIAL
            next_loc = next((cand for cand in pool if _canonical_env_group(cand) != loc_canon), pool[0])
            loc = next_loc
            env = next_loc
            loc_canon = _canonical_env_group(loc)
            meta["location_context"] = loc
            meta["environment_type"] = env
            same_loc_run = 1
        prev_loc_canon = loc_canon

        is_res = loc in RESIDENTIAL_CONTEXTS
        is_exit_ok = loc in ("commercial_hallway", "night_shift_facility")

        # 0. Regra rígida EXIT fora de commercial_hallway / night_shift_facility e props por bioma
        if not is_exit_ok:
            if not auto_fix and meta.get("has_exit_sign"):
                raise ValueError(f"Cena {idx + 1} ({loc}) não permite placa SAÍDA/EXIT fora de commercial_hallway/night_shift_facility")
            meta["has_exit_sign"] = False
        if meta.get("required_props"):
            meta["required_props"] = filter_props_by_biome(list(meta["required_props"]), loc, env)

        # 1. Nenhuma cena residencial pode ter mochila, lanterna ou placa comercial de saída
        if is_res:
            if not auto_fix:
                if meta.get("has_backpack"):
                    raise ValueError(f"Cena {idx + 1} residencial ({loc}) não pode ter has_backpack=True")
                if meta.get("has_exit_sign"):
                    raise ValueError(f"Cena {idx + 1} residencial ({loc}) não pode ter has_exit_sign=True")
            meta["has_backpack"] = False
            meta["has_flashlight"] = False
            meta["has_exit_sign"] = False
            meta["character_outfit"] = "casual_home"
            if meta.get("lighting_mood") == "emergency_red":
                meta["lighting_mood"] = "warm_domestic"
            if meta.get("environment_type") in ("dark_corridor", "stairwell"):
                meta["environment_type"] = loc if loc != "residential_house" else "living_room"
            chars = meta.get("characters")
            if isinstance(chars, list):
                for ch in chars:
                    if isinstance(ch, dict):
                        ch["has_backpack"] = False
                        ch["has_flashlight"] = False
                        if ch.get("type") in ("protagonist", "human_npc", "female_casual", "male_casual", "partner_or_friend"):
                            ch["outfit"] = "casual_home"

        # 1b. Proibição de fallback aleatório de entidades quando a narração não cita ameaça visual
        if narr and not _EXPLICIT_VISUAL_THREAT_RE.search(narr):
            meta["entity"] = "none"
            chars_cur = meta.get("characters")
            if isinstance(chars_cur, list):
                human_keep = {"protagonist", "female_casual", "male_casual", "explorer_hiker", "ranger_guard", "partner_or_friend", "child_or_elderly", "human_npc"}
                meta["characters"] = [
                    c for c in chars_cur
                    if isinstance(c, dict) and (c.get("role") == "protagonist" or c.get("type") in human_keep)
                ]
            if meta.get("camera_shot") in ("entity_reveal", "creature_detail"):
                meta["camera_shot"] = "pov_look" if prev_shot != "pov_look" else "medium_character"

        # 2. Nunca repetir camera_shot duas cenas seguidas e nunca usar medium_character estático em prop_action ativa
        shot = str(meta.get("camera_shot", "") or "over_shoulder")
        if shot not in ALLOWED_CAMERA_SHOTS:
            shot = "over_shoulder"
        active_prop_act = str(meta.get("prop_action", "") or "")
        if shot == "medium_character" and active_prop_act in (
            "vibrate_shake", "slide_across", "swing_or_rock", "power_on_flicker", "topple_fall", "creak_open",
            "vibrate_object", "slide_object", "light_or_screen_flash", "door_creak_open", "handle_shake",
        ):
            if not auto_fix:
                raise ValueError(f"Cena {idx + 1} descreve prop_action='{active_prop_act}' mas usou camera_shot='medium_character'")
            shot = "action_focus" if prev_shot != "action_focus" else "over_shoulder"
        if prev_shot and shot == prev_shot:
            if not auto_fix:
                raise ValueError(f"Cena {idx + 1} repetiu camera_shot='{shot}' consecutivamente")
            cand_shots = ["medium_character", "action_focus", "pov_look", "mirror_or_window_view", "over_shoulder"]
            if str(meta.get("entity", "none")) != "none":
                cand_shots.insert(0, "creature_detail")
                cand_shots.append("entity_reveal")
            for cand in cand_shots:
                if cand != prev_shot:
                    shot = cand
                    break
        meta["camera_shot"] = shot
        if meta.get("camera_mode") in ALLOWED_CAMERA_SHOTS and meta.get("camera_mode") != shot:
            meta["camera_mode"] = shot
        prev_shot = shot

        cam_act_cur = str(meta.get("camera_action", "look_around") or "look_around")
        if auto_fix and prev_cam_action and cam_act_cur == prev_cam_action and cam_act_cur != "panic_run":
            for cand_act in ("look_around", "creep_zoom", "walk_forward"):
                if cand_act != prev_cam_action:
                    cam_act_cur = cand_act
                    meta["camera_action"] = cand_act
                    break
        prev_cam_action = cam_act_cur

        # 3. Todo substantivo-chave da narração deve constar em required_props
        if narr:
            needed = _extract_required_props(narr)
            cur_props = list(meta.get("required_props") or [])
            missing = [p for p in needed if p not in cur_props]
            if missing:
                if not auto_fix:
                    raise ValueError(f"Cena {idx + 1} omitiu props exigidos pela narração: {missing}")
                cur_props.extend(missing)
            meta["required_props"] = cur_props
            if not meta.get("focus_prop") and cur_props:
                meta["focus_prop"] = cur_props[0]
            if "door_handle" in cur_props and not meta.get("prop_action"):
                meta["prop_action"] = "vibrate_object"

        # 4. Variedade de animação do protagonista e bloqueio de pose deitada fora da cama
        chars_anim = meta.get("characters")
        if auto_fix and isinstance(chars_anim, list):
            for ch in chars_anim:
                if not isinstance(ch, dict):
                    continue
                is_prot_ch = ch.get("role") == "protagonist" or ch.get("type") in _PROTAGONIST_SET
                if not is_prot_ch:
                    continue
                cur_anim = str(ch.get("anim", "idle_nervous") or "idle_nervous")
                allow_lying = loc in ("bedroom", "bedroom_night") and bool(_EXPLICIT_LYING_IN_BED_RE.search(narr))
                if cur_anim in ("lying_bed", "lying_sofa") and not allow_lying:
                    cur_anim = "idle_nervous"
                    ch["anim"] = cur_anim
                if cur_anim in ("sitting_couch", "sitting_stare") and loc not in ("living_room", "living_room_cozy"):
                    cur_anim = "idle_nervous"
                    ch["anim"] = cur_anim
                if prev_prot_anim and cur_anim == prev_prot_anim:
                    if loc in ("living_room", "living_room_cozy"):
                        anim_pool = ("sitting_couch", "looking_out_window", "holding_phone", "recoil_fear", "look_back", "idle_nervous")
                    elif is_res:
                        anim_pool = ("looking_out_window", "holding_phone", "recoil_fear", "look_back", "idle_nervous", "walk_cautious")
                    elif loc_canon in _FAMILY_COMMERCIAL:
                        anim_pool = ("holding_phone", "look_back", "recoil_fear", "sneak", "idle_nervous", "walk_cautious")
                    else:
                        anim_pool = ("look_back", "sneak", "recoil_fear", "holding_phone", "walk_cautious", "panic_run")
                    for cand_anim in anim_pool:
                        if cand_anim != prev_prot_anim:
                            cur_anim = cand_anim
                            ch["anim"] = cand_anim
                            break
                prev_prot_anim = cur_anim
                break

    return scene_metas


def enforce_min_character_presence(
    scene_metas: list[dict],
    horror_theme: str = "",
    channel_key: str = "terror",
    min_ratio: float = 0.70,
    protagonist_profile: dict | None = None,
) -> list[dict]:
    """Garante que pelo menos 70% das cenas tenham ao menos um personagem/criatura visível em quadro."""
    from src.project_manifest import RESIDENTIAL_CONTEXTS

    total = len(scene_metas)
    if total == 0:
        return scene_metas

    required = math.ceil(total * min_ratio)
    present = sum(1 for m in scene_metas if m.get("characters"))
    if present >= required:
        return scene_metas

    prof = protagonist_profile or {}
    for idx, meta in enumerate(scene_metas):
        if present >= required:
            break
        if meta.get("characters"):
            continue
        if meta.get("camera_shot") in ("prop_closeup", "action_focus", "pov_look") and meta.get("prop_action"):
            continue
        cam_action = meta.get("camera_action", "walk_forward")
        env_type = meta.get("environment_type", "home_hallway")
        loc_ctx = str(meta.get("location_context", env_type) or env_type)
        is_res = loc_ctx in RESIDENTIAL_CONTEXTS

        prot_anim = (
            "sprint_charge"
            if cam_action == "panic_run"
            else ("sneak" if cam_action == "creep_zoom" else ("look_back" if cam_action == "look_around" else "walk"))
        )
        if is_res:
            prot_type = "female_casual" if prof.get("gender") == "female" else "male_casual"
        else:
            cand_p = str(prof.get("character_type") or "explorer_hiker")
            prot_type = "explorer_hiker" if cand_p in ("male_casual", "female_casual") else cand_p
        chars: list[dict] = [
            {
                "type": prot_type,
                "role": "protagonist",
                "hair": str(prof.get("hair", "long" if prof.get("gender") == "female" else "short")),
                "anim": prot_anim,
                "outfit": "casual_home" if is_res else "explorer_night",
                "has_backpack": False if is_res else bool(meta.get("has_backpack", True)),
                "has_flashlight": False if is_res else bool(meta.get("has_flashlight", True)),
            }
        ]
        # NUNCA injetar fantasmas ou criaturas como fallback em cenas sem ameaça visual explícita

        if meta.get("camera_mode") == "pov":
            meta["camera_mode"] = meta.get("camera_shot", "medium_character")
        meta["characters"] = chars
        present += 1

    return scene_metas


def plan_3d_directives_for_script(
    script: AdaptedScript,
    channel_key: str,
    force_gemini: bool = False,
) -> list[dict]:
    """Planeja metadados 3D cena a cena (Gemini Visual Director + fallback regex), garantindo coesão e variedade."""
    total = len(script.scenes)
    prev_env = ""
    prev_action = ""
    prev_shot = ""
    prev_loc = ""
    h_theme = getattr(script, "horror_theme", "")
    p_profile = getattr(script, "protagonist_profile", None) or {}

    already_gemini = bool(script.scenes) and all(
        isinstance(sc.shot_config, dict)
        and sc.shot_config.get("storyboard_source") == "gemini"
        for sc in script.scenes
    )
    gemini_plan = (
        None
        if (already_gemini and not force_gemini)
        else plan_visual_storyboard_with_gemini(
            scenes=script.scenes,
            horror_theme=h_theme,
            protagonist_profile=p_profile,
        )
    )
    sb_source = "gemini" if gemini_plan else "offline_fallback"

    out: list[dict] = []
    for idx, sc in enumerate(script.scenes, start=1):
        cfg = dict(sc.shot_config) if isinstance(sc.shot_config, dict) else {}
        if gemini_plan and idx - 1 < len(gemini_plan) and isinstance(gemini_plan[idx - 1], dict):
            g_cfg = gemini_plan[idx - 1]
            for k, v in g_cfg.items():
                if v not in (None, "", []):
                    cfg.setdefault(k, v)
                    if k in ("environment_type", "location_context", "camera_shot", "camera_action", "prop_action", "focus_prop", "required_props", "characters"):
                        cfg[k] = v
        meta = plan_3d_scene_metadata(
            narration=sc.narration,
            channel_key=channel_key,
            scene_idx=idx,
            total_scenes=total,
            prev_env=prev_env,
            prev_action=prev_action,
            prev_shot=prev_shot,
            prev_location=prev_loc,
            shot_config=cfg or None,
            horror_theme=h_theme,
            protagonist_profile=p_profile,
        )
        meta["storyboard_source"] = sb_source
        out.append(meta)
        prev_env = str(meta["environment_type"])
        prev_action = str(meta["camera_action"])
        prev_shot = str(meta.get("camera_shot", ""))
        prev_loc = str(meta.get("location_context", ""))
    out = enforce_min_character_presence(
        out,
        horror_theme=h_theme,
        channel_key=channel_key,
        min_ratio=0.70,
        protagonist_profile=p_profile,
    )
    return validate_scene_cohesion(out, narrations=[sc.narration for sc in script.scenes], auto_fix=True)
