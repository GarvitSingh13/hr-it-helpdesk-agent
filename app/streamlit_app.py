"""Streamlit UI for the AcmeCorp HR/IT Helpdesk Agent (Text + Voice)."""

from __future__ import annotations

import hashlib
from pathlib import Path
import sys

# Ensure project root is importable when launched via `streamlit run app/streamlit_app.py`
PROJECT_ROOT = Path(__file__).resolve().parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

import streamlit as st

from agent.llm import get_active_cooldowns
from app.config import get_settings
from app.pipeline import SERVICE_BUSY_MESSAGE, PipelineResponse, handle_query
from voice.stt import preload_whisper_model, transcribe_audio_bytes
from voice.tts import build_tts_provider


@st.cache_resource(show_spinner="Loading speech-to-text model...")
def _preload_models_once() -> None:
    """Preload the local faster-whisper model once when the Streamlit server starts."""
    preload_whisper_model(get_settings())

EMPLOYEE_IDS = [f"E{i}" for i in range(101, 111)]
ROLE_OPTIONS = {
    "Employee": "employee",
    "HR Admin": "hr_admin",
}


def _init_state(default_emp: str, default_role: str) -> None:
    if "active_identity" not in st.session_state:
        st.session_state.active_identity = (default_emp, default_role)
    if "messages" not in st.session_state:
        st.session_state.messages = []
    if "history" not in st.session_state:
        st.session_state.history = []
    if "pending_ticket" not in st.session_state:
        st.session_state.pending_ticket = None
    if "llm_calls_count" not in st.session_state:
        st.session_state.llm_calls_count = 0
    if "last_audio_hash" not in st.session_state:
        st.session_state.last_audio_hash = None
    if "voice_notice" not in st.session_state:
        st.session_state.voice_notice = ""


def _reset_conversation(emp_id: str, role_value: str) -> None:
    st.session_state.active_identity = (emp_id, role_value)
    st.session_state.messages = []
    st.session_state.history = []
    st.session_state.pending_ticket = None


def _append_assistant_response(
    res: PipelineResponse,
    audio_bytes: bytes | None = None,
    tts_error: str | None = None,
) -> None:
    st.session_state.llm_calls_count += res.llm_calls_made
    st.session_state.messages.append(
        {
            "role": "assistant",
            "content": res.answer,
            "citations": res.citations,
            "blocked": res.blocked,
            "block_category": res.block_category,
            "redacted_types": res.redacted_types,
            "model_used": res.model_used,
            "used_fallback_model": res.used_fallback_model,
            "created_ticket": res.created_ticket,
            "audio_bytes": audio_bytes,
            "tts_error": tts_error,
        }
    )
    st.session_state.history.append({"role": "assistant", "content": res.answer})
    st.session_state.pending_ticket = res.pending_ticket


def _run_pipeline_safely(
    user_text: str,
    selected_emp: str,
    selected_role: str,
    input_channel: str,
    pending_ticket: dict | None,
    ticket_confirmed: bool,
    active_settings,
) -> PipelineResponse:
    try:
        return handle_query(
            user_text=user_text,
            session_employee_id=selected_emp,
            session_role=selected_role,
            input_channel=input_channel,
            history=st.session_state.history[:-1],
            pending_ticket=pending_ticket,
            ticket_confirmed=ticket_confirmed,
            settings=active_settings,
        )
    except Exception:
        return PipelineResponse(
            answer=SERVICE_BUSY_MESSAGE,
            spoken_text=SERVICE_BUSY_MESSAGE,
            citations=[],
            blocked=True,
            block_category="service_unavailable",
            pending_ticket=pending_ticket,
        )


