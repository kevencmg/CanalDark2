"""Validação do cliente resiliente Gemini (_call_gemini_with_retry) e fallback offline sem Traceback."""

from __future__ import annotations

import os
from types import SimpleNamespace
from unittest.mock import patch

import src.config as cfg
import src.gemini_client as gc
from src.reddit_fetcher import RedditStory
from src.story_adapter import _ensure_pt_br, adapt_story


def test_config_defaults() -> None:
    assert cfg.GEMINI_FALLBACK_MODELS == ["gemini-3.5-flash", "gemini-3.5-flash-lite"], (
        f"GEMINI_FALLBACK_MODELS inesperado: {cfg.GEMINI_FALLBACK_MODELS}"
    )
    # Se GEMINI_MODEL não estiver fixado no .env do usuário, o default deve ser gemini-3.5-flash
    if not os.getenv("GEMINI_MODEL"):
        assert cfg.GEMINI_MODEL == "gemini-3.5-flash", f"GEMINI_MODEL inesperado: {cfg.GEMINI_MODEL}"
    print(f"[Config OK] GEMINI_MODEL={cfg.GEMINI_MODEL!r} | GEMINI_FALLBACK_MODELS={cfg.GEMINI_FALLBACK_MODELS}")


def test_retry_and_model_fallback() -> None:
    attempts_log: list[str] = []
    sleeps: list[float] = []

    class FakeModels:
        def generate_content(self, model: str, contents, config=None):
            attempts_log.append(model)
            if model == "gemini-3.5-pro":
                raise RuntimeError("503 UNAVAILABLE: model overloaded")
            if model == "gemini-3.5-flash":
                raise RuntimeError("429 RESOURCE_EXHAUSTED: rate limit exceeded")
            if model == "gemini-3.5-flash-lite":
                return SimpleNamespace(text='{"ok": true}')
            raise AssertionError(f"Modelo inesperado: {model}")

    fake_client = SimpleNamespace(models=FakeModels())

    resp = gc._call_gemini_with_retry(
        contents="teste",
        model="gemini-3.5-pro",
        fallback_models=["gemini-3.5-flash", "gemini-3.5-flash-lite"],
        client=fake_client,
        max_attempts=3,
        backoff_delays=(2.0, 5.0, 10.0),
        sleep_fn=lambda d: sleeps.append(d),
    )
    assert resp.text == '{"ok": true}'
    assert attempts_log == [
        "gemini-3.5-pro", "gemini-3.5-pro", "gemini-3.5-pro",
        "gemini-3.5-flash", "gemini-3.5-flash", "gemini-3.5-flash",
        "gemini-3.5-flash-lite",
    ], f"Ordem inesperada de tentativas: {attempts_log}"
    assert sleeps == [2.0, 5.0, 2.0, 5.0], f"Backoff inesperado: {sleeps}"

    # Verifica que o 3o erro de backoff usa 10s se max_attempts=4
    sleeps_4: list[float] = []
    try:
        gc._call_gemini_with_retry(
            contents="teste",
            model="gemini-3.5-pro",
            fallback_models=[],
            client=fake_client,
            max_attempts=4,
            backoff_delays=(2.0, 5.0, 10.0),
            sleep_fn=lambda d: sleeps_4.append(d),
        )
    except RuntimeError:
        pass
    assert sleeps_4 == [2.0, 5.0, 10.0], f"Backoff exponencial 2s/5s/10s inesperado: {sleeps_4}"
    print(f"[Retry/Fallback OK] Tentativas={attempts_log} | Backoffs={sleeps} | 4-attempt={sleeps_4}")


def test_offline_fallback_no_traceback() -> None:
    story = RedditStory(
        post_id="retry_offline_01",
        subreddit="nosleep",
        author="u/teste",
        title="Something tapped on my window at night",
        selftext="I was alone in my bedroom at night when something tapped on the glass window outside.",
        score=500,
        num_comments=40,
        url="https://reddit.com/r/nosleep/comments/retry_offline_01",
        created_utc=1733870000.0,
        lang="en",
        detected_theme="assombracao",
    )

    with (
        patch.object(cfg, "GEMINI_API_KEY", "fake_key_for_test"),
        patch("src.gemini_client._call_gemini_with_retry", side_effect=RuntimeError("503 UNAVAILABLE")),
        patch("src.story_adapter._translate_chunk_pt_br", side_effect=lambda ch, source_lang="auto": ch),
    ):
        # _ensure_pt_br não deve lançar Traceback quando tradutores online falham
        safe_txt = _ensure_pt_br("Something tapped on the window", force_translate=True)
        assert isinstance(safe_txt, str) and len(safe_txt) > 0

        # adapt_story deve cair no adaptador local offline sem lançar Traceback
        script = adapt_story(story, channel_key="terror")
        assert script.story_id == "retry_offline_01"
        assert len(script.scenes) >= 1
    print(f"[Offline Fallback OK] adapt_story concluiu sem Traceback ({len(script.scenes)} cenas).")


def main() -> None:
    test_config_defaults()
    test_retry_and_model_fallback()
    test_offline_fallback_no_traceback()
    print("\nALL_GEMINI_RESILIENCE_TESTS_OK")


if __name__ == "__main__":
    main()
