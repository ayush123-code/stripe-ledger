-- Week 1-2 schema. No UPDATE of posted journal lines is allowed by the app.
-- Balances are derived: SUM(debit) / SUM(credit) per account.

CREATE TABLE IF NOT EXISTS accounts (
    id TEXT PRIMARY KEY,
    name TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS processed_events (
    event_id TEXT PRIMARY KEY,
    posted_at TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE TABLE IF NOT EXISTS entries (
    id BIGSERIAL PRIMARY KEY,
    event_id TEXT NOT NULL REFERENCES processed_events (event_id),
    account_id TEXT NOT NULL REFERENCES accounts (id),
    debit NUMERIC(12, 2) NOT NULL DEFAULT 0 CHECK (debit >= 0),
    credit NUMERIC(12, 2) NOT NULL DEFAULT 0 CHECK (credit >= 0),
    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    CHECK (debit > 0 OR credit > 0),
    CHECK (NOT (debit > 0 AND credit > 0))
);

CREATE INDEX IF NOT EXISTS entries_event_id_idx ON entries (event_id);

INSERT INTO accounts (id, name) VALUES
    ('cash', 'Cash'),
    ('revenue', 'Revenue')
ON CONFLICT (id) DO NOTHING;
