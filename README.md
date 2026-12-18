# stripe-ledger

SaaS billing backend: Stripe webhooks ack on HTTP, money posts on a worker into an append-only Postgres ledger.

**Week 3:** signature check, raw-body archive, SQS enqueue, worker posts `payment_intent.succeeded`, `refund.created`, and `refund.failed`.

## Run

```powershell
docker compose up -d postgres elasticmq
.\.venv\Scripts\activate
pip install -e ".[dev]"
pytest
```

Full stack: `docker compose up --build -d` then `http://localhost:8080/healthz`.

A 200 means the raw body is in `data/webhooks/` (or `ARCHIVE_DIR`) and the event is on ElasticMQ. It does not mean the ledger posted.

Live Stripe CLI (your machine): put `whsec_...` from `stripe listen` into `.env` as `STRIPE_WEBHOOK_SECRET`, run ingress and the worker, then:

```powershell
stripe listen --forward-to localhost:8080/webhooks/stripe
stripe trigger payment_intent.succeeded
```

Trigger the same fixture twice. Postgres should still have one journal for that `event_id`. Then trigger a refund and check four balanced rows.

## Layout

- `src/stripe_ledger/posting.py` — the only way money is written
- `src/stripe_ledger/ingress/app.py` — verify, archive, enqueue
- `src/stripe_ledger/worker/app.py` — poll SQS, post, ack
- `migrations/001_init.sql` — accounts, processed_events, entries
- `tests/test_ledger_invariants.py` — week 1–2 bar
- `tests/test_webhook_ingress.py` — signature, archive, queue
- `tests/test_worker.py` — post, duplicate, refund, skip, rollback
- `GLOSSARY.md` — **you** write this
