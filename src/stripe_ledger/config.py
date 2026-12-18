from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    database_url: str = "postgresql+psycopg://ledger:ledger@localhost:5432/ledger"
    sqs_endpoint_url: str = "http://localhost:9324"
    sqs_queue_name: str = "stripe-events"
    aws_region: str = "us-east-1"
    aws_access_key_id: str = "local"
    aws_secret_access_key: str = "local"
    stripe_webhook_secret: str = "whsec_test"
    archive_dir: str = "data/webhooks"


settings = Settings()
