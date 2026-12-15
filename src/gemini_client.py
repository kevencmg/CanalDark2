"""Cliente centralizado Gemini com retry exponencial (503/429/timeout) e fallback automático de modelos."""

from __future__ import annotations

import time
from typing import Any, Callable

import requests

import src.config as _cfg

_TRANSIENT_MARKERS: tuple[str, ...] = (
    "503",
    "unavailable",
    "429",
    "resource_exhausted",
    "overloaded",
    "rate limit",
    "quota",
    "timeout",
    "timed out",
    "deadline exceeded",
    "temporarily unavailable",
    "connection reset",
)


def _is_daily_quota_error(exc: Exception) -> bool:
    """Identifica erro de limite diário esgotado (perday/per_day), que não deve gastar retries no mesmo modelo."""
    msg = str(exc or "").lower()
    return "perday" in msg or "per_day" in msg


def _is_transient_gemini_error(exc: Exception) -> bool:
    """Identifica erros transitórios (503 UNAVAILABLE, 429 RESOURCE_EXHAUSTED, timeout/rede), exceto cota diária."""
    if isinstance(exc, (TimeoutError, requests.Timeout)):
        return True
    if _is_daily_quota_error(exc):
        return False
    msg = str(exc or "").lower()
    return any(marker in msg for marker in _TRANSIENT_MARKERS)


def _call_gemini_with_retry(
    contents: Any,
    config: Any = None,
    *,
    model: str | None = None,
    fallback_models: list[str] | None = None,
    api_key: str | None = None,
    client: Any = None,
    max_attempts: int = 3,
    backoff_delays: tuple[float, ...] = (2.0, 5.0, 10.0),
    sleep_fn: Callable[[float], None] = time.sleep,
) -> Any:
    """Chama Gemini com até 3 tentativas + backoff exponencial e fallback em cascata para modelos mais leves."""
    from google import genai

    primary = (model or _cfg.GEMINI_MODEL).strip() or "gemini-3.5-flash"
    fb_list = list(fallback_models) if fallback_models is not None else list(_cfg.GEMINI_FALLBACK_MODELS)
    model_chain: list[str] = [primary]
    for fb in fb_list:
        fb_clean = str(fb or "").strip()
        if fb_clean and fb_clean not in model_chain:
            model_chain.append(fb_clean)

    active_client = client
    if active_client is None:
        key = (api_key if api_key is not None else _cfg.GEMINI_API_KEY).strip()
        if not key:
            raise RuntimeError("GEMINI_API_KEY não configurada.")
        active_client = genai.Client(api_key=key)

    attempts = max(1, int(max_attempts))
    last_exc: Exception | None = None

    for m_idx, cur_model in enumerate(model_chain):
        for attempt in range(1, attempts + 1):
            try:
                kwargs: dict[str, Any] = {"model": cur_model, "contents": contents}
                if config is not None:
                    kwargs["config"] = config
                return active_client.models.generate_content(**kwargs)
            except Exception as exc:
                last_exc = exc
                if _is_daily_quota_error(exc):
                    print(
                        f"[Aviso] Gemini ({cur_model}) atingiu limite diário de cota ({exc}); "
                        "pulando imediatamente para o próximo modelo."
                    )
                    break
                if not _is_transient_gemini_error(exc):
                    raise
                print(
                    f"[Aviso] Gemini ({cur_model}) tentativa {attempt}/{attempts} falhou ({exc})."
                )
                if attempt < attempts:
                    delay = float(backoff_delays[min(attempt - 1, len(backoff_delays) - 1)])
                    sleep_fn(delay)

        if m_idx < len(model_chain) - 1:
            next_model = model_chain[m_idx + 1]
            print(
                f"[Aviso] Modelo '{cur_model}' indisponível após {attempts} tentativas; "
                f"fazendo fallback para '{next_model}'."
            )

    if last_exc is not None:
        raise last_exc
    raise RuntimeError("Falha ao chamar Gemini: nenhum modelo disponível.")


call_gemini_with_retry = _call_gemini_with_retry
