"""Session-identity access control enforced in Python before any MCP call."""

from __future__ import annotations

import re
from typing import Literal

EMPLOYEE_ID_RE = re.compile(r"^E\d{3,6}$")
RoleType = Literal["employee", "hr_admin"]


def authorize_employee_access(
    requested_employee_id: str | None,
    session_employee_id: str,
    session_role: RoleType,
) -> tuple[bool, str, str]:
    """Validate target employee_id against the authenticated session identity.

    Returns:
        (allowed, target_employee_id, message)
    """
    session_emp = session_employee_id.strip().upper()
    target = (requested_employee_id or session_emp).strip().upper()

    if not EMPLOYEE_ID_RE.match(target):
        return (
            False,
            target,
            f"Invalid employee ID format: '{requested_employee_id}'. Expected e.g. 'E102'.",
        )

    if session_role == "hr_admin":
        return True, target, "Authorized as HR admin."

    if session_role != "employee":
        return False, target, f"Access denied: unrecognized session role '{session_role}'."

    if target != session_emp:
        return (
            False,
            target,
            (
                f"Access denied: you are logged in as employee {session_emp} and can only "
                f"access your own records (cannot access {target})."
            ),
        )

    return True, target, "Authorized for own employee records."
