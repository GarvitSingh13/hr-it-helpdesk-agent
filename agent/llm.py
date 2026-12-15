"""Configurable LLM factory with automatic rate-limit fallback."""

from __future__ import annotations

import logging
from typing import Any, Sequence

from langchain_core.language_models.chat_models import BaseChatModel
from langchain_core.messages import AIMessage, BaseMessage
from langchain_google_genai import ChatGoogleGenerativeAI

from app.config import Settings, get_settings

logger = logging.getLogger(__name__)

RATE_LIMIT_MARKERS = (
    "429",
    "503",
    "504",
    "resource_exhausted",
    "resourceexhausted",
    "rate limit",
    "quota",
    "unavailable",
    "deadline_exceeded",
    "deadline expired",
    "timed out",
    "too many requests",
)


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


def is_rate_limit_or_transient_error(exc: Exception) -> bool:
    """Return True if an exception indicates API rate-limiting or temporary unavailability."""
    msg = f"{type(exc).__name__}: {exc}".lower()
    return any(marker in msg for marker in RATE_LIMIT_MARKERS)


def build_chat_model(
    model_name: str,
    settings: Settings | None = None,
    *,
    max_retries: int = 1,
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
        "timeout": 20 if max_retries == 1 else 45,
    }
    lower_name = model_name.lower()
    if "hydrogen" in lower_name or "gemini-4" in lower_name:
        kwargs["thinking_config"] = {"thinking_level": "LOW"}
    elif "gemini-3" not in lower_name:
        kwargs["temperature"] = 0.0

    return ChatGoogleGenerativeAI(**kwargs)


def invoke_llm_with_fallback(
    messages: Sequence[BaseMessage],
    tools: Sequence[Any] | None = None,
    settings: Settings | None = None,
    prefer_fallback: bool = False,
) -> tuple[AIMessage, str, bool, str | None]:
    """Invoke the primary model and fall back to LLM_FALLBACK_MODEL on rate limits.

    Returns:
        (ai_message, model_used, used_fallback, fallback_reason)
    """
    cfg = settings or get_settings()
    primary_name = cfg.llm_model
    fallback_name = cfg.llm_fallback_model

    if prefer_fallback and fallback_name:
        fallback = build_chat_model(fallback_name, cfg, max_retries=2)
        fb_runnable = fallback.bind_tools(list(tools)) if tools else fallback
        response = fb_runnable.invoke(list(messages))
        return response, fallback_name, True, None

    primary = build_chat_model(primary_name, cfg, max_retries=1)
    runnable = primary.bind_tools(list(tools)) if tools else primary

    try:
        response = runnable.invoke(list(messages))
        return response, primary_name, False, None
    except Exception as exc:
        if not is_rate_limit_or_transient_error(exc) or not fallback_name or fallback_name == primary_name:
            raise
        reason = f"{type(exc).__name__}: {str(exc)[:180]}"
        logger.warning(
            "Primary model '%s' hit rate limit/transient error (%s); falling back to '%s'.",
            primary_name,
            reason,
            fallback_name,
        )
        fallback = build_chat_model(fallback_name, cfg, max_retries=2)
        fb_runnable = fallback.bind_tools(list(tools)) if tools else fallback
        response = fb_runnable.invoke(list(messages))
        return response, fallback_name, True, reason
