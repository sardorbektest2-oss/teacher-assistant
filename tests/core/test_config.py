"""Sozlamalar: env'dan öqiş va tuşunarli xatolar."""

from pathlib import Path

import pytest

from app.core.config import ConfigError, load_settings


@pytest.fixture
def clean_env(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> pytest.MonkeyPatch:
    # .env yöq papkada işlaymiz va loyihaga oid özgaruvçilarni tozalaymiz
    monkeypatch.chdir(tmp_path)
    for name in ("TELEGRAM_BOT_TOKEN", "OPENROUTER_API_KEY", "TEACHER_TELEGRAM_IDS", "HOST"):
        monkeypatch.delenv(name, raising=False)
    return monkeypatch


def test_reads_env_and_splits_teacher_ids(clean_env: pytest.MonkeyPatch) -> None:
    clean_env.setenv("TELEGRAM_BOT_TOKEN", "1:abc")
    clean_env.setenv("OPENROUTER_API_KEY", "key")
    clean_env.setenv("TEACHER_TELEGRAM_IDS", "111, 222,")

    settings = load_settings()

    assert settings.teacher_telegram_ids == frozenset({111, 222})
    assert settings.openrouter_model == "qwen/qwen3.8-27b"
    assert settings.dashboard_url == "http://127.0.0.1:8000"


def test_missing_keys_are_named_without_values(clean_env: pytest.MonkeyPatch) -> None:
    clean_env.setenv("OPENROUTER_API_KEY", "super-secret-value")

    with pytest.raises(ConfigError) as error:
        load_settings()

    message = str(error.value)
    assert "TELEGRAM_BOT_TOKEN" in message
    assert ".env.example" in message
    assert "super-secret-value" not in message


def test_blank_token_is_rejected(clean_env: pytest.MonkeyPatch) -> None:
    clean_env.setenv("TELEGRAM_BOT_TOKEN", "   ")
    clean_env.setenv("OPENROUTER_API_KEY", "key")

    with pytest.raises(ConfigError, match="TELEGRAM_BOT_TOKEN"):
        load_settings()


def test_non_loopback_host_is_rejected(clean_env: pytest.MonkeyPatch) -> None:
    clean_env.setenv("TELEGRAM_BOT_TOKEN", "1:abc")
    clean_env.setenv("OPENROUTER_API_KEY", "key")
    clean_env.setenv("HOST", "0.0.0.0")

    with pytest.raises(ConfigError, match="no auth"):
        load_settings()


def test_teacher_ids_must_be_numbers(clean_env: pytest.MonkeyPatch) -> None:
    clean_env.setenv("TELEGRAM_BOT_TOKEN", "1:abc")
    clean_env.setenv("OPENROUTER_API_KEY", "key")
    clean_env.setenv("TEACHER_TELEGRAM_IDS", "abc")

    with pytest.raises(ConfigError, match="TEACHER_TELEGRAM_IDS"):
        load_settings()
