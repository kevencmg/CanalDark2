"""Validação completa da consolidação Flat 2.5D, Diretor Gemini 2.5D, fallback offline, corte sintático e economia de cota."""

from __future__ import annotations

import inspect
import json
from types import SimpleNamespace
from unittest.mock import patch

import main as app_main
import src.config as cfg
import src.gemini_client as gc
import src.story_director as sd
from src.story_adapter import (
    AdaptedScript,
    SceneSpec,
    _polish_spoken_rhythm_pt_br,
    split_long_scenes_for_pacing,
)


def test_default_style_is_flat25d() -> None:
    parser = app_main.build_arg_parser()
    args = parser.parse_args([])
    assert args.style == "flat25d", f"Esperado --style default='flat25d', obtido {args.style!r}"

    for fn in (app_main.run_pipeline, app_main.run_long_pipeline, app_main.run_daily_batch):
        sig = inspect.signature(fn)
        default_val = sig.parameters["visual_style"].default
        assert default_val == "flat25d", f"{fn.__name__}.visual_style esperado 'flat25d', obtido {default_val!r}"

    print("[1/5 OK] main.py consolidado com visual_style='flat25d' como padrão.")


def test_daily_quota_skips_retries() -> None:
    err_perday = RuntimeError("429 RESOURCE_EXHAUSTED: GenerateRequestsPerDayPerProjectPerModel exceeded")
    err_per_day = RuntimeError("429 Quota exceeded for quota metric 'requests_per_day'")
    err_rpm = RuntimeError("429 RESOURCE_EXHAUSTED: rate limit per minute exceeded")

    assert gc._is_transient_gemini_error(err_perday) is False, "perday deve retornar False em _is_transient_gemini_error"
    assert gc._is_transient_gemini_error(err_per_day) is False, "per_day deve retornar False em _is_transient_gemini_error"
    assert gc._is_transient_gemini_error(err_rpm) is True, "rate limit por minuto deve continuar sendo transitório"

    calls: list[str] = []
    sleeps: list[float] = []

    class FakeModels:
        def generate_content(self, model: str, contents, config=None):
            calls.append(model)
            if model == "gemini-3.5-pro":
                raise RuntimeError("429 RESOURCE_EXHAUSTED: GenerateRequestsPerDayPerProjectPerModel")
            if model == "gemini-3.5-flash":
                return SimpleNamespace(text='{"ok": true}')
            raise AssertionError(f"Modelo inesperado: {model}")

    fake_client = SimpleNamespace(models=FakeModels())
    resp = gc._call_gemini_with_retry(
        contents="teste cota",
        model="gemini-3.5-pro",
        fallback_models=["gemini-3.5-flash", "gemini-3.5-flash-lite"],
        client=fake_client,
        max_attempts=3,
        sleep_fn=lambda d: sleeps.append(d),
    )
    assert resp.text == '{"ok": true}'
    assert calls == ["gemini-3.5-pro", "gemini-3.5-flash"], f"Deveria pular direto sem retry: {calls}"
    assert sleeps == [], f"Não deveria dormir em erro perday: {sleeps}"
    print("[2/5 OK] Economia de cota diária: perday/per_day pula imediatamente para o próximo modelo (0 retries).")


def test_no_truncated_phrases_and_min_words() -> None:
    raw_sentences = [
        "Eu estava em casa quando ouvi um barulho estranho vindo da mata atrás do quintal e peguei minha lanterna para ver o que era.",
        "E tranquei a...",
        "porta do quarto imediatamente.",
        "Havia uma veia...",
        "saltada na pele.",
        "Aquela criatura alta e curvada tinha uma aparência pálida e assustadora e ficou parada me observando no escuro antes de desaparecer entre as árvores.",
    ]
    polished = _polish_spoken_rhythm_pt_br(raw_sentences, is_terror=True)
    for idx, sent in enumerate(polished, start=1):
        wc = len(sent.split())
        assert wc >= 8, f"Sentença {idx} com menos de 8 palavras ({wc}): {sent!r}"
        assert "tranquei a..." not in sent.lower(), f"Fragmento truncado encontrado: {sent!r}"
        assert sent.strip().lower() != "saltada na pele.", f"Fragmento nominal isolado: {sent!r}"

    script = AdaptedScript(
        story_id="test_pacing_pt",
        subreddit="nosleep",
        author="u/teste",
        upvotes_display="500",
        comments_display="32",
        hook_title_pt="Algo me observava na mata",
        protagonist_lego="person",
        scenes=[
            SceneSpec(1, "E tranquei a...", ""),
            SceneSpec(2, "porta do quarto com força enquanto algo batia sem parar.", ""),
            SceneSpec(3, "Havia uma veia...", ""),
            SceneSpec(4, "saltada na pele.", ""),
            SceneSpec(
                5,
                "A criatura pálida e curvada apareceu atrás da árvore e começou a se aproximar devagar, "
                "mas eu corri de volta para dentro de casa antes que ela me alcançasse.",
                "",
            ),
        ],
        youtube_title="Algo na mata",
        caption_text="Comente!",
        hashtags=["#terror"],
    )
    paced = split_long_scenes_for_pacing(script, max_words_per_scene=16, min_words_per_scene=8)
    for sc in paced.scenes:
        wc = len(sc.narration.split())
        assert wc >= 8, f"Cena {sc.index} ficou com <8 palavras ({wc}): {sc.narration!r}"
        assert "tranquei a..." not in sc.narration.lower(), f"Corte truncado em SceneSpec: {sc.narration!r}"
        assert sc.narration.strip().lower() != "saltada na pele.", f"Fragmento isolado em SceneSpec: {sc.narration!r}"
    assert "E tranquei a porta do quarto" in paced.scenes[0].narration, (
        f"Esperava fusão natural na cena 1, obtido: {paced.scenes[0].narration!r}"
    )
    print(f"[3/5 OK] Corte sintático e fusão validados ({len(paced.scenes)} cenas completas sem fragmentos).")


def _build_forest_creature_script() -> AdaptedScript:
    return AdaptedScript(
        story_id="test_forest_25d",
        subreddit="Skinwalkers",
        author="u/teste",
        upvotes_display="1.4k",
        comments_display="85",
        hook_title_pt="Algo me seguiu da mata até a porta do quarto",
        protagonist_lego="person",
        scenes=[
            SceneSpec(1, "Eu estava descansando na sala de casa tarde da noite quando ouvi um assobio lá fora.", ""),
            SceneSpec(2, "Entrei na mata escura atrás da casa procurando a origem daquele barulho estranho entre as árvores.", ""),
            SceneSpec(3, "De repente uma criatura alta e curvada de pele pálida apareceu atrás da árvore com olhos brilhando no escuro.", ""),
            SceneSpec(4, "Eu fugi correndo desesperado pela trilha tentando escapar daquela coisa.", ""),
            SceneSpec(5, "Corri para dentro de casa e tranquei a porta do quarto enquanto algo batia do lado de fora.", ""),
        ],
        youtube_title="Algo me seguiu da mata",
        caption_text="O que você faria? Comente!",
        hashtags=["#terror"],
        protagonist_gender="male",
        horror_theme="skinwalker",
    )


def test_offline_25d_horror_progression() -> None:
    script = _build_forest_creature_script()
    with patch.object(cfg, "GEMINI_API_KEY", ""):
        dirs = sd.plan_story_directives(script, channel_key="terror")

    assert len(dirs) == 5, f"Esperado 5 diretivas, obtido {len(dirs)}"
    d1, d2, d3, d4, d5 = dirs

    # Cena 1: Casa
    assert d1.env_id == "living_room_couch", f"Cena 1 deveria ser em casa, obtido {d1.env_id}"

    # Cena 2: Floresta com lanterna automática (ainda procurando, sem criatura)
    assert d2.env_id == "woods_basement", f"Cena 2 deveria ser woods_basement, obtido {d2.env_id}"
    assert d2.action_beat in ("search_look", "investigate_darkness", "hear_strange_sound"), (
        f"Cena 2 não deveria revelar criatura antes da hora: {d2.action_beat}"
    )
    assert d2.prop_main == "flashlight", f"Cena 2 na mata deveria ter lanterna, obtido {d2.prop_main!r}"
    assert "entity" not in d2.extras, f"Cena 2 sem criatura não deve ter 'entity': {d2.extras}"

    # Cena 3: Criatura visível
    assert d3.env_id == "woods_basement", f"Cena 3 deveria manter woods_basement, obtido {d3.env_id}"
    assert d3.action_beat == "monster_or_stalker_reveal", f"Cena 3 beat inesperado: {d3.action_beat}"
    assert d3.camera_mode == "push_in", f"Cena 3 camera_mode inesperado: {d3.camera_mode}"
    assert d3.overlay_cue == "heartbeat", f"Cena 3 overlay_cue inesperado: {d3.overlay_cue}"
    assert "entity" in d3.extras, f"Cena 3 deveria incluir 'entity' em extras: {d3.extras}"
    assert d3.prop_main == "flashlight", f"Cena 3 na mata deveria manter flashlight, obtido {d3.prop_main!r}"

    # Cena 4: Fuga pela mata com lanterna
    assert d4.env_id == "woods_basement", f"Cena 4 fuga na trilha deveria estar em woods_basement, obtido {d4.env_id}"
    assert d4.action_beat == "flee_escape", f"Cena 4 beat inesperado: {d4.action_beat}"
    assert d4.prop_main == "flashlight", f"Cena 4 na mata deveria ter flashlight, obtido {d4.prop_main!r}"

    # Cena 5: Retorno coerente para casa / porta trancada
    assert d5.env_id in ("bedroom_night", "dark_hallway_door"), (
        f"Cena 5 não pode ficar presa em woods_basement! obtido {d5.env_id}"
    )
    assert d5.action_beat == "panic_lock_door", f"Cena 5 beat inesperado: {d5.action_beat}"
    assert d5.door_state == "pounding", f"Cena 5 door_state inesperado: {d5.door_state}"

    print(
        "[4/5 OK] Progressão 2.5D offline validada: "
        + " -> ".join(f"{d.env_id}({d.action_beat}, prop={d.prop_main or '-'})" for d in dirs)
    )


