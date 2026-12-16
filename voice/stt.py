"""Local speech-to-text using faster-whisper with silence and unclear-audio handling."""

from __future__ import annotations

from dataclasses import dataclass
from functools import lru_cache
import io
from typing import Literal

import av
from faster_whisper import WhisperModel
import numpy as np

from app.config import Settings, get_settings

MIN_AUDIO_BYTES = 1024
MIN_DURATION_SECONDS = 0.25
SILENCE_RMS_THRESHOLD = 0.0025
MAX_NO_SPEECH_PROB = 0.85


@dataclass(frozen=True)
class TranscriptionResult:
    """Result of transcribing spoken audio bytes."""

    text: str
    status: Literal["ok", "silence", "unclear", "error"]
    language: str = ""
    duration_seconds: float = 0.0
    rms_energy: float = 0.0
    avg_logprob: float = 0.0
    no_speech_prob: float = 0.0
    error_message: str = ""


@lru_cache(maxsize=2)
def _load_whisper_model(model_size: str, compute_type: str) -> WhisperModel:
    return WhisperModel(model_size, device="cpu", compute_type=compute_type)


def preload_whisper_model(settings: Settings | None = None) -> WhisperModel:
    """Eagerly load and cache the configured Whisper model at app startup."""
    cfg = settings or get_settings()
    return _load_whisper_model(cfg.whisper_model_size, cfg.whisper_compute_type)


def _decode_to_mono_16k(audio_bytes: bytes) -> tuple[np.ndarray, float]:
    """Decode WAV/WebM/MP3/OGG bytes to 16kHz mono float32 PCM using bundled PyAV."""
    resampler = av.AudioResampler(format="flt", layout="mono", rate=16000)
    chunks: list[np.ndarray] = []

    with av.open(io.BytesIO(audio_bytes)) as container:
        audio_streams = [s for s in container.streams if s.type == "audio"]
        if not audio_streams:
            raise ValueError("No audio stream found in recording.")
        stream = audio_streams[0]
        for frame in container.decode(stream):
            for resampled in resampler.resample(frame):
                arr = resampled.to_ndarray().reshape(-1).astype(np.float32)
                if arr.size:
                    chunks.append(arr)
        for flushed in resampler.resample(None):
            arr = flushed.to_ndarray().reshape(-1).astype(np.float32)
            if arr.size:
                chunks.append(arr)

    if not chunks:
        return np.zeros(0, dtype=np.float32), 0.0
    pcm = np.concatenate(chunks)
    duration = float(pcm.size) / 16000.0
    return pcm, duration


def transcribe_audio_bytes(
    audio_bytes: bytes,
    settings: Settings | None = None,
) -> TranscriptionResult:
    """Transcribe browser-recorded audio bytes cleanly, handling silence and unclear speech."""
    if not audio_bytes or len(audio_bytes) < MIN_AUDIO_BYTES:
        return TranscriptionResult(
            text="",
            status="silence",
            error_message="No audio captured (recording was empty or too short). Please try again.",
        )

    try:
        pcm, duration = _decode_to_mono_16k(audio_bytes)
    except Exception as exc:
        return TranscriptionResult(
            text="",
            status="error",
            error_message=f"Could not decode audio recording ({type(exc).__name__}). Please re-record or type your question.",
        )

    if pcm.size == 0 or duration < MIN_DURATION_SECONDS:
        return TranscriptionResult(
            text="",
            status="silence",
            duration_seconds=duration,
            error_message="Recording was too short. Please hold and speak your question clearly.",
        )

    rms = float(np.sqrt(np.mean(np.square(pcm))))
    if rms < SILENCE_RMS_THRESHOLD:
        return TranscriptionResult(
            text="",
            status="silence",
            duration_seconds=duration,
            rms_energy=rms,
            error_message="Only silence was detected. Please check your microphone and speak clearly.",
        )

    cfg = settings or get_settings()
    try:
        model = _load_whisper_model(cfg.whisper_model_size, cfg.whisper_compute_type)
        segments, info = model.transcribe(pcm, vad_filter=True, beam_size=5)
        seg_list = list(segments)
    except Exception as exc:
        return TranscriptionResult(
            text="",
            status="error",
            duration_seconds=duration,
            rms_energy=rms,
            error_message=f"Speech recognition failed ({type(exc).__name__}). Please type your question.",
        )

    transcript = " ".join(seg.text.strip() for seg in seg_list if seg.text.strip()).strip()
    if not transcript:
        return TranscriptionResult(
            text="",
            status="silence",
            duration_seconds=duration,
            rms_energy=rms,
            error_message="No speech detected in the recording. Please try speaking again.",
        )

    avg_no_speech = float(np.mean([seg.no_speech_prob for seg in seg_list]))
    avg_logprob = float(np.mean([seg.avg_logprob for seg in seg_list]))

    if avg_no_speech > MAX_NO_SPEECH_PROB or (avg_logprob < -1.6 and len(transcript) < 12):
        return TranscriptionResult(
            text="",
            status="unclear",
            language=getattr(info, "language", ""),
            duration_seconds=duration,
            rms_energy=rms,
            avg_logprob=avg_logprob,
            no_speech_prob=avg_no_speech,
            error_message="Audio was unclear. Please speak closer to the microphone or type your question.",
        )

    return TranscriptionResult(
        text=transcript,
        status="ok",
        language=getattr(info, "language", ""),
        duration_seconds=duration,
        rms_energy=rms,
        avg_logprob=avg_logprob,
        no_speech_prob=avg_no_speech,
    )
