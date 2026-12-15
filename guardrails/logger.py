"""Structured JSONL audit logger for guardrail blocks and PII redactions (no raw PII stored)."""

from __future__ import annotations

from datetime import datetime, timezone
import json
from pathlib import Path
from typing import Any

from app.config import get_settings
from guardrails.output_guard import redact_pii


def log_guardrail_event(
    event_type: str,
    reason: str,
    session_employee_id: str,
    session_role: str,
    input_channel: str = "text",
    category: str = "",
    message_snippet: str = "",
    extra: dict[str, Any] | None = None,
    log_path: Path | None = None,
) -> Path:
    """Append a PII-redacted JSONL audit entry for blocks, errors, or redactions."""
    settings = get_settings()
    target_path = log_path or Path(settings.audit_log_path)
    target_path.parent.mkdir(parents=True, exist_ok=True)

    safe_snippet = redact_pii(message_snippet[:200]).text if message_snippet else ""
    safe_reason = redact_pii(reason).text if reason else ""

    entry: dict[str, Any] = {
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "event_type": event_type,
        "category": category,
        "reason": safe_reason,
        "session_employee_id": session_employee_id,
        "session_role": session_role,
        "input_channel": input_channel,
        "redacted_preview": safe_snippet,
    }
    if extra:
        entry["details"] = extra

    with target_path.open("a", encoding="utf-8") as fh:
        fh.write(json.dumps(entry, ensure_ascii=False) + "\n")

    return target_path