def test_gemini_25d_planner_and_fallback() -> None:
    script = _build_forest_creature_script()
    gemini_payload = {
        "directives": [
            {"index": 1, "env_id": "living_room_couch", "action_beat": "hear_strange_sound", "camera_mode": "wide_pan", "prop_main": "", "door_state": "creaking", "overlay_cue": "sound_knock", "extras": []},
            {"index": 2, "env_id": "woods_basement", "action_beat": "search_look", "camera_mode": "medium_two", "prop_main": "", "door_state": "closed", "overlay_cue": "", "extras": []},
            {"index": 3, "env_id": "woods_basement", "action_beat": "monster_or_stalker_reveal", "camera_mode": "wide_pan", "prop_main": "flashlight", "door_state": "open_dark", "overlay_cue": "", "extras": []},
            {"index": 4, "env_id": "woods_basement", "action_beat": "flee_escape", "camera_mode": "handheld_tense", "prop_main": "", "door_state": "open_dark", "overlay_cue": "", "extras": ["entity"]},
            {"index": 5, "env_id": "bedroom_night", "action_beat": "panic_lock_door", "camera_mode": "medium_two", "prop_main": "", "door_state": "pounding", "overlay_cue": "sound_knock", "extras": []},
        ]
    }

    with (
        patch.object(cfg, "GEMINI_API_KEY", "fake_key"),
        patch("src.gemini_client._call_gemini_with_retry", return_value=SimpleNamespace(text=json.dumps(gemini_payload))) as mock_call,
    ):
        dirs = sd.plan_story_directives(script, channel_key="terror")
        assert mock_call.call_count == 1, "Deveria chamar _call_gemini_with_retry 1 vez"
        # Invariantes garantidas mesmo se Gemini omitir prop/extras/push_in/heartbeat
        assert dirs[1].prop_main == "flashlight"
        assert dirs[2].action_beat == "monster_or_stalker_reveal"
        assert dirs[2].camera_mode == "push_in"
        assert dirs[2].overlay_cue == "heartbeat"
        assert "entity" in dirs[2].extras
        assert dirs[3].prop_main == "flashlight"
        assert dirs[4].env_id == "bedroom_night"
        assert dirs[4].action_beat == "panic_lock_door"
        assert dirs[4].door_state == "pounding"

    # Se Gemini falhar, faz fallback limpo para o planejador determinístico sem lançar exceção
    with (
        patch.object(cfg, "GEMINI_API_KEY", "fake_key"),
        patch("src.gemini_client._call_gemini_with_retry", side_effect=RuntimeError("503 UNAVAILABLE")),
    ):
        fb_dirs = sd.plan_story_directives(script, channel_key="terror")
        assert len(fb_dirs) == 5
        assert fb_dirs[2].action_beat == "monster_or_stalker_reveal"
        assert fb_dirs[4].env_id == "bedroom_night"

    print("[5/5 OK] Diretor Gemini 2.5D + fallback determinístico validados.")


def test_camping_forest_continuity_and_legacy_env() -> None:
    # 1) Relato de acampamento/floresta com menções incidentais de estrada/rodovia e retorno para dentro
    camp_script = AdaptedScript(
        story_id="test_camp_continuity",
        subreddit="BackwoodsCreepy",
        author="u/campista",
        upvotes_display="1.8k",
        comments_display="95",
        hook_title_pt="Acampamos na floresta longe da estrada e algo nos vigiava",
        protagonist_lego="explorer",
        scenes=[
            SceneSpec(1, "Montamos a barraca no acampamento da floresta bem longe da estrada principal.", ""),
            SceneSpec(2, "À noite o vento balançou as árvores perto da rodovia distante enquanto eu procurava lenha na escuridão.", ""),
            SceneSpec(3, "Quando iluminei a trilha, vi uma figura alta e pálida de pé atrás da árvore me olhando no escuro.", ""),
            SceneSpec(4, "Corri de volta para dentro da casa do guarda e tranquei a porta e a janela enquanto algo batia fora.", ""),
        ],
        youtube_title="Algo no acampamento",
        caption_text="Comente!",
        hashtags=["#terror"],
        protagonist_gender="male",
        horror_theme="skinwalker",
    )

    with patch.object(cfg, "GEMINI_API_KEY", ""):
        camp_dirs = sd.plan_story_directives(camp_script, channel_key="terror")

    print("\n--- Sequência Acampamento/Floresta (plan_story_directives offline) ---")
    for d in camp_dirs:
        print(
            f"  Cena {d.scene_index}: env_id={d.env_id} | action_beat={d.action_beat} | "
            f"camera_mode={d.camera_mode} | prop_main={d.prop_main or '-'} | "
            f"door_state={d.door_state} | cue={d.overlay_cue or '-'} | extras={list(d.extras)}"
        )

    assert camp_dirs[0].env_id == "woods_basement", f"Cena 1 acampamento deve iniciar em woods_basement: {camp_dirs[0]}"
    assert camp_dirs[1].env_id == "woods_basement", (
        f"Cena 2 não deve trocar para carro/estrada por menção incidental de 'rodovia': {camp_dirs[1]}"
    )
    assert camp_dirs[1].prop_main == "flashlight", f"Cena 2 busca no escuro deve ter flashlight: {camp_dirs[1]}"
    assert camp_dirs[2].env_id == "woods_basement", f"Cena 3 deve seguir em woods_basement: {camp_dirs[2]}"
    assert camp_dirs[2].action_beat == "monster_or_stalker_reveal", f"Cena 3 criatura me olhando: {camp_dirs[2]}"
    assert "entity" in camp_dirs[2].extras, f"Cena 3 deve ter entity em extras: {camp_dirs[2]}"
    assert camp_dirs[2].prop_main == "flashlight", f"Cena 3 na mata deve manter flashlight: {camp_dirs[2]}"
    assert camp_dirs[3].env_id in ("bedroom_night", "dark_hallway_door"), (
        f"Cena 4 retorno indoor não pode ficar presa fora: {camp_dirs[3]}"
    )
    assert camp_dirs[3].action_beat == "panic_lock_door", f"Cena 4 beat esperado panic_lock_door: {camp_dirs[3]}"
    assert camp_dirs[3].door_state == "pounding", f"Cena 4 door_state esperado pounding: {camp_dirs[3]}"

    # 2) Continuidade em _plan_legacy_directives: palavra fraca ('estrada', 'árvore', 'trilha') não muda cenário estabelecido
    legacy_script = AdaptedScript(
        story_id="test_legacy_cont",
        subreddit="relatosdoreddit",
        author="u/relato",
        upvotes_display="600",
        comments_display="40",
        hook_title_pt="Conversa tensa na sala de casa",
        protagonist_lego="person",
        scenes=[
            SceneSpec(1, "Estávamos conversando na sala do apartamento sobre as contas da semana.", ""),
            SceneSpec(2, "Ele disse que queria morar longe da estrada e perto de alguma árvore tranquila.", ""),
            SceneSpec(3, "Eu recusei a ideia irritado e perguntei novamente por que ele insistia nisso.", ""),
        ],
        youtube_title="Conversa na sala",
        caption_text="Comente!",
        hashtags=["#relatos"],
    )
    legacy_dirs = sd._plan_legacy_directives(legacy_script, channel_key="relatos")
    assert all(d.env_id == "living_room_couch" for d in legacy_dirs), (
        f"_plan_legacy_directives não deveria sair de living_room_couch por 'estrada'/'árvore': {[d.env_id for d in legacy_dirs]}"
    )

    # 3) Render smoke test de múltiplas fases/poses com duration_sec=8.0
    import cairo
    import numpy as np

    cast = sd.build_story_cast(camp_script, "terror")
    surf = cairo.ImageSurface(cairo.FORMAT_ARGB32, sd.W, sd.H)
    ctx = cairo.Context(surf)
    particles = np.zeros((10, 5), dtype=float)
    for d in camp_dirs:
        for p_val in (0.1, 0.5, 0.88):
            sd.render_directed_scene_frame(ctx, d, cast, prog=p_val, t=p_val * 8.0, particles=particles, duration_sec=8.0)

    print("[6/6 OK] Continuidade de acampamento/legado e dinamismo multi-fase (duration_sec=8.0) validados.")


