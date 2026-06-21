from pydantic_settings import BaseSettings
from typing import Optional


class Settings(BaseSettings):
    # ── WhatsApp (Meta Cloud API) ──────────────────────────────────────────
    WHATSAPP_TOKEN: str
    WHATSAPP_PHONE_NUMBER_ID: str
    WEBHOOK_VERIFY_TOKEN: str = "my_secret_verify_token"

    # ── AI Provider ────────────────────────────────────────────────────────
    # Set AI_PROVIDER to "claude" or "groq" and supply the matching key.
    # Groq is 100% free: https://console.groq.com
    AI_PROVIDER: str = "claude"
    ANTHROPIC_API_KEY: Optional[str] = None
    GROQ_API_KEY: Optional[str] = None

    # ── Google Calendar ────────────────────────────────────────────────────
    GOOGLE_CALENDAR_ID: str = "primary"          # or full calendar email address
    GOOGLE_CREDENTIALS_PATH: str = "google_credentials.json"

    # ── Business ───────────────────────────────────────────────────────────
    BUSINESS_NAME: str = "My Business"
    BUSINESS_TIMEZONE: str = "Asia/Kolkata"
    BUSINESS_HOURS_START: int = 9                # 9 AM
    BUSINESS_HOURS_END: int = 18                 # 6 PM
    APPOINTMENT_DURATION_MINUTES: int = 60

    class Config:
        env_file = ".env"
        extra = "ignore"


settings = Settings()
