from pathlib import Path

from stripe_ledger.config import settings


def archive_raw_event(event_id: str, payload: bytes) -> None:
    """Write the verified raw body. Raises on failure so ingress must not 200."""
    if not event_id or any(sep in event_id for sep in ("/", "\\", "..")):
        raise ValueError("event_id is not a safe archive key")
    directory = Path(settings.archive_dir)
    directory.mkdir(parents=True, exist_ok=True)
    (directory / f"{event_id}.json").write_bytes(payload)
