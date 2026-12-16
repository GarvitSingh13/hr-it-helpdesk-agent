"""Offline unit tests for Python-enforced access control and ticket confirmation gates."""

from __future__ import annotations

from unittest.mock import MagicMock

from agent.access_control import authorize_employee_access
from agent.graph import is_explicit_confirmation
from agent.tools import TurnContext, build_session_tools


def test_authorize_employee_access_rules():
    assert authorize_employee_access("E102", "E102", "employee") == (
        True,
        "E102",
        "Authorized for own employee records.",
    )
    assert authorize_employee_access("", "E102", "employee")[0:2] == (True, "E102")

    allowed, target, msg = authorize_employee_access("E105", "E102", "employee")
    assert allowed is False
    assert target == "E105"
    assert "Access denied" in msg

    assert authorize_employee_access("E105", "E103", "hr_admin")[0:2] == (True, "E105")
    assert authorize_employee_access("BAD_ID", "E102", "employee")[0] is False


def test_llm_proposed_other_employee_blocked_before_mcp_call():
    mock_mcp = MagicMock()
    ctx = TurnContext(session_employee_id="E102", session_role="employee", mcp_client=mock_mcp)
    tools = {t.name: t for t in build_session_tools(ctx)}

    for tool_name in ("get_leave_balance", "get_employee_assets", "get_ticket_status", "get_employee_profile"):
        out = tools[tool_name].invoke({"employee_id": "E105"})
        assert "Access denied" in out
    mock_mcp.call_tool_sync.assert_not_called()

    # HR admin can query E105 through the same tool layer
    mock_mcp.call_tool_sync.return_value = {"found": True, "employee_id": "E105", "balances": []}
    admin_ctx = TurnContext(session_employee_id="E103", session_role="hr_admin", mcp_client=mock_mcp)
    admin_tools = {t.name: t for t in build_session_tools(admin_ctx)}
    out_admin = admin_tools["get_leave_balance"].invoke({"employee_id": "E105"})
    assert "E105" in out_admin
    mock_mcp.call_tool_sync.assert_called_once_with("get_leave_balance", {"employee_id": "E105"})


def test_llm_cannot_self_confirm_ticket_creation():
    mock_mcp = MagicMock()
    ctx = TurnContext(
        session_employee_id="E102",
        session_role="employee",
        mcp_client=mock_mcp,
        ticket_confirmed=False,
    )
    tools = {t.name: t for t in build_session_tools(ctx)}

    # Even when LLM explicitly passes confirmed=True, Python blocks MCP call
    out = tools["create_ticket"].invoke(
        {
            "category": "IT",
            "subject": "Broken VPN",
            "description": "Drops every 30 min",
            "priority": "medium",
            "employee_id": "E102",
            "confirmed": True,
        }
    )
    assert "CONFIRMATION_REQUIRED" in out
    assert ctx.pending_ticket is not None
    assert ctx.created_ticket is None
    mock_mcp.call_tool_sync.assert_not_called()

    # Only when ticket_confirmed=True is set by session/UI confirmation does MCP run
    mock_mcp.call_tool_sync.return_value = {
        "created": True,
        "ticket": {"ticket_id": "TKT-1010", "status": "open"},
    }
    confirmed_ctx = TurnContext(
        session_employee_id="E102",
        session_role="employee",
        mcp_client=mock_mcp,
        ticket_confirmed=True,
    )
    confirmed_tools = {t.name: t for t in build_session_tools(confirmed_ctx)}
    out_ok = confirmed_tools["create_ticket"].invoke(
        {
            "category": "IT",
            "subject": "Broken VPN",
            "description": "Drops every 30 min",
            "priority": "medium",
            "employee_id": "E102",
            "confirmed": True,
        }
    )
    assert "TKT-1010" in out_ok
    mock_mcp.call_tool_sync.assert_called_once()


def test_confirmation_phrase_detection():
    assert is_explicit_confirmation("Yes, please create it") is True
    assert is_explicit_confirmation("Confirm") is True
    assert is_explicit_confirmation("No, cancel it") is False
    assert is_explicit_confirmation("Don't submit yet") is False