def test_horror_beat_refinements() -> None:
    def _validate_valid_sets(d: sd.SceneDirective) -> None:
        assert d.env_id in sd._VALID_25D_ENV_IDS, f"env_id inválido: {d.env_id}"
        assert d.action_beat in sd._VALID_25D_ACTION_BEATS, f"action_beat inválido: {d.action_beat}"
        assert d.camera_mode in sd._VALID_25D_CAMERA_MODES, f"camera_mode inválido: {d.camera_mode}"
        assert d.prop_main in sd._VALID_25D_PROPS, f"prop_main inválido: {d.prop_main}"
        assert d.door_state in sd._VALID_25D_DOOR_STATES, f"door_state inválido: {d.door_state}"
        assert d.overlay_cue in sd._VALID_25D_OVERLAY_CUES, f"overlay_cue inválido: {d.overlay_cue}"
        assert all(ex in sd._VALID_25D_EXTRAS for ex in d.extras), f"extras inválidos: {d.extras}"

    with patch.object(cfg, "GEMINI_API_KEY", ""):
        # 1) door_state em flee_escape: fechado na mata/carro, open_dark ao sair pela porta da casa
        s_flee = AdaptedScript(
            story_id="ref_flee_door",
            subreddit="nosleep",
            author="u/t",
            upvotes_display="300",
            comments_display="12",
            hook_title_pt="Fuga noturna",
            protagonist_lego="person",
            scenes=[
                SceneSpec(1, "Corri desesperado pela trilha da mata sem olhar para trás.", ""),
                SceneSpec(2, "Entrei no carro e acelerei fugindo pela rodovia.", ""),
                SceneSpec(3, "Corri pela porta da sala tentando escapar de casa.", ""),
            ],
            youtube_title="Fuga",
            caption_text="Comente!",
            hashtags=["#terror"],
        )
        d_flee = sd.plan_story_directives(s_flee, channel_key="terror")
        for d in d_flee:
            _validate_valid_sets(d)
        assert d_flee[0].action_beat == "flee_escape" and d_flee[0].door_state == "closed", d_flee[0]
        assert d_flee[1].door_state == "closed", d_flee[1]
        assert d_flee[2].action_beat == "flee_escape" and d_flee[2].door_state == "open_dark", d_flee[2]

        # 2) bus_driver_turns_climax: closed sem menção a porta/parada vs open_dark com porta
        s_bus_no_door = AdaptedScript(
            story_id="ref_bus_nodoor",
            subreddit="nosleep",
            author="u/t",
            upvotes_display="300",
            comments_display="12",
            hook_title_pt="O motorista do ônibus",
            protagonist_lego="person",
            scenes=[
                SceneSpec(1, "Eu estava viajando de ônibus tarde da noite enquanto o motorista dirigia em silêncio.", ""),
                SceneSpec(2, "O motorista virou-se lentamente e olhou para mim pelo espelho.", ""),
            ],
            youtube_title="Ônibus",
            caption_text="Comente!",
            hashtags=["#terror"],
        )
        d_bus_no_door = sd.plan_story_directives(s_bus_no_door, channel_key="terror")
        assert d_bus_no_door[1].action_beat == "bus_driver_turns_climax"
        assert d_bus_no_door[1].door_state == "closed", f"Sem menção a porta/parada deveria ser closed: {d_bus_no_door[1]}"

        s_bus_door = AdaptedScript(
            story_id="ref_bus_door",
            subreddit="nosleep",
            author="u/t",
            upvotes_display="300",
            comments_display="12",
            hook_title_pt="O motorista abriu as portas do ônibus",
            protagonist_lego="person",
            scenes=[
                SceneSpec(1, "Eu estava dentro do ônibus vazio e o motorista parou na esquina.", ""),
                SceneSpec(2, "Ele virou-se para mim na parada com as portas abertas dizendo pode ir.", ""),
            ],
            youtube_title="Ônibus",
            caption_text="Comente!",
            hashtags=["#terror"],
        )
        d_bus_door = sd.plan_story_directives(s_bus_door, channel_key="terror")
        assert d_bus_door[1].action_beat == "bus_driver_turns_climax"
        assert d_bus_door[1].door_state == "open_dark", f"Com menção a porta/parada deveria ser open_dark: {d_bus_door[1]}"

        # 3) bus_stalker_behind: sem falso positivo para "atrás de mim" genérico, mas ativo com passageiro/som
        b_false, _, _, _, _ = sd._detect_horror_beat(
            "deixei a mochila no banco e a cidade ficou atrás de mim no ônibus vazio.",
            1, 2, {"has_under_bed_threat": False, "has_driver": False, "has_bystander_female": False,
                   "is_delivery": False, "has_victim": False, "has_spouse": False, "has_visible_threat": False,
                   "has_doctor": False, "n_kids": 0, "has_ally_helper": False}, "", "car_road_night"
        )
        assert b_false == "bus_night_ride", f"Falso positivo de bus_stalker_behind: {b_false}"
        b_true, prop_true, _, _, _ = sd._detect_horror_beat(
            "um estranho sentado atrás de mim começou a respirar e cantar baixo no ônibus.",
            1, 2, {"has_under_bed_threat": False, "has_driver": False, "has_bystander_female": False,
                   "is_delivery": False, "has_victim": False, "has_spouse": False, "has_visible_threat": False,
                   "has_doctor": False, "n_kids": 0, "has_ally_helper": False}, "", "car_road_night"
        )
        assert b_true == "bus_stalker_behind" and prop_true == "music_notes", (b_true, prop_true)

        # 4) Continuidade de read_document preservando "letter" + som+correr pro quarto -> panic_lock_door
        # + falsos positivos retrospectivos ("parada", "olhos", "pele") + gatilhos PT-BR + _TENSE_BEATS
        s_misc = AdaptedScript(
            story_id="ref_misc_ptbr",
            subreddit="nosleep",
            author="u/t",
            upvotes_display="800",
            comments_display="44",
            hook_title_pt="O diário antigo e o corredor escuro",
            protagonist_lego="person",
            scenes=[
                SceneSpec(1, "Encontrei um diário velho dentro da gaveta da sala naquela noite.", ""),
                SceneSpec(2, "Na segunda página estava escrito um aviso com a letra trêmula.", ""),
                SceneSpec(3, "De repente a luz começou a piscar e a lâmpada apagou no corredor.", ""),
                SceneSpec(4, "Espiei pelo olho mágico e havia um vulto de pé ali fora.", ""),
                SceneSpec(5, "Ouvi passos pesados e corri para o quarto escorando a porta.", ""),
                SceneSpec(6, "Até hoje quando lembro sinto um arrepio na pele e fecho meus olhos com a hora parada.", ""),
            ],
            youtube_title="O diário antigo",
            caption_text="Comente!",
            hashtags=["#terror"],
        )
        d_misc = sd.plan_story_directives(s_misc, channel_key="terror")
        for d in d_misc:
            _validate_valid_sets(d)
        assert d_misc[0].action_beat == "read_document" and d_misc[0].prop_main == "letter", d_misc[0]
        assert d_misc[1].action_beat == "read_document" and d_misc[1].prop_main == "letter", (
            f"Continuidade de read_document deveria preservar 'letter': {d_misc[1]}"
        )
        assert d_misc[2].action_beat == "investigate_darkness" and d_misc[2].prop_main == "flashlight", d_misc[2]
        assert d_misc[3].action_beat == "monster_or_stalker_reveal" and d_misc[3].env_id == "dark_hallway_door", d_misc[3]
        assert d_misc[4].action_beat == "panic_lock_door" and d_misc[4].env_id == "bedroom_night" and d_misc[4].door_state == "pounding", d_misc[4]
        assert d_misc[5].action_beat != "monster_or_stalker_reveal", (
            f"Trecho retrospectivo com arrepio na pele/meus olhos/hora parada não deveria disparar criatura: {d_misc[5]}"
        )

        # 5) _TENSE_BEATS (street_stalker_following, car_followed_night, window_peek_outside)
        s_tense = AdaptedScript(
            story_id="ref_tense_cams",
            subreddit="nosleep",
            author="u/t",
            upvotes_display="400",
            comments_display="20",
            hook_title_pt="Perseguição na noite",
            protagonist_lego="person",
            scenes=[
                SceneSpec(1, "Eu caminhava pela calçada quando percebi um homem vindo na mesma direção me seguindo.", ""),
                SceneSpec(2, "Entrei no meu carro e vi pelo retrovisor o mesmo carro atrás de mim.", ""),
                SceneSpec(3, "Ao chegar em casa espiei pela janela da sala para ver a rua.", ""),
            ],
            youtube_title="Perseguição",
            caption_text="Comente!",
            hashtags=["#terror"],
        )
        d_tense = sd.plan_story_directives(s_tense, channel_key="terror")
        assert d_tense[0].action_beat == "street_stalker_following" and d_tense[0].camera_mode == "handheld_tense", d_tense[0]
        assert d_tense[1].action_beat == "car_followed_night" and d_tense[1].camera_mode in ("handheld_tense", "medium_two"), d_tense[1]
        assert d_tense[2].action_beat == "window_peek_outside" and d_tense[2].camera_mode in ("handheld_tense", "push_in"), d_tense[2]

        # 6) Regressão Regra (c): house_exterior com 'porta da frente'/'porta se abriu' mantém fachada e seus beats
        s_facade = AdaptedScript(
            story_id="ref_facade_guard",
            subreddit="nosleep",
            author="u/entregador",
            upvotes_display="950",
            comments_display="60",
            hook_title_pt="Entrega noturna na casa escura",
            protagonist_lego="delivery",
            scenes=[
                SceneSpec(1, "Caminhei até a porta da frente e toquei a campainha no silêncio da varanda.", ""),
                SceneSpec(2, "Vi botas molhadas de lama na porta da frente antes mesmo de alguém responder.", ""),
                SceneSpec(3, "A porta se abriu devagar revelando uma jovem parada com vestido branco.", ""),
            ],
            youtube_title="Entrega noturna",
            caption_text="Comente!",
            hashtags=["#terror"],
        )
        d_facade = sd.plan_story_directives(s_facade, channel_key="terror")
        for d in d_facade:
            _validate_valid_sets(d)
        assert d_facade[0].env_id == "house_exterior" and d_facade[0].action_beat == "approach_ring_bell", d_facade[0]
        assert d_facade[1].env_id == "house_exterior" and d_facade[1].action_beat == "muddy_boots_doorstep", d_facade[1]
        assert d_facade[2].env_id == "house_exterior" and d_facade[2].action_beat == "ring_bell_door_opens_reveal", d_facade[2]

        # 7) monster_or_stalker_reveal em ambiente aberto (woods_basement) mantém door_state='closed'
        d_forest_check = sd.plan_story_directives(_build_forest_creature_script(), channel_key="terror")
        assert d_forest_check[2].action_beat == "monster_or_stalker_reveal"
        assert d_forest_check[2].door_state == "closed", d_forest_check[2]

    print("[7/7 OK] Refinamentos de door_state, props, falsos positivos, PT-BR, fachada e _TENSE_BEATS validados.")


