"""Construção determinística do elenco (`StoryCast`), vocabulário 2.5D e regras semânticas de cenário/terror."""

from __future__ import annotations

import re
from typing import Any

from src.director.models import (
    CharacterLook,
    SceneDirective,
    StoryCast,
    _COAT_PALETTES_DARK,
    _COAT_PALETTES_RELATOS,
    _ENT_DEER_SKULL_RE,
    _HAIR_PALETTES,
    _KID_COATS,
    _SKIN_PALETTES,
    _TINT_SIGNATURES,
    _WOODS_BRIDGE_RE,
    _WOODS_CAMPFIRE_RE,
    _WOODS_TRACKS_RE,
    _seed_int,
)
from src.story_adapter import AdaptedScript


_VALID_25D_ENV_IDS: frozenset[str] = frozenset(
    {
        "bedroom_night", "living_room_couch", "bathroom_mirror", "dark_hallway_door",
        "kitchen_dining", "office_desk", "cafe_restaurant", "street_night_bus",
        "car_road_night", "car_driving_night", "roadside_car_night", "gas_station_night", "woods_basement",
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
        "campfire", "train_tracks", "stone_bridge", "deer_skull",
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
    entity_deer_skull = bool(_ENT_DEER_SKULL_RE.search(low))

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
        "entity_deer_skull": entity_deer_skull,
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



def build_story_cast(script: AdaptedScript, channel_key: str) -> StoryCast:
    """Cria elenco único e determinístico com TODOS os personagens citados na história."""
    facts = _story_facts(script)
    full_text = script.full_narration()
    h = _seed_int(f"{script.story_id}|{script.hook_title_pt}|{channel_key}")
    is_fem = facts["is_fem"]
    low = full_text.lower()

    coats = _COAT_PALETTES_DARK if channel_key in ("terror", "lendas", "apocalipse") else _COAT_PALETTES_RELATOS
    p_idx = h % len(coats)
    p_coat = coats[p_idx]
    s_idx = (h // 7 + 2) % len(coats)
    if coats[s_idx] == p_coat:
        s_idx = (s_idx + 1) % len(coats)
    s_coat = coats[s_idx]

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
            "curvada", "vulto", "sombra", "galhada", "chifre", "cervo",
        )
    )
    ent_acc = "deer_skull" if facts["entity_deer_skull"] else ""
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
            accessory=ent_acc,
        )
    elif is_supernatural:
        antagonist = CharacterLook(
            coat_rgb=(0.04, 0.05, 0.08),
            pants_rgb=(0.03, 0.04, 0.06),
            hair_rgb=(0.02, 0.03, 0.05),
            skin_rgb=(0.06, 0.07, 0.10),
            hair_style="silhouette",
            outfit_style="jacket",
            accessory=ent_acc,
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
    ("roadside_car_night", ("acostamento", "carro parado", "carro quebrado", "carro quebrou", "pneu furado", "pneu furou", "encostei o carro", "parei o carro", "paramos o carro", "saí do carro", "saímos do carro", "desci do carro", "descemos do carro", "luz do carro", "luzes do carro", "beira da estrada", "ao lado do carro", "fora do carro")),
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


def _collect_scene_conditional_extras(
    env_id: str,
    narr_low: str,
    full_low: str,
    extras_list: list[str],
) -> list[str]:
    """Anexa extras condicionais de cenário (fogueira, trilhos, ponte) e acessório deer_skull da entidade."""
    out = list(extras_list)
    if env_id == "woods_basement":
        if _WOODS_CAMPFIRE_RE.search(narr_low) and "campfire" not in out:
            out.append("campfire")
        if _WOODS_TRACKS_RE.search(narr_low) and "train_tracks" not in out:
            out.append("train_tracks")
        if _WOODS_BRIDGE_RE.search(narr_low) and "stone_bridge" not in out:
            out.append("stone_bridge")
    if (_ENT_DEER_SKULL_RE.search(narr_low) or (("entity" in out or "threat_present" in out) and _ENT_DEER_SKULL_RE.search(full_low))) and "deer_skull" not in out:
        out.append("deer_skull")
    return out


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
        ("roadside_car_night", r"acostamento|encost(?:ei|ou|amos)\s+o\s+carro|par(?:ei|ou|amos)\s+o\s+carro|carro\s+parado|carro\s+quebr(?:ou|ado)|carro\s+engui[çc]|pneu\s+fur(?:ou|ado)|sa[íi](?:mos)?\s+do\s+carro|desc(?:i|emos)\s+do\s+carro|luz(?:es)?\s+do\s+carro|far[óo]is?\s+do\s+carro|estacion(?:ei|ou|amos)\s+(?:na\s+estrada|no\s+acostamento|perto\s+da\s+mata|na\s+beira)|beira\s+da\s+estrada|ao\s+lado\s+do\s+carro|fora\s+do\s+carro|porta-malas|cap[ôo]\s+do\s+carro"),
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
    {"woods_basement", "street_night_bus", "car_driving_night", "car_road_night", "roadside_car_night"}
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


__all__ = [
    "_VALID_25D_ENV_IDS",
    "_VALID_25D_CAMERA_MODES",
    "_VALID_25D_DOOR_STATES",
    "_VALID_25D_OVERLAY_CUES",
    "_VALID_25D_PROPS",
    "_VALID_25D_EXTRAS",
    "_VALID_25D_ACTION_BEATS",
    "_FEMALE_NAMES",
    "_detect_protagonist_female",
    "_COMPANION_EXPLICIT_RE",
    "_COMPANION_PLURAL_RE",
    "_ALONE_EXPLICIT_RE",
    "_story_facts",
    "build_story_cast",
    "_ENV_RULES",
    "_WEAK_TERRAIN_KWS",
    "_EXPLICIT_RELOC_RE",
    "_kw_hit",
    "_extract_clock_time",
    "_collect_scene_conditional_extras",
    "apply_companion_persistence",
    "_HORROR_ENV_RULES",
    "_rx",
    "_HORROR_VEHICLE_CTX_RE",
    "_HORROR_WEAK_OUTDOOR_RE",
    "_HORROR_OUTDOOR_MOVE_RE",
    "_EXIT_VEHICLE_RE",
    "_INDOOR_HOME_ENVS",
    "_horror_env_for",
    "_GENERIC_HORROR_BEATS",
    "_CONTINUABLE_BEATS",
    "_CREATURE_STRONG_RE",
    "_CREATURE_NO_ESCURO_RE",
    "_HOME_RETURN_LOCK_RE",
    "_EXPLICIT_LOCK_RE",
    "_OPEN_OR_VEHICLE_ENVS",
    "_FACADE_BEATS",
    "_REFLECTIVE_MEM_RE",
    "_RESIDENTIAL_EXTERIOR_RE",
    "_ENTITY_VANISHED_RE",
    "_REVEAL_INTRUDER_BEATS",
    "_EXPLICIT_FLASHBACK_RE",
    "_INDOOR_WALL_ENVS",
    "_DRAMATIC_NO_REPEAT_BEATS",
    "_BREATHER_OBSERVE_BEATS",
    "_REVEAL_CONVERTIBLE_BEATS",
    "_ROUTINE_NO_ENTITY_BEATS",
    "_ENTITY_DIRECT_BEATS",
    "_REVEAL_BEATS",
    "_TENSE_BEATS",
    "_WIDE_BEATS",
]
