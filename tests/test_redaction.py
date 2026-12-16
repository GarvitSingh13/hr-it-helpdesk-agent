"""Offline unit tests for PII redaction and PII-safe audit logging."""

from __future__ import annotations

from app.config import Settings
from guardrails.logger import log_guardrail_event
from guardrails.output_guard import redact_pii


def test_redacts_all_pii_types():
    raw = (
        "Email: priya.nair@acmecorp.example, Phone: +91-98201-44210, "
        "Aadhaar: 1234 5678 9012, PAN: ABCDE1234F, "
        "Bank account no: 98765432101234, Salary: INR 18,50,000."
    )
    res = redact_pii(raw)
    assert "[REDACTED_EMAIL]" in res.text
    assert "[REDACTED_PHONE]" in res.text
    assert "[REDACTED_AADHAAR]" in res.text
    assert "[REDACTED_PAN]" in res.text
    assert "[REDACTED_BANK_ACCOUNT]" in res.text
    assert "[REDACTED_SALARY]" in res.text
    assert "priya.nair@acmecorp.example" not in res.text
    assert "98201-44210" not in res.text
    assert "1234 5678 9012" not in res.text
    assert "ABCDE1234F" not in res.text
    assert "98765432101234" not in res.text
    assert "18,50,000" not in res.text


def test_redacts_implicit_salary_phrases():
    for phrase in [
        "Annual pay: 18,50,000",
        "Priya makes 1850000 a year",
        "Package is 18.5 LPA",
    ]:
        res = redact_pii(phrase)
        assert "[REDACTED_SALARY]" in res.text, phrase
        assert res.redaction_count == 1


def test_preserves_ordinary_ids_leave_counts_and_valid_policy_amounts():
    safe = (
        "Employee E102 (manager E101) has 8 casual leave days, 8 sick leave days, "
        "and 12 earned leave days left. Open ticket TKT-1001 on asset AST-1002. "
        "Wi-Fi reimbursement is INR 1,500/month, relocation allowance is INR 75,000, "
        "and medical insurance coverage is INR 5,00,000."
    )
    res = redact_pii(safe)
    assert res.redaction_count == 0
    assert res.redacted_types == []
    assert res.text == safe


def test_audit_logger_never_writes_raw_pii(tmp_path):
    log_path = tmp_path / "audit.jsonl"
    settings = Settings(audit_log_path=str(log_path))
    log_guardrail_event(
        event_type="pii_redacted",
        reason="Leak check for priya.nair@acmecorp.example",
        session_employee_id="E102",
        session_role="employee",
        input_channel="voice",
        category="pii_redaction",
        message_snippet="Email priya.nair@acmecorp.example and PAN ABCDE1234F and salary 1850000",
        log_path=tmp_path / "audit.jsonl",
    )
    assert settings.audit_log_path
    written = log_path.read_text(encoding="utf-8")
    assert "priya.nair@acmecorp.example" not in written
    assert "ABCDE1234F" not in written
    assert "[REDACTED_EMAIL]" in written
    assert "[REDACTED_PAN]" in written
