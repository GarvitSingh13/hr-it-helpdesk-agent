"""Configurable LLM factory with ordered fallback chain, 503 backoff retry, and 429 cooldowns."""

from __future__ import annotations

from collections import deque
import logging
import re
import threading
import time
from typing import Any, Sequence

from langchain_core.language_models.chat_models import BaseChatModel
from langchain_core.messages import AIMessage, BaseMessage
from langchain_google_genai import ChatGoogleGenerativeAI

from app.config import Settings, get_settings

logger = logging.getLogger(__name__)

_COOLDOWN_LOCK = threading.Lock()
_MODEL_COOLDOWNS: dict[str, float] = {}

_PACER_LOCK = threading.Lock()
_MODEL_CALL_TIMESTAMPS: dict[str, deque[float]] = {}

RETRY_DELAY_RE = re.compile(r"retry(?:\s+in\s+|Delay['\":\s]+)(\d+(?:\.\d+)?)\s*s", re.I)

RATE_LIMIT_429_MARKERS = (
    "429",
    "resource_exhausted",
    "resourceexhausted",
    "too many requests",
    "quota",
    "rate limit",
)

TRANSIENT_503_MARKERS = (
    "503",
    "504",
    "unavailable",
    "high demand",
    "overloaded",
    "deadline_exceeded",
    "deadline expired",
    "timed out",
    "readtimeout",
)


class AllModelsUnavailableError(RuntimeError):
    """Raised when every model in the configured chain fails or is in cooldown."""

    def __init__(self, message: str, calls_made: int = 0) -> None:
        super().__init__(message)
        self.calls_made = calls_made


def clear_model_cooldowns() -> None:
    """Clear all remembered 429 model cooldowns and rate-pacer windows (mainly for testing)."""
    with _COOLDOWN_LOCK:
        _MODEL_COOLDOWNS.clear()
    with _PACER_LOCK:
        _MODEL_CALL_TIMESTAMPS.clear()


def pace_model_call(model_name: str, settings: Settings | None = None) -> float:
    """Sleep only when needed to stay under the configured per-model RPM limit."""
    cfg = settings or get_settings()
    rpm_limit = cfg.get_rpm_limits().get(model_name)
    if not rpm_limit or rpm_limit <= 0:
        return 0.0

    slept = 0.0
    while True:
        with _PACER_LOCK:
            now = time.monotonic()
            window = _MODEL_CALL_TIMESTAMPS.setdefault(model_name, deque())
            while window and (now - window[0]) >= 60.0:
                window.popleft()
            if len(window) < rpm_limit:
                window.append(now)
                return slept
            wait_seconds = max(0.05, 60.0 - (now - window[0]) + 0.05)

        logger.info(
            "Rate pacer: sleeping %.2fs to stay within %d RPM for '%s'.",
            wait_seconds,
            rpm_limit,
            model_name,
        )
        time.sleep(wait_seconds)
        slept += wait_seconds


def mark_model_cooldown(model_name: str, seconds: float) -> None:
    """Record a cooldown period during which model_name will be skipped."""
    if seconds <= 0:
        return
    with _COOLDOWN_LOCK:
        _MODEL_COOLDOWNS[model_name] = time.monotonic() + seconds


def is_model_in_cooldown(model_name: str) -> tuple[bool, float]:
    """Check whether model_name is currently in 429 cooldown."""
    now = time.monotonic()
    with _COOLDOWN_LOCK:
        expiry = _MODEL_COOLDOWNS.get(model_name)
        if expiry is None:
            return False, 0.0
        remaining = expiry - now
        if remaining <= 0:
            _MODEL_COOLDOWNS.pop(model_name, None)
            return False, 0.0
        return True, remaining


def get_active_cooldowns() -> dict[str, int]:
    """Return active {model_name: remaining_seconds} for UI status display."""
    now = time.monotonic()
    active: dict[str, int] = {}
    with _COOLDOWN_LOCK:
        expired = [m for m, exp in _MODEL_COOLDOWNS.items() if exp <= now]
        for m in expired:
            _MODEL_COOLDOWNS.pop(m, None)
        for m, exp in _MODEL_COOLDOWNS.items():
            active[m] = max(1, int(exp - now))
    return active


def parse_retry_after_seconds(exc: Exception) -> float:
    """Infer an appropriate cooldown duration from a 429 error payload."""
    text = str(exc)
    lower = text.lower()
    if any(k in lower for k in ("perday", "per_day", "requestsperday", "daily")):
        return 3600.0
    match = RETRY_DELAY_RE.search(text)
    if match:
        return max(5.0, float(match.group(1)))
    return 60.0


def is_rate_limit_429(exc: Exception) -> bool:
    """Return True if an exception indicates 429 quota/rate exhaustion."""
    msg = f"{type(exc).__name__}: {exc}".lower()
    return any(marker in msg for marker in RATE_LIMIT_429_MARKERS)


def is_transient_503(exc: Exception) -> bool:
    """Return True if an exception indicates a temporary 503/504 service busy error."""
    msg = f"{type(exc).__name__}: {exc}".lower()
    return any(marker in msg for marker in TRANSIENT_503_MARKERS)


def extract_text(content: Any) -> str:
    """Normalize AIMessage.content (str or Gemini block list) into plain text."""
    if content is None:
        return ""
    if isinstance(content, str):
        return content.strip()
    if isinstance(content, list):
        parts: list[str] = []
        for item in content:
            if isinstance(item, str):
                parts.append(item)
            elif isinstance(item, dict) and item.get("type") == "text":
                parts.append(str(item.get("text", "")))
        return "\n".join(p for p in parts if p).strip()
    return str(content).strip()


