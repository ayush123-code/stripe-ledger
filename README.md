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

Health: `docker compose up --build -d ingress` then `http://localhost:8080/healthz`.

Webhook (week 3, worker still idle):

```powershell
docker compose up -d postgres elasticmq
.\.venv\Scripts\pip install -e ".[dev]"
.\.venv\Scripts\pytest.exe tests/test_webhook_ingress.py tests/test_ledger_invariants.py
```

Live Stripe CLI (your machine): put `whsec_...` from `stripe listen` into `.env` as `STRIPE_WEBHOOK_SECRET`, run ingress, then:

```powershell
stripe listen --forward-to localhost:8080/webhooks/stripe
stripe trigger payment_intent.succeeded
```

A 200 means the event is on ElasticMQ, not that the ledger posted.

## Layout

- `src/stripe_ledger/posting.py` — the only way money is written
- `migrations/001_init.sql` — accounts, processed_events, entries
- `tests/test_ledger_invariants.py` — the week 1–2 bar
- `GLOSSARY.md` — **you** write this
