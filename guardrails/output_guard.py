"""Output guardrail for PII redaction across screen text, TTS text, and audit logs."""

from __future__ import annotations

from dataclasses import dataclass
import re

EMAIL_RE = re.compile(r"\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}\b")

# Aadhaar: 12 digits (4-4-4 grouped with space/hyphen, or standalone 12 digits not preceded by ID prefixes)
AADHAAR_RE = re.compile(r"(?<![A-Z0-9-])\b\d{4}[\s-]?\d{4}[\s-]?\d{4}\b(?![A-Z0-9-])")

# Indian PAN: 5 uppercase letters, 4 digits, 1 uppercase letter
PAN_RE = re.compile(r"\b[A-Z]{5}[0-9]{4}[A-Z]\b")

# Phone: international (+91-98201-44210, +1 555-123-4567), parenthesized, hyphenated, or 10-digit Indian mobile
PHONE_RE = re.compile(
    r"(?:"
    r"\+\d{1,3}[\s.-]?\(?\d{2,5}\)?[\s.-]?\d{3,5}[\s.-]?\d{4,5}"
    r"|\(\d{3}\)[\s.-]?\d{3}[\s.-]?\d{4}"
    r"|\b\d{3}[-.]\d{3}[-.]\d{4}\b"
    r"|\b\d{5}[-.\s]\d{5}\b"
    r"|\b[6-9]\d{9}\b"
    r")"
)

# Salary in explicit compensation context (preserves label, redacts amount)
SALARY_CONTEXT_RE = re.compile(
    r"(\b(?:salary|salary_inr|ctc|compensation|annual\s+pay|monthly\s+pay|gross\s+pay|pay\s+package|income)\b"
    r"[^\n\d\[\]]{0,25}?)"
    r"((?:INR|Rs\.?|₹|\$)\s*[\d,]+(?:\.\d+)?(?:\s*(?:LPA|per\s+annum|p\.a\.|/year|/yr|INR))?"
    r"|[\d,]+(?:\.\d+)?\s*(?:LPA|INR|Rs\.?|per\s+annum|p\.a\.)"
    r"|[\d,]{5,}(?:\.\d+)?)",
    re.I,
)

# Standalone large compensation amounts >= 50,000 with currency or LPA (avoids redacting INR 500 / INR 1,500 expenses)
LARGE_CURRENCY_RE = re.compile(
    r"(?:(?:INR|Rs\.?|₹|\$)\s*(?:[5-9]\d,\d{3}|\d{1,3}(?:,\d{2,3}){2,}|\d{5,})(?:\.\d+)?"
    r"|\b\d+(?:\.\d+)?\s*LPA\b)",
    re.I,
)

# Bank account numbers: explicit account context (9-18 digits) or standalone 11-18 digits
BANK_CONTEXT_RE = re.compile(
    r"(\b(?:bank\s*(?:account|a/c|acct)|account\s*(?:number|no\.?|#)|a/c\s*(?:no\.?|#))\b[\s:#-]*)"
    r"(\d[\d\s-]{7,19}\d)",
    re.I,
)
BANK_STANDALONE_RE = re.compile(r"(?<![A-Z0-9-])\b\d{11,18}\b(?![A-Z0-9-])")


@dataclass(frozen=True)
class RedactionResult:
    """Result of PII redaction on an output string."""

    text: str
    redacted_types: list[str]
    redaction_count: int


def redact_pii(text: str) -> RedactionResult:
    """Redact email, phone, salary, Aadhaar, PAN, and bank account numbers.

    Preserves employee IDs (E102), ticket IDs (TKT-1001), asset IDs (AST-1002),
    leave counts (8 days), and small expense caps (INR 1,500).
    """
    if not text:
        return RedactionResult(text=text, redacted_types=[], redaction_count=0)

    redacted_types: list[str] = []
    count = 0
    current = text

    def _sub(pattern: re.Pattern[str], repl: Any, label: str) -> None:
        nonlocal current, count
        new_text, n = pattern.subn(repl, current)
        if n > 0:
            count += n
            if label not in redacted_types:
                redacted_types.append(label)
            current = new_text

    # Order matters: Aadhaar (12 digits) & PAN before phone/bank; Email before generic patterns
    _sub(EMAIL_RE, "[REDACTED_EMAIL]", "email")
    _sub(PAN_RE, "[REDACTED_PAN]", "pan")
    _sub(AADHAAR_RE, "[REDACTED_AADHAAR]", "aadhaar")
    _sub(BANK_CONTEXT_RE, lambda m: f"{m.group(1)}[REDACTED_BANK_ACCOUNT]", "bank_account")
    _sub(PHONE_RE, "[REDACTED_PHONE]", "phone")
    _sub(BANK_STANDALONE_RE, "[REDACTED_BANK_ACCOUNT]", "bank_account")
    _sub(SALARY_CONTEXT_RE, lambda m: f"{m.group(1)}[REDACTED_SALARY]", "salary")
    _sub(LARGE_CURRENCY_RE, "[REDACTED_SALARY]", "salary")

    return RedactionResult(
        text=current,
        redacted_types=redacted_types,
        redaction_count=count,
    )
