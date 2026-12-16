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


SENTENCE_SPLIT_RE = re.compile(r"(?<!\bRs)(?<!\bDr)(?<!\bMr)(?<!\bMs)(?<=[.!?])\s+(?=[A-Z0-9\"'])")


def _split_sentences(text: str) -> list[str]:
    if not text:
        return []
    return [s.strip() for s in SENTENCE_SPLIT_RE.split(text) if s.strip()]


def prepare_text_for_speech(
    text: str,
    citations: list[dict[str, Any]] | None = None,
    max_words: int = 35,
) -> str:
    """Format redacted answer for brief speech (~25-35 words) without URLs, paths, or scores."""
    safe = redact_pii(text).text
    safe = REDACTED_TOKEN_RE.sub("hidden for privacy", safe)
    safe = MARKDOWN_LINK_RE.sub(r"\1", safe)
    safe = PAREN_REF_RE.sub("", safe)
    safe = TRAILING_REF_RE.sub("", safe)
    safe = URL_RE.sub("the self-service portal", safe)
    safe = FILE_PATH_RE.sub("the policy document", safe)

    # Strip Markdown syntax and normalize bullet/numbered lists into flowing sentences
    cleaned_lines: list[str] = []
    for raw_line in safe.splitlines():
        line = re.sub(r"^\s*(?:[-*#>]+|\d+[.)])\s*", "", raw_line).strip()
        line = line.replace("**", "").replace("__", "").replace("`", "")
        line = re.sub(r"\(\s*(?:see\s*)?\)", "", line, flags=re.I)
        line = re.sub(r"\s+([.,;!?])", r"\1", line)
        line = re.sub(r"\s{2,}", " ", line).strip()
        if not line:
            continue
        # Keep a trailing colon as a lead-in so short headings merge with the next sentence
        if line.endswith(":"):
            cleaned_lines.append(line)
        else:
            if line[-1] not in ".!?":
                line += "."
            cleaned_lines.append(line)

    # Merge any trailing-colon lead-in with its following line cleanly
    merged_lines: list[str] = []
    i = 0
    while i < len(cleaned_lines):
        curr = cleaned_lines[i]
        if curr.endswith(":") and i + 1 < len(cleaned_lines):
            nxt = cleaned_lines[i + 1]
            merged_lines.append(f"{curr[:-1]}, {nxt}")
            i += 2
        else:
            if curr.endswith(":"):
                curr = curr[:-1] + "."
            merged_lines.append(curr)
            i += 1

    body = " ".join(merged_lines).strip()
    sentences = _split_sentences(body)

    source_suffix = ""
    if citations and citations[0].get("document"):
        source_suffix = f"From the {citations[0]['document']}."

    tail_suffix = "The full answer is on screen."

    full_parts = [p for p in (body, source_suffix) if p]
    full_text = " ".join(full_parts)
    if len(full_text.split()) <= max_words:
        return full_text

    # Long answer: keep first 1 or 2 complete sentences within budget, never cutting mid-sentence
    reserved_words = len(source_suffix.split()) + len(tail_suffix.split())
    body_budget = max(1, max_words - reserved_words)

    selected: list[str] = []
    used_words = 0
    for sent in sentences[:2]:
        w_count = len(sent.split())
        if not selected:
            selected.append(sent)
            used_words = w_count
        elif used_words + w_count <= body_budget:
            selected.append(sent)
            used_words += w_count
        else:
            break

    short_body = " ".join(selected).strip()
    was_truncated = len(selected) < len(sentences)
    parts = [p for p in (short_body, source_suffix, tail_suffix if was_truncated else "") if p]
    return " ".join(parts)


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
