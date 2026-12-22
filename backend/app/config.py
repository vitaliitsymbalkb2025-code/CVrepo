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

    # ---- public site (stage 7). Every integration has a mode: "mock" works with no keys at all. ----
    # Where the site is reachable by browsers (used in payment return links and the product feed).
    site_url: str = "http://localhost:8081"
    # Prefix of the site that LiqPay can reach for server callbacks (needs a public HTTPS URL in real mode).
    public_base_url: str = "http://localhost:8081"
    payments_mode: str = "mock"  # mock | liqpay (liqpay is always used with sandbox=1: test payments only)
    liqpay_public_key: str = ""
    liqpay_private_key: str = ""
    shipping_mode: str = "mock"  # mock | nova_poshta
    np_api_key: str = ""
    # Sender data for creating a waybill (TTN); copy the refs from your Nova Poshta business cabinet / API
    np_city_sender: str = ""
    np_sender: str = ""
    np_sender_address: str = ""
    np_contact_sender: str = ""
    np_sender_phone: str = ""
    # Public order creation limit per IP (in-memory, single API instance)
    public_orders_per_window: int = 5
    public_orders_window_seconds: int = 600
    # A website order that is still unpaid after this long is cancelled, so it stops holding reserved stock
    unpaid_order_ttl_minutes: int = 120


settings = Settings()
