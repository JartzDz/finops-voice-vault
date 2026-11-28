from decimal import Decimal

from pydantic import Field, SecretStr
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    APP_NAME: str = "FinOps Voice Vault"
    APP_ENV: str = "development"
    SUPABASE_URL: str = ""
    SUPABASE_SECRET_KEY: str = ""
    ADMIN_API_KEY: str = ""
    SOLANA_RPC_URL: str = "https://api.devnet.solana.com"
    SOLANA_VAULT_PRIVATE_KEY: SecretStr = SecretStr("")
    SOLANA_SAVINGS_PUBLIC_KEY: str = ""
    SOLANA_USDC_MINT: str = ""
    ELEVENLABS_API_KEY: str = ""
    ELEVENLABS_VOICE_ID: str = ""
    ELEVENLABS_MODEL_ID: str = "eleven_multilingual_v2"
    FIRECRAWL_API_KEY: str = ""
    GEMINI_API_KEY: str = ""
    GEMINI_MODEL: str = "gemini-3.5-flash-lite"
    CORS_ORIGINS: list[str] = ["http://localhost:5173", "http://127.0.0.1:5173"]
    CPU_THRESHOLD: Decimal = Field(default=Decimal("10"), ge=0, le=100)
    ANOMALY_THRESHOLD: Decimal = Field(default=Decimal("30"), ge=0)
    RIGHTSIZING_SAVINGS_RATE: Decimal = Field(default=Decimal("0.5"), ge=0, le=1)

    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", extra="ignore")


settings = Settings()
