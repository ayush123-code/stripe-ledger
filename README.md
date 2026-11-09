# stripe-ledger

SaaS billing backend: Stripe webhooks ack on HTTP, money posts on a worker into an append-only Postgres ledger.

**Week 1–2 (now):** domain + invariant tests + local Compose. No Stripe, no AWS, no Kubernetes.

## Run

```bash
docker compose up -d postgres elasticmq
python -m venv .venv
.venv\Scripts\activate
pip install -e ".[dev]"
pytest
```

Health (optional): `docker compose up --build ingress` then `http://localhost:8080/healthz`.

## Layout

- `src/stripe_ledger/posting.py` — the only way money is written
- `migrations/001_init.sql` — accounts, processed_events, entries
- `tests/test_ledger_invariants.py` — the week 1–2 bar
- `GLOSSARY.md` — **you** write this
