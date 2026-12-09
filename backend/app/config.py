from pathlib import Path

from pydantic import SecretStr
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=Path(__file__).resolve().parent.parent / ".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    database_url: str = ""
    test_database_url: str = ""
    demo_admin_password: SecretStr | None = None
    jwt_secret: SecretStr | None = None
    jwt_expire_minutes: int = 60
    frontend_origin: str = "http://localhost:5173"


settings = Settings()
