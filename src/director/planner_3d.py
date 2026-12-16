"""Planejador semântico 3D Low-Poly / PS1 Horror (templates, metadados, coesão e Gemini Visual Director)."""

from __future__ import annotations

import math
import re
import sys
from typing import Any

from src.story_adapter import AdaptedScript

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
    _plan_gemini = getattr(
        sys.modules.get("src.story_director"),
        "plan_visual_storyboard_with_gemini",
        plan_visual_storyboard_with_gemini,
    )
    gemini_plan = (
        None
        if (already_gemini and not force_gemini)
        else _plan_gemini(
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

__all__ = [
    "_3D_ENV_PATTERNS",
    "_PROP_NOUN_MAP",
    "_GROUP_NPC_RE",
    "_COMMERCIAL_CONTEXT_RE",
    "_ABANDONED_RUIN_RE",
    "_EXPLORER_GEAR_RE",
    "_3D_ACTION_PATTERNS",
    "_3D_TERROR_ENV_CYCLE",
    "_infer_3d_env_from_shot_name",
    "_extract_required_props",
    "_EXPLICIT_LYING_IN_BED_RE",
    "SCENE_TEMPLATES",
    "_EXPLICIT_VISUAL_THREAT_RE",
    "_CREATURE_DETAIL_CUE_RE",
    "filter_props_by_biome",
    "select_scene_template",
    "_resolve_location_context",
    "plan_3d_scene_metadata",
    "_canonical_env_group",
    "plan_visual_storyboard_with_gemini",
    "validate_scene_cohesion",
    "enforce_min_character_presence",
    "plan_3d_directives_for_script",
]
