from fastapi import FastAPI

app = FastAPI(title="stripe-ledger ingress", version="0.1.0")


@app.get("/healthz")
def healthz() -> dict[str, bool]:
    """Liveness only. Week 1-2: no Stripe, no enqueue."""
    return {"ok": True}
