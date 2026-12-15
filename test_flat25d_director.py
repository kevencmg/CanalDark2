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
    print("\nALL_FLAT25D_DIRECTOR_TESTS_OK")


if __name__ == "__main__":
    main()
