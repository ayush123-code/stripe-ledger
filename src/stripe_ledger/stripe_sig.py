from stripe import SignatureVerificationError, WebhookSignature

from stripe_ledger.config import settings


def verify_stripe_signature(payload: bytes, signature_header: str | None) -> None:
    """HMAC over the raw body. Raises SignatureVerificationError if invalid/missing."""
    if not signature_header:
        raise SignatureVerificationError("missing Stripe-Signature", None)
    if not settings.stripe_webhook_secret:
        raise SignatureVerificationError("webhook secret is not configured", None)
    WebhookSignature.verify_header(
        payload,
        signature_header,
        settings.stripe_webhook_secret,
        tolerance=300,
    )
