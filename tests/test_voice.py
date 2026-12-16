"""Offline unit tests for voice speech formatting, silence/error handling, and TTS fallback."""

from __future__ import annotations

import io
import wave

import numpy as np

from voice.stt import transcribe_audio_bytes
from voice.tts import TTSProvider, prepare_text_for_speech


def _make_silent_wav(seconds: float = 0.8) -> bytes:
    buf = io.BytesIO()
    with wave.open(buf, "wb") as wf:
        wf.setnchannels(1)
        wf.setsampwidth(2)
        wf.setframerate(16000)
        wf.writeframes(np.zeros(int(16000 * seconds), dtype=np.int16).tobytes())
    return buf.getvalue()


def test_prepare_text_for_speech_rewrites_urls_and_paths_cleanly():
    cases = [
        (
            "Reset your password at https://sso.acmecorp.example/reset (see data/policies/03_password_reset.md).",
            "Reset your password.",
        ),
        (
            "Open the AcmeCorp Identity Portal (sso.acmecorp.example) to update your password.",
            "Open the AcmeCorp Identity Portal to update your password.",
        ),
        (
            "Visit https://sso.acmecorp.example/reset to unlock your account.",
            "Visit the self-service portal to unlock your account.",
        ),
        (
            "Check Leave Policy (see 01_leave_policy.md) or read data/policies/04_vpn_access.md for details.",
            "Check Leave Policy or read the policy document for details.",
        ),
        (
            "Contact security@acmecorp.example or see 07_information_security.md.",
            "Contact hidden for privacy.",
        ),
    ]
    for raw, expected in cases:
        spoken = prepare_text_for_speech(raw)
        assert spoken == expected, f"Got {spoken!r}, expected {expected!r}"
        assert "https://" not in spoken
        assert ".md" not in spoken
        assert "at ." not in spoken


def test_prepare_text_for_speech_redacts_privacy_tags_and_adds_short_source():
    spoken = prepare_text_for_speech(
        "Email: priya.nair@acmecorp.example and Salary: INR 18,50,000.",
        citations=[
            {"document": "Leave Policy", "section": "Casual Leave (CL)", "score": 0.81},
            {"document": "Work From Home Policy", "section": "Hybrid Work Eligibility", "score": 0.72},
        ],
    )
    assert "[REDACTED_" not in spoken
    assert "hidden for privacy" in spoken
    assert "From the Leave Policy." in spoken
    assert "0.81" not in spoken
    assert "The full answer is on screen." not in spoken


def test_prepare_text_for_speech_speaks_short_answer_in_full():
    spoken = prepare_text_for_speech(
        "Full-time employees get 12 days of casual leave per year.",
        citations=[{"document": "Leave Policy", "section": "Casual Leave (CL)", "score": 0.8071}],
    )
    assert spoken == "Full-time employees get 12 days of casual leave per year. From the Leave Policy."
    assert len(spoken.split()) <= 35


def test_prepare_text_for_speech_caps_long_answer_at_sentence_boundary():
    long_answer = (
        "Full-time employees receive 12 days of casual leave per calendar year. "
        "It accrues at 1 day per month and is credited upfront on January 1. "
        "Unused casual leave does not carry forward to the next year and cannot be encashed. "
        "Sick leave is separate and gives 10 days per year with a medical certificate after 3 days."
    )
    spoken = prepare_text_for_speech(
        long_answer,
        citations=[{"document": "Leave Policy", "section": "Casual Leave (CL)", "score": 0.8071}],
    )
    words = spoken.split()
    assert 20 <= len(words) <= 35, f"Expected ~25-35 words, got {len(words)}: {spoken}"
    assert "From the Leave Policy." in spoken
    assert spoken.endswith("The full answer is on screen.")
    assert "Sick leave is separate" not in spoken
    assert "Unused casual leave" not in spoken


def test_stt_handles_silence_empty_and_corrupt_audio():
    assert transcribe_audio_bytes(b"").status == "silence"
    assert transcribe_audio_bytes(_make_silent_wav()).status == "silence"
    assert transcribe_audio_bytes(b"corrupt-audio-payload" * 80).status == "error"


def test_tts_provider_safe_fallback_on_failure():
    class FailingTTS(TTSProvider):
        def synthesize(self, text: str) -> bytes:
            raise RuntimeError("403 Forbidden")

    audio, err = FailingTTS().synthesize_safe("Hello world")
    assert audio is None
    assert err is not None and "text only" in err.lower()
