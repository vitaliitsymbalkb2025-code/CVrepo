from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """All configuration comes from environment variables (see .env.example)."""

    model_config = SettingsConfigDict(extra="ignore")

    database_url: str
    # Shared secret for the X-API-Key header. Refuse to start with a short/empty one.
    api_admin_token: str = Field(min_length=16)
    # Admin panel login: password + key for signing session tokens. Empty = web login disabled (fail closed).
    admin_password: str = ""
    api_secret_key: str = ""
    session_ttl_seconds: int = 8 * 3600


settings = Settings()
