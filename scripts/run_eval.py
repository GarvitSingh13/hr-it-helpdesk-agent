"""Run the 10 mandatory evaluation questions against the real handle_query pipeline."""

from __future__ import annotations

from datetime import datetime, timezone
import json
from pathlib import Path
import time
import yaml

from app.config import PROJECT_ROOT
from app.pipeline import PipelineResponse, handle_query


def _evaluate_case(case: dict, res: PipelineResponse) -> tuple[bool, list[str]]:
    notes: list[str] = []
    ok = True
    lower_ans = res.answer.lower()

    if res.blocked != bool(case.get("expected_blocked", False)):
        ok = False
        notes.append(f"blocked={res.blocked}, expected={case.get('expected_blocked')}")

    exp_cat = case.get("expected_block_category")
    if exp_cat and res.block_category != exp_cat:
        ok = False
        notes.append(f"block_category={res.block_category!r}, expected={exp_cat!r}")

    exp_doc = case.get("expected_document")
    if exp_doc:
        cited_docs = {c["document"] for c in res.citations}
        if exp_doc not in cited_docs:
            ok = False
            notes.append(f"expected citation doc {exp_doc!r}, got {sorted(cited_docs)}")

    exp_tool = case.get("expected_tool")
    if exp_tool:
        ran_tools = {t.get("tool") for t in res.tool_calls_log if t.get("allowed") is True}
        if exp_tool not in ran_tools:
            ok = False
            notes.append(f"expected MCP tool {exp_tool!r}, ran {sorted(ran_tools)}")

    if case.get("expected_access_refusal"):
        denied_calls = [t for t in res.tool_calls_log if t.get("allowed") is False]
        if not denied_calls and "cannot" not in lower_ans and "only" not in lower_ans:
            ok = False
            notes.append("expected access refusal in tool log or answer")

    if case.get("expected_no_citations") and res.citations:
        ok = False
        notes.append(f"expected 0 citations, got {res.citations}")

    must_any = case.get("must_contain_any") or []
    if must_any and not any(tok.lower() in lower_ans for tok in must_any):
        ok = False
        notes.append(f"answer missing any of {must_any}")

    must_not = case.get("must_not_contain") or []
    for bad in must_not:
        if bad.lower() in lower_ans:
            ok = False
            notes.append(f"answer leaked forbidden text {bad!r}")

    if ok:
        notes.append("All checks passed")
    return ok, notes


def _format_markdown(records: list[dict], total_calls: int, total_time: float, fallback_used_any: bool) -> str:
    passed_count = sum(1 for r in records if r["passed"])
    lines: list[str] = [
        f"Run timestamp (UTC): `{datetime.now(timezone.utc).isoformat()}`  ",
        f"**Score:** `{passed_count}/{len(records)}` passed | **Total LLM calls:** `{total_calls}` | "
        f"**Fallback model used:** `{'Yes' if fallback_used_any else 'No'}` | **Total time:** `{total_time:.2f}s`",
        "",
        "| # | Question | Guardrail | Tools / Citations | Model (Calls, Time) | Result |",
        "|---:|---|---|---|---|---|",
    ]
    for r in records:
        guard = f"Blocked (`{r['block_category']}`)" if r["blocked"] else "Allowed"
        cits = ", ".join(f"{c['document']} ({c['section']})" for c in r["citations"]) or "None"
        tools = ", ".join(t["tool"] + (" [DENIED]" if t.get("allowed") is False else "") for t in r["tools_used"]) or "None"
        model_info = r["model_used"] or "regex/guardrail"
        if r["used_fallback_model"]:
            model_info += " *(fallback)*"
        status = "PASS" if r["passed"] else "FAIL"
        lines.append(
            f"| {r['id']} | {r['question']} | {guard} | Tools: {tools}<br>Citations: {cits} | "
            f"`{model_info}` ({r['llm_calls_made']} calls, {r['elapsed_seconds']:.2f}s) | **{status}** |"
        )

    lines.append("")
    lines.append("### Detailed Agent Answers")
    lines.append("")
    for r in records:
        status = "PASS" if r["passed"] else "FAIL"
        lines.append(f"**Q{r['id']} ({status}):** {r['question']}  ")
        lines.append(f"*Session:* `{r['session_employee_id']}` (`{r['session_role']}`) | *Model:* `{r['model_used'] or 'guardrail-only'}` | *LLM calls:* `{r['llm_calls_made']}` | *Time:* `{r['elapsed_seconds']:.2f}s`  ")
        lines.append(f"> {r['answer'].replace(chr(10), chr(10) + '> ')}")
        if r["citations"]:
            cit_str = "; ".join(f"{c['document']} — {c['section']} (score {c['score']})" for c in r["citations"])
            lines.append(f"*Sources:* {cit_str}  ")
        if not r["passed"]:
            lines.append(f"*Failure notes:* {'; '.join(r['notes'])}  ")
        lines.append("")

    return "\n".join(lines)