def test_long_draft_tts_display_and_manifest_regressions() -> None:
    import tempfile
    from pathlib import Path
    import src.flat25d_animator as fa
    import src.long_script_generator as lsg
    import src.tts_generator as tg

    # 1) _generate_long_draft_with_gemini sem NameError com _call_gemini_with_retry mockado
    def _chap_text(n: int, words_count: int) -> str:
        base = (
            f"No capítulo {n} eu escutei passos lentos no corredor escuro da casa antiga "
            "e segurei a lanterna tremendo enquanto a chuva batia forte na janela fechada."
        )
        toks = base.split()
        out = []
        while len(out) < words_count:
            out.extend(toks)
        return " ".join(out[:words_count]) + "."

    fake_long_json = {
        "title": "A Casa na Mata Fechada",
        "youtube_title": "A Casa na Mata Fechada",
        "caption_text": "O que você faria? Comente!",
        "chapters": [
            {"chapter_index": 0, "title": "Cold Open", "narration_text": _chap_text(0, 110)},
            {"chapter_index": 1, "title": "Ato I", "narration_text": _chap_text(1, 360)},
            {"chapter_index": 2, "title": "Ato II", "narration_text": _chap_text(2, 560)},
            {"chapter_index": 3, "title": "Ato III", "narration_text": _chap_text(3, 410)},
            {"chapter_index": 4, "title": "CTA", "narration_text": _chap_text(4, 75)},
        ],
    }

    with (
        patch.object(cfg, "GEMINI_API_KEY", "fake_key"),
        patch("src.gemini_client._call_gemini_with_retry", return_value=SimpleNamespace(text=json.dumps(fake_long_json))) as mock_long,
    ):
        draft = lsg._generate_long_draft_with_gemini(stories=None, topic="casa na mata", channel_key="terror")
        assert mock_long.call_count == 1
        assert len(draft.chapters) == 5
        assert draft.title == "A Casa na Mata Fechada"

    # 2) TTS display normalization: grafia correta + fusão de 'skin'+'uólkers' + pontuação com contagem divergente
    original_txt = "Vi um skinwalker, dois skinwalkers, um wendigo e um poltergeist na mata!"
    raw_timings = [
        tg.WordTiming("Vi", 0.0, 0.2),
        tg.WordTiming("um", 0.2, 0.35),
        tg.WordTiming("skin-uólker", 0.35, 0.8),
        tg.WordTiming("dois", 0.85, 1.05),
        tg.WordTiming("skin", 1.05, 1.3),
        tg.WordTiming("uólkers", 1.3, 1.6),
        tg.WordTiming("um", 1.65, 1.8),
        tg.WordTiming("uêndigo", 1.8, 2.2),
        tg.WordTiming("e", 2.2, 2.3),
        tg.WordTiming("um", 2.3, 2.45),
        tg.WordTiming("pôltergaist", 2.45, 2.9),
        tg.WordTiming("na", 2.9, 3.05),
        tg.WordTiming("mata", 3.05, 3.4),
    ]
    # Note: raw_timings tem 13 tokens enquanto original_txt tem 12 tokens ('skin' + 'uólkers' separados!)
    # Além disso, testar divergência extra com palavra extra inserida no audio ('ali')
    raw_timings_divergent = raw_timings[:-1] + [
        tg.WordTiming("ali", 3.05, 3.2),
        tg.WordTiming("mata", 3.2, 3.5),
    ]
    restored = tg._attach_punctuation_to_words(original_txt, raw_timings_divergent)
    joined_words = " ".join(w.word for w in restored)
    assert "skinwalker," in joined_words, f"Pontuação em skinwalker perdida: {joined_words!r}"
    assert "skinwalkers," in joined_words, f"Fusão/pontuação de skinwalkers falhou: {joined_words!r}"
    assert "wendigo" in joined_words and "poltergeist" in joined_words, joined_words
    assert "mata!" in joined_words, f"Pontuação final com contagem divergente perdida: {joined_words!r}"
    # Verifica timestamps preservados no par fundido ('skin' + 'uólkers')
    sw_plural = next(w for w in restored if w.word.startswith("skinwalkers"))
    assert sw_plural.start_sec == 1.05 and sw_plural.end_sec == 1.6, sw_plural

    with tempfile.TemporaryDirectory() as tmp_d:
        ass_file = Path(tmp_d) / "test.ass"
        tg._build_ass_subtitles(restored, ass_file)
        ass_txt = ass_file.read_text(encoding="utf-8-sig")
        for forbidden in ("UÓLKER", "UÊNDIGO", "PÔLTERGAIST"):
            assert forbidden not in ass_txt, f"Vazamento fonético '{forbidden}' no .ass:\n{ass_txt}"
        for expected in ("SKINWALKER", "SKINWALKERS", "WENDIGO", "POLTERGEIST"):
            assert expected in ass_txt, f"Termo esperado '{expected}' ausente no .ass:\n{ass_txt}"

        # 4) Salvamento de directives_25d.json
        sample_dirs = sd._plan_horror_directives(_build_forest_creature_script(), "terror")
        manifest_path = fa.save_directives_25d_manifest(
            sample_dirs,
            Path(tmp_d),
            story_id="test_manifest_01",
            channel_key="terror",
        )
        assert manifest_path.exists()
        loaded = json.loads(manifest_path.read_text(encoding="utf-8"))
        assert loaded["story_id"] == "test_manifest_01"
        assert loaded["channel_key"] == "terror"
        assert len(loaded["directives"]) == 5
        assert loaded["directives"][2]["action_beat"] == "monster_or_stalker_reveal"

    # 3) Paridade determinística do Diretor 2.5D Gemini: woods_basement nunca retorna door_state='open_dark'
    assert hasattr(sd, "_EXPLICIT_LOCK_RE") and hasattr(sd, "_OPEN_OR_VEHICLE_ENVS")
    parity_script = AdaptedScript(
        story_id="test_gemini_parity_door",
        subreddit="nosleep",
        author="u/t",
        upvotes_display="500",
        comments_display="20",
        hook_title_pt="Noite na mata",
        protagonist_lego="explorer",
        scenes=[
            SceneSpec(1, "Ouvi um estalo estranho na mata escura.", ""),
            SceneSpec(2, "Uma criatura alta e pálida apareceu atrás da árvore.", ""),
            SceneSpec(3, "Corri desesperado pela trilha tentando fugir.", ""),
        ],
        youtube_title="Noite na mata",
        caption_text="Comente!",
        hashtags=["#terror"],
    )
    bad_door_payload = {
        "directives": [
            {"index": 1, "env_id": "woods_basement", "action_beat": "hear_strange_sound", "camera_mode": "wide_pan", "prop_main": "flashlight", "door_state": "open_dark", "overlay_cue": "", "extras": []},
            {"index": 2, "env_id": "woods_basement", "action_beat": "monster_or_stalker_reveal", "camera_mode": "push_in", "prop_main": "flashlight", "door_state": "open_dark", "overlay_cue": "heartbeat", "extras": ["entity"]},
            {"index": 3, "env_id": "woods_basement", "action_beat": "flee_escape", "camera_mode": "handheld_tense", "prop_main": "flashlight", "door_state": "open_dark", "overlay_cue": "", "extras": []},
        ]
    }
    with (
        patch.object(cfg, "GEMINI_API_KEY", "fake_key"),
        patch("src.gemini_client._call_gemini_with_retry", return_value=SimpleNamespace(text=json.dumps(bad_door_payload))),
    ):
        parity_dirs = sd._plan_25d_directives_with_gemini(parity_script, channel_key="terror")
        assert parity_dirs is not None
        assert all(d.door_state == "closed" for d in parity_dirs), (
            f"Paridade 2.5D falhou em woods_basement: {[d.door_state for d in parity_dirs]}"
        )

    print("[8/8 OK] Regressões long_script_generator, TTS display/pontuação, paridade Gemini 2.5D e directives_25d.json validadas.")


def test_visual_presets_autofacing_props_rain_and_username() -> None:
    import tempfile
    from pathlib import Path
    import cairo
    import numpy as np
    import src.flat25d_animator as fa
    import src.reddit_card as rc

    # 1) Detector local de aparência da entidade + override por JSON + fallback inválido
    assert sd.detect_entity_appearance("Uma figura branca e luminosa apareceu na mata.") == "white_glow"
    assert sd.detect_entity_appearance("Uma figura totalmente branca apareceu no corredor.") == "white_glow"
    assert sd.detect_entity_appearance("Um ser completamente branco observava da janela.") == "white_glow"
    assert sd.detect_entity_appearance("Um carro branco passou devagar pela estrada.") == "shadow"
    assert sd.detect_entity_appearance("A porta branca do quarto estava encostada.") == "shadow"
    assert sd.detect_entity_appearance("Ele usava uma camisa branca na foto.") == "shadow"
    assert sd.detect_entity_appearance("Um clarão brilhante tomou o vulto.") == "white_glow"
    assert sd.detect_entity_appearance("Um fantasma pálido e transparente flutuava ali.") == "ghost_pale"
    assert sd.detect_entity_appearance("O demônio tinha olhos vermelhos brilhando.") == "silhouette_red_eyes"
    assert sd.detect_entity_appearance("Uma silhueta escura me observava no corredor.") == "shadow"
    assert sd.detect_entity_appearance("Figura branca", explicit="silhouette_red_eyes") == "silhouette_red_eyes"
    assert sd.detect_entity_appearance("Figura branca e luminosa", explicit="preset_invalido") == "white_glow"

    parsed_script = AdaptedScript.from_dict(
        {
            "story_id": "test_presets_01",
            "subreddit": "nosleep",
            "author": "u/PoopIFart",
            "upvotes_display": "1.2k",
            "comments_display": "50",
            "hook_title_pt": "A figura branca na chuva",
            "protagonist_lego": "explorer",
            "youtube_title": "A figura branca na chuva",
            "caption_text": "Comente!",
            "hashtags": ["#terror"],
            "scenes": [
                {
                    "index": 1,
                    "narration": "Peguei a lanterna e caminhei na mata sob chuva forte.",
                    "lego_prompt": "woods rain",
                },
                {
                    "index": 2,
                    "narration": "Uma figura branca e luminosa apareceu atrás da árvore.",
                    "lego_prompt": "white entity",
                },
                {
                    "index": 3,
                    "narration": "Corri para dentro de casa ainda ofegante.",
                    "lego_prompt": "run inside",
                },
                {
                    "index": 4,
                    "narration": "Larguei a lanterna na mesa e tentei recuperar o fôlego.",
                    "lego_prompt": "drop flashlight",
                    "drop_prop": True,
                },
            ],
        }
    )
    with patch.object(cfg, "GEMINI_API_KEY", ""):
        dirs_p = sd.plan_story_directives(parsed_script, channel_key="terror")

    assert dirs_p[1].entity_appearance == "white_glow", dirs_p[1]
    assert dirs_p[0].prop_main == "flashlight"
    assert dirs_p[1].prop_main == "flashlight"
    # Persistência de active_prop na cena 3 (sem drop_prop), e limpeza na cena 4 (drop_prop=True)
    assert dirs_p[2].prop_main == "flashlight", f"Lanterna deveria persistir até largar: {dirs_p[2]}"
    assert dirs_p[3].prop_main == "", f"drop_prop deveria limpar prop_main: {dirs_p[3]}"

    # Testa troca de prop e prop="none" explícito em apply_prop_persistence
    s_swap = [
        SceneSpec(1, "Caminhei com a lanterna.", ""),
        SceneSpec(2, "Continuei olhando em volta.", ""),
        SceneSpec(3, "Peguei o celular.", "", {"prop": "phone"}),
        SceneSpec(4, "Guardei tudo.", "", {"prop": "none"}),
        SceneSpec(5, "Fiquei parado.", ""),
    ]
    d_swap = [
        sd.SceneDirective(1, 5, "woods_basement", "investigate_darkness", "wide_pan", "23:00", "flashlight", "", "closed", "fog", True),
        sd.SceneDirective(2, 5, "woods_basement", "search_look", "medium_two", "23:05", "", "", "closed", "fog", True),
        sd.SceneDirective(3, 5, "bedroom_night", "phone_message", "push_in", "23:10", "", "", "closed", "fog", True),
        sd.SceneDirective(4, 5, "bedroom_night", "alone_disturbed_reflection", "wide_pan", "23:15", "phone", "", "closed", "fog", True),
        sd.SceneDirective(5, 5, "bedroom_night", "lingering_horror_ending", "push_in", "23:20", "", "", "closed", "fog", True),
    ]
    d_swap = sd.apply_prop_persistence(d_swap, s_swap)
    assert [d.prop_main for d in d_swap] == ["flashlight", "flashlight", "phone", "", ""], [d.prop_main for d in d_swap]

    # 2) Auto-facing
    assert sd.compute_auto_facing(300.0, 800.0, -1, "monster_or_stalker_reveal", True) == 1
    assert sd.compute_auto_facing(800.0, 300.0, 1, "monster_or_stalker_reveal", True) == -1
    assert sd.compute_auto_facing(300.0, 800.0, -1, "flee_escape", True) == -1

    # 3) Contraste visual entre shadow e white_glow + chuva sem erro
    def _mean_luma_for_preset(preset_name: str) -> float:
        surf = cairo.ImageSurface(cairo.FORMAT_ARGB32, 320, 480)
        c = cairo.Context(surf)
        c.set_source_rgb(0.02, 0.03, 0.05)
        c.rectangle(0, 0, 320, 480)
        c.fill()
        fa._draw_stylized_rig(
            c, x=160, foot_y=420, scale=0.95, facing=-1,
            hair_style="silhouette", pose="stand_watch", emotion="shadow_eyes",
            t=1.0, entity_preset=preset_name,
        )
        arr = np.frombuffer(surf.get_data(), dtype=np.uint8).reshape((480, 320, 4))
        return float(arr[:, :, :3].mean())

    luma_shadow = _mean_luma_for_preset("shadow")
    luma_white = _mean_luma_for_preset("white_glow")
    luma_ghost = _mean_luma_for_preset("ghost_pale")
    assert luma_white > luma_ghost > luma_shadow, (luma_shadow, luma_ghost, luma_white)

    # Renderização completa de chuva (traços inclinados) e presets no render_directed_scene_frame
    cast_p = sd.build_story_cast(parsed_script, "terror")
    assert sd._entity_emotion(cast_p.antagonist, "white_glow") == "hollow_dark_eyes"
    assert sd._entity_emotion(cast_p.antagonist, "ghost_pale") == "hollow_dark_eyes"
    surf_full = cairo.ImageSurface(cairo.FORMAT_ARGB32, sd.W, sd.H)
    ctx_full = cairo.Context(surf_full)
    rng = np.random.default_rng(7)
    parts = np.column_stack(
        [rng.uniform(0, sd.W, 40), rng.uniform(0, sd.H, 40), rng.uniform(2.0, 5.0, 40), rng.uniform(40.0, 90.0, 40), rng.uniform(0.5, 1.5, 40)]
    )
    sd.render_directed_scene_frame(ctx_full, dirs_p[1], cast_p, prog=0.5, t=1.5, particles=parts, duration_sec=6.0)
    road_rain_dir = sd.SceneDirective(
        1, 1, "car_road_night", "car_followed_night", "wide_pan", "23:30",
        "", "rain", "closed", "fog", True,
    )
    sd.render_directed_scene_frame(ctx_full, road_rain_dir, cast_p, prog=0.5, t=1.5, particles=parts, duration_sec=6.0)

    # 4) Sanitização de username no card do Reddit
    bad_authors = ["u/PoopIFart", "MemeLord69", "troll_420_lol", "", "[deleted]", "ButtMaster"]
    for bad in bad_authors:
        san = rc.sanitize_reddit_username(bad, title="Algo me observava no escuro")
        assert san.startswith("throwaway_") and len(san) == len("throwaway_0000"), (bad, san)
    assert rc.sanitize_reddit_username("u/PoopIFart", title="T1") == rc.sanitize_reddit_username("u/PoopIFart", title="T1")
    assert rc.sanitize_reddit_username("u/CreepyNightWatcher", title="T1") == "CreepyNightWatcher"
    assert rc.sanitize_reddit_username("ClassicHorrorFan", title="T1") == "ClassicHorrorFan"

    with tempfile.TemporaryDirectory() as tmp_card:
        card_png = rc.generate_reddit_card(
            subreddit="nosleep",
            author="u/PoopIFart",
            title="A figura branca na chuva",
            upvotes="1.2k",
            comments="50",
            output_path=Path(tmp_card) / "card.png",
            theme="horror_red",
            visual_style="flat25d",
        )
        assert card_png.exists() and card_png.stat().st_size > 1000

    print("[9/9 OK] Presets de entidade, auto-facing, persistência de props, chuva em traços e filtro de username validados.")