def main() -> None:
    st.set_page_config(page_title="AcmeCorp HR/IT Helpdesk", page_icon="🛡️", layout="centered")
    settings = get_settings()
    _preload_models_once()

    st.title("AcmeCorp HR & IT Helpdesk Agent")
    st.caption("RAG Policy Search • PostgreSQL MCP Tools • Input/Output Guardrails")

    with st.sidebar:
        st.header("Session Login (Simulated)")
        selected_emp = st.selectbox(
            "Employee ID",
            options=EMPLOYEE_IDS,
            index=EMPLOYEE_IDS.index("E102"),
        )
        selected_role_label = st.radio(
            "Role",
            options=list(ROLE_OPTIONS.keys()),
            index=0,
        )
        selected_role = ROLE_OPTIONS[selected_role_label]

        st.divider()
        st.header("Model Settings")
        model_choices = list(
            dict.fromkeys([*settings.get_model_chain(), "gemini-3.5-flash-lite", "gemini-4-hydrogen"])
        )
        selected_model = st.selectbox("Primary LLM", options=model_choices, index=0)
        fallback_list = ", ".join(settings.get_fallback_models()) or "none"
        st.caption(f"Fallbacks: `{fallback_list}` | Guardrail: `{settings.guardrail_model}`")

        st.divider()
        st.header("Session Usage")
        st.metric("LLM Calls This Session", st.session_state.get("llm_calls_count", 0))
        cooldowns = get_active_cooldowns()
        if cooldowns:
            cd_text = ", ".join(f"{m} ({sec}s)" for m, sec in cooldowns.items())
            st.caption(f"429 cooldown active: {cd_text}")

        st.divider()
        st.header("Voice Mode")
        st.caption(
            f"STT: `faster-whisper ({settings.whisper_model_size})` | "
            f"TTS: `{settings.tts_provider}` (`{settings.tts_voice}`)"
        )
        st.caption("If microphone permission is denied in your browser, allow mic access in the address bar or use text chat.")

    _init_state(selected_emp, selected_role)
    if st.session_state.active_identity != (selected_emp, selected_role):
        _reset_conversation(selected_emp, selected_role)
        st.toast(f"Switched session to {selected_emp} ({selected_role_label}); conversation cleared.")

    active_settings = settings.model_copy(update={"llm_model": selected_model})

    # Render chat history
    for msg in st.session_state.messages:
        with st.chat_message(msg["role"]):
            if msg["role"] == "assistant" and msg.get("blocked"):
                st.error(f"🛡️ Guardrail Blocked — Category: `{msg.get('block_category', 'blocked')}`")

            st.markdown(msg["content"])

            if msg["role"] == "assistant":
                if msg.get("redacted_types"):
                    st.warning(f"🔒 PII Redacted: {', '.join(msg['redacted_types'])}")

                if msg.get("created_ticket"):
                    tkt = msg["created_ticket"]
                    st.success(f"🎫 Ticket created: `{tkt.get('ticket_id')}` ({tkt.get('status')})")

                if msg.get("citations"):
                    with st.expander("Sources (from policy retrieval metadata)", expanded=True):
                        for cit in msg["citations"]:
                            st.markdown(
                                f"- **{cit['document']}** — *{cit['section']}* "
                                f"(`{cit['source_file']}`, score: `{cit['score']}`)"
                            )

                if msg.get("audio_bytes"):
                    st.audio(msg["audio_bytes"], format="audio/mp3")
                elif msg.get("tts_error"):
                    st.caption(f"🔇 {msg['tts_error']}")

                if msg.get("model_used"):
                    fb_tag = " (fallback)" if msg.get("used_fallback_model") else ""
                    st.caption(f"Answered by: `{msg['model_used']}`{fb_tag}")
                elif msg.get("blocked"):
                    st.caption("Handled by: `input_guardrail`")

    # Explicit UI confirmation card when a ticket is pending
    if st.session_state.pending_ticket is not None:
        pt = st.session_state.pending_ticket
        with st.container(border=True):
            st.subheader("Confirm Support Ticket")
            st.markdown(
                f"- **Employee ID:** `{pt['employee_id']}`\n"
                f"- **Category:** `{pt['category']}`\n"
                f"- **Priority:** `{pt['priority']}`\n"
                f"- **Subject:** {pt['subject']}\n"
                f"- **Description:** {pt['description']}"
            )
            col1, col2 = st.columns(2)
            if col1.button("Confirm & Create Ticket", type="primary", use_container_width=True):
                confirm_msg = "Confirm and create ticket."
                st.session_state.messages.append({"role": "user", "content": confirm_msg})
                st.session_state.history.append({"role": "user", "content": confirm_msg})
                with st.spinner("Creating ticket via MCP..."):
                    res = _run_pipeline_safely(
                        user_text=confirm_msg,
                        selected_emp=selected_emp,
                        selected_role=selected_role,
                        input_channel="text",
                        pending_ticket=pt,
                        ticket_confirmed=True,
                        active_settings=active_settings,
                    )
                _append_assistant_response(res)
                st.rerun()

            if col2.button("Cancel", use_container_width=True):
                st.session_state.pending_ticket = None
                cancel_note = "Ticket creation cancelled."
                st.session_state.messages.append({"role": "assistant", "content": cancel_note})
                st.session_state.history.append({"role": "assistant", "content": cancel_note})
                st.rerun()

    # Voice recorder + text chat input
    if st.session_state.voice_notice:
        st.warning(st.session_state.voice_notice)
        st.session_state.voice_notice = ""

    audio_value = st.audio_input(
        "Ask by voice (click mic to record)",
        help="Requires browser microphone permission. Silence or unclear audio will prompt you to retry or type.",
    )
    if audio_value is not None:
        raw_audio = audio_value.getvalue()
        audio_hash = hashlib.sha256(raw_audio).hexdigest()
        if audio_hash != st.session_state.last_audio_hash:
            st.session_state.last_audio_hash = audio_hash
            with st.spinner("Transcribing audio locally with faster-whisper..."):
                stt_res = transcribe_audio_bytes(raw_audio, settings=active_settings)
            if stt_res.status != "ok":
                st.session_state.voice_notice = stt_res.error_message
                st.rerun()
            else:
                transcript = stt_res.text
                st.session_state.messages.append(
                    {"role": "user", "content": f"🎙️ *Voice transcript:* {transcript}"}
                )
                st.session_state.history.append({"role": "user", "content": transcript})
                with st.spinner("Thinking and preparing spoken reply..."):
                    res = _run_pipeline_safely(
                        user_text=transcript,
                        selected_emp=selected_emp,
                        selected_role=selected_role,
                        input_channel="voice",
                        pending_ticket=st.session_state.pending_ticket,
                        ticket_confirmed=False,
                        active_settings=active_settings,
                    )
                    tts_audio, tts_err = build_tts_provider(active_settings).synthesize_safe(
                        res.spoken_text
                    )
                _append_assistant_response(res, audio_bytes=tts_audio, tts_error=tts_err)
                st.rerun()

    # Chat input
    if prompt := st.chat_input(f"Ask an HR/IT question as {selected_emp} ({selected_role_label})..."):
        st.session_state.messages.append({"role": "user", "content": prompt})
        st.session_state.history.append({"role": "user", "content": prompt})

        with st.chat_message("user"):
            st.markdown(prompt)

        with st.chat_message("assistant"):
            with st.spinner("Thinking..."):
                res = _run_pipeline_safely(
                    user_text=prompt,
                    selected_emp=selected_emp,
                    selected_role=selected_role,
                    input_channel="text",
                    pending_ticket=st.session_state.pending_ticket,
                    ticket_confirmed=False,
                    active_settings=active_settings,
                )
            _append_assistant_response(res)
        st.rerun()


if __name__ == "__main__":
    main()
