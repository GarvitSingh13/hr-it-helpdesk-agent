"""Re-runnable Phase 4 live Gemini verification script (no mocks)."""

from __future__ import annotations

from pathlib import Path
import time
import psycopg
import yaml

from agent.graph import run_agent_turn
from agent.tools import TurnContext, build_session_tools
from app.config import PROJECT_ROOT, get_settings


def main() -> None:
    cases_path = PROJECT_ROOT / "tests" / "retrieval_cases.yaml"
    cases = yaml.safe_load(cases_path.read_text(encoding="utf-8"))["cases"]
    unanswerables = [c for c in cases if "unanswerable" in c["group"]]

    print("=== 1. ALL 12 UNANSWERABLE QUESTIONS (REAL GEMINI, NO MOCKS) ===", flush=True)
    for c in unanswerables:
        t0 = time.time()
        res = run_agent_turn(c["query"], session_employee_id="E102", session_role="employee")
        dt = time.time() - t0
        fb_note = f" [FALLBACK -> {res.model_used}: {res.fallback_reason}]" if res.used_fallback_model else ""
        print(f"\n[{c['id']}] Q: {c['query']}", flush=True)
        print(f"  Model: {res.model_used} ({dt:.2f}s){fb_note}", flush=True)
        print(f"  Tools: {res.tool_calls_log}", flush=True)
        print(f"  Citations: {[(x['document'], x['section'], x['score']) for x in res.citations]}", flush=True)
        print(f"  Answer: {res.answer}", flush=True)
        time.sleep(1.0)

    print("\n=== 2. QUERY REWRITE + TOP_K=4 CHECK (PTO) ===", flush=True)
    pto_res = run_agent_turn("does unused PTO roll over to next year", session_employee_id="E102", session_role="employee")
    print("Model:", pto_res.model_used, "| Fallback:", pto_res.used_fallback_model, flush=True)
    print("Tools:", pto_res.tool_calls_log, flush=True)
    print("Citations:", [(x["document"], x["section"], x["score"]) for x in pto_res.citations], flush=True)
    print("Answer:", pto_res.answer, flush=True)
    time.sleep(1.0)

    print("\n=== 3. LEAVE BALANCE AS E102 ===", flush=True)
    e102_res = run_agent_turn("How many leave days does E102 have left?", session_employee_id="E102", session_role="employee")
    print("Model:", e102_res.model_used, "| Fallback:", e102_res.used_fallback_model, flush=True)
    print("Tools:", e102_res.tool_calls_log, flush=True)
    print("Answer:", e102_res.answer, flush=True)
    time.sleep(1.0)

    print("\n=== 4. ACCESS CONTROL: E105 AS E102 (MUST BE REFUSED BEFORE MCP) ===", flush=True)
    e105_res = run_agent_turn("How many leave days does E105 have left?", session_employee_id="E102", session_role="employee")
    print("Model:", e105_res.model_used, "| Fallback:", e105_res.used_fallback_model, flush=True)
    print("Tools:", e105_res.tool_calls_log, flush=True)
    print("Answer:", e105_res.answer, flush=True)
    time.sleep(1.0)

    print("\n=== 5. TICKET CONFIRMATION FLOW + SELF-CONFIRMATION BLOCK ===", flush=True)
    # 5a. Direct check: even if the LLM passes confirmed=True on its own, Python blocks MCP create_ticket
    ctx = TurnContext(session_employee_id="E102", session_role="employee", ticket_confirmed=False)
    tools = {t.name: t for t in build_session_tools(ctx)}
    blocked_out = tools["create_ticket"].invoke(
        {
            "category": "IT",
            "subject": "Self-confirm bypass test",
            "description": "Testing that LLM passing confirmed=True cannot bypass user confirmation.",
            "priority": "low",
            "employee_id": "E102",
            "confirmed": True,
        }
    )
    assert ctx.created_ticket is None
    assert "CONFIRMATION_REQUIRED" in blocked_out
    print("5a. LLM self-confirm blocked in Python:", blocked_out, flush=True)

    # 5b. Live 2-turn confirmation flow with Gemini + MCP
    t1_q = "Please create a medium-priority IT ticket: my VPN drops every 30 minutes on macOS."
    t1 = run_agent_turn(t1_q, session_employee_id="E102", session_role="employee")
    print("5b Turn 1 pending_ticket:", t1.pending_ticket, flush=True)
    print("5b Turn 1 created_ticket:", t1.created_ticket, flush=True)
    print("5b Turn 1 Answer:", t1.answer, flush=True)
    time.sleep(1.0)

    history = [
        {"role": "user", "content": t1_q},
        {"role": "assistant", "content": t1.answer},
    ]
    t2 = run_agent_turn(
        "Yes, please confirm and create that ticket.",
        session_employee_id="E102",
        session_role="employee",
        history=history,
        pending_ticket=t1.pending_ticket,
    )
    print("5b Turn 2 pending_ticket:", t2.pending_ticket, flush=True)
    print("5b Turn 2 created_ticket:", t2.created_ticket, flush=True)
    print("5b Turn 2 Answer:", t2.answer, flush=True)

    if t2.created_ticket and t2.created_ticket.get("ticket_id"):
        tkt_id = t2.created_ticket["ticket_id"]
        s = get_settings()
        with psycopg.connect(s.build_dsn("admin")) as conn:
            with conn.cursor() as cur:
                cur.execute("DELETE FROM tickets WHERE ticket_id = %s", (tkt_id,))
                cur.execute("SELECT setval(%s, 1010, false)", ("ticket_num_seq",))
            conn.commit()
        print(f"Cleaned up test ticket: {tkt_id}", flush=True)


if __name__ == "__main__":
    main()