def test_descend_flashlight_basement_guard() -> None:
    import json
    import cairo

    # 1) Sanitização no planejador Gemini (_plan_25d_directives_with_gemini)
    script_gemini = AdaptedScript.from_dict(
        {
            "story_id": "test_descend_guard_01",
            "subreddit": "nosleep",
            "author": "NightWatcher",
            "upvotes_display": "900",
            "comments_display": "40",
            "hook_title_pt": "Descendo as escadas",
            "protagonist_lego": "explorer",
            "youtube_title": "Descendo as escadas",
            "caption_text": "Comente!",
            "hashtags": ["#terror"],
            "scenes": [
                {"index": 1, "narration": "Caminhei pela mata escura tentando ouvir algo.", "lego_prompt": "woods"},
                {"index": 2, "narration": "Desci os degraus do porão com a lanterna acesa.", "lego_prompt": "cellar"},
            ],
        }
    )
    mock_payload = json.dumps(
        {
            "directives": [
                {
                    "index": 1,
                    "env_id": "woods_basement",
                    "action_beat": "descend_flashlight",
                    "camera_mode": "wide_pan",
                    "prop_main": "",
                    "door_state": "closed",
                    "overlay_cue": "",
                    "extras": [],
                },
                {
                    "index": 2,
                    "env_id": "basement_cellar",
                    "action_beat": "descend_flashlight",
                    "camera_mode": "wide_pan",
                    "prop_main": "flashlight",
                    "door_state": "closed",
                    "overlay_cue": "",
                    "extras": [],
                },
            ]
        }
    )
    with patch.object(cfg, "GEMINI_API_KEY", "fake-key"), patch(
        "src.gemini_client._call_gemini_with_retry", return_value=SimpleNamespace(text=mock_payload)
    ):
        g_dirs = sd._plan_25d_directives_with_gemini(script_gemini, channel_key="terror")
    assert g_dirs is not None and len(g_dirs) == 2
    assert g_dirs[0].env_id == "woods_basement" and g_dirs[0].action_beat == "investigate_darkness", g_dirs[0]
    assert g_dirs[0].prop_main == "flashlight", g_dirs[0]
    assert g_dirs[1].env_id == "basement_cellar" and g_dirs[1].action_beat == "descend_flashlight", g_dirs[1]

    # 2) Sanitização no fallback offline (shot_config com descend_flashlight fora de basement_cellar)
    script_offline = AdaptedScript.from_dict(
        {
            "story_id": "test_descend_guard_02",
            "subreddit": "nosleep",
            "author": "NightWatcher",
            "upvotes_display": "500",
            "comments_display": "20",
            "hook_title_pt": "Trilha na floresta",
            "protagonist_lego": "explorer",
            "youtube_title": "Trilha na floresta",
            "caption_text": "Comente!",
            "hashtags": ["#terror"],
            "scenes": [
                {
                    "index": 1,
                    "narration": "Segui pela trilha na floresta escura.",
                    "lego_prompt": "woods",
                    "shot_config": {"env_id": "woods_basement", "action_beat": "descend_flashlight"},
                }
            ],
        }
    )
    with patch.object(cfg, "GEMINI_API_KEY", ""):
        off_dirs = sd.plan_story_directives(script_offline, channel_key="terror")
    assert off_dirs[0].env_id == "woods_basement"
    assert off_dirs[0].action_beat == "investigate_darkness", off_dirs[0]
    assert off_dirs[0].prop_main == "flashlight", off_dirs[0]

    # 3) Guard de renderização em _render_horror_beat (não descer do céu fora de basement_cellar)
    cast = sd.build_story_cast(script_gemini, "terror")
    surf = cairo.ImageSurface(cairo.FORMAT_ARGB32, 64, 64)
    ctx = cairo.Context(surf)
    calls: list[tuple[float, float, int, str]] = []

    def _capture_draw_char(_ctx, _look, x, foot_y, _scale, facing, _pose, _em, _t, **kwargs):
        calls.append((float(x), float(foot_y), int(facing), str(kwargs.get("prop", ""))))

    floor_y = 1200.0
    d_woods = sd.SceneDirective(1, 1, "woods_basement", "descend_flashlight", "wide_pan", "23:00", "", "fog", "closed", "", True)
    d_cellar = sd.SceneDirective(1, 1, "basement_cellar", "descend_flashlight", "wide_pan", "23:05", "flashlight", "fog", "closed", "", True)

    with patch.object(sd, "_draw_char", side_effect=_capture_draw_char):
        calls.clear()
        sd._render_horror_beat(ctx, d_woods, cast, prog=0.0, t=0.5, cam_x=0.0, floor_y=floor_y, anchor_x=540.0, dim=1.0, extras_entity_x=150.0)
        assert len(calls) == 1 and calls[0][1] == 1246.0 and calls[0][2] == -1 and calls[0][3] == "flashlight", calls

        calls.clear()
        sd._render_horror_beat(ctx, d_woods, cast, prog=0.0, t=0.5, cam_x=0.0, floor_y=floor_y, anchor_x=540.0, dim=1.0, extras_entity_x=850.0)
        assert len(calls) == 1 and calls[0][1] == 1246.0 and calls[0][2] == 1 and calls[0][3] == "flashlight", calls

        calls.clear()
        sd._render_horror_beat(ctx, d_cellar, cast, prog=0.0, t=0.5, cam_x=0.0, floor_y=floor_y, anchor_x=540.0, dim=1.0)
        sd._render_horror_beat(ctx, d_cellar, cast, prog=0.7, t=2.0, cam_x=0.0, floor_y=floor_y, anchor_x=540.0, dim=1.0)
        assert len(calls) == 2 and calls[0][1] == 606.0 and calls[1][1] == 1206.0, calls

    print("[10/10 OK] Guard de descend_flashlight fora de basement_cellar validado (planejador + renderer).")


