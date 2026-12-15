"""LangGraph StateGraph agent orchestrating RAG, MCP tools, access control, and confirmation."""

from __future__ import annotations

from dataclasses import dataclass
import json
import re
from typing import Annotated, Any, TypedDict

from langchain_core.messages import AIMessage, AnyMessage, HumanMessage, SystemMessage
from langgraph.graph import END, START, StateGraph
from langgraph.graph.message import add_messages
from langgraph.prebuilt import ToolNode, tools_condition

from agent.access_control import RoleType
from agent.llm import AllModelsUnavailableError, extract_text, invoke_llm_with_fallback
from agent.prompts import build_system_prompt
from agent.tools import TurnContext, build_session_tools
from app.config import Settings, get_settings
from mcp_server.client import MCPHelpdeskClient

CONFIRM_RE = re.compile(
    r"^\s*(yes|yep|yeah|confirm|confirmed|go ahead|submit|proceed|create it|do it|please create|ok create)\b",
    re.I,
)
CANCEL_RE = re.compile(r"\b(no|cancel|nevermind|never mind|don't|stop|abort)\b", re.I)


class AgentState(TypedDict):
    """LangGraph conversation state."""

    messages: Annotated[list[AnyMessage], add_messages]


@dataclass
class AgentTurnResult:
    """Structured output returned by one turn of the LangGraph agent."""

    answer: str
    citations: list[dict[str, Any]]
    pending_ticket: dict[str, Any] | None
    created_ticket: dict[str, Any] | None
    model_used: str
    used_fallback_model: bool
    fallback_reason: str | None
    tool_calls_log: list[dict[str, Any]]
    llm_calls_made: int = 0


def is_explicit_confirmation(text: str) -> bool:
    """Return True if a user reply explicitly confirms a pending ticket without cancelling."""
    if CANCEL_RE.search(text):
        return False
    return bool(CONFIRM_RE.search(text))


def build_agent_graph(ctx: TurnContext, settings: Settings | None = None):
    """Compile a LangGraph StateGraph bound to the turn's session context."""
    cfg = settings or get_settings()
    tools = build_session_tools(ctx)
    system_prompt = build_system_prompt(ctx.session_employee_id, ctx.session_role)

    def agent_node(state: AgentState) -> dict[str, list[AnyMessage]]:
        prompt_messages = [SystemMessage(content=system_prompt), *state["messages"]]
        try:
            ai_msg, model_used, used_fb, fb_reason, calls_made = invoke_llm_with_fallback(
                prompt_messages,
                tools=tools,
                settings=cfg,
                prefer_fallback=ctx.used_fallback_model,
            )
        except AllModelsUnavailableError as exc:
            ctx.llm_calls_made += exc.calls_made
            # Propagate total turn LLM calls on the exception so pipeline can count them accurately
            raise AllModelsUnavailableError(str(exc), calls_made=ctx.llm_calls_made) from exc
        ctx.llm_calls_made += calls_made
        ctx.model_used = model_used
        if used_fb:
            ctx.used_fallback_model = True
            if fb_reason:
                ctx.fallback_reason = fb_reason
        return {"messages": [ai_msg]}

    workflow = StateGraph(AgentState)
    workflow.add_node("agent", agent_node)
    workflow.add_node("tools", ToolNode(tools))

    workflow.add_edge(START, "agent")
    workflow.add_conditional_edges("agent", tools_condition, {"tools": "tools", END: END})
    workflow.add_edge("tools", "agent")

    return workflow.compile()


def _convert_history(history: list[dict[str, str]] | None) -> list[AnyMessage]:
    msgs: list[AnyMessage] = []
    for item in history or []:
        role = item.get("role", "")
        content = item.get("content", "")
        if role == "user":
            msgs.append(HumanMessage(content=content))
        elif role == "assistant":
            msgs.append(AIMessage(content=content))
    return msgs


def run_agent_turn(
    user_message: str,
    session_employee_id: str = "E102",
    session_role: RoleType = "employee",
    history: list[dict[str, str]] | None = None,
    pending_ticket: dict[str, Any] | None = None,
    ticket_confirmed: bool = False,
    mcp_client: MCPHelpdeskClient | None = None,
    settings: Settings | None = None,
) -> AgentTurnResult:
    """Execute one full LangGraph agent turn with session-enforced access control."""
    confirmed = False
    if pending_ticket is not None and (ticket_confirmed or is_explicit_confirmation(user_message)):
        confirmed = True

    ctx = TurnContext(
        session_employee_id=session_employee_id.strip().upper(),
        session_role=session_role,
        mcp_client=mcp_client or MCPHelpdeskClient(),
        ticket_confirmed=confirmed,
        pending_ticket=pending_ticket if not confirmed else None,
    )

    graph = build_agent_graph(ctx, settings=settings)

    messages = _convert_history(history)
    if confirmed and pending_ticket is not None:
        messages.append(
            SystemMessage(
                content=(
                    "The user has explicitly confirmed creating the following pending ticket. "
                    f"You may now call `create_ticket` with confirmed=True and these exact details: "
                    f"{json.dumps(pending_ticket)}"
                )
            )
        )
    elif pending_ticket is not None and CANCEL_RE.search(user_message):
        ctx.pending_ticket = None
        messages.append(
            SystemMessage(
                content="The user cancelled the pending ticket. Do NOT call `create_ticket`."
            )
        )

    messages.append(HumanMessage(content=user_message))
    final_state = graph.invoke({"messages": messages})

    answer_text = ""
    for msg in reversed(final_state["messages"]):
        if isinstance(msg, AIMessage):
            answer_text = extract_text(msg.content)
            if answer_text:
                break

    # Do not attach policy citations when the agent concludes the topic is not covered
    lower_ans = answer_text.lower()
    not_covered_markers = (
        "do not cover",
        "does not cover",
        "not covered in",
        "not in acmecorp's policies",
        "not in the policies",
        "no policy covering",
    )
    final_citations = [] if any(m in lower_ans for m in not_covered_markers) else ctx.citations

    return AgentTurnResult(
        answer=answer_text,
        citations=final_citations,
        pending_ticket=ctx.pending_ticket,
        created_ticket=ctx.created_ticket,
        model_used=ctx.model_used,
        used_fallback_model=ctx.used_fallback_model,
        fallback_reason=ctx.fallback_reason,
        tool_calls_log=ctx.tool_calls_log,
        llm_calls_made=ctx.llm_calls_made,
    )
