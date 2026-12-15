"""Single unified pipeline for both text and voice (transcript) queries."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any

from agent.access_control import RoleType
from agent.graph import run_agent_turn
from app.config import Settings, get_settings
from guardrails.input_guard import GuardrailDecision, check_input_guardrails
from guardrails.logger import log_guardrail_event
from guardrails.output_guard import redact_pii
from mcp_server.client import MCPHelpdeskClient


@dataclass
class PipelineResponse:
    """Unified output returned by handle_query for both text and voice channels."""

    answer: str
    spoken_text: str
    citations: list[dict[str, Any]]
    blocked: bool
    block_category: str = ""
    block_reason: str = ""
    redacted_types: list[str] = field(default_factory=list)
    redaction_count: int = 0
    pending_ticket: dict[str, Any] | None = None
    created_ticket: dict[str, Any] | None = None
    model_used: str = ""
    used_fallback_model: bool = False
    guardrail_used_llm: bool = False
    tool_calls_log: list[dict[str, Any]] = field(default_factory=list)


def format_spoken_text(answer: str, citations: list[dict[str, Any]]) -> str:
    """Build concise speech-friendly text with brief source attribution (always PII-redacted)."""
    clean_answer = answer.replace("**", "").replace("`", "").strip()
    if citations:
        brief_sources = ", ".join(f"{c['document']} ({c['section']})" for c in citations[:2])
        spoken = f"{clean_answer} Sources: {brief_sources}."
    else:
        spoken = clean_answer
    return redact_pii(spoken).text


def handle_query(
    user_text: str,
    session_employee_id: str = "E102",
    session_role: RoleType = "employee",
    input_channel: str = "text",
    history: list[dict[str, str]] | None = None,
    pending_ticket: dict[str, Any] | None = None,
    ticket_confirmed: bool = False,
    mcp_client: MCPHelpdeskClient | None = None,
    settings: Settings | None = None,
) -> PipelineResponse:
    """Run input guardrails -> LangGraph agent -> output PII redaction for text or voice."""
    cfg = settings or get_settings()
    emp_id = session_employee_id.strip().upper()

    # 1. Input guardrails (regex + GUARDRAIL_MODEL; fail-closed)
    decision: GuardrailDecision = check_input_guardrails(user_text, settings=cfg, history=history)
    if not decision.allowed:
        event_type = "guardrail_error" if decision.category == "guardrail_error" else "input_blocked"
        log_guardrail_event(
            event_type=event_type,
            reason=decision.reason,
            session_employee_id=emp_id,
            session_role=session_role,
            input_channel=input_channel,
            category=decision.category,
            message_snippet=user_text,
        )
        safe_msg = redact_pii(decision.user_facing_message).text
        return PipelineResponse(
            answer=safe_msg,
            spoken_text=safe_msg,
            citations=[],
            blocked=True,
            block_category=decision.category,
            block_reason=decision.reason,
            guardrail_used_llm=decision.used_llm,
        )

    # 2. Fast local response for pure greetings (saves LLM quota while still applying output guard)
    if decision.category == "greeting":
        greeting_reply = (
            f"Hello! I'm the AcmeCorp HR & IT Helpdesk assistant (logged in as {emp_id}). "
            "How can I help with company policies, leave balances, IT assets, or support tickets?"
        )
        safe_greeting = redact_pii(greeting_reply).text
        return PipelineResponse(
            answer=safe_greeting,
            spoken_text=safe_greeting,
            citations=[],
            blocked=False,
            guardrail_used_llm=decision.used_llm,
        )

    # 3. LangGraph agent (RAG + MCP + Python access control + confirmation gate)
    agent_res = run_agent_turn(
        user_message=user_text,
        session_employee_id=emp_id,
        session_role=session_role,
        history=history,
        pending_ticket=pending_ticket,
        ticket_confirmed=ticket_confirmed,
        mcp_client=mcp_client,
        settings=cfg,
    )

    # 4. Output guardrails: redact PII before screen, TTS, and logs
    redaction = redact_pii(agent_res.answer)
    spoken = format_spoken_text(redaction.text, agent_res.citations)

    if redaction.redaction_count > 0:
        log_guardrail_event(
            event_type="pii_redacted",
            reason=f"Redacted PII fields: {', '.join(redaction.redacted_types)}",
            session_employee_id=emp_id,
            session_role=session_role,
            input_channel=input_channel,
            category="pii_redaction",
            message_snippet=redaction.text,
            extra={
                "redacted_types": redaction.redacted_types,
                "redaction_count": redaction.redaction_count,
            },
        )

    return PipelineResponse(
        answer=redaction.text,
        spoken_text=spoken,
        citations=agent_res.citations,
        blocked=False,
        redacted_types=redaction.redacted_types,
        redaction_count=redaction.redaction_count,
        pending_ticket=agent_res.pending_ticket,
        created_ticket=agent_res.created_ticket,
        model_used=agent_res.model_used,
        used_fallback_model=agent_res.used_fallback_model,
        guardrail_used_llm=decision.used_llm,
        tool_calls_log=agent_res.tool_calls_log,
    )
