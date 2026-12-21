from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Everything comes from environment variables (.env). The code never hardcodes a provider."""

    model_config = SettingsConfigDict(extra="ignore", env_file=None)

    llm_base_url: str = "https://generativelanguage.googleapis.com/v1beta/openai/"
    llm_model: str = "gemini-2.5-flash"
    llm_api_key: str = ""
    api_url: str = "http://api:8000"  # backend base URL
    api_admin_token: str = ""
    max_tool_rounds: int = 6  # hard stop against tool-call loops
    history_limit: int = 30  # messages kept in the conversation window
