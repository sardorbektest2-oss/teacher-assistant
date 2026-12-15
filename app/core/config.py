"""Ilova sozlamalari: faqat environment yoki `.env` dan öqiladi va startda tekşiriladi."""

from typing import Annotated

from pydantic import Field, SecretStr, ValidationError, field_validator
from pydantic_settings import BaseSettings, NoDecode, SettingsConfigDict

LOOPBACK_HOSTS = frozenset({"127.0.0.1", "localhost"})
DEFAULT_MODEL = "qwen/qwen3.8-27b"


class ConfigError(RuntimeError):
    """Sozlamalar yetişmaydi yoki notöğri — xabar nimani va qayerda tuzatişni aytadi."""


class DatabaseSettings(BaseSettings):
    """Faqat DB manzili: Alembic CLI uçun boşqa kalitlarsiz işlaşi kerak."""

    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", extra="ignore")

    database_url: str = "sqlite+aiosqlite:///data/app.db"


class Settings(DatabaseSettings):
    """Ilovaning barça sozlamalari."""

    telegram_bot_token: SecretStr
    openrouter_api_key: SecretStr
    teacher_telegram_ids: Annotated[frozenset[int], NoDecode] = frozenset()
    openrouter_model: str = DEFAULT_MODEL
    openrouter_base_url: str = "https://openrouter.ai/api/v1"
    host: str = "127.0.0.1"
    port: int = Field(default=8000, ge=1, le=65535)
    quiz_auto_close_minutes: int = Field(default=30, ge=1, le=600)
    log_level: str = "INFO"

    @field_validator("telegram_bot_token", "openrouter_api_key")
    @classmethod
    def _not_blank(cls, value: SecretStr) -> SecretStr:
        if not value.get_secret_value().strip():
            raise ValueError("must not be empty")
        return value

    @field_validator("teacher_telegram_ids", mode="before")
    @classmethod
    def _split_ids(cls, value: object) -> object:
        # .env'da "111,222" körinişida yoziladi
        if isinstance(value, str):
            return frozenset(int(part) for part in value.split(",") if part.strip())
        return value

    @field_validator("host")
    @classmethod
    def _loopback_only(cls, value: str) -> str:
        # 1-bosqiçda dashboard'da auth yöq — tarmoqqa oçiş taqiqlangan
        if value not in LOOPBACK_HOSTS:
            raise ValueError(
                "dashboard has no auth in phase 1 — only 127.0.0.1 or localhost is allowed"
            )
        return value

    @property
    def dashboard_url(self) -> str:
        """Dashboard manzili (bot havolasi uçun)."""
        return f"http://{self.host}:{self.port}"


def load_settings() -> Settings:
    """Sozlamalarni yuklaydi.

    Returns:
        Tekşirilgan sozlamalar.

    Raises:
        ConfigError: Qiymat yetişmasa yoki notöğri bölsa (özgaruvçi nomlari bilan).
    """
    try:
        return Settings()
    except ValidationError as error:
        raise ConfigError(format_config_errors(error)) from error


def format_config_errors(error: ValidationError) -> str:
    """Pydantic xatosini özgaruvçi nomlari bilan qisqa matnga aylantiradi (qiymatlarsiz)."""
    lines = [
        f"  - {'.'.join(str(part) for part in item['loc']).upper()}: {item['msg']}"
        for item in error.errors()
    ]
    return (
        "Invalid configuration:\n"
        + "\n".join(lines)
        + "\nFix: copy .env.example to .env and fill in the values (see README.md)."
    )
