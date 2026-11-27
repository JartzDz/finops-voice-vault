from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    APP_NAME: str = "FinOps Voice Vault"
    APP_ENV: str = "development"

    SUPABASE_URL: str
    SUPABASE_SECRET_KEY: str

    CPU_THRESHOLD: float = 10
    ANOMALY_THRESHOLD: float = 30
    RIGHTSIZING_SAVINGS_RATE: float = 0.5

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore"
    )


settings = Settings()