def build_chat_model(
    model_name: str,
    settings: Settings | None = None,
    *,
    max_retries: int = 0,
) -> BaseChatModel:
    """Instantiate a chat model from provider/model settings."""
    cfg = settings or get_settings()
    provider = cfg.llm_provider.strip().lower()

    if provider != "gemini":
        raise ValueError(
            f"Unsupported LLM_PROVIDER='{cfg.llm_provider}'. "
            "Configure 'gemini' or add a provider branch in agent/llm.py."
        )

    if not cfg.google_api_key or cfg.google_api_key.startswith("your-"):
        raise ValueError("GOOGLE_API_KEY is not configured in .env.")

    kwargs: dict[str, Any] = {
        "model": model_name,
        "google_api_key": cfg.google_api_key,
        "max_retries": max_retries,
        "timeout": 20 if "hydrogen" in model_name.lower() else 30,
    }
    lower_name = model_name.lower()
    if "hydrogen" in lower_name or "gemini-4" in lower_name:
        kwargs["thinking_config"] = {"thinking_level": "LOW"}
    elif "gemini-3" not in lower_name:
        kwargs["temperature"] = 0.0

    return ChatGoogleGenerativeAI(**kwargs)


def invoke_with_model_chain(
    messages: Sequence[BaseMessage],
    model_chain: Sequence[str],
    tools: Sequence[Any] | None = None,
    settings: Settings | None = None,
    backoff_seconds: float = 1.5,
) -> tuple[AIMessage, str, bool, str | None, int]:
    """Try each model in model_chain with 429 cooldown skipping and one 503 backoff retry.

    Returns:
        (ai_message, model_used, used_fallback, fallback_reason, calls_made)
    """
    cfg = settings or get_settings()
    ordered = list(dict.fromkeys(m.strip() for m in model_chain if m and m.strip()))
    if not ordered:
        raise AllModelsUnavailableError("No LLM models configured.", calls_made=0)

    primary_name = ordered[0]
    calls_made = 0
    failure_reasons: list[str] = []

    for idx, model_name in enumerate(ordered):
        in_cooldown, remaining = is_model_in_cooldown(model_name)
        if in_cooldown:
            note = f"{model_name}: skipped (429 cooldown {int(remaining)}s remaining)"
            logger.info(note)
            failure_reasons.append(note)
            continue

        model = build_chat_model(model_name, cfg, max_retries=0)
        runnable = model.bind_tools(list(tools)) if tools else model

        try:
            pace_model_call(model_name, cfg)
            calls_made += 1
            response = runnable.invoke(list(messages))
            used_fallback = idx > 0 or model_name != cfg.llm_model
            fb_reason = "; ".join(failure_reasons) if failure_reasons else None
            return response, model_name, used_fallback, fb_reason, calls_made
        except Exception as exc:
            if is_rate_limit_429(exc):
                cooldown_s = parse_retry_after_seconds(exc)
                mark_model_cooldown(model_name, cooldown_s)
                note = f"{model_name}: 429 quota/rate limit (cooldown {int(cooldown_s)}s)"
                logger.warning(note)
                failure_reasons.append(note)
                continue

            if is_transient_503(exc):
                logger.warning(
                    "Model '%s' returned 503/transient error; retrying once after %.1fs backoff.",
                    model_name,
                    backoff_seconds,
                )
                time.sleep(backoff_seconds)
                try:
                    pace_model_call(model_name, cfg)
                    calls_made += 1
                    response = runnable.invoke(list(messages))
                    used_fallback = idx > 0 or model_name != cfg.llm_model
                    fb_reason = "; ".join(failure_reasons) if failure_reasons else None
                    return response, model_name, used_fallback, fb_reason, calls_made
                except Exception as retry_exc:
                    if is_rate_limit_429(retry_exc):
                        cooldown_s = parse_retry_after_seconds(retry_exc)
                        mark_model_cooldown(model_name, cooldown_s)
                        note = f"{model_name}: 429 on retry (cooldown {int(cooldown_s)}s)"
                    elif is_transient_503(retry_exc):
                        note = f"{model_name}: 503/transient after retry ({type(retry_exc).__name__})"
                    else:
                        raise
                    logger.warning(note)
                    failure_reasons.append(note)
                    continue

            # Non-transient / non-rate-limit errors (e.g. bad API key) should fail immediately
            raise

    summary = "; ".join(failure_reasons) or "All configured models failed or are in cooldown."
    raise AllModelsUnavailableError(summary, calls_made=calls_made)


def invoke_llm_with_fallback(
    messages: Sequence[BaseMessage],
    tools: Sequence[Any] | None = None,
    settings: Settings | None = None,
    prefer_fallback: bool = False,
) -> tuple[AIMessage, str, bool, str | None, int]:
    """Invoke the configured primary + LLM_FALLBACK_MODELS chain."""
    cfg = settings or get_settings()
    chain = cfg.get_model_chain()
    if prefer_fallback and len(chain) > 1:
        # Move primary to end if it already failed earlier in this same turn
        chain = [*chain[1:], chain[0]]

    return invoke_with_model_chain(
        messages=messages,
        model_chain=chain,
        tools=tools,
        settings=cfg,
    )
