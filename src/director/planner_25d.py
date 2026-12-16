"""Planejador semântico de cenas 2.5D (legado, terror determinístico e Diretor Gemini 2.5D)."""

from __future__ import annotations

import re
from typing import Any

from src.director.cast_and_rules import (
    _BREATHER_OBSERVE_BEATS,
    _CONTINUABLE_BEATS,
    _CREATURE_NO_ESCURO_RE,
    _CREATURE_STRONG_RE,
    _DRAMATIC_NO_REPEAT_BEATS,
    _ENTITY_DIRECT_BEATS,
    _ENTITY_VANISHED_RE,
    _ENV_RULES,
    _EXIT_VEHICLE_RE,
    _EXPLICIT_FLASHBACK_RE,
    _EXPLICIT_LOCK_RE,
    _EXPLICIT_RELOC_RE,
    _FACADE_BEATS,
    _GENERIC_HORROR_BEATS,
    _HOME_RETURN_LOCK_RE,
    _HORROR_VEHICLE_CTX_RE,
    _INDOOR_WALL_ENVS,
    _OPEN_OR_VEHICLE_ENVS,
    _REFLECTIVE_MEM_RE,
    _RESIDENTIAL_EXTERIOR_RE,
    _REVEAL_BEATS,
    _REVEAL_CONVERTIBLE_BEATS,
    _REVEAL_INTRUDER_BEATS,
    _ROUTINE_NO_ENTITY_BEATS,
    _TENSE_BEATS,
    _VALID_25D_ACTION_BEATS,
    _VALID_25D_CAMERA_MODES,
    _VALID_25D_DOOR_STATES,
    _VALID_25D_ENV_IDS,
    _VALID_25D_EXTRAS,
    _VALID_25D_OVERLAY_CUES,
    _VALID_25D_PROPS,
    _WEAK_TERRAIN_KWS,
    _WIDE_BEATS,
    _collect_scene_conditional_extras,
    _extract_clock_time,
    _horror_env_for,
    _kw_hit,
    _rx,
    _story_facts,
    apply_companion_persistence,
)
from src.director.models import (
    SceneDirective,
    _resolve_scene_entity_appearance,
    _sanitize_descend_flashlight,
    _seed_int,
    apply_prop_persistence,
)
from src.story_adapter import AdaptedScript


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
                    extras=tuple(_collect_scene_conditional_extras(d_env, narr_low, full_low, list(cfg.get("extras", ())))),
                    entity_appearance=_resolve_scene_entity_appearance(scene, full_low),
                    scene_text=scene.narration,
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

        legacy_extras = _collect_scene_conditional_extras(best_env, narr_low, full_low, [])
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
                extras=tuple(legacy_extras),
                entity_appearance=_resolve_scene_entity_appearance(scene, full_low),
                scene_text=scene.narration,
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
                    extras=tuple(_collect_scene_conditional_extras(d_env, scene.narration.lower(), full_low, list(cfg.get("extras", ())))),
                    entity_appearance=_resolve_scene_entity_appearance(scene, full_low),
                    scene_text=scene.narration,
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
        elif idx > 1 and (escaped_to_safety or cur_env in ("house_exterior", "gas_station_night", "car_driving_night", "roadside_car_night")) and not raw_env and _rx(r"largando aquele trabalho|larguei|estou pensando demais|não consigo tirar essa imagem|ainda penso nisso|e você\.\.\.", low):
            env = "living_room_couch"

        # Evita retornar para woods_basement em reflexão retrospectiva após já ter voltado para casa
        if returned_home and env == "woods_basement" and _rx(r"nunca mais|até hoje|daquela mata|naquela floresta|ainda penso|dentro de casa", low):
            env = cur_env if cur_env in ("bedroom_night", "dark_hallway_door", "living_room_couch") else "bedroom_night"

        beat, prop, cue, door, env_force = _detect_horror_beat(low, idx, total, facts, prev_beat, env, prev_prop=prev_prop)
        if env_force:
            env = env_force

        # Regra (c): Retorno coerente para casa/porta trancada — nunca prender em cenário externo ao voltar/trancar
        is_vehicle_door = _rx(r"porta do carro|porta d[ao] caminhonete|porta do [ôo]nibus|banco de tr[áa]s", low)
        is_outdoor_env = cur_env in ("woods_basement", "house_exterior", "street_night_bus", "car_driving_night", "roadside_car_night") or env in ("woods_basement", "house_exterior", "street_night_bus", "car_driving_night", "roadside_car_night")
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
            env = cur_env if cur_env in ("car_driving_night", "car_road_night", "roadside_car_night", "street_night_bus", "woods_basement", "house_exterior") else "house_exterior"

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
        extras = _collect_scene_conditional_extras(env, low, full_low, extras)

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
                scene_text=scene.narration,
            )
        )
        prev_beat, prev_cam, prev_prop = beat, cam, prop

    return apply_companion_persistence(
        apply_entity_pacing(apply_prop_persistence(directives, script.scenes), script.scenes),
        script.scenes,
        has_companion=facts["has_companion"],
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
        "2b. Use env_id='roadside_car_night' quando o carro estiver parado/quebrado no acostamento, com pneu furado, "
        "ou quando os personagens saírem do carro / ficarem fora do carro à beira da estrada diante da luz do carro (NUNCA use 'car_road_night' para carro parado no acostamento).\n"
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
                and env_id in ("woods_basement", "house_exterior", "street_night_bus", "car_driving_night", "roadside_car_night")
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
                env_id = prev_env if prev_env in ("car_driving_night", "car_road_night", "roadside_car_night", "street_night_bus", "woods_basement", "house_exterior") else (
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

            extras_list = _collect_scene_conditional_extras(env_id, narr_low, script.full_narration().lower(), extras_list)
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
                    scene_text=script.scenes[idx - 1].narration,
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


__all__ = [
    "_plan_legacy_directives",
    "_avoid_repeated_dramatic_beat",
    "_has_creature_presence",
    "apply_entity_pacing",
    "_detect_horror_beat",
    "_plan_horror_directives",
    "_plan_25d_directives_with_gemini",
    "plan_story_directives",
]
