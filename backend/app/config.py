from pathlib import Path

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    app_name: str = "CodeAtlas"
    database_url: str = "sqlite:///./data/codeatlas.db"
    data_dir: Path = Path("./data")
    upload_limit_bytes: int = 100 * 1024 * 1024
    cors_origins: list[str] = ["http://localhost:5173"]
    ai_base_url: str | None = None
    ai_api_key: str | None = None
    ai_model: str = "local-model"

    model_config = SettingsConfigDict(
        env_file=".env",
        env_prefix="CODEATLAS_",
        extra="ignore",
    )


settings = Settings()

