"""Streamlit UI for the AcmeCorp HR/IT Helpdesk Agent (Phase 6: Text + Confirmation)."""

from __future__ import annotations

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


def _reset_conversation(emp_id: str, role_value: str) -> None:
    st.session_state.active_identity = (emp_id, role_value)
    st.session_state.messages = []
    st.session_state.history = []
    st.session_state.pending_ticket = None


def _append_assistant_response(res: PipelineResponse) -> None:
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
        }
    )
    st.session_state.history.append({"role": "assistant", "content": res.answer})
    st.session_state.pending_ticket = res.pending_ticket


def main() -> None:
    st.set_page_config(page_title="AcmeCorp HR/IT Helpdesk", page_icon="🛡️", layout="centered")
    settings = get_settings()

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
        st.info("🎙️ Voice input (faster-whisper) & spoken playback (edge-tts) — coming in Phase 7.")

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
                    try:
                        res = handle_query(
                            user_text=confirm_msg,
                            session_employee_id=selected_emp,
                            session_role=selected_role,
                            input_channel="text",
                            history=st.session_state.history[:-1],
                            pending_ticket=pt,
                            ticket_confirmed=True,
                            settings=active_settings,
                        )
                    except Exception:
                        res = PipelineResponse(
                            answer=SERVICE_BUSY_MESSAGE,
                            spoken_text=SERVICE_BUSY_MESSAGE,
                            citations=[],
                            blocked=True,
                            block_category="service_unavailable",
                            pending_ticket=pt,
                        )
                _append_assistant_response(res)
                st.rerun()

            if col2.button("Cancel", use_container_width=True):
                st.session_state.pending_ticket = None
                cancel_note = "Ticket creation cancelled."
                st.session_state.messages.append({"role": "assistant", "content": cancel_note})
                st.session_state.history.append({"role": "assistant", "content": cancel_note})
                st.rerun()

    # Chat input
    if prompt := st.chat_input(f"Ask an HR/IT question as {selected_emp} ({selected_role_label})..."):
        st.session_state.messages.append({"role": "user", "content": prompt})
        st.session_state.history.append({"role": "user", "content": prompt})

        with st.chat_message("user"):
            st.markdown(prompt)

        with st.chat_message("assistant"):
            with st.spinner("Thinking..."):
                try:
                    res = handle_query(
                        user_text=prompt,
                        session_employee_id=selected_emp,
                        session_role=selected_role,
                        input_channel="text",
                        history=st.session_state.history[:-1],
                        pending_ticket=st.session_state.pending_ticket,
                        ticket_confirmed=False,
                        settings=active_settings,
                    )
                except Exception:
                    res = PipelineResponse(
                        answer=SERVICE_BUSY_MESSAGE,
                        spoken_text=SERVICE_BUSY_MESSAGE,
                        citations=[],
                        blocked=True,
                        block_category="service_unavailable",
                        pending_ticket=st.session_state.pending_ticket,
                    )
            _append_assistant_response(res)
        st.rerun()


if __name__ == "__main__":
    main()
