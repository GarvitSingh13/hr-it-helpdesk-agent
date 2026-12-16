"""Replaceable Text-to-Speech interface with EdgeTTSProvider and speech formatting."""

from __future__ import annotations

from abc import ABC, abstractmethod
import asyncio
from concurrent.futures import ThreadPoolExecutor
import re
from typing import Any

import edge_tts

from app.config import Settings, get_settings
from guardrails.output_guard import redact_pii

REDACTED_TOKEN_RE = re.compile(r"\[REDACTED_[A-Z_]+\]")
URL_PATTERN = r"https?://\S+|\b[\w.-]+\.(?:example|com|org|net|io|dev)(?:/\S*)?"
FILE_PATH_PATTERN = r"(?:[A-Za-z]:\\[^\s)]+|/(?:[\w.-]+/)+[\w.-]+|\b(?:[\w.-]+/)*\d{2}_[a-z0-9_]+\.md\b)"
URL_RE = re.compile(URL_PATTERN, re.I)
FILE_PATH_RE = re.compile(FILE_PATH_PATTERN, re.I)
PAREN_REF_RE = re.compile(
    rf"\(\s*(?:(?:see|at|via|check|in)\s+)?(?:{URL_PATTERN}|{FILE_PATH_PATTERN})\s*\)",
    re.I,
)
TRAILING_REF_RE = re.compile(
    rf"(?:,?\s*\b(?:or\s+see|and\s+see|see|at|on|via|from|under|in)\b\s*)+(?:{URL_PATTERN}|{FILE_PATH_PATTERN})(?=\s*(?:[.,;!?]|$))",
    re.I,
)
MARKDOWN_LINK_RE = re.compile(r"\[([^\]]+)\]\([^)]+\)")


def _run_coro_sync(coro: Any) -> Any:
    try:
        asyncio.get_running_loop()
    except RuntimeError:
        return asyncio.run(coro)
    with ThreadPoolExecutor(max_workers=1) as pool:
        return pool.submit(asyncio.run, coro).result()


def prepare_text_for_speech(
    text: str,
    citations: list[dict[str, Any]] | None = None,
    max_chars: int = 480,
) -> str:
    """Format redacted answer for natural, concise speech without URLs, paths, or bracket tags."""
    safe = redact_pii(text).text
    safe = REDACTED_TOKEN_RE.sub("hidden for privacy", safe)
    safe = MARKDOWN_LINK_RE.sub(r"\1", safe)
    safe = PAREN_REF_RE.sub("", safe)
    safe = TRAILING_REF_RE.sub("", safe)
    safe = URL_RE.sub("the self-service portal", safe)
    safe = FILE_PATH_RE.sub("the policy document", safe)

    # Strip Markdown syntax and normalize bullet lists into flowing speech
    cleaned_lines: list[str] = []
    for raw_line in safe.splitlines():
        line = re.sub(r"^\s*[-*#>]+\s*", "", raw_line).strip()
        line = line.replace("**", "").replace("__", "").replace("`", "")
        line = re.sub(r"\(\s*(?:see\s*)?\)", "", line, flags=re.I)
        line = re.sub(r"\s+([.,;!?])", r"\1", line)
        line = re.sub(r"\s{2,}", " ", line).strip().rstrip(":")
        if line:
            if line[-1] not in ".!?":
                line += "."
            cleaned_lines.append(line)

    body = " ".join(cleaned_lines).strip()
    if len(body) > max_chars:
        cut = body[:max_chars].rsplit(".", 1)[0].strip()
        body = (cut + ".") if cut else body[:max_chars].rstrip() + "..."

    if citations:
        brief = ", ".join(f"{c['document']}, {c['section']}" for c in citations[:2])
        return f"{body} Sources: {brief}." if body else f"Sources: {brief}."
    return body


class TTSProvider(ABC):
    """Abstract interface so Edge TTS can be swapped for Piper, Kokoro, etc."""

    @abstractmethod
    def synthesize(self, text: str) -> bytes:
        """Convert plain text into audio bytes (e.g. MP3)."""

    def synthesize_safe(self, text: str) -> tuple[bytes | None, str | None]:
        """Synthesize audio without raising; returns (audio_bytes, error_message)."""
        if not text or not text.strip():
            return None, "Nothing to speak."
        try:
            audio = self.synthesize(text)
            if not audio:
                return None, "TTS returned empty audio."
            return audio, None
        except Exception as exc:
            return None, f"Voice playback unavailable ({type(exc).__name__}); showing text only."


class EdgeTTSProvider(TTSProvider):
    """Text-to-speech implementation backed by edge-tts."""

    def __init__(self, voice: str = "en-US-AriaNeural") -> None:
        self.voice = voice

    async def _synthesize_async(self, text: str) -> bytes:
        communicate = edge_tts.Communicate(text=text, voice=self.voice)
        chunks: list[bytes] = []
        async for chunk in communicate.stream():
            if chunk.get("type") == "audio":
                chunks.append(chunk["data"])
        return b"".join(chunks)

    def synthesize(self, text: str) -> bytes:
        return _run_coro_sync(self._synthesize_async(text))


def build_tts_provider(settings: Settings | None = None) -> TTSProvider:
    """Instantiate the configured TTSProvider from settings."""
    cfg = settings or get_settings()
    provider = cfg.tts_provider.strip().lower()
    if provider == "edge":
        return EdgeTTSProvider(voice=cfg.tts_voice)
    raise ValueError(
        f"Unsupported TTS_PROVIDER='{cfg.tts_provider}'. "
        "Supported: 'edge' (or register another TTSProvider in voice/tts.py)."
    )