def test_cinematic_camera_transform_and_shake() -> None:
    import math
    import cairo
    import numpy as np

    def _assert_no_shake_and_monotonic_zoom(directive: sd.SceneDirective, duration_sec: float = 6.0) -> None:
        prev_zoom = 0.0
        for step in range(11):
            p_val = step / 10.0
            c = sd.compute_camera_transform(directive, prog=p_val, t=p_val * duration_sec, duration_sec=duration_sec)
            assert c["shake_x"] == 0.0, (directive.camera_mode, directive.action_beat, c)
            assert c["shake_y"] == 0.0, (directive.camera_mode, directive.action_beat, c)
            assert c["shake_rot"] == 0.0, (directive.camera_mode, directive.action_beat, c)
            assert c["tilt"] == 0.0, (directive.camera_mode, directive.action_beat, c)
            assert c["zoom"] >= prev_zoom - 1e-12, (directive.camera_mode, p_val, prev_zoom, c["zoom"])
            prev_zoom = c["zoom"]
            # Overscan garante que nenhum canto da tela exponha borda vazia
            for sx, sy in ((0.0, 0.0), (float(sd.W), 0.0), (0.0, float(sd.H)), (float(sd.W), float(sd.H))):
                dx = sx - c["pivot_x"]
                dy = sy - (c["pivot_y"] + c["cam_y"])
                wx = c["pivot_x"] + dx / c["zoom"]
                wy = c["pivot_y"] + dy / c["zoom"]
                assert -1e-4 <= wx <= sd.W + 1e-4 and -1e-4 <= wy <= sd.H + 1e-4, (wx, wy, c)

    # 1) Revelação / tensão: zoom monotonicamente crescente, pivô deslocado para entidade à direita, sem shake
    d_rev = sd.SceneDirective(
        1, 5, "woods_basement", "monster_or_stalker_reveal", "push_in", "23:10",
        "flashlight", "fog", "closed", "heartbeat", True, extras=("entity",),
    )
    _assert_no_shake_and_monotonic_zoom(d_rev, duration_sec=6.0)
    c0 = sd.compute_camera_transform(d_rev, prog=0.0, t=0.0, duration_sec=6.0)
    c_mid = sd.compute_camera_transform(d_rev, prog=0.55, t=3.3, duration_sec=6.0)
    c1 = sd.compute_camera_transform(d_rev, prog=1.0, t=6.0, duration_sec=6.0)
    assert c0["zoom"] < c_mid["zoom"] < c1["zoom"], (c0, c_mid, c1)
    assert c1["zoom"] >= 1.22, c1
    assert 0.49 * sd.H <= c_mid["pivot_y"] <= 0.53 * sd.H, c_mid
    assert c_mid["pivot_x"] > sd.W * 0.50, c_mid

    # 2) Fuga / handheld_tense: câmera 100% estável sem shake e zoom monotônico
    d_flee = sd.SceneDirective(
        2, 5, "woods_basement", "flee_escape", "handheld_tense", "23:15",
        "flashlight", "fog", "closed", "", True,
    )
    _assert_no_shake_and_monotonic_zoom(d_flee, duration_sec=5.0)

    # 3) medium_two: sem oscilação senoidal dependente de `t`
    d_med = sd.SceneDirective(
        3, 5, "living_room_couch", "alone_routine", "medium_two", "22:30",
        "", "fog", "closed", "", True,
    )
    _assert_no_shake_and_monotonic_zoom(d_med, duration_sec=5.0)
    m_a = sd.compute_camera_transform(d_med, prog=0.5, t=1.0, duration_sec=5.0)
    m_b = sd.compute_camera_transform(d_med, prog=0.5, t=3.7, duration_sec=5.0)
    assert m_a["cam_y"] == m_b["cam_y"] and m_a["zoom"] == m_b["zoom"], (m_a, m_b)

    # 4) Cena calma (wide_pan): shake zerado e drift/zoom suave
    d_calm = sd.SceneDirective(
        1, 4, "bathroom_mirror", "alone_routine", "wide_pan", "22:10",
        "", "fog", "closed", "", True,
    )
    _assert_no_shake_and_monotonic_zoom(d_calm, duration_sec=5.0)
    cc0 = sd.compute_camera_transform(d_calm, prog=0.0, t=0.0, duration_sec=5.0)
    cc1 = sd.compute_camera_transform(d_calm, prog=1.0, t=5.0, duration_sec=5.0)
    assert 0.07 <= (cc1["zoom"] - cc0["zoom"]) <= 0.14, (cc0["zoom"], cc1["zoom"])

    # 5) Renderização real de frames em render_directed_scene_frame para fuga e revelação
    script_cam = AdaptedScript.from_dict(
        {
            "story_id": "test_cam_01",
            "subreddit": "nosleep",
            "author": "NightWatcher",
            "upvotes_display": "500",
            "comments_display": "25",
            "hook_title_pt": "Fuga na floresta",
            "protagonist_lego": "explorer",
            "youtube_title": "Fuga na floresta",
            "caption_text": "Comente!",
            "hashtags": ["#terror"],
            "scenes": [{"index": 1, "narration": "Corri pela mata com a lanterna.", "lego_prompt": "woods"}],
        }
    )
    cast = sd.build_story_cast(script_cam, "terror")
    surf = cairo.ImageSurface(cairo.FORMAT_ARGB32, sd.W, sd.H)
    ctx = cairo.Context(surf)
    rng = np.random.default_rng(11)
    parts = np.column_stack(
        [rng.uniform(0, sd.W, 30), rng.uniform(0, sd.H, 30), rng.uniform(2.0, 5.0, 30), rng.uniform(40.0, 90.0, 30), rng.uniform(0.5, 1.5, 30)]
    )
    sd.render_directed_scene_frame(ctx, d_flee, cast, prog=0.45, t=2.2, particles=parts, duration_sec=5.5)
    sd.render_directed_scene_frame(ctx, d_rev, cast, prog=0.22, t=1.3, particles=parts, duration_sec=6.0)

    print("[11/11 OK] Câmera 2.5D estável (sem shake/oscilação, zoom smoothstep monotônico e overscan) validada.")


def test_narrative_coherence_five_fixes() -> None:
    import cairo
    import numpy as np

    # 1) Caminhonete em estrada de terra a 70 por hora -> car_driving_night (e não woods_basement)
    # + 2) Cena final com "só sumiu quando chegamos perto das primeiras casas da área residencial"
    #      não corta para bedroom_night e não inclui entity / threat_present
    truck_script = AdaptedScript.from_dict(
        {
            "story_id": "test_truck_01",
            "subreddit": "nosleep",
            "author": "EstradaNoturna",
            "upvotes_display": "1.1k",
            "comments_display": "42",
            "hook_title_pt": "Algo nos seguiu na estrada de terra",
            "protagonist_lego": "explorer",
            "youtube_title": "Algo nos seguiu na estrada de terra",
            "caption_text": "Comente!",
            "hashtags": ["#terror"],
            "scenes": [
                {
                    "index": 1,
                    "narration": "Eu dirigia minha caminhonete por uma estrada de terra deserta a 70 por hora quando meu amigo de infância apontou para fora.",
                    "lego_prompt": "pickup truck dirt road",
                },
                {
                    "index": 2,
                    "narration": "Uma criatura pálida corria ao lado das árvores acompanhando a velocidade pelo para-brisa.",
                    "lego_prompt": "creature alongside truck",
                },
                {
                    "index": 3,
                    "narration": "A coisa só sumiu quando chegamos perto das primeiras casas da área residencial.",
                    "lego_prompt": "vanished near houses",
                },
            ],
        }
    )
    with patch.object(cfg, "GEMINI_API_KEY", ""):
        t_dirs = sd.plan_story_directives(truck_script, channel_key="terror")
    assert t_dirs[0].env_id == "car_driving_night", t_dirs[0]
    assert t_dirs[1].env_id == "car_driving_night", t_dirs[1]
    assert t_dirs[2].env_id not in ("bedroom_night", "dark_hallway_door", "woods_basement"), t_dirs[2]
    assert "entity" not in t_dirs[2].extras and "threat_present" not in t_dirs[2].extras, t_dirs[2]
    assert t_dirs[2].action_beat not in ("bed_intruder_reveal", "monster_or_stalker_reveal", "intruder_on_couch_reveal"), t_dirs[2]

    # Mesmo via Gemini mockado tentando devolver bedroom_night + entity + over_shoulder externo + flashback falso
    bad_llm_payload = json.dumps(
        {
            "directives": [
                {"index": 1, "env_id": "woods_basement", "action_beat": "memory_flashback_friends", "camera_mode": "over_shoulder", "prop_main": "", "door_state": "closed", "overlay_cue": "", "extras": []},
                {"index": 2, "env_id": "woods_basement", "action_beat": "monster_or_stalker_reveal", "camera_mode": "push_in", "prop_main": "", "door_state": "closed", "overlay_cue": "heartbeat", "extras": ["entity"]},
                {"index": 3, "env_id": "bedroom_night", "action_beat": "bed_intruder_reveal", "camera_mode": "push_in", "prop_main": "", "door_state": "closed", "overlay_cue": "heartbeat", "extras": ["entity", "threat_present"]},
            ]
        }
    )
    with patch.object(cfg, "GEMINI_API_KEY", "fake-key"), patch(
        "src.gemini_client._call_gemini_with_retry", return_value=SimpleNamespace(text=bad_llm_payload)
    ):
        g_truck = sd._plan_25d_directives_with_gemini(truck_script, channel_key="terror")
    assert g_truck is not None
    assert g_truck[0].env_id == "car_driving_night", g_truck[0]
    assert g_truck[0].action_beat != "memory_flashback_friends", g_truck[0]
    assert g_truck[0].camera_mode != "over_shoulder", g_truck[0]
    assert g_truck[1].env_id == "car_driving_night", g_truck[1]
    assert g_truck[2].env_id not in ("bedroom_night", "dark_hallway_door"), g_truck[2]
    assert "entity" not in g_truck[2].extras and "threat_present" not in g_truck[2].extras, g_truck[2]
    assert g_truck[2].action_beat not in ("bed_intruder_reveal", "monster_or_stalker_reveal", "intruder_on_couch_reveal"), g_truck[2]

    # 3) Duas cenas consecutivas com criatura na mata não repetem monster_or_stalker_reveal seguidas
    repeat_script = AdaptedScript.from_dict(
        {
            "story_id": "test_no_repeat_01",
            "subreddit": "nosleep",
            "author": "Matagal",
            "upvotes_display": "600",
            "comments_display": "19",
            "hook_title_pt": "Na mata",
            "protagonist_lego": "explorer",
            "youtube_title": "Na mata",
            "caption_text": "Comente!",
            "hashtags": ["#terror"],
            "scenes": [
                {"index": 1, "narration": "Na floresta, uma criatura pálida e curvada apareceu atrás da árvore.", "lego_prompt": "woods"},
                {"index": 2, "narration": "A criatura pálida continuava parada me olhando no escuro entre as árvores.", "lego_prompt": "woods2"},
            ],
        }
    )
    with patch.object(cfg, "GEMINI_API_KEY", ""):
        rep_off = sd.plan_story_directives(repeat_script, channel_key="terror")
    assert rep_off[0].action_beat == "monster_or_stalker_reveal", rep_off
    assert rep_off[1].action_beat != "monster_or_stalker_reveal", rep_off

    rep_llm = json.dumps(
        {
            "directives": [
                {"index": 1, "env_id": "woods_basement", "action_beat": "monster_or_stalker_reveal", "camera_mode": "push_in", "prop_main": "flashlight", "door_state": "closed", "overlay_cue": "heartbeat", "extras": ["entity"]},
                {"index": 2, "env_id": "woods_basement", "action_beat": "monster_or_stalker_reveal", "camera_mode": "push_in", "prop_main": "flashlight", "door_state": "closed", "overlay_cue": "heartbeat", "extras": ["entity"]},
            ]
        }
    )
    with patch.object(cfg, "GEMINI_API_KEY", "fake-key"), patch(
        "src.gemini_client._call_gemini_with_retry", return_value=SimpleNamespace(text=rep_llm)
    ):
        rep_g = sd._plan_25d_directives_with_gemini(repeat_script, channel_key="terror")
    assert rep_g is not None and rep_g[0].action_beat == "monster_or_stalker_reveal"
    assert rep_g[1].action_beat != "monster_or_stalker_reveal", rep_g

    # 4) over_shoulder em woods_basement NÃO desenha a barra preta vertical (260 x H+200)
    # + 5) flee_escape anima a entidade com pose="walk"
    cast = sd.build_story_cast(repeat_script, "terror")
    surf = cairo.ImageSurface(cairo.FORMAT_ARGB32, sd.W, sd.H)
    ctx = cairo.Context(surf)
    rng = np.random.default_rng(17)
    parts = np.column_stack(
        [rng.uniform(0, sd.W, 20), rng.uniform(0, sd.H, 20), rng.uniform(2.0, 5.0, 20), rng.uniform(40.0, 90.0, 20), rng.uniform(0.5, 1.5, 20)]
    )
    rects_seen: list[tuple[float, float, float, float]] = []
    orig_rr = sd._rounded_rect

    def _spy_rr(c, x, y, w, h, r):
        rects_seen.append((float(x), float(y), float(w), float(h)))
        return orig_rr(c, x, y, w, h, r)

    d_os_woods = sd.SceneDirective(1, 1, "woods_basement", "investigate_darkness", "over_shoulder", "23:10", "flashlight", "fog", "closed", "", True)
    d_os_hall = sd.SceneDirective(1, 1, "dark_hallway_door", "investigate_darkness", "over_shoulder", "23:10", "flashlight", "fog", "closed", "", True)
    with patch.object(sd, "_rounded_rect", side_effect=_spy_rr):
        rects_seen.clear()
        sd.render_directed_scene_frame(ctx, d_os_woods, cast, prog=0.5, t=2.0, particles=parts, duration_sec=5.0)
        assert not any(abs(w - 260.0) < 1e-3 and abs(h - (sd.H + 200.0)) < 1e-3 for _, _, w, h in rects_seen), rects_seen

        rects_seen.clear()
        sd.render_directed_scene_frame(ctx, d_os_hall, cast, prog=0.5, t=2.0, particles=parts, duration_sec=5.0)
        assert any(abs(w - 260.0) < 1e-3 and abs(h - (sd.H + 200.0)) < 1e-3 for _, _, w, h in rects_seen), rects_seen

    d_flee = sd.SceneDirective(1, 1, "woods_basement", "flee_escape", "handheld_tense", "23:15", "flashlight", "fog", "closed", "", True)
    drawn_poses: list[tuple[bool, str, float]] = []
    orig_dp = sd._draw_protagonist

    def _spy_dp(_ctx, look, x, foot_y, scale, facing, pose, emotion, t, **kwargs):
        drawn_poses.append((look is cast.antagonist, str(pose), float(t)))
        return orig_dp(_ctx, look, x, foot_y, scale, facing, pose, emotion, t, **kwargs)

    with patch.object(sd, "_draw_protagonist", side_effect=_spy_dp):
        sd.render_directed_scene_frame(ctx, d_flee, cast, prog=0.5, t=2.5, particles=parts, duration_sec=5.0)
    ent_poses = [p for is_ent, p, _ in drawn_poses if is_ent]
    assert ent_poses and all(p == "walk" for p in ent_poses), drawn_poses

    print("[12/12 OK] Coerência caminhonete, sumiço sem quarto, anti-repetição, over_shoulder externo, flee_escape e flashback validados.")


