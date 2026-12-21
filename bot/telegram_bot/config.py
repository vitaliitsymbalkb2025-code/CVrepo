from confectionery_agent.config import Settings


class BotSettings(Settings):
    """Agent settings + Telegram settings, all from environment variables (.env)."""

    telegram_bot_token: str = ""
    telegram_allowed_ids: str = ""  # comma-separated Telegram user IDs

    @property
    def allowed_ids(self) -> frozenset[int]:
        ids = set()
        for part in self.telegram_allowed_ids.split(","):
            part = part.strip()
            if not part:
                continue
            if not part.lstrip("-").isdigit():
                raise ValueError(f"TELEGRAM_ALLOWED_IDS must contain numbers only, got '{part}'")
            ids.add(int(part))
        return frozenset(ids)

    def validate_for_start(self) -> None:
        """Fail closed: refuse to start without a token or with an empty whitelist."""
        if not self.telegram_bot_token:
            raise SystemExit("TELEGRAM_BOT_TOKEN is empty. Create a bot in @BotFather and put the token into .env")
        if not self.allowed_ids:
            raise SystemExit("TELEGRAM_ALLOWED_IDS is empty: refusing to start a bot that anyone could use. "
                             "Put your Telegram user ID into .env")
