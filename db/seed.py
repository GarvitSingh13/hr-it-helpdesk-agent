"""Idempotent database schema initializer and fictional data seeder (E101-E110)."""

from __future__ import annotations

from pathlib import Path
import psycopg
from psycopg import sql

from app.config import get_settings

INIT_SQL_PATH = Path(__file__).resolve().parent / "init.sql"

EMPLOYEES = [
    ("E101", "Aarav Mehta", "Engineering", "Engineering Manager", None, "Bengaluru", "2022-03-15", "aarav.mehta@acmecorp.example", "+91-98100-11001", 3200000),
    ("E102", "Priya Nair", "Engineering", "Senior Software Engineer", "E101", "Bengaluru", "2023-06-01", "priya.nair@acmecorp.example", "+91-98201-44210", 1850000),
    ("E103", "Kabir Sharma", "People Operations", "HR Business Partner", None, "Mumbai", "2021-11-10", "kabir.sharma@acmecorp.example", "+91-98302-55320", 1600000),
    ("E104", "Ananya Iyer", "IT Operations", "IT Systems Administrator", None, "Bengaluru", "2022-08-22", "ananya.iyer@acmecorp.example", "+91-98403-66430", 1450000),
    ("E105", "Rohan Verma", "Product", "Product Manager", "E101", "Delhi NCR", "2023-01-09", "rohan.verma@acmecorp.example", "+91-98504-77540", 2100000),
    ("E106", "Sneha Kulkarni", "Engineering", "Software Engineer", "E101", "Pune", "2024-02-12", "sneha.kulkarni@acmecorp.example", "+91-98605-88650", 1350000),
    ("E107", "Vikram Desai", "Finance", "Senior Financial Analyst", None, "Mumbai", "2022-05-18", "vikram.desai@acmecorp.example", "+91-98706-99760", 1550000),
    ("E108", "Meera Krishnan", "Design", "Product Designer", "E105", "Bengaluru", "2024-04-01", "meera.krishnan@acmecorp.example", "+91-98807-10870", 1400000),
    ("E109", "Arjun Patel", "IT Operations", "Helpdesk Engineer", "E104", "Hyderabad", "2023-09-14", "arjun.patel@acmecorp.example", "+91-98908-21980", 950000),
    ("E110", "Divya Menon", "People Operations", "Talent Acquisition Lead", "E103", "Chennai", "2023-07-03", "divya.menon@acmecorp.example", "+91-99009-32090", 1300000),
]

LEAVE_BALANCES = [
    # (employee_id, leave_type, total_days, used_days, year)
    ("E101", "casual", 12, 3, 2026),
    ("E101", "sick", 10, 1, 2026),
    ("E101", "earned", 18, 5, 2026),
    ("E102", "casual", 12, 4, 2026),
    ("E102", "sick", 10, 2, 2026),
    ("E102", "earned", 18, 6, 2026),
    ("E103", "casual", 12, 2, 2026),
    ("E103", "sick", 10, 0, 2026),
    ("E103", "earned", 18, 4, 2026),
    ("E104", "casual", 12, 5, 2026),
    ("E104", "sick", 10, 3, 2026),
    ("E104", "earned", 18, 2, 2026),
    ("E105", "casual", 12, 6, 2026),
    ("E105", "sick", 10, 1, 2026),
    ("E105", "earned", 18, 8, 2026),
    ("E106", "casual", 12, 1, 2026),
    ("E106", "sick", 10, 0, 2026),
    ("E106", "earned", 15, 3, 2026),
    ("E107", "casual", 12, 4, 2026),
    ("E107", "sick", 10, 2, 2026),
    ("E107", "earned", 18, 7, 2026),
    ("E108", "casual", 12, 2, 2026),
    ("E108", "sick", 10, 1, 2026),
    ("E108", "earned", 15, 2, 2026),
    ("E109", "casual", 12, 3, 2026),
    ("E109", "sick", 10, 2, 2026),
    ("E109", "earned", 18, 4, 2026),
    ("E110", "casual", 12, 5, 2026),
    ("E110", "sick", 10, 0, 2026),
    ("E110", "earned", 18, 6, 2026),
]

