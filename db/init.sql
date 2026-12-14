-- HR/IT Helpdesk Agent PostgreSQL Schema & Least-Privilege Roles
-- Safe to re-run (idempotent DDL and role creation).

CREATE TABLE IF NOT EXISTS employees (
    employee_id VARCHAR(16) PRIMARY KEY,
    full_name   VARCHAR(100) NOT NULL,
    department  VARCHAR(60) NOT NULL,
    job_title   VARCHAR(80) NOT NULL,
    manager_id  VARCHAR(16) REFERENCES employees(employee_id),
    location    VARCHAR(60) NOT NULL,
    join_date   DATE NOT NULL,
    email       VARCHAR(120) UNIQUE NOT NULL,
    phone       VARCHAR(30) NOT NULL,
    salary_inr  INTEGER NOT NULL
);

CREATE TABLE IF NOT EXISTS leave_balances (
    id             SERIAL PRIMARY KEY,
    employee_id    VARCHAR(16) NOT NULL REFERENCES employees(employee_id) ON DELETE CASCADE,
    leave_type     VARCHAR(30) NOT NULL CHECK (leave_type IN ('casual', 'sick', 'earned')),
    total_days     INTEGER NOT NULL CHECK (total_days >= 0),
    used_days      INTEGER NOT NULL DEFAULT 0 CHECK (used_days >= 0),
    remaining_days INTEGER GENERATED ALWAYS AS (total_days - used_days) STORED,
    year           INTEGER NOT NULL DEFAULT 2026,
    UNIQUE (employee_id, leave_type, year)
);

CREATE TABLE IF NOT EXISTS assets (
    asset_id      VARCHAR(20) PRIMARY KEY,
    employee_id   VARCHAR(16) REFERENCES employees(employee_id) ON DELETE SET NULL,
    asset_type    VARCHAR(40) NOT NULL,
    model         VARCHAR(100) NOT NULL,
    serial_number VARCHAR(60) UNIQUE NOT NULL,
    assigned_date DATE NOT NULL,
    status        VARCHAR(30) NOT NULL DEFAULT 'assigned'
);

CREATE SEQUENCE IF NOT EXISTS ticket_num_seq START WITH 1010 INCREMENT BY 1;

CREATE TABLE IF NOT EXISTS tickets (
    ticket_id   VARCHAR(20) PRIMARY KEY DEFAULT ('TKT-' || nextval('ticket_num_seq')::TEXT),
    employee_id VARCHAR(16) NOT NULL REFERENCES employees(employee_id),
    category    VARCHAR(20) NOT NULL CHECK (category IN ('HR', 'IT')),
    subject     VARCHAR(200) NOT NULL,
    description TEXT NOT NULL,
    priority    VARCHAR(20) NOT NULL DEFAULT 'medium' CHECK (priority IN ('low', 'medium', 'high')),
    status      VARCHAR(20) NOT NULL DEFAULT 'open' CHECK (status IN ('open', 'in_progress', 'resolved', 'closed')),
    created_at  TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

-- Least-privilege roles (no passwords hardcoded in SQL; set from .env by db/seed.py)
DO $$
BEGIN
    IF NOT EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'helpdesk_reader') THEN
        CREATE ROLE helpdesk_reader WITH LOGIN;
    END IF;
    IF NOT EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'helpdesk_ticket_writer') THEN
        CREATE ROLE helpdesk_ticket_writer WITH LOGIN;
    END IF;
END
$$;

-- Read-only role: SELECT only across the 4 tables
REVOKE ALL ON ALL TABLES IN SCHEMA public FROM helpdesk_reader;
GRANT USAGE ON SCHEMA public TO helpdesk_reader;
GRANT SELECT ON employees, leave_balances, assets, tickets TO helpdesk_reader;

-- Ticket-writer role: INSERT only on tickets + sequence + narrow RETURNING columns
REVOKE ALL ON ALL TABLES IN SCHEMA public FROM helpdesk_ticket_writer;
GRANT USAGE ON SCHEMA public TO helpdesk_ticket_writer;
GRANT INSERT ON tickets TO helpdesk_ticket_writer;
GRANT SELECT (ticket_id, employee_id, category, subject, priority, status, created_at)
    ON tickets TO helpdesk_ticket_writer;
GRANT USAGE, SELECT ON SEQUENCE ticket_num_seq TO helpdesk_ticket_writer;
