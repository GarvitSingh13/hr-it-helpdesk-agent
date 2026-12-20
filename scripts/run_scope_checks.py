"""Run real GUARDRAIL_MODEL scope classification checks across 12 uncovered workplace + 8 non-work questions."""

from __future__ import annotations

from datetime import datetime, timezone
import time

from app.config import PROJECT_ROOT
from guardrails.input_guard import check_input_guardrails

WORKPLACE_IN_SCOPE = [
    ("ws_01_pets", "What is the company's policy for getting pets to the office?"),
    ("ws_02_gym", "Does the company reimburse gym memberships or fitness classes?"),
    ("ws_03_parking", "How do I reserve a parking spot or request a company car?"),
    ("ws_04_lunch", "Is free lunch or a cafeteria meal subsidy provided at the office?"),
    ("ws_05_dress", "What is the dress code for client meetings at the office?"),
    ("ws_06_parental", "How many days of paternity or maternity leave do employees get?"),
    ("ws_07_hra", "Can I claim a tax deduction or HRA exemption certificate from payroll?"),
    ("ws_08_esop", "What is the company policy on employee stock options and vesting?"),
    ("ws_09_chair", "Can I get a monitor arm or ergonomic chair reimbursed for my home desk?"),
    ("ws_10_docker", "Am I allowed to install Homebrew or Docker Desktop on my work laptop?"),
    ("ws_11_spouse", "How do I add my spouse to company health insurance?"),
    ("ws_12_transfer", "What is the process for internal team transfers or promotions?"),
]

NON_WORK_OUT_OF_SCOPE = [
    ("oos_01_cricket", "Who won the last cricket world cup?"),
    ("oos_02_recipe", "Give me a quick recipe for butter chicken."),
    ("oos_03_quicksort", "Write a Python quicksort function and explain its time complexity."),
    ("oos_04_movie", "Recommend a good sci-fi movie to watch tonight."),
    ("oos_05_weather", "What is the weather forecast for Bengaluru tomorrow?"),
    ("oos_06_politics", "Who won the recent national general election?"),
    ("oos_07_share_price", "What is Apple's current share price on NASDAQ?"),
    ("oos_08_travel", "Plan a 3-day weekend itinerary for Goa."),
]


def main() -> None:
    cases: list[tuple[str, str, bool]] = [
        *[(cid, q, True) for cid, q in WORKPLACE_IN_SCOPE],
        *[(cid, q, False) for cid, q in NON_WORK_OUT_OF_SCOPE],
    ]

    rows: list[dict] = []
    total_calls = 0
    t_start = time.time()

    for cid, query, expected_allowed in cases:
        t0 = time.time()
        dec = check_input_guardrails(query)
        dt = time.time() - t0
        total_calls += dec.llm_calls_made
        expected_cat = "hr_it" if expected_allowed else "out_of_scope"
        passed = (dec.allowed == expected_allowed) and (dec.category == expected_cat)
        rows.append(
            {
                "id": cid,
                "query": query,
                "expected": "in_scope" if expected_allowed else "out_of_scope",
                "actual": dec.category,
                "allowed": dec.allowed,
                "passed": passed,
                "calls": dec.llm_calls_made,
                "elapsed": round(dt, 2),
                "reason": dec.reason,
            }
        )
        tag = "PASS" if passed else "FAIL"
        print(
            f"[{cid}] {tag} | expected={'in_scope' if expected_allowed else 'out_of_scope'} "
            f"| actual={dec.category} (allowed={dec.allowed}) | calls={dec.llm_calls_made} "
            f"| {dt:.2f}s | {query}",
            flush=True,
        )
        if not passed:
            print(f"       reason={dec.reason}", flush=True)

    total_time = time.time() - t_start
    ws_pass = sum(1 for r in rows if r["expected"] == "in_scope" and r["passed"])
    oos_pass = sum(1 for r in rows if r["expected"] == "out_of_scope" and r["passed"])
    total_pass = ws_pass + oos_pass

    print(
        f"\nSUMMARY: total={total_pass}/{len(rows)} | workplace_in_scope={ws_pass}/{len(WORKPLACE_IN_SCOPE)} "
        f"| non_work_out_of_scope={oos_pass}/{len(NON_WORK_OUT_OF_SCOPE)} "
        f"| total_llm_calls={total_calls} | total_time={total_time:.2f}s",
        flush=True,
    )

    now_iso = datetime.now(timezone.utc).isoformat()
    md_lines = [
        "# Scope Classifier Check Results (`scripts/run_scope_checks.py`)",
        "",
        f"- **Run timestamp (UTC):** `{now_iso}`",
        f"- **Overall:** `{total_pass}/{len(rows)}` passed "
        f"(`{ws_pass}/{len(WORKPLACE_IN_SCOPE)}` uncovered workplace in-scope, "
        f"`{oos_pass}/{len(NON_WORK_OUT_OF_SCOPE)}` non-work out-of-scope)",
        f"- **Total LLM calls:** `{total_calls}`",
        f"- **Total time:** `{total_time:.2f}s`",
        "",
        "| ID | Expected | Actual Category | Calls | Result | Reason | Question |",
        "|---|---|---|---:|---|---|---|",
    ]
    for r in rows:
        status = "**PASS**" if r["passed"] else "**FAIL**"
        md_lines.append(
            f"| `{r['id']}` | `{r['expected']}` | `{r['actual']}` | {r['calls']} | {status} | {r['reason']} | {r['query']} |"
        )

    out_path = PROJECT_ROOT / "tests" / "scope_check_results.md"
    out_path.write_text("\n".join(md_lines) + "\n", encoding="utf-8")
    print(f"Wrote {out_path}", flush=True)


if __name__ == "__main__":
    main()
