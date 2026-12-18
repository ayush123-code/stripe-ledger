import json
import logging

from fastapi import FastAPI, Request, Response
from stripe import SignatureVerificationError

from stripe_ledger.archive import archive_raw_event
from stripe_ledger.queue import send_stripe_event
from stripe_ledger.stripe_sig import verify_stripe_signature

log = logging.getLogger("ingress")

app = FastAPI(title="stripe-ledger ingress", version="0.1.0")


@app.get("/healthz")
def healthz() -> dict[str, bool]:
    return {"ok": True}


@app.post("/webhooks/stripe")
async def stripe_webhook(request: Request) -> Response:
    """Verify raw-body HMAC, archive the body, enqueue, then 200. Does not post the ledger."""
    payload = await request.body()
    signature = request.headers.get("stripe-signature")
    try:
        verify_stripe_signature(payload, signature)
    except SignatureVerificationError as exc:
        log.warning("stripe signature rejected: %s", exc)
        return Response(status_code=400, content="invalid signature")

    try:
        event = json.loads(payload.decode("utf-8"))
    except (UnicodeDecodeError, json.JSONDecodeError):
        return Response(status_code=400, content="invalid json")

    if not isinstance(event, dict) or not event.get("id") or not event.get("type"):
        return Response(status_code=400, content="missing event id or type")

    try:
        archive_raw_event(event["id"], payload)
    except (OSError, ValueError):
        log.exception("archive failed for %s", event.get("id"))
        return Response(status_code=500, content="archive unavailable")

    try:
        send_stripe_event(event)
    except RuntimeError:
        log.exception("sqs send failed for %s", event.get("id"))
        return Response(status_code=500, content="queue unavailable")

    return Response(status_code=200, content="ok")