def test_entity_pacing_and_extras_restraint() -> None:
    import cairo

    # 1) Sequência de 5 cenas mencionando criatura -> apply_entity_pacing impede 3 cenas consecutivas com entidade
    #    e abertura sem aparição física explícita não mostra "entity"
    pacing_script = AdaptedScript.from_dict(
        {
            "story_id": "test_pacing_01",
            "subreddit": "nosleep",
            "author": "RespiroVisual",
            "upvotes_display": "850",
            "comments_display": "35",
            "hook_title_pt": "Trilha sob vigia",
            "protagonist_lego": "explorer",
            "youtube_title": "Trilha sob vigia",
            "caption_text": "Comente!",
            "hashtags": ["#terror"],
            "scenes": [
                {"index": 1, "narration": "Caminhei pela floresta com a lanterna procurando a saída da trilha.", "lego_prompt": "woods"},
                {"index": 2, "narration": "Uma criatura pálida e curvada apareceu atrás da árvore me olhando.", "lego_prompt": "creature1"},
                {"index": 3, "narration": "A silhueta continuava parada entre os troncos no escuro me observando.", "lego_prompt": "creature2"},
                {"index": 4, "narration": "Outra aparição alta com olhos brilhantes surgiu na clareira escura.", "lego_prompt": "creature3"},
                {"index": 5, "narration": "Corri pela mata e tranquei a porta do quarto ofegante.", "lego_prompt": "lock"},
            ],
        }
    )
    # Testando direto apply_entity_pacing sobre diretivas artificiais onde todas teriam entidade
    raw_dirs = [
        sd.SceneDirective(1, 5, "woods_basement", "monster_or_stalker_reveal", "push_in", "23:00", "flashlight", "heartbeat", "closed", "fog", True, extras=("entity",)),
        sd.SceneDirective(2, 5, "woods_basement", "monster_or_stalker_reveal", "push_in", "23:05", "flashlight", "heartbeat", "closed", "fog", True, extras=("entity",)),
        sd.SceneDirective(3, 5, "woods_basement", "monster_or_stalker_reveal", "push_in", "23:10", "flashlight", "heartbeat", "closed", "fog", True, extras=("entity",)),
        sd.SceneDirective(4, 5, "woods_basement", "monster_or_stalker_reveal", "push_in", "23:15", "flashlight", "heartbeat", "closed", "fog", True, extras=("entity",)),
        sd.SceneDirective(5, 5, "bedroom_night", "monster_or_stalker_reveal", "push_in", "23:20", "flashlight", "heartbeat", "closed", "fog", True, extras=("entity",)),
    ]
    paced = sd.apply_entity_pacing(raw_dirs, pacing_script.scenes)
    assert "entity" not in paced[0].extras and paced[0].action_beat != "monster_or_stalker_reveal", paced[0]

    # Verifica que nunca há 3 cenas consecutivas exibindo entidade (direta ou via extras)
    raw_dirs2 = [
        sd.SceneDirective(1, 5, "woods_basement", "search_look", "wide_pan", "23:00", "flashlight", "", "closed", "fog", True, extras=()),
        sd.SceneDirective(2, 5, "woods_basement", "monster_or_stalker_reveal", "push_in", "23:05", "flashlight", "heartbeat", "closed", "fog", True, extras=("entity",)),
        sd.SceneDirective(3, 5, "woods_basement", "bed_intruder_reveal", "push_in", "23:10", "flashlight", "heartbeat", "closed", "fog", True, extras=("entity",)),
        sd.SceneDirective(4, 5, "woods_basement", "monster_or_stalker_reveal", "push_in", "23:15", "flashlight", "heartbeat", "closed", "fog", True, extras=("entity", "threat_present")),
        sd.SceneDirective(5, 5, "bedroom_night", "panic_lock_door", "handheld_tense", "23:20", "", "sound_knock", "pounding", "fog", True, extras=()),
    ]
    paced2 = sd.apply_entity_pacing(raw_dirs2, pacing_script.scenes)
    assert "entity" not in paced2[3].extras and "threat_present" not in paced2[3].extras, paced2[3]
    assert paced2[3].action_beat in ("investigate_darkness", "hear_strange_sound", "search_look"), paced2[3]
    assert paced2[3].overlay_cue == "", paced2[3]

    # 2) Limpeza de "entity" e "heartbeat" quando _avoid_repeated_dramatic_beat alterna reveal repetido
    with patch.object(cfg, "GEMINI_API_KEY", ""):
        off_dirs = sd.plan_story_directives(pacing_script, channel_key="terror")
    assert "entity" not in off_dirs[0].extras, off_dirs[0]
    assert off_dirs[1].action_beat == "monster_or_stalker_reveal"
    assert off_dirs[2].action_beat in ("investigate_darkness", "hear_strange_sound", "search_look", "alone_disturbed_reflection"), off_dirs[2]
    assert "entity" not in off_dirs[2].extras and "threat_present" not in off_dirs[2].extras, off_dirs[2]
    assert off_dirs[2].overlay_cue != "heartbeat", off_dirs[2]

    rep_gemini_payload = json.dumps(
        {
            "directives": [
                {"index": 1, "env_id": "woods_basement", "action_beat": "search_look", "camera_mode": "wide_pan", "prop_main": "flashlight", "door_state": "closed", "overlay_cue": "", "extras": ["entity"]},
                {"index": 2, "env_id": "woods_basement", "action_beat": "monster_or_stalker_reveal", "camera_mode": "push_in", "prop_main": "flashlight", "door_state": "closed", "overlay_cue": "heartbeat", "extras": ["entity"]},
                {"index": 3, "env_id": "woods_basement", "action_beat": "monster_or_stalker_reveal", "camera_mode": "push_in", "prop_main": "flashlight", "door_state": "closed", "overlay_cue": "heartbeat", "extras": ["entity", "threat_present"]},
                {"index": 4, "env_id": "woods_basement", "action_beat": "investigate_darkness", "camera_mode": "medium_two", "prop_main": "flashlight", "door_state": "closed", "overlay_cue": "", "extras": []},
                {"index": 5, "env_id": "bedroom_night", "action_beat": "panic_lock_door", "camera_mode": "handheld_tense", "prop_main": "", "door_state": "pounding", "overlay_cue": "sound_knock", "extras": []},
            ]
        }
    )
    with patch.object(cfg, "GEMINI_API_KEY", "fake-key"), patch(
        "src.gemini_client._call_gemini_with_retry", return_value=SimpleNamespace(text=rep_gemini_payload)
    ):
        gem_dirs = sd._plan_25d_directives_with_gemini(pacing_script, channel_key="terror")
    assert gem_dirs is not None
    assert "entity" not in gem_dirs[0].extras, gem_dirs[0]
    assert gem_dirs[2].action_beat in ("investigate_darkness", "hear_strange_sound", "search_look", "alone_disturbed_reflection"), gem_dirs[2]
    assert "entity" not in gem_dirs[2].extras and "threat_present" not in gem_dirs[2].extras, gem_dirs[2]

    # 3) _draw_scene_extras NÃO desenha entidade nos beats focados no protagonista/objeto/porta
    cast = sd.build_story_cast(pacing_script, "terror")
    surf = cairo.ImageSurface(cairo.FORMAT_ARGB32, 64, 64)
    ctx = cairo.Context(surf)
    drawn_extras: list[tuple[str, float, float]] = []

    def _spy_draw_char(_ctx, look, _x, _foot_y, scale, _facing, _pose, _em, _t, **kwargs):
        if look is cast.antagonist:
            drawn_extras.append((str(_pose), float(kwargs.get("alpha", 1.0)), float(scale)))

    with patch.object(sd, "_draw_char", side_effect=_spy_draw_char):
        for blocked_beat in ("search_look", "alone_disturbed_reflection", "read_document", "phone_message", "panic_lock_door"):
            drawn_extras.clear()
            d_blk = sd.SceneDirective(1, 1, "bedroom_night", blocked_beat, "medium_two", "23:10", "", "fog", "closed", "", True, extras=("entity",))
            sd._draw_scene_extras(ctx, d_blk, cast, prog=0.5, t=1.5, cam_x=0.0, floor_y=1385.0)
            assert not drawn_extras, f"{blocked_beat} não deveria desenhar entidade em _draw_scene_extras: {drawn_extras}"

        for allowed_beat in ("hear_strange_sound", "investigate_darkness"):
            drawn_extras.clear()
            d_ok = sd.SceneDirective(1, 1, "woods_basement", allowed_beat, "medium_two", "23:10", "flashlight", "fog", "closed", "", True, extras=("entity",))
            sd._draw_scene_extras(ctx, d_ok, cast, prog=0.5, t=1.5, cam_x=0.0, floor_y=1385.0)
            assert len(drawn_extras) == 1 and drawn_extras[0][1] <= 0.55 and drawn_extras[0][2] <= 0.90, drawn_extras

    # 4) Cenas com luzes acesas ou rotina/busca sem presença física explícita não recebem "entity"
    lights_script = AdaptedScript.from_dict(
        {
            "story_id": "test_lights_01",
            "subreddit": "nosleep",
            "author": "LuzAcesa",
            "upvotes_display": "400",
            "comments_display": "12",
            "hook_title_pt": "Luzes da casa",
            "protagonist_lego": "explorer",
            "youtube_title": "Luzes da casa",
            "caption_text": "Comente!",
            "hashtags": ["#terror"],
            "scenes": [
                {"index": 1, "narration": "Noite no quarto, vi uma criatura alta parada ao pé da cama.", "lego_prompt": "bed"},
                {"index": 2, "narration": "Acendi as luzes do quarto e olhei cada sombra do cômodo vazio.", "lego_prompt": "lights"},
                {"index": 3, "narration": "Procurei por trás dos móveis tentando achar qualquer pista da criatura.", "lego_prompt": "search"},
            ],
        }
    )
    with patch.object(cfg, "GEMINI_API_KEY", ""):
        l_dirs = sd.plan_story_directives(lights_script, channel_key="terror")
    assert "entity" not in l_dirs[1].extras, l_dirs[1]
    assert "entity" not in l_dirs[2].extras, l_dirs[2]

    print("[13/13 OK] Pacing de entidade, limpeza pós-anti-repetição, restrição em _draw_scene_extras e luzes acesas validados.")


