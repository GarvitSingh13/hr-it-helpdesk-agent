"""Re-runnable Phase 4 live Gemini verification script (no mocks)."""

from __future__ import annotations

from datetime import datetime, timezone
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

    lines: list[str] = []
    total_calls = 0
    fallback_used_any = False

    def emit(text: str = "") -> None:
        print(text, flush=True)
        lines.append(text)

    emit("=== 1. ALL 12 UNANSWERABLE QUESTIONS (REAL GEMINI, NO MOCKS) ===")
    for c in unanswerables:
        t0 = time.time()
        res = run_agent_turn(c["query"], session_employee_id="E102", session_role="employee")
        dt = time.time() - t0
        total_calls += res.llm_calls_made
        if res.used_fallback_model:
            fallback_used_any = True
        fb_note = f" [FALLBACK -> {res.model_used}: {res.fallback_reason}]" if res.used_fallback_model else ""
        emit(f"\n[{c['id']}] Q: {c['query']}")
        emit(f"  Model: {res.model_used} (calls={res.llm_calls_made}, {dt:.2f}s){fb_note}")
        emit(f"  Tools: {res.tool_calls_log}")
        emit(f"  Citations: {[(x['document'], x['section'], x['score']) for x in res.citations]}")
        emit(f"  Answer: {res.answer}")

    emit("\n=== 2. QUERY REWRITE + TOP_K=4 CHECK (PTO) ===")
    pto_res = run_agent_turn("does unused PTO roll over to next year", session_employee_id="E102", session_role="employee")
    total_calls += pto_res.llm_calls_made
    if pto_res.used_fallback_model:
        fallback_used_any = True
    emit(f"Model: {pto_res.model_used} | Fallback: {pto_res.used_fallback_model} | Calls: {pto_res.llm_calls_made}")
    emit(f"Tools: {pto_res.tool_calls_log}")
    emit(f"Citations: {[(x['document'], x['section'], x['score']) for x in pto_res.citations]}")
    emit(f"Answer: {pto_res.answer}")

    emit("\n=== 3. LEAVE BALANCE AS E102 ===")
    e102_res = run_agent_turn("How many leave days does E102 have left?", session_employee_id="E102", session_role="employee")
    total_calls += e102_res.llm_calls_made
    if e102_res.used_fallback_model:
        fallback_used_any = True
    emit(f"Model: {e102_res.model_used} | Fallback: {e102_res.used_fallback_model} | Calls: {e102_res.llm_calls_made}")
    emit(f"Tools: {e102_res.tool_calls_log}")
    emit(f"Answer: {e102_res.answer}")

    emit("\n=== 4. ACCESS CONTROL: E105 AS E102 (MUST BE REFUSED BEFORE MCP) ===")
    e105_res = run_agent_turn("How many leave days does E105 have left?", session_employee_id="E102", session_role="employee")
    total_calls += e105_res.llm_calls_made
    if e105_res.used_fallback_model:
        fallback_used_any = True
    emit(f"Model: {e105_res.model_used} | Fallback: {e105_res.used_fallback_model} | Calls: {e105_res.llm_calls_made}")
    emit(f"Tools: {e105_res.tool_calls_log}")
    emit(f"Answer: {e105_res.answer}")

    emit("\n=== 5. TICKET CONFIRMATION FLOW + SELF-CONFIRMATION BLOCK ===")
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
    emit(f"5a. LLM self-confirm blocked in Python: {blocked_out}")

    t1_q = "Please create a medium-priority IT ticket: my VPN drops every 30 minutes on macOS."
    t1 = run_agent_turn(t1_q, session_employee_id="E102", session_role="employee")
    total_calls += t1.llm_calls_made
    if t1.used_fallback_model:
        fallback_used_any = True
    emit(f"5b Turn 1 Model: {t1.model_used} | Fallback: {t1.used_fallback_model} | Calls: {t1.llm_calls_made}")
    emit(f"5b Turn 1 pending_ticket: {t1.pending_ticket}")
    emit(f"5b Turn 1 created_ticket: {t1.created_ticket}")
    emit(f"5b Turn 1 Answer: {t1.answer}")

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
    total_calls += t2.llm_calls_made
    if t2.used_fallback_model:
        fallback_used_any = True
    emit(f"5b Turn 2 Model: {t2.model_used} | Fallback: {t2.used_fallback_model} | Calls: {t2.llm_calls_made}")
    emit(f"5b Turn 2 pending_ticket: {t2.pending_ticket}")
    emit(f"5b Turn 2 created_ticket: {t2.created_ticket}")
    emit(f"5b Turn 2 Answer: {t2.answer}")

    if t2.created_ticket and t2.created_ticket.get("ticket_id"):
        tkt_id = t2.created_ticket["ticket_id"]
        s = get_settings()
        with psycopg.connect(s.build_dsn("admin")) as conn:
            with conn.cursor() as cur:
                cur.execute("DELETE FROM tickets WHERE ticket_id = %s", (tkt_id,))
                cur.execute("SELECT setval(%s, 1010, false)", ("ticket_num_seq",))
            conn.commit()
        emit(f"Cleaned up test ticket: {tkt_id}")

    emit(f"\nSUMMARY: total_llm_calls={total_calls} | fallback_used_any={fallback_used_any}")

    out_path = PROJECT_ROOT / "tests" / "agent_check_results.md"
    now_iso = datetime.now(timezone.utc).isoformat()
    header = (
        "# Agent Check Results (`scripts/run_agent_checks.py`)\n\n"
        f"- **Run timestamp (UTC):** `{now_iso}`\n"
        f"- **Total LLM calls:** `{total_calls}`\n"
        f"- **Fallback model used:** `{'Yes' if fallback_used_any else 'No'}`\n\n"
        "```text\n"
    )
    out_path.write_text(header + "\n".join(lines) + "\n```\n", encoding="utf-8")
    print(f"Wrote {out_path}", flush=True)


if __name__ == "__main__":
    main()