ASSETS = [
    ("AST-1001", "E101", "Laptop", "MacBook Pro 16 M3 Pro", "SN-MBP16-1001", "2024-01-15", "assigned"),
    ("AST-1002", "E102", "Laptop", "MacBook Pro 14 M3", "SN-MBP14-1002", "2023-06-05", "assigned"),
    ("AST-1003", "E102", "Security Key", "YubiKey 5C NFC", "SN-YUBI-1003", "2023-06-05", "assigned"),
    ("AST-1004", "E102", "Monitor", "Dell UltraSharp 27 4K", "SN-DELL27-1004", "2023-07-01", "assigned"),
    ("AST-1005", "E103", "Laptop", "ThinkPad X1 Carbon Gen 11", "SN-TPX1-1005", "2023-03-10", "assigned"),
    ("AST-1006", "E104", "Laptop", "ThinkPad T14s Gen 4", "SN-TPT14-1006", "2023-08-12", "assigned"),
    ("AST-1007", "E105", "Laptop", "MacBook Air 15 M3", "SN-MBA15-1007", "2024-02-20", "assigned"),
    ("AST-1008", "E106", "Laptop", "MacBook Pro 14 M3", "SN-MBP14-1008", "2024-02-15", "assigned"),
    ("AST-1009", "E107", "Laptop", "Dell Latitude 7440", "SN-DL7440-1009", "2023-10-01", "assigned"),
    ("AST-1010", "E108", "Laptop", "MacBook Pro 16 M3", "SN-MBP16-1010", "2024-04-03", "assigned"),
    ("AST-1011", "E109", "Laptop", "ThinkPad T14 Gen 4", "SN-TPT14-1011", "2023-09-18", "assigned"),
    ("AST-1012", "E110", "Laptop", "MacBook Air 13 M2", "SN-MBA13-1012", "2023-07-10", "assigned"),
]

TICKETS = [
    ("TKT-1001", "E102", "IT", "VPN client disconnects after 30 minutes", "WireGuard profile drops intermittently on macOS Sequoia.", "medium", "in_progress"),
    ("TKT-1002", "E102", "HR", "Update emergency contact details", "Need to update secondary emergency phone number in HRIS.", "low", "resolved"),
    ("TKT-1003", "E105", "IT", "Request Figma Enterprise license", "Need edit seat for Q2 product roadmap sprint.", "medium", "open"),
    ("TKT-1004", "E106", "HR", "Clarify relocation reimbursement receipt format", "Checking whether GST invoice is mandatory for cab receipts.", "low", "open"),
]


def seed_database() -> dict[str, int]:
    """Apply schema DDL, synchronize role passwords from Settings, and seed sample data."""
    settings = get_settings()
    admin_dsn = settings.build_dsn("admin")
    # Validate reader/writer passwords are set in .env before applying ALTER ROLE
    settings.build_dsn("reader")
    settings.build_dsn("writer")
    init_sql = INIT_SQL_PATH.read_text(encoding="utf-8")

    with psycopg.connect(admin_dsn) as conn:
        with conn.cursor() as cur:
            cur.execute(init_sql)

            # Ensure least-privilege role passwords match .env configuration
            cur.execute(
                sql.SQL("ALTER ROLE {} WITH PASSWORD {}").format(
                    sql.Identifier(settings.postgres_reader_user),
                    sql.Literal(settings.postgres_reader_password),
                )
            )
            cur.execute(
                sql.SQL("ALTER ROLE {} WITH PASSWORD {}").format(
                    sql.Identifier(settings.postgres_writer_user),
                    sql.Literal(settings.postgres_writer_password),
                )
            )

            for emp in EMPLOYEES:
                cur.execute(
                    """
                    INSERT INTO employees (
                        employee_id, full_name, department, job_title,
                        manager_id, location, join_date, email, phone, salary_inr
                    )
                    VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
                    ON CONFLICT (employee_id) DO NOTHING
                    """,
                    emp,
                )

            for lb in LEAVE_BALANCES:
                cur.execute(
                    """
                    INSERT INTO leave_balances (
                        employee_id, leave_type, total_days, used_days, year
                    )
                    VALUES (%s, %s, %s, %s, %s)
                    ON CONFLICT (employee_id, leave_type, year) DO NOTHING
                    """,
                    lb,
                )

            for asset in ASSETS:
                cur.execute(
                    """
                    INSERT INTO assets (
                        asset_id, employee_id, asset_type, model,
                        serial_number, assigned_date, status
                    )
                    VALUES (%s, %s, %s, %s, %s, %s, %s)
                    ON CONFLICT (asset_id) DO NOTHING
                    """,
                    asset,
                )

            for ticket in TICKETS:
                cur.execute(
                    """
                    INSERT INTO tickets (
                        ticket_id, employee_id, category, subject,
                        description, priority, status
                    )
                    VALUES (%s, %s, %s, %s, %s, %s, %s)
                    ON CONFLICT (ticket_id) DO NOTHING
                    """,
                    ticket,
                )

            # Fetch row counts to report real database state
            counts = {}
            for table in ("employees", "leave_balances", "assets", "tickets"):
                cur.execute(
                    sql.SQL("SELECT COUNT(*) FROM {}").format(sql.Identifier(table))
                )
                counts[table] = cur.fetchone()[0]

        conn.commit()

    return counts


if __name__ == "__main__":
    result = seed_database()
    print("Database seeded successfully:", result)
