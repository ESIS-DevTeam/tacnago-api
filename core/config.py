from pathlib import Path
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    DATABASE_URL: str
    CORS_ORIGINS: str = "http://localhost:5173,http://127.0.0.1:5173"
    TACNA_MEDIA_DIR: Path | None = None
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")


settings = Settings()
