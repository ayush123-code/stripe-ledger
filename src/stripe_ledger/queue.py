import json

import boto3
from botocore.client import BaseClient
from botocore.exceptions import BotoCoreError, ClientError

from stripe_ledger.config import settings

_client: BaseClient | None = None
_queue_url: str | None = None


def sqs_client() -> BaseClient:
    global _client
    if _client is None:
        _client = boto3.client(
            "sqs",
            region_name=settings.aws_region,
            endpoint_url=settings.sqs_endpoint_url,
            aws_access_key_id=settings.aws_access_key_id,
            aws_secret_access_key=settings.aws_secret_access_key,
        )
    return _client


def queue_url() -> str:
    """Create the queue if needed, then return its URL."""
    global _queue_url
    if _queue_url is None:
        client = sqs_client()
        try:
            _queue_url = client.get_queue_url(QueueName=settings.sqs_queue_name)[
                "QueueUrl"
            ]
        except ClientError:
            _queue_url = client.create_queue(
                QueueName=settings.sqs_queue_name,
                Attributes={"VisibilityTimeout": "60"},
            )["QueueUrl"]
    return _queue_url


def send_stripe_event(event: dict) -> None:
    """Put the verified Stripe event on SQS. Raises on send failure (caller must not 200)."""
    body = json.dumps(event, separators=(",", ":"))
    try:
        sqs_client().send_message(QueueUrl=queue_url(), MessageBody=body)
    except (BotoCoreError, ClientError) as exc:
        raise RuntimeError(f"sqs send failed: {exc}") from exc


def reset_queue_client() -> None:
    """Tests: drop cached client after env changes."""
    global _client, _queue_url
    _client = None
    _queue_url = None
