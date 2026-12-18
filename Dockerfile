FROM python:3.12-slim

WORKDIR /app
COPY pyproject.toml /app/pyproject.toml
COPY src /app/src
COPY migrations /app/migrations
RUN pip install --no-cache-dir -e ".[dev]"

ENV PYTHONUNBUFFERED=1
CMD ["python", "-m", "stripe_ledger.worker"]
