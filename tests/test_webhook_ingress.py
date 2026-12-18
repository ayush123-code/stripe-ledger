"""Week 3 ingress bar. 200 means archived and queued, not booked."""

import hashlib
import hmac
import json
import time

import pytest
from fastapi.testclient import TestClient

from stripe_ledger.config import settings
from stripe_ledger.ingress.app import app
from stripe_ledger.queue import queue_url, reset_queue_client, sqs_client

EVENT = {
    "id": "evt_1",
    "object": "event",
    "type": "payment_intent.succeeded",
    "data": {"object": {"id": "pi_1", "amount": 1000}},
}


def signed_header(payload: bytes, secret: str | None = None) -> str:
    secret = secret or settings.stripe_webhook_secret
    timestamp = str(int(time.time()))
    signed = timestamp.encode() + b"." + payload
    digest = hmac.new(secret.encode(), signed, hashlib.sha256).hexdigest()
    return f"t={timestamp},v1={digest}"


def drain() -> list[str]:
    reset_queue_client()
    url = queue_url()
    client = sqs_client()
    bodies: list[str] = []
    while True:
        resp = client.receive_message(
            QueueUrl=url, MaxNumberOfMessages=10, WaitTimeSeconds=0, VisibilityTimeout=1
        )
        messages = resp.get("Messages", [])
        if not messages:
            break
        for msg in messages:
            bodies.append(msg["Body"])
            client.delete_message(QueueUrl=url, ReceiptHandle=msg["ReceiptHandle"])
    return bodies


@pytest.fixture
def client(tmp_path, monkeypatch):
    monkeypatch.setattr(settings, "archive_dir", str(tmp_path))
    reset_queue_client()
    drain()
    yield TestClient(app)
    drain()


def test_missing_signature_is_400_and_does_not_enqueue(client: TestClient, tmp_path) -> None:
    body = json.dumps(EVENT).encode()
    response = client.post("/webhooks/stripe", content=body)
    assert response.status_code == 400
    assert drain() == []
    assert list(tmp_path.iterdir()) == []


def test_bad_signature_is_400_and_does_not_enqueue(client: TestClient) -> None:
    body = json.dumps(EVENT).encode()
    response = client.post(
        "/webhooks/stripe",
        content=body,
        headers={"Stripe-Signature": signed_header(body, secret="whsec_wrong")},
    )
    assert response.status_code == 400
    assert drain() == []


def test_valid_signature_returns_200_and_one_queue_message(
    client: TestClient, tmp_path
) -> None:
    body = json.dumps(EVENT).encode()
    response = client.post(
        "/webhooks/stripe",
        content=body,
        headers={"Stripe-Signature": signed_header(body)},
    )
    assert response.status_code == 200
    messages = drain()
    assert len(messages) == 1
    queued = json.loads(messages[0])
    assert queued["id"] == "evt_1"
    assert queued["type"] == "payment_intent.succeeded"
    archived = tmp_path / "evt_1.json"
    assert archived.read_bytes() == body


def test_archive_failure_is_500_and_does_not_enqueue(
    client: TestClient, monkeypatch
) -> None:
    def boom(event_id: str, payload: bytes) -> None:
        raise OSError("disk full")

    monkeypatch.setattr("stripe_ledger.ingress.app.archive_raw_event", boom)
    body = json.dumps(EVENT).encode()
    response = client.post(
        "/webhooks/stripe",
        content=body,
        headers={"Stripe-Signature": signed_header(body)},
    )
    assert response.status_code == 500
    assert drain() == []
