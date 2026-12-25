"""Smoke tests for configuration validation."""

from pathlib import Path

import pytest

from app.config import PROJECT_ROOT, load_settings


def test_load_settings_uses_safe_defaults() -> None:
    settings = load_settings({})

    assert settings.environment == "development"
    assert settings.max_upload_bytes == 50 * 1024 * 1024
    assert settings.data_dir == PROJECT_ROOT / "data"
    assert settings.reports_dir == PROJECT_ROOT / "reports"
    assert not settings.llm_configured


def test_load_settings_reads_optional_llm_settings() -> None:
    settings = load_settings(
        {
            "DAA_LLM_PROVIDER": "openai",
            "DAA_LLM_MODEL": "example-model",
            "DAA_LLM_API_KEY": "not-a-real-key",
        }
    )

    assert settings.llm_configured
    assert settings.llm_provider == "openai"


@pytest.mark.parametrize("value", ["0", "-1", "not-a-number"])
def test_load_settings_rejects_invalid_upload_limit(value: str) -> None:
    with pytest.raises(ValueError, match="DAA_MAX_UPLOAD_MB"):
        load_settings({"DAA_MAX_UPLOAD_MB": value})


def test_load_settings_rejects_paths_outside_project() -> None:
    with pytest.raises(ValueError, match="relative"):
        load_settings({"DAA_DATA_DIR": str(Path("C:/outside-project"))})



def test_load_settings_accepts_standard_gemini_environment_names() -> None:
    settings = load_settings({"GEMINI_API_KEY": "test-key", "GEMINI_MODEL": "gemini-test"})
    assert settings.llm_configured
    assert settings.llm_provider == "gemini"
    assert settings.llm_model == "gemini-test"
    assert settings.llm_api_key == "test-key"
