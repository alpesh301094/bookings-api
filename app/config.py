from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    database_url: str = "postgresql+psycopg://hotel:hotel_pass@localhost:5433/bookings"
    secret_key: str  # no default: the app must not start without a real secret
    access_token_minutes: int = 30
    log_level: str = "INFO"


settings = Settings()
