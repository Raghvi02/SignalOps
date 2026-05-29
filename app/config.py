"""Application configuration.

All settings are read from environment variables (or a local `.env` file
during development). Reading them through Pydantic gives us type checking
and automatic validation at startup -- the app refuses to boot if a
required value is missing or malformed.
"""

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    DATABASE_URL: str
    API_KEY: str
    LOG_LEVEL: str = "INFO"

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
        case_sensitive=True,
    )


settings = Settings()
