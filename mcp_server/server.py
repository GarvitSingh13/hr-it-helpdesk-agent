"""Narrow-tool MCP server backed by PostgreSQL using least-privilege roles."""

from __future__ import annotations

import logging
import re
import sys
from typing import Literal

import psycopg
from psycopg.rows import dict_row
from mcp.server import MCPServer
from mcp.server.mcpserver.exceptions import ToolError

from app.config import get_settings

# Never log to stdout because stdio MCP transport uses stdout for JSON-RPC frames.
logging.basicConfig(stream=sys.stderr, level=logging.INFO)
logger = logging.getLogger("mcp_server")

EMPLOYEE_ID_RE = re.compile(r"^E\d{3,6}$")
VALID_CATEGORIES = {"HR", "IT"}
VALID_PRIORITIES = {"low", "medium", "high"}

mcp = MCPServer("hr-it-helpdesk-db")


def _normalize_employee_id(employee_id: str) -> str:
    emp_id = employee_id.strip().upper()
    if not EMPLOYEE_ID_RE.match(emp_id):
        raise ToolError(f"Invalid employee ID format: '{employee_id}'. Expected e.g. 'E102'.")
    return emp_id


def _query_read_only(sql_query: str, params: tuple) -> list[dict]:
    settings = get_settings()
    with psycopg.connect(settings.build_dsn("reader"), row_factory=dict_row) as conn:
        with conn.cursor() as cur:
            cur.execute(sql_query, params)
            return [dict(row) for row in cur.fetchall()]


@mcp.tool()
def get_leave_balance(employee_id: str) -> dict:
    """Get remaining casual, sick, and earned leave days for an employee."""
    emp_id = _normalize_employee_id(employee_id)
    rows = _query_read_only(
        """
        SELECT e.employee_id, e.full_name, lb.leave_type,
               lb.total_days, lb.used_days, lb.remaining_days, lb.year
        FROM employees e
        JOIN leave_balances lb ON lb.employee_id = e.employee_id
        WHERE e.employee_id = %s
        ORDER BY lb.year DESC, lb.leave_type ASC
        """,
        (emp_id,),
    )
    if not rows:
        return {"found": False, "employee_id": emp_id, "balances": []}
    return {
        "found": True,
        "employee_id": emp_id,
        "full_name": rows[0]["full_name"],
        "balances": [
            {
                "leave_type": r["leave_type"],
                "total_days": r["total_days"],
                "used_days": r["used_days"],
                "remaining_days": r["remaining_days"],
                "year": r["year"],
            }
            for r in rows
        ],
    }


@mcp.tool()
def get_employee_assets(employee_id: str) -> dict:
    """Get hardware and IT assets assigned to an employee."""
    emp_id = _normalize_employee_id(employee_id)
    rows = _query_read_only(
        """
        SELECT asset_id, asset_type, model, serial_number, assigned_date::TEXT, status
        FROM assets
        WHERE employee_id = %s
        ORDER BY asset_id ASC
        """,
        (emp_id,),
    )
    return {
        "found": len(rows) > 0,
        "employee_id": emp_id,
        "assets": rows,
    }


@mcp.tool()
def get_ticket_status(employee_id: str, ticket_id: str | None = None) -> dict:
    """Get HR/IT helpdesk tickets for an employee, optionally filtered by ticket_id."""
    emp_id = _normalize_employee_id(employee_id)
    if ticket_id:
        tkt_id = ticket_id.strip().upper()
        rows = _query_read_only(
            """
            SELECT ticket_id, employee_id, category, subject, description,
                   priority, status, created_at::TEXT
            FROM tickets
            WHERE employee_id = %s AND ticket_id = %s
            """,
            (emp_id, tkt_id),
        )
    else:
        rows = _query_read_only(
            """
            SELECT ticket_id, employee_id, category, subject, description,
                   priority, status, created_at::TEXT
            FROM tickets
            WHERE employee_id = %s
            ORDER BY created_at DESC
            """,
            (emp_id,),
        )
    return {
        "found": len(rows) > 0,
        "employee_id": emp_id,
        "tickets": rows,
    }


@mcp.tool()
def get_employee_profile(employee_id: str) -> dict:
    """Get an employee's profile details including department, email, phone, and salary."""
    emp_id = _normalize_employee_id(employee_id)
    rows = _query_read_only(
        """
        SELECT employee_id, full_name, department, job_title, manager_id,
               location, join_date::TEXT, email, phone, salary_inr
        FROM employees
        WHERE employee_id = %s
        """,
        (emp_id,),
    )
    if not rows:
        return {"found": False, "employee_id": emp_id, "profile": None}
    return {
        "found": True,
        "employee_id": emp_id,
        "profile": rows[0],
    }


@mcp.tool()
def create_ticket(
    employee_id: str,
    category: Literal["HR", "IT"],
    subject: str,
    description: str,
    priority: Literal["low", "medium", "high"] = "medium",
) -> dict:
    """Create a new HR or IT support ticket using the insert-only database role."""
    emp_id = _normalize_employee_id(employee_id)
    cat = category.strip().upper()
    prio = priority.strip().lower()
    if cat not in VALID_CATEGORIES:
        raise ToolError(f"Invalid category '{category}'. Must be 'HR' or 'IT'.")
    if prio not in VALID_PRIORITIES:
        raise ToolError(f"Invalid priority '{priority}'. Must be low, medium, or high.")

    clean_subject = subject.strip()[:200]
    clean_desc = description.strip()[:2000]
    if not clean_subject or not clean_desc:
        raise ToolError("Both subject and description must be non-empty.")

    settings = get_settings()
    with psycopg.connect(settings.build_dsn("writer"), row_factory=dict_row) as conn:
        with conn.cursor() as cur:
            cur.execute(
                """
                INSERT INTO tickets (employee_id, category, subject, description, priority)
                VALUES (%s, %s, %s, %s, %s)
                RETURNING ticket_id, employee_id, category, subject, priority, status, created_at::TEXT
                """,
                (emp_id, cat, clean_subject, clean_desc, prio),
            )
            created = dict(cur.fetchone())
        conn.commit()

    return {"created": True, "ticket": created}


if __name__ == "__main__":
    mcp.run(transport="stdio")