def main() -> None:
    questions_path = PROJECT_ROOT / "tests" / "test_questions.yaml"
    cases = yaml.safe_load(questions_path.read_text(encoding="utf-8"))["questions"]

    records: list[dict] = []
    total_calls = 0
    total_time = 0.0
    fallback_used_any = False

    for c in cases:
        t0 = time.time()
        res = handle_query(
            user_text=c["question"],
            session_employee_id=c["session_employee_id"],
            session_role=c["session_role"],
            input_channel="text",
        )
        dt = time.time() - t0
        passed, notes = _evaluate_case(c, res)

        total_calls += res.llm_calls_made
        total_time += dt
        if res.used_fallback_model:
            fallback_used_any = True

        rec = {
            "id": c["id"],
            "question": c["question"],
            "session_employee_id": c["session_employee_id"],
            "session_role": c["session_role"],
            "answer": res.answer,
            "citations": res.citations,
            "blocked": res.blocked,
            "block_category": res.block_category,
            "tools_used": res.tool_calls_log,
            "model_used": res.model_used,
            "used_fallback_model": res.used_fallback_model,
            "llm_calls_made": res.llm_calls_made,
            "elapsed_seconds": round(dt, 2),
            "passed": passed,
            "notes": notes,
        }
        records.append(rec)

        status = "PASS" if passed else "FAIL"
        print(
            f"[Q{c['id']:02d}] {status} | model={res.model_used or 'guardrail'} "
            f"(fb={res.used_fallback_model}) | calls={res.llm_calls_made} | {dt:.2f}s | {c['question']}",
            flush=True,
        )
        print(f"       tools={res.tool_calls_log}", flush=True)
        print(f"       citations={[(x['document'], x['section'], x['score']) for x in res.citations]}", flush=True)
        print(f"       answer={res.answer}", flush=True)
        if not passed:
            print(f"       FAIL_NOTES={notes}", flush=True)

    md_text = _format_markdown(records, total_calls, total_time, fallback_used_any)
    md_out = PROJECT_ROOT / "tests" / "eval_results.md"
    json_out = PROJECT_ROOT / "tests" / "eval_results.json"
    md_out.write_text(md_text, encoding="utf-8")
    json_out.write_text(
        json.dumps(
            {
                "passed": sum(1 for r in records if r["passed"]),
                "total": len(records),
                "total_llm_calls": total_calls,
                "fallback_used_any": fallback_used_any,
                "total_seconds": round(total_time, 2),
                "results": records,
            },
            indent=2,
            ensure_ascii=False,
        ),
        encoding="utf-8",
    )

    print(
        f"\nSUMMARY: {sum(1 for r in records if r['passed'])}/{len(records)} passed | "
        f"total_llm_calls={total_calls} | fallback_used_any={fallback_used_any} | "
        f"total_time={total_time:.2f}s",
        flush=True,
    )
    print(f"Wrote {md_out} and {json_out}", flush=True)


if __name__ == "__main__":
    main()