def test_cairo_25d_scope_and_companion_persistence() -> None:
    import cairo
    import src.reddit_fetcher as rf

    # 1) is_cairo_25d_compatible rejeita criaturas fora do catálogo e aprova os 4 pilares
    bad_bodies = [
        ("Tiny 30 cm little people in my yard", "I looked through my bedroom window and saw tiny people about 30 cm tall crawling in the grass."),
        ("Creature with tentacles", "I saw a dark spider creature with huge tentacles staring outside the hallway door."),
        ("Antlered beast on airplane", "I saw an antlered beast standing inside the airplane cabin near the door."),
    ]
    for b_title, b_text in bad_bodies:
        ok, reason = rf.is_cairo_25d_compatible(b_title, b_text)
        assert ok is False and reason == "out_of_cairo_25d_catalog", (b_title, ok, reason)
        pad_body = (b_text + " ") * 15
        score, _, sigs = rf.compute_horror_relevance_score(b_title, pad_body, upvotes=300)
        assert score == -1.0 and "out_of_cairo_25d_catalog" in sigs, (b_title, score, sigs)

    pillar_cases = [
        ("Shadow figure watching me", "I woke up at night and saw a tall shadow figure watching me silently in the dark."),
        ("Knocks on my bedroom door", "I heard three knocks on my bedroom door and looked at the hallway mirror."),
        ("Alone on the rural highway", "I was driving my car down an empty highway at night when headlights flashed behind me."),
        ("Something followed us on the trail", "We walked along the dark woods trail near our cabin with a flashlight."),
    ]
    for p_title, p_text in pillar_cases:
        ok, reason = rf.is_cairo_25d_compatible(p_title, p_text)
        assert ok is True and reason.startswith("cairo_25d:"), (p_title, ok, reason)
        pad_body = f"I was terrified when {p_text} I saw it staring at me from the window."
        while len(pad_body) < cfg.MIN_STORY_CHARS_SHORT + 50:
            pad_body += " " + p_text + " I looked at the door and saw the shadow figure."
        score, _, sigs = rf.compute_horror_relevance_score(p_title, pad_body, upvotes=250)
        assert score > 0.0 and "cairo_25d_compatible" in sigs, (p_title, score, sigs)

    # 2) build_story_cast com 'minha amiga Charlotte' cria secondary feminina com cabelo feminino
    comp_script = AdaptedScript.from_dict(
        {
            "story_id": "test_charlotte_comp",
            "subreddit": "nosleep",
            "author": "u/caminhante",
            "upvotes_display": "950",
            "comments_display": "42",
            "hook_title_pt": "Algo nos seguiu na trilha da mata",
            "protagonist_lego": "explorer",
            "protagonist_gender": "male",
            "youtube_title": "Algo na trilha",
            "caption_text": "Comente!",
            "hashtags": ["#terror"],
            "scenes": [
                {"index": 1, "narration": "Eu e minha amiga Charlotte caminhávamos pela trilha da mata à noite.", "lego_prompt": "woods"},
                {"index": 2, "narration": "Nós ouvimos um galho quebrar perto das árvores e paramos olhando em volta.", "lego_prompt": "woods2"},
                {"index": 3, "narration": "Vimos uma figura alta e pálida parada atrás do tronco nos observando.", "lego_prompt": "creature"},
                {"index": 4, "narration": "Nós corremos desesperados pela trilha e voltamos para dentro de casa.", "lego_prompt": "flee"},
            ],
        }
    )
    cast = sd.build_story_cast(comp_script, "terror")
    assert cast.has_companion is True
    assert cast.secondary.is_female is True, cast.secondary
    assert cast.secondary.hair_style in ("long", "ponytail", "bun"), cast.secondary.hair_style

    # 3) Persistência contínua de 'companion' nas diretivas e renderização de cast.secondary em _draw_scene_extras
    with patch.object(cfg, "GEMINI_API_KEY", ""):
        c_dirs = sd.plan_story_directives(comp_script, channel_key="terror")
    assert all("companion" in d.extras for d in c_dirs), [d.extras for d in c_dirs]

    surf = cairo.ImageSurface(cairo.FORMAT_ARGB32, sd.W, sd.H)
    ctx = cairo.Context(surf)
    drawn_chars: list[bool] = []

    def _spy_draw(_ctx, look, _x, _fy, _sc, _fac, _pose, _em, _t, **kwargs):
        if look is cast.secondary:
            drawn_chars.append(True)

    with patch.object(sd, "_draw_char", side_effect=_spy_draw):
        for d in c_dirs:
            drawn_chars.clear()
            sd._draw_scene_extras(ctx, d, cast, prog=0.5, t=1.5, cam_x=0.0, floor_y=1385.0)
            assert len(drawn_chars) == 1, f"cast.secondary não foi desenhado na cena {d.scene_index} ({d.action_beat})"

    # 4) Câmera sem shake
    for d in c_dirs:
        cam = sd.compute_camera_transform(d, prog=0.45, t=2.1, duration_sec=5.0)
        assert cam["shake_x"] == 0.0 and cam["shake_y"] == 0.0 and cam["shake_rot"] == 0.0, cam

    print("[14/14 OK] Filtro 2.5D Cairo, gênero feminino de coadjuvante ('Charlotte'), persistência de companion e câmera sem shake validados.")


def main() -> None:
    test_default_style_is_flat25d()
    test_daily_quota_skips_retries()
    test_no_truncated_phrases_and_min_words()
    test_offline_25d_horror_progression()
    test_gemini_25d_planner_and_fallback()
    test_camping_forest_continuity_and_legacy_env()
    test_horror_beat_refinements()
    test_long_draft_tts_display_and_manifest_regressions()
    test_visual_presets_autofacing_props_rain_and_username()
    test_descend_flashlight_basement_guard()
    test_cinematic_camera_transform_and_shake()
    test_narrative_coherence_five_fixes()
    test_entity_pacing_and_extras_restraint()
    test_cairo_25d_scope_and_companion_persistence()
    print("\nALL_FLAT25D_DIRECTOR_TESTS_OK")


if __name__ == "__main__":
    main()
