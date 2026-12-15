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


def main() -> None:
    test_default_style_is_flat25d()
    test_daily_quota_skips_retries()
    test_no_truncated_phrases_and_min_words()
    test_offline_25d_horror_progression()
    test_gemini_25d_planner_and_fallback()
    print("\nALL_FLAT25D_DIRECTOR_TESTS_OK")


if __name__ == "__main__":
    main()
