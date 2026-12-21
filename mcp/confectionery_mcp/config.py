from pathlib import Path

from pydantic_settings import BaseSettings, SettingsConfigDict

ROOT = Path(__file__).resolve().parents[2]


class Settings(BaseSettings):
    """Read from the process environment, then from <repo>/.env.

    Reading .env here means the Claude Desktop config does not need to contain any secret.
    """

    model_config = SettingsConfigDict(extra="ignore", env_file=ROOT / ".env")

    api_url: str = "http://localhost:8000"  # the API is published on localhost:8000 by docker compose
    api_admin_token: str = ""
    mcp_actor: str = "agent:mcp"  # actor name in audit_log
    confirm_ttl_seconds: int = 300  # how long a proposed change can wait for confirm_action